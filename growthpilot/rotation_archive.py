"""Offline preservation primitive, not a production cutover command.

Caller must stop and verify ALL writers externally before passing writers_stopped.
Keep writers stopped after this call. No keys, database records, or new active
backup generation are created. No archived file is deleted or overwritten.
"""
import os,json,re,fcntl
from pathlib import Path
from . import backup_maintenance as bm
from .rotation_preflight import fingerprint,snapshot_lock
from .core import Invalid

def _validate(root,service,expected):
    bm.plain_dir(root)
    rows=expected['payload']['sets']
    if {p.name for p in root.iterdir()}!={r['name'] for r in rows}|{'.lock'}:
        raise Invalid('Backup generation changed')
    for row in rows:
        if not re.fullmatch(bm.NAME,row['name']):raise Invalid('Invalid backup name')
        p=root/row['name'];bm.read_set(service,p)
        actual={f.name:{'size':f.stat().st_size,'sha256':bm.sha(f)} for f in sorted(bm.safe_files(p))}
        if actual!=row['files']:raise Invalid('Backup bytes changed')

def preserve_offline(directory,service,expected,*,pinned_digest,writers_stopped=False):
    if writers_stopped is not True:raise Invalid('Externally verified stopped writers required')
    if not re.fullmatch(r'[0-9a-f]{64}',pinned_digest or ''):raise Invalid('Pinned manifest digest required')
    if expected.get('cutover_authorized') is not False or expected.get('sha256')!=pinned_digest or fingerprint(expected['payload'])!=pinned_digest:
        raise Invalid('Manifest pin does not match')
    if not expected['payload']['sets']:raise Invalid('Empty generation')
    directory=Path(directory);bm.plain_dir(directory)
    archives=directory/'preserved-generations'
    archives.mkdir(mode=0o700,exist_ok=True);bm.plain_dir(archives)
    fd=os.open(archives/'.operation.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        entry=archives/pinned_digest;entry.mkdir(mode=0o700,exist_ok=True);bm.plain_dir(entry)
        source=directory/'managed-v1';target=entry/'managed-v1'
        if source.is_symlink() or target.is_symlink():raise Invalid('Symlink generation refused')
        if source.exists()==target.exists():raise Invalid('Ambiguous or missing generation; manual review required')
        location=source if source.exists() else target
        with snapshot_lock(location):
            _validate(location,service,expected)
            manifest=entry/'manifest.json';data=json.dumps(expected,sort_keys=True).encode()
            if manifest.exists() or manifest.is_symlink():
                if manifest.is_symlink() or manifest.read_bytes()!=data:raise Invalid('Archive manifest mismatch')
            else:
                out=os.open(manifest,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                with os.fdopen(out,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
                bm.sync_dir(entry);bm.sync_dir(archives);bm.sync_dir(directory)
            if location==source:
                source.rename(target)
            bm.sync_dir(directory);bm.sync_dir(entry)
            _validate(target,service,expected)
        return {'archive':str(target),'manifest_sha256':pinned_digest,'sets_preserved':len(expected['payload']['sets']),'writers_must_remain_stopped':True,'key_rotated':False}
    finally:os.close(fd)
