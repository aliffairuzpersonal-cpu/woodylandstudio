import tempfile,unittest
from app import Store
PNG=b'\x89PNG\r\n\x1a\n'+b'test fixture bytes'
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def test_duplicate_original_immutable(self):
  a=self.s.ingest('charm.png',PNG,'original','unknown')['asset']
  d=self.s.ingest('other.png',PNG,'generated','commercial')
  self.assertTrue(d['duplicate']);self.assertEqual(d['asset']['origin'],'original')
  self.assertEqual(self.s.read_asset(a['id'])[1],PNG)
 def test_generated_not_evidence(self):
  a=self.s.ingest('generated.png',PNG,'generated','internal')['asset']
  with self.assertRaises(ValueError):self.s.add_evidence('PRL-BAG-001-V01',a['id'],'front')
 def test_link_does_not_unlock(self):
  a=self.s.ingest('charm.png',PNG,'original','commercial')['asset']
  self.s.add_evidence('PRL-BAG-001-V01',a['id'],'attachment-detail')
  self.assertEqual(self.s.refs()[0]['status'],'LIMITED')
  self.assertEqual(len(self.s.refs()[0]['evidence']),1)
 def test_review_persists(self):
  a=self.s.ingest('charm.png',PNG,'original','unknown')['asset'];self.s.review(a['id'],'Product','internal','Pilot','Needs detail')
  self.assertEqual(Store(self.tmp.name).assets()[0]['permission'],'internal')
 def test_unsupported(self):
  with self.assertRaises(ValueError):self.s.ingest('bad.svg',b'<svg>','original','unknown')
 def product(self,origin='original',permission='internal',collection='Pilot'):
  a=self.s.ingest('charm.png',PNG,origin,permission,collection)['asset']
  self.s.review(a['id'],'Product',permission,collection,'')
  return a['id']
 def test_registration_is_limited(self):
  aid=self.product();pid=self.s.propose(aid)
  proposal=self.s.proposals()[0]
  self.assertIsNone(proposal['snapshot']['family'])
  self.assertEqual(proposal['snapshot']['observations'],[])
  d=self.s.decide_proposal(pid,'accept','Charm','Variant A','Gold-tone clasp','Reverse and attachment unknown')
  ref=next(r for r in self.s.refs() if r['id']==d['reference_id'])
  self.assertEqual(ref['status'],'LIMITED');self.assertEqual(ref['attachment'],'unknown')
  self.assertEqual(ref['evidence'],[]);self.assertEqual(ref['registrations'][0]['source_asset_id'],aid)
  self.assertEqual(Store(self.tmp.name).proposals()[0]['status'],'ACCEPTED')
  with self.assertRaises(ValueError):self.s.propose(aid)
  with self.assertRaises(ValueError):self.s.decide_proposal(pid,'reject',note='repeat')
 def test_proposal_reject_version(self):
  aid=self.product();pid=self.s.propose(aid)
  with self.assertRaises(ValueError):self.s.propose(aid)
  with self.assertRaises(ValueError):self.s.decide_proposal(pid,'reject')
  self.s.decide_proposal(pid,'reject',note='Wrong variant')
  self.s.propose(aid)
  self.assertEqual(self.s.proposals()[0]['revision'],2)
 def test_generated_cannot_propose(self):
  with self.assertRaises(ValueError):self.s.propose(self.product(origin='generated'))
 def test_rights_change_blocks_accept(self):
  aid=self.product();pid=self.s.propose(aid)
  self.s.review(aid,'Product','commercial','Pilot','')
  with self.assertRaises(ValueError):self.s.decide_proposal(pid,'accept','Charm','A','Clasp','Reverse unknown')
 def test_no_auto_merge_or_empty_inventory(self):
  pid=self.s.propose(self.product())
  with self.assertRaises(ValueError):self.s.decide_proposal(pid,'accept','Charm','A','','Unknown')
  with self.assertRaises(ValueError):self.s.decide_proposal(pid,'accept','Charm','A','Clasp','Unknown',existing_ref='PRL-BAG-001-V01')
 def test_collection_mismatch(self):
  pid=self.s.propose(self.product())
  d=self.s.decide_proposal(pid,'accept','Charm','A','Clasp','Unknown')
  other=self.s.ingest('other.png',PNG+b'2','original','commercial','Other')['asset']
  with self.assertRaises(ValueError):self.s.add_evidence(d['reference_id'],other['id'],'front')
if __name__=='__main__':unittest.main()
