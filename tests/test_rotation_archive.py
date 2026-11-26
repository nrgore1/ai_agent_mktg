import tempfile,os,unittest
from pathlib import Path
from unittest.mock import patch
from growthpilot.platform import Platform
from growthpilot.marketing_consent import MarketingConsent
from growthpilot.rotation_preflight import snapshot
from growthpilot.rotation_archive import preserve_offline
from growthpilot.core import Invalid

class ArchiveTests(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
  env=patch.dict(os.environ,{'GROWTHPILOT_CONSENT_SECRET':'synthetic-archive-only-'*3});env.start();self.addCleanup(env.stop)
  self.s=Platform(self.root/'growthpilot.db');self.d=self.root/'backups';self.s.backup(self.d);self.service=MarketingConsent(self.s);self.plan=snapshot(self.d,self.service)
  self.kw={'pinned_digest':self.plan['sha256'],'writers_stopped':True}
 def run_archive(self):return preserve_offline(self.d,self.service,self.plan,**self.kw)
 def test_preserves_bytes_and_retry_is_idempotent(self):
  before={str(p.relative_to(self.d/'managed-v1')):p.read_bytes() for p in (self.d/'managed-v1').rglob('*') if p.is_file()}
  result=self.run_archive();target=Path(result['archive']);self.assertFalse((self.d/'managed-v1').exists())
  self.assertEqual(before,{str(p.relative_to(target)):p.read_bytes() for p in target.rglob('*') if p.is_file()});self.assertEqual(result,self.run_archive())
 def test_unstopped_writers_refused(self):
  self.kw['writers_stopped']=False
  with self.assertRaises(Invalid):self.run_archive()
  self.assertTrue((self.d/'managed-v1').exists())
 def test_stale_manifest_refused(self):
  self.s.backup(self.d)
  with self.assertRaises(Invalid):self.run_archive()
  self.assertTrue((self.d/'managed-v1').exists())
 def test_wrong_pin_refused(self):
  self.kw['pinned_digest']='a'*64
  with self.assertRaises(Invalid):self.run_archive()
 def test_crash_before_rename_retries(self):
  original=Path.rename
  def fail(p,target):raise OSError('synthetic interrupted rename')
  with patch.object(Path,'rename',fail):
   with self.assertRaises(OSError):self.run_archive()
  self.assertTrue((self.d/'managed-v1').exists());self.assertTrue(Path(self.run_archive()['archive']).exists())
 def test_crash_after_rename_retries(self):
  original=Path.rename
  def fail(p,target):original(p,target);raise OSError('synthetic interrupted fsync')
  with patch.object(Path,'rename',fail):
   with self.assertRaises(OSError):self.run_archive()
  self.assertFalse((self.d/'managed-v1').exists());self.assertTrue(Path(self.run_archive()['archive']).exists())
 def test_new_source_after_archive_refused(self):
  self.run_archive();self.s.backup(self.d)
  with self.assertRaises(Invalid):self.run_archive()
 def test_archive_root_symlink_refused(self):
  outside=self.root/'outside';outside.mkdir();(self.d/'preserved-generations').symlink_to(outside,target_is_directory=True)
  with self.assertRaises(Invalid):self.run_archive()
  self.assertEqual(list(outside.iterdir()),[])
 def test_tampered_archive_refused(self):
  archive=Path(self.run_archive()['archive']);next(archive.glob('*/growthpilot.db')).write_bytes(b'corruption')
  with self.assertRaises(Invalid):self.run_archive()

 def test_archived_old_and_new_generations_restore(self):
  from growthpilot.recovery import checkpoint,restore
  checkpoint(self.s,self.root/'old-checkpoint');archive=Path(self.run_archive()['archive']);oldbundle=next(archive.glob('*/growthpilot.recovery.tar.gz'))
  with patch.dict(os.environ,{'GROWTHPILOT_CONSENT_SECRET':'synthetic-replacement-only-'*3}):
   for _ in range(17):last=self.s.backup(self.d)
   self.assertEqual(last['retention']['status'],'ok');self.assertEqual(len(list((self.d/'managed-v1').glob('v1-*'))),14)
   checkpoint(self.s,self.root/'new-checkpoint')
   self.assertTrue(restore(self.s,self.d/last['bundle'],self.root/'new-restored',self.root/'new-checkpoint')['audit_valid'])
   with self.assertRaises(Invalid):restore(self.s,oldbundle,self.root/'wrong-key',self.root/'old-checkpoint')
  self.assertTrue(restore(self.s,oldbundle,self.root/'old-restored',self.root/'old-checkpoint')['audit_valid'])
