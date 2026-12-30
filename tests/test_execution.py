import tempfile, unittest
from app import Store
PNG=b'\x89PNG\r\n\x1a\n'
class Execution(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.s=Store(self.temp.name)
  self.a=self.s.ingest('source.png',PNG+b'original','original','commercial','fixture')['asset']['id']
  self.s.review(self.a,'Product','commercial','fixture','Confirmed')
  self.p=self.s.create_project('Pilot',[self.a],'World','Editorial photography','B2B partner','Show product')
  self.s.review_project(self.p,1,'approve-direction','Approved direction')
 def tearDown(self): self.temp.cleanup()
 def run_create(self,provider='GPT',mode='studio',permission=True):return self.s.create_execution(self.p,1,provider,mode,permission)
 def test_manual_snapshot_and_adaptive(self):
  a=self.run_create();b=self.run_create('Google AI','editorial')
  r={x['id']:x for x in Store(self.temp.name).execution_runs()}
  self.assertEqual(r[a]['snapshot']['sources'],r[b]['snapshot']['sources'])
  self.assertEqual(r[a]['snapshot']['recommended_alternatives'],1)
  self.assertEqual(r[b]['snapshot']['recommended_alternatives'],3)
  self.assertIn('EMPTY',r[a]['snapshot']['prompt']);self.assertIn('HOLD',r[a]['release'])
 def test_permission_and_draft(self):
  with self.assertRaises(ValueError):self.run_create(permission=False)
  self.s.revise_project(self.p,1,'New','Draft')
  with self.assertRaises(ValueError):self.run_create()
 def test_outputs_metrics_no_release(self):
  r=self.run_create();a=self.s.ingest('result.png',PNG+b'result','generated','unknown','fixture')['asset']['id']
  with self.assertRaises(ValueError):self.s.add_execution_output(r,self.a,'studio-photo',1)
  with self.assertRaises(ValueError):self.s.add_execution_output(r,a,'studio-photo',2)
  self.s.add_execution_output(r,a,'studio-photo',1)
  self.s.record_execution_metrics(r,315,None,'Manual elapsed')
  p=self.s.execution_runs()[0];self.assertEqual(p['metrics']['seconds'],315);self.assertIsNone(p['metrics']['cost_idr']);self.assertIn('HOLD',p['release'])
  self.s.review(self.a,'Product','internal','fixture','Revoked')
  self.assertFalse(self.s.execution_runs()[0]['source_current'])
  with self.assertRaises(ValueError): self.run_create()
if __name__=='__main__':unittest.main()
