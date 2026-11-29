import hashlib,json,shutil,sqlite3,tempfile,unittest
from pathlib import Path
from growthpilot.qa_cleanup_verifier import verify,sha,VOLUME
from growthpilot.core import Invalid

class CleanupVerifierTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)/'backups';self.root.mkdir()
  self.a=self.root/'growthpilot-20261104-000001.db';self.b=self.root/'growthpilot-20261104-000002.db'
  with sqlite3.connect(self.a) as db:db.execute('create table example(id integer)')
  shutil.copyfile(self.a,self.b)
  row={'name':self.a.name,'bytes':self.a.stat().st_size,'sha256':sha(self.a)}
  self.m={'volume':VOLUME,'directory':'backups','retain':[row],'delete':[dict(row,name=self.b.name,retain=self.a.name)],'reclaim_bytes':row['bytes'],'examined':2}
 def run_check(self,**kw):
  raw=json.dumps(self.m).encode();args={'observed_volume':VOLUME,'writers_stopped':True};args.update(kw)
  return verify(self.root,raw,hashlib.sha256(raw).hexdigest(),**args)
 def test_read_only_success(self):
  before={p.name:p.read_bytes() for p in self.root.iterdir()};r=self.run_check()
  self.assertFalse(r['deletion_authorized']);self.assertEqual(r['files_deleted'],0);self.assertEqual(r['verified_duplicates'],1)
  self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
 def test_missing_writer_or_wrong_volume_refused(self):
  for kw in [{'writers_stopped':False},{'observed_volume':'production'}]:
   with self.assertRaises(Invalid):self.run_check(**kw)
 def test_wrong_pin_refused(self):
  with self.assertRaises(Invalid):verify(self.root,json.dumps(self.m).encode(),'0'*64,observed_volume=VOLUME,writers_stopped=True)
 def test_traversal_refused(self):
  self.m['delete'][0]['name']='../growthpilot-20261104-000002.db'
  with self.assertRaises(Invalid):self.run_check()
 def test_duplicate_keep_delete_refused(self):
  self.m['delete'][0]['name']=self.a.name
  with self.assertRaises(Invalid):self.run_check()
 def test_sidecar_refused(self):
  Path(str(self.b)+'-wal').write_bytes(b'')
  with self.assertRaises(Invalid):self.run_check()
 def test_tampered_copy_refused(self):
  self.b.write_bytes(b'changed')
  with self.assertRaises(Invalid):self.run_check()
 def test_symlink_refused(self):
  self.b.unlink();self.b.symlink_to(self.a)
  with self.assertRaises(Invalid):self.run_check()
 def test_missing_keeper_refused(self):
  self.m['delete'][0]['retain']='unknown'
  with self.assertRaises(Invalid):self.run_check()
 def test_totals_refused(self):
  self.m['reclaim_bytes']+=1
  with self.assertRaises(Invalid):self.run_check()
