import unittest,tempfile,os,copy,time,base64
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from core import Monetisation,DEFAULT,Denied
from admob import handle_ssv

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Monetisation(os.path.join(self.tmp.name,'db'));self.s.register_trusted('a',admin=True);self.s.register_trusted('u');self.s.register_trusted('p',pro=True);self.s.consent('u','non_personalised','v1');self.units={('test','admob','unit')}
 def tearDown(self):self.tmp.cleanup()
 def enable(self):
  c=copy.deepcopy(DEFAULT);c['enabled']=True;c['placements']={p:True for p in c['placements']};self.s.admin_update('a',c);self.s.consent('p','personalised','v1')
 def exhaust(self):
  for n in range(3):self.s.reserve_scan('u',str(n))
 def token(self):return self.s.start_reward('u','admob','unit',self.units)
 def grant(self,t,n):return self.s.reward_verified_trusted('admob',n,t,'unit','test')
 def test_defaults_and_pro(self):
  self.assertFalse(self.s.status('u')['ad_allowed']);self.enable();self.assertFalse(self.s.status('p')['ad_allowed']);self.assertFalse(any(self.s.status('p')['placements'].values()))
 def test_complimentary_admin_pro(self):
  self.enable();self.s.consent('a','personalised','v1')
  m=self.s.status('a');self.assertTrue(m['admin_pro']);self.assertFalse(m['paid_pro']);self.assertFalse(m['ad_allowed']);self.assertIsNone(m['remaining'])
  for i in range(5):self.assertTrue(self.s.reserve_scan('a',str(i))['new'])
  with self.assertRaises(Denied):self.s.start_reward('a','admob','unit',self.units)
  d=self.s.admin_dashboard('a','2020-01-01','2099-01-01');self.assertEqual(d['active_admin_30d'],1);self.assertEqual(d['active_pro_30d'],1);self.assertEqual(d['active_free_30d'],1)
 def test_admin(self):
  with self.assertRaises(Denied):self.s.admin_update('u',DEFAULT)
  with self.assertRaises(Denied):self.s.admin_dashboard('u','2020-01-01','2099-01-01')
 def test_concurrent_quota(self):
  def scan(i):
   try:return self.s.reserve_scan('u',str(i))['new']
   except Denied:return False
  with ThreadPoolExecutor(max_workers=12) as ex:self.assertEqual(sum(ex.map(scan,range(20))),3)
 def test_duplicate_and_refund(self):
  self.s.reserve_scan('u','1');self.assertFalse(self.s.reserve_scan('u','1')['new']);self.assertTrue(self.s.finish_scan_trusted('u','1',False));self.assertFalse(self.s.finish_scan_trusted('u','1',False));self.assertEqual(self.s.status('u')['remaining'],3)
 def test_reward_cap(self):
  self.enable();self.exhaust();t=self.token();self.assertEqual(self.grant(t,'tx1'),'granted');self.assertEqual(self.grant(t,'tx1'),'duplicate')
  with self.assertRaises(Denied):self.grant(t,'tx2')
  self.s.reserve_scan('u','extra1');self.grant(self.token(),'tx3');self.s.reserve_scan('u','extra2')
  with self.assertRaises(Denied):self.token()
  with self.assertRaises(Denied):self.s.reserve_scan('u','extra3')
 def test_consent_withdrawal(self):
  self.enable();self.exhaust();t=self.token();self.s.consent('u','none','v1');self.assertFalse(self.s.status('u')['ad_allowed'])
  with self.assertRaises(Denied):self.grant(t,'x')
 def test_signed_callback(self):
  self.enable();self.exhaust();t=self.token();key=ec.generate_private_key(ec.SECP256R1());pub=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo);query=urlencode(dict(ad_unit='unit',custom_data=t,reward_amount='1',reward_item='scan',timestamp=int(time.time()*1000),transaction_id='signed')).encode();sig=base64.urlsafe_b64encode(key.sign(query,ec.ECDSA(hashes.SHA256()))).rstrip(b'=');raw=query+b'&signature='+sig+b'&key_id=1'
  with self.assertRaises(Denied):handle_ssv(raw.replace(b'reward_amount=1',b'reward_amount=2'),self.s,{'1':pub},{'unit':('test','scan')})
  self.assertEqual(handle_ssv(raw,self.s,{'1':pub},{'unit':('test','scan')}),'granted')
 def test_no_fake_revenue(self):
  d=self.s.admin_dashboard('a','2020-01-01','2099-01-01');self.assertIsNone(d['combined_reported_revenue']);self.assertIsNone(d['metrics']['impressions'])
 def test_disabled_and_provider(self):
  self.exhaust()
  with self.assertRaises(Denied):self.token()
  self.enable()
  with self.assertRaises(Denied):self.s.start_reward('u','web','unit',self.units)
if __name__=='__main__':unittest.main()
