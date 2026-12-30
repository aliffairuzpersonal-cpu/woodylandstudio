import tempfile,unittest
from app import Store
from prl import ATTRS
PNG=b'\x89PNG\r\n\x1a\n'
PASS={k:'pass' for k in ATTRS}
SCORES={'photography':5,'brand':5,'creativity':5}
class PRL(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(self.tmp.name);self.rid='PRL-BAG-001-V01';self.s.set_profile(self.rid,'Bag charm','Test','A');self.i=0
 def tearDown(self):self.tmp.cleanup()
 def asset(self,origin='original',rights='commercial',collection='A'):
  self.i+=1;a=self.s.ingest('fixture.png',PNG+str(self.i).encode(),origin,rights,collection)['asset']['id'];self.s.review(a,'Product',rights,collection,'');return a
 def view(self,view,aid=None):
  a=aid or self.asset();self.s.add_evidence(self.rid,a,view);self.s.confirm_view(self.rid,a,view,'Human fixture review');return a
 def annotation(self,a,**kwargs):
  data=dict(rid=self.rid,aid=a,type='Bead',name='Heart',color='Red',material='glass',material_verified=False,position=1,region=[.1,.1,.2,.2]);data.update(kwargs);return self.s.component(**data)
 def studio(self):
  a=self.view('front');self.view('back');self.view('side');self.annotation(a);return a
 def test_lock_needs_evidence(self):
  with self.assertRaises(ValueError):self.s.lock_reference(self.rid,'studio',PASS,'test')
 def test_annotate_requires_original_link(self):
  a=self.asset()
  with self.assertRaises(ValueError):self.annotation(a)
  a=self.asset('generated')
  with self.assertRaises(ValueError):self.annotation(a)
 def test_annotation_material_unknown_and_scope(self):
  a=self.view('front');self.annotation(a)
  self.assertEqual(self.s.prl_state(self.rid)['components'][0]['material'],'Unknown')
  self.assertEqual(self.s.prl_state(self.rid)['library'],[])
  with self.assertRaises(ValueError):self.annotation(a,position=2,share=True)
  self.annotation(a,position=2,scope='generic',share=True)
  self.assertNotIn('asset_id',self.s.prl_state(self.rid)['library'][0])
 def test_invalid_region_and_order(self):
  a=self.view('front')
  with self.assertRaises(ValueError):self.annotation(a,region=[.9,.9,.3,.3])
  self.annotation(a)
  with self.assertRaises(ValueError):self.annotation(a)
 def test_distinct_view_requirement(self):
  a=self.view('front');self.view('back',a);self.view('side',a);self.annotation(a)
  with self.assertRaises(ValueError):self.s.lock_reference(self.rid,'studio',PASS,'test')
 def test_studio_contextual_gate(self):
  self.studio();self.assertEqual(self.s.lock_reference(self.rid,'studio',PASS,'test'),1)
  self.assertEqual(self.s.prl_state(self.rid)['studio_version'],1)
  with self.assertRaises(ValueError):self.s.lock_reference(self.rid,'contextual',PASS,'test','Bag A')
  self.view('attachment-full');self.view('attachment-detail')
  self.assertEqual(self.s.lock_reference(self.rid,'contextual',PASS,'test','Bag A'),2)
  j=self.s.create_qa_job(self.rid,'contextual','Bag B')
  with self.assertRaises(ValueError):self.s.qa_review(j,self.asset('generated'),PASS,SCORES,'test','approve')
 def test_permission_revocation_invalidates_lock(self):
  a=self.studio();self.s.lock_reference(self.rid,'studio',PASS,'test')
  self.s.review(a,'Product','internal','A','Rights changed')
  self.assertIsNone(self.s.prl_state(self.rid)['studio_version'])
  j=self.s.create_qa_job(self.rid,'studio')
  with self.assertRaises(ValueError):self.s.qa_review(j,self.asset('generated'),PASS,SCORES,'test','approve')
 def test_unknown_gate_and_review_history(self):
  self.studio();self.s.lock_reference(self.rid,'studio',PASS,'test')
  j=self.s.create_qa_job(self.rid,'studio')
  with self.assertRaises(ValueError):self.s.qa_review(j,self.asset('generated'),{**PASS,'sequence':'unknown'},SCORES,'test','approve')
  self.assertEqual(self.s.qa_review(j,self.asset('generated'),PASS,SCORES,'test','approve')['verdict'],'APPROVED')
  self.assertEqual(Store(self.tmp.name).qa_jobs()[0]['reviews'][0]['details']['reference_version'],1)
 def test_retry_limit(self):
  j=self.s.create_qa_job(self.rid,'studio')
  for n in range(3):
   r=self.s.qa_review(j,self.asset('generated'),{},SCORES,'unknown product','revise')
  self.assertEqual(r['attempt'],3);self.assertEqual(r['verdict'],'HUMAN_REVIEW')
  with self.assertRaises(ValueError):self.s.qa_review(j,self.asset('generated'),{},SCORES,'fourth','revise')
 def test_candidate_rights_and_collection(self):
  self.studio();self.s.lock_reference(self.rid,'studio',PASS,'test');j=self.s.create_qa_job(self.rid,'studio')
  with self.assertRaises(ValueError):self.s.qa_review(j,self.asset('generated','internal'),PASS,SCORES,'test','approve')
  with self.assertRaises(ValueError):self.s.qa_review(j,self.asset('generated',collection='B'),PASS,SCORES,'test','approve')
 def test_changed_components_invalidates(self):
  a=self.studio();self.s.lock_reference(self.rid,'studio',PASS,'test');self.annotation(a,position=2)
  self.assertIsNone(self.s.prl_state(self.rid)['studio_version'])
if __name__=='__main__':unittest.main()
