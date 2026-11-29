"""Read-only validation of a pinned QA duplicate-backup cleanup proposal.

No deletion API. The operator must independently verify the volume mapping and
that every writer is stopped. A successful result grants no deletion approval.
"""
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from .core import Invalid

NAME = re.compile(r"growthpilot-\d{8}-\d{6}\.db")
VOLUME = 'agentvire-work-assignment-qa-20261104'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def verify(directory, raw, pinned_digest, *, observed_volume, writers_stopped=False):
    if writers_stopped is not True or observed_volume!=VOLUME:
        raise Invalid('Stopped QA volume must be independently verified')
    if hashlib.sha256(raw).hexdigest()!=pinned_digest:
        raise Invalid('Manifest pin mismatch')
    m=json.loads(raw)
    if m.get('volume')!=VOLUME or m.get('directory')!='backups':
        raise Invalid('Unexpected cleanup scope')
    root=Path(directory)
    if root.name!='backups' or root.is_symlink() or not root.is_dir() or root.absolute()!=root.resolve():
        raise Invalid('Unsafe backup directory')
    kept=m.get('retain');removed=m.get('delete')
    if not isinstance(kept,list) or not kept or not isinstance(removed,list) or not removed:
        raise Invalid('Empty or invalid cleanup manifest')
    names=set();index={}
    for row in kept+removed:
        name=row.get('name','')
        if not isinstance(name,str) or not NAME.fullmatch(name) or name in names:
            raise Invalid('Invalid or repeated backup name')
        names.add(name)
        if type(row.get('bytes')) is not int or row['bytes']<=0 or not re.fullmatch('[0-9a-f]{64}',row.get('sha256','')):
            raise Invalid('Invalid backup fingerprint')
        p=root/name
        if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1:
            raise Invalid('Unsafe or missing backup')
        if any(Path(str(p)+suffix).exists() or Path(str(p)+suffix).is_symlink() for suffix in ('-wal','-shm','-journal')):
            raise Invalid('Sidecar-associated backup excluded')
        if p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:
            raise Invalid('Backup fingerprint changed')
    for row in kept:
        index[row['name']]=row
        with sqlite3.connect((root/row['name']).as_uri()+'?mode=ro&immutable=1',uri=True) as db:
            if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
                raise Invalid('Retained snapshot integrity failure')
    for row in removed:
        keeper=index.get(row.get('retain'))
        if not keeper or any(row[k]!=keeper[k] for k in ('bytes','sha256')):
            raise Invalid('No identical retained snapshot')
    reclaim=sum(r['bytes'] for r in removed)
    if reclaim!=m.get('reclaim_bytes') or len(names)!=m.get('examined'):
        raise Invalid('Manifest totals mismatch')
    return {'verified_duplicates':len(removed),'distinct_retained':len({r['sha256'] for r in kept}),
            'reclaim_bytes':reclaim,'manifest_sha256':pinned_digest,'deletion_authorized':False,
            'files_deleted':0,'limitations':'Writer quiescence and volume identity are external assertions; revalidate immediately before an approved cleanup.'}
