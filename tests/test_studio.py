import tempfile,unittest
from app import Store
PNG=b'\x89PNG\r\n\x1a\nfixture'
class Studio(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.s=Store(self.temp.name)
  self.a=self.s.ingest('fixture.png',PNG,'original','unknown')['asset']['id']
 def tearDown(self):self.temp.cleanup()
 def create(self,**kwargs):
  d=dict(title='Fixture creative',asset_ids=[self.a],pillar='World',format='Feed post',audience='B2B partner',goal='Show a detail')
  d.update(kwargs);return self.s.create_project(**d)
 def test_create_persisted_template_and_hold(self):
  pid=self.create();p=Store(self.temp.name).projects()[0]
  self.assertEqual(pid,p['id']);self.assertEqual(p['drafts'][0]['status'],'DRAFT');self.assertTrue(p['rights_hold'])
  self.assertIn('HOLD',p['commercial_output_status'])
 def test_campaign_link(self):
  cid=self.s.create_campaign('Test','2027-01-01','Making');self.create(campaign_id=cid)
  self.assertEqual(self.s.projects()[0]['campaign_id'],cid)
  with self.assertRaises(ValueError):self.create(campaign_id='missing')
  with self.assertRaises(ValueError):self.s.create_campaign('Invalid','tomorrow','Making')
 def test_invalid_inputs(self):
  with self.assertRaises(ValueError):self.create(asset_ids=[])
  with self.assertRaises(ValueError):self.create(asset_ids=['missing'])
  with self.assertRaises(ValueError):self.create(pillar='Invalid')
 def test_versions_and_review(self):
  pid=self.create();self.s.review_project(pid,1,'revise','More negative space')
  v=self.s.revise_project(pid,1,'New direction','New caption')
  self.assertEqual(v,2);self.s.review_project(pid,2,'approve-direction','Direction approved only')
  p=self.s.projects()[0];self.assertEqual(p['drafts'][0]['status'],'REVISION_REQUESTED')
  self.assertEqual(p['drafts'][1]['status'],'DIRECTION_APPROVED');self.assertIn('HOLD',p['commercial_output_status'])
  with self.assertRaises(ValueError):self.s.revise_project(pid,1,'Stale','Stale')
  with self.assertRaises(ValueError):self.s.review_project(pid,2,'approve-direction','Again')
 def test_permission_update(self):
  self.create();self.s.review(self.a,'Product','commercial','','Confirmed')
  self.assertFalse(self.s.projects()[0]['rights_hold']);self.assertIn('HOLD',self.s.projects()[0]['commercial_output_status'])
if __name__=='__main__':unittest.main()
