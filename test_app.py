import os,tempfile,unittest
from app import create_app
class AppTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.app=create_app(dict(TESTING=True,SECRET_KEY='x'*40,DB=os.path.join(self.tmp.name,'test.db'),SESSION_COOKIE_SECURE=False));self.c=self.app.test_client()
 def tearDown(self):self.tmp.cleanup()
 def token(self,c):
  c.get('/')
  with c.session_transaction() as s:return s['csrf']
 def signup(self,c,email):
  r=c.post('/api/register',json={'email':email,'password':'a-long-password-123'},headers={'X-CSRF-Token':self.token(c)});self.assertEqual(r.status_code,200);return r.json['csrf']
 def test_auth_csrf(self):
  self.assertEqual(self.c.get('/api/me').status_code,401);self.assertEqual(self.c.post('/api/register',json={}).status_code,403)
  t=self.signup(self.c,'test@example.com');m=self.c.get('/api/me').json;self.assertEqual(m['remaining'],3);self.assertFalse(m['ad_allowed']);self.assertFalse(m['admin']);self.assertEqual(self.c.get('/api/admin').status_code,403);self.assertEqual(self.c.post('/api/logout',headers={'X-CSRF-Token':t}).status_code,200);self.assertEqual(self.c.get('/api/me').status_code,401)
 def test_items_and_isolation(self):
  t=self.signup(self.c,'one@example.com');data={'title':'Test product','cost':'10','resale':'30','fees':'3','shipping':'2','source':'Manual estimate'}
  r=self.c.post('/api/items',json=data,headers={'X-CSRF-Token':t});self.assertEqual(r.status_code,201);self.assertEqual(r.json['profit'],1500);item=r.json['id']
  other=self.app.test_client();t2=self.signup(other,'two@example.com');self.assertEqual(other.get('/api/items').json,[]);other.delete('/api/items/'+item,headers={'X-CSRF-Token':t2});self.assertEqual(len(self.c.get('/api/items').json),1)
 def test_unconfigured_scan_no_charge(self):
  t=self.signup(self.c,'scan@example.com');r=self.c.post('/api/scan',headers={'X-CSRF-Token':t});self.assertEqual(r.status_code,503);self.assertEqual(self.c.get('/api/me').json['remaining'],3)
 def test_cloudflare_admin_gate_and_refund(self):
  import io
  from unittest.mock import patch
  from PIL import Image
  self.app.config.update(CF_ACCOUNT='a'*32,CF_TOKEN='test-token')
  t=self.signup(self.c,'vision@example.com')
  self.assertFalse(self.c.get('/api/me').json['scanner_ready'])
  with self.c.session_transaction() as s: uid=s['uid']
  with self.app.extensions['monetisation'].tx() as db: db.execute('UPDATE accounts SET admin=1 WHERE id=?',(uid,))
  self.assertTrue(self.c.get('/api/me').json['scanner_ready'])
  def data(rid):
   buf=io.BytesIO();Image.new('RGB',(10,10)).save(buf,'JPEG');buf.seek(0)
   return dict(photo=(buf,'item.jpg'),photo_permission='yes',request_id=rid)
  with patch('vision.identify_cloudflare',side_effect=ValueError('test failure')):
   r=self.c.post('/api/scan',data=data('a'*36),headers={'X-CSRF-Token':t});self.assertEqual(r.status_code,502)
  self.assertIsNone(self.c.get('/api/me').json['remaining'])
  with patch('vision.identify_cloudflare',return_value='Test identification') as mocked:
   r=self.c.post('/api/scan',data=data('b'*36),headers={'X-CSRF-Token':t});self.assertEqual(r.status_code,200);self.assertEqual(r.json['analysis'],'Test identification');mocked.assert_called_once()
  self.assertIsNone(self.c.get('/api/me').json['remaining'])
 def test_valuation(self):
  from datetime import date
  t=self.signup(self.c,'valuation@example.com')
  rows=[dict(url='https://www.ebay.co.uk/itm/'+str(123456789000+i),date=str(date.today()),price=p) for i,p in enumerate([80,100,120])]
  data=dict(title='Example product',comparables=rows,confirmed=True,cost='50',fees='10',shipping='5')
  response=self.c.post('/api/valuation',json=data,headers={'X-CSRF-Token':t})
  self.assertEqual(response.status_code,200);self.assertEqual(response.json['median'],10000);self.assertEqual(response.json['profit'],3500)
  self.assertEqual(self.c.get('/api/me').json['remaining'],3)
  rows[1]['url']=rows[0]['url']
  self.assertEqual(self.c.post('/api/valuation',json=data,headers={'X-CSRF-Token':t}).status_code,400)
 def test_deals_disabled(self):
  t=self.signup(self.c,'deals@example.com')
  self.assertEqual(self.c.get('/api/deals?q=ps4').status_code,503)
 def test_ebay_adapter(self):
  from ebay import Ebay
  from unittest.mock import patch
  e=Ebay('test','secret','production')
  responses=[dict(access_token='test',expires_in=7200),dict(itemSummaries=[dict(title='Example',price=dict(value='50.00',currency='GBP'),itemWebUrl='https://www.ebay.co.uk/itm/123456789000'),dict(title='Bad URL',price=dict(value='1',currency='GBP'),itemWebUrl='https://example.com')])]
  with patch.object(e,'request',side_effect=responses) as m:
   items=e.search('ps4',10000,'price');self.assertEqual(len(items),1);self.assertEqual(items[0]['price'],5000);self.assertIsNone(items[0]['shipping']);self.assertEqual(m.call_count,2)
 def test_billing_admin_gate(self):
  t=self.signup(self.c,'billing@example.com')
  self.assertEqual(self.c.post('/api/billing-test/checkout',json={},headers={'X-CSRF-Token':t}).status_code,403)
 def test_billing_price_guard(self):
  from billing import TestStripe
  from unittest.mock import patch
  with self.assertRaises(ValueError):TestStripe('sk_live_invalid','price_test')
  s=TestStripe('sk_test_example','price_test')
  with patch.object(s,'request',return_value=dict(livemode=True)) as m:
   with self.assertRaises(ValueError):s.checkout('u','attempt')
   self.assertEqual(m.call_count,1)
 def test_checkout_uses_supported_payment_method_parameter(self):
  from billing import TestStripe
  from unittest.mock import patch
  s=TestStripe('sk_test_example','price_test')
  price=dict(livemode=False,active=True,currency='gbp',unit_amount=1999,recurring=dict(interval='month',interval_count=1,usage_type='licensed'))
  checkout=dict(livemode=False,client_reference_id='u',id='cs_test_example',url='https://checkout.stripe.com/example')
  with patch.object(s,'request',side_effect=[price,checkout]) as m:
   self.assertEqual(s.checkout('u','attempt'),checkout)
   args=m.call_args.args
   self.assertEqual(args[1]['allowed_payment_method_types[0]'],'card')
   self.assertNotIn('payment_method_types[0]',args[1])
   self.assertEqual(args[2],'checkout-v2-attempt')
 def test_checkout_versioned_idempotency_is_stable_on_retry(self):
  from billing import TestStripe
  from unittest.mock import patch
  s=TestStripe('sk_test_example','price_test')
  price=dict(livemode=False,active=True,currency='gbp',unit_amount=1999,recurring=dict(interval='month',interval_count=1,usage_type='licensed'))
  checkout=dict(livemode=False,client_reference_id='u',id='cs_test_example',url='https://checkout.stripe.com/example')
  with patch.object(s,'request',side_effect=[price,checkout,price,checkout]) as m:
   s.checkout('u','old-attempt')
   s.checkout('u','old-attempt')
   first=m.call_args_list[1].args
   second=m.call_args_list[3].args
   self.assertEqual(first[2],'checkout-v2-old-attempt')
   self.assertEqual(first,second)
   self.assertNotEqual(first[2],'old-attempt')
 def test_sandbox_membership_verification_and_cancellation(self):
  from billing import TestStripe
  from unittest.mock import patch
  import copy
  s=TestStripe('sk_test_example','price_test')
  price=dict(id='price_test',currency='gbp',unit_amount=1999,recurring=dict(interval='month',interval_count=1))
  sub=dict(id='sub_example',customer='cus_example',livemode=False,status='active',cancel_at_period_end=False,items=dict(has_more=False,data=[dict(price=price,quantity=1,current_period_end=1900000000)]))
  checkout=dict(mode='subscription',status='complete',payment_status='paid',livemode=False,customer='cus_example',subscription=sub)
  self.assertTrue(s.status(checkout)['confirmed'])
  wrong=copy.deepcopy(checkout);wrong['subscription']['items']['data'][0]['price']['id']='price_other'
  self.assertFalse(s.status(wrong)['confirmed'])
  wrong=copy.deepcopy(checkout);wrong['subscription']['livemode']=True
  self.assertFalse(s.status(wrong)['confirmed'])
  updated=copy.deepcopy(checkout);updated['subscription']['cancel_at_period_end']=True
  with patch.object(s,'session',side_effect=[checkout,updated]),patch.object(s,'request',return_value=updated['subscription']) as m:
   result=s.set_cancel('cs_test_example','u',True)
   self.assertTrue(result['cancel_at_period_end']);self.assertTrue(result['confirmed'])
   m.assert_called_once_with('subscriptions/sub_example',{'cancel_at_period_end':'true'})
  canceled=copy.deepcopy(checkout);canceled['subscription']['status']='canceled'
  self.assertFalse(s.status(canceled)['confirmed'])
 def test_sandbox_cancellation_admin_gate(self):
  t=self.signup(self.c,'cancel@example.com')
  self.assertEqual(self.c.post('/api/billing-test/cancel',json={'cancel':True},headers={'X-CSRF-Token':t}).status_code,403)
  self.assertFalse(self.c.get('/api/me').json['pro'])
 def test_ad_preview_gates(self):
  import copy
  from monetisation.core import DEFAULT
  t=self.signup(self.c,'ads@example.com')
  with self.c.session_transaction() as s: uid=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(uid,))
  c=copy.deepcopy(DEFAULT);c['enabled']=True;c['placements']={k:True for k in c['placements']}
  h={'X-CSRF-Token':t}
  self.assertEqual(self.c.put('/api/admin',json=c,headers=h).status_code,200)
  self.assertFalse(any(self.c.get('/api/me').json['preview_placements'].values()))
  self.c.post('/api/privacy',json={'choice':'non_personalised'},headers=h)
  m=self.c.get('/api/me').json
  self.assertTrue(m['admin_pro']);self.assertFalse(any(m['preview_placements'].values()));self.assertFalse(m['ad_allowed']);self.assertFalse(m['reward_available']);self.assertFalse(m['preview_placements']['rewarded'])
  c['mode']='live';self.assertEqual(self.c.put('/api/admin',json=c,headers=h).status_code,400)
  with svc.tx() as db:db.execute('UPDATE accounts SET pro=1 WHERE id=?',(uid,))
  self.assertFalse(any(self.c.get('/api/me').json['preview_placements'].values()))
  with svc.tx() as db:db.execute('UPDATE accounts SET pro=0,admin=0 WHERE id=?',(uid,))
  m=self.c.get('/api/me').json
  self.assertTrue(m['preview_placements']['home_banner']);self.assertTrue(m['preview_placements']['saved_banner']);self.assertFalse(m['ad_allowed']);self.assertFalse(m['reward_available'])
  self.assertEqual(self.c.put('/api/admin',json=DEFAULT,headers=h).status_code,403)
  self.c.post('/api/privacy',json={'choice':'none'},headers=h)
  self.assertFalse(any(self.c.get('/api/me').json['preview_placements'].values()))
 def test_global_ad_preview_switch_for_other_account(self):
  import copy
  from monetisation.core import DEFAULT
  t=self.signup(self.c,'admin-ads@example.com')
  with self.c.session_transaction() as s: uid=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(uid,))
  other=self.app.test_client()
  t2=self.signup(other,'free-ads@example.com')
  h={'X-CSRF-Token':t};h2={'X-CSRF-Token':t2}
  other.post('/api/privacy',json={'choice':'non_personalised'},headers=h2)
  self.assertFalse(any(other.get('/api/me').json['preview_placements'].values()))
  c=copy.deepcopy(DEFAULT);c['enabled']=True;c['placements']['home_banner']=True
  self.assertEqual(self.c.put('/api/admin',json=c,headers=h).status_code,200)
  self.assertTrue(other.get('/api/me').json['preview_placements']['home_banner'])
  self.assertFalse(other.get('/api/me').json['preview_placements']['saved_banner'])
  c['enabled']=False
  self.assertEqual(self.c.put('/api/admin',json=c,headers=h).status_code,200)
  self.assertFalse(any(other.get('/api/me').json['preview_placements'].values()))
 def test_permanent_admin_pro_without_stripe(self):
  import io
  from unittest.mock import patch
  from PIL import Image
  from monetisation.core import day
  self.app.config.update(CF_ACCOUNT='a'*32,CF_TOKEN='test-token')
  t=self.signup(self.c,'admin-pro@example.com')
  with self.c.session_transaction() as session: user=session['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:
   db.execute('UPDATE accounts SET admin=1 WHERE id=?',(user,))
   db.execute('INSERT INTO daily(uid,day,used,earned) VALUES(?,?,3,0) ON CONFLICT(uid,day) DO UPDATE SET used=3,earned=0',(user,day()))
  def data(rid):
   buf=io.BytesIO();Image.new('RGB',(10,10)).save(buf,'JPEG');buf.seek(0)
   return dict(photo=(buf,'item.jpg'),photo_permission='yes',request_id=rid)
  h={'X-CSRF-Token':t}
  m=self.c.get('/api/me').json
  self.assertTrue(m['pro']);self.assertTrue(m['admin_pro']);self.assertFalse(m['paid_pro']);self.assertIsNone(m['remaining']);self.assertFalse(m['billing_test_ready'])
  with patch('vision.identify_cloudflare',return_value='Example'):
   for i in range(4):self.assertEqual(self.c.post('/api/scan',data=data(str(i)*36),headers=h).status_code,200)
  with svc.tx() as db:
   self.assertEqual(db.execute('SELECT COUNT(*) FROM conversions').fetchone()[0],0)
   db.execute('UPDATE accounts SET admin=0 WHERE id=?',(user,))
  self.assertFalse(self.c.get('/api/me').json['pro'])
  self.assertEqual(svc.status(user)['remaining'],0)
  from monetisation.core import Denied
  with self.assertRaises(Denied):svc.reserve_scan(user,'after-demotion')
 def test_password_change_revokes_other_sessions(self):
  t=self.signup(self.c,'security@example.com')
  other=self.app.test_client()
  r=other.post('/api/login',json={'email':'security@example.com','password':'a-long-password-123'},headers={'X-CSRF-Token':self.token(other)})
  self.assertEqual(r.status_code,200)
  h={'X-CSRF-Token':t}
  self.assertEqual(self.c.post('/api/security/password',json={'current_password':'wrong','new_password':'new-long-password-123'},headers=h).status_code,400)
  r=self.c.post('/api/security/password',json={'current_password':'a-long-password-123','new_password':'new-long-password-123'},headers=h)
  self.assertEqual(r.status_code,200)
  self.assertEqual(other.get('/api/me').status_code,401)
  self.assertEqual(self.c.get('/api/me').status_code,200)
  h2={'X-CSRF-Token':r.json['csrf']}
  self.assertEqual(self.c.post('/api/security/logout-all',json={},headers=h2).status_code,200)
  self.assertEqual(self.c.get('/api/me').status_code,401)
  other.get('/')
  with other.session_transaction() as s: csrf=s['csrf']
  self.assertEqual(other.post('/api/login',json={'email':'security@example.com','password':'new-long-password-123'},headers={'X-CSRF-Token':csrf}).status_code,200)
 def test_data_export_requires_password_and_is_isolated(self):
  t=self.signup(self.c,'export@example.com')
  other=self.app.test_client();t2=self.signup(other,'private@example.com')
  item=dict(title='Other account secret',cost='1',resale='2',fees='0',shipping='0',source='Manual')
  self.assertEqual(other.post('/api/items',json=item,headers={'X-CSRF-Token':t2}).status_code,201)
  item['title']='My own item'
  self.assertEqual(self.c.post('/api/items',json=item,headers={'X-CSRF-Token':t}).status_code,201)
  self.assertEqual(self.c.post('/api/privacy/export',json={'password':'wrong'},headers={'X-CSRF-Token':t}).status_code,400)
  r=self.c.post('/api/privacy/export',json={'password':'a-long-password-123'},headers={'X-CSRF-Token':t})
  self.assertEqual(r.status_code,200)
  self.assertEqual([i['title'] for i in r.json['saved_items']],['My own item'])
  self.assertNotIn('password',r.json);self.assertNotIn('auth_token',r.json)
 def test_legacy_session_requires_fresh_login(self):
  self.signup(self.c,'legacy@example.com')
  with self.c.session_transaction() as s:s.pop('auth_token')
  self.assertEqual(self.c.get('/api/me').status_code,401)
 def test_admin_mfa_enrollment_and_login(self):
  import time
  from mfa import code_at
  t=self.signup(self.c,'mfa@example.com')
  h={'X-CSRF-Token':t}
  self.assertEqual(self.c.post('/api/security/mfa/start',json={'password':'a-long-password-123'},headers=h).status_code,403)
  with self.c.session_transaction() as s:user=s['uid']
  with self.app.extensions['monetisation'].tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(user,))
  r=self.c.post('/api/security/mfa/start',json={'password':'a-long-password-123'},headers=h)
  self.assertEqual(r.status_code,200);secret=r.json['secret'];step=int(time.time())//30
  from unittest.mock import patch
  with patch('mfa._clock',return_value=step*30):
   r=self.c.post('/api/security/mfa/confirm',json={'otp':code_at(secret,step)},headers=h)
   self.assertEqual(r.status_code,200);self.assertTrue(self.c.get('/api/me').json['mfa_enabled']);codes=r.json['recovery_codes'];self.assertEqual(len(codes),8)
   other=self.app.test_client();csrf=self.token(other)
   d=dict(email='mfa@example.com',password='a-long-password-123')
   self.assertEqual(other.post('/api/login',json=d,headers={'X-CSRF-Token':csrf}).status_code,401)
   d['otp']=code_at(secret,step)
   self.assertEqual(other.post('/api/login',json=d,headers={'X-CSRF-Token':csrf}).status_code,401)
  with patch('mfa._clock',return_value=(step+1)*30):
   d['otp']=code_at(secret,step+1)
   self.assertEqual(other.post('/api/login',json=d,headers={'X-CSRF-Token':csrf}).status_code,200)
   recovery=self.app.test_client();csrf2=self.token(recovery);d['otp']=codes[0]
   self.assertEqual(recovery.post('/api/login',json=d,headers={'X-CSRF-Token':csrf2}).status_code,200)
   self.assertEqual(recovery.get('/api/me').json['recovery_remaining'],7)
   self.assertEqual(other.get('/api/me').status_code,401)
   replay=self.app.test_client()
   self.assertEqual(replay.post('/api/login',json=d,headers={'X-CSRF-Token':self.token(replay)}).status_code,401)
  with patch('mfa._clock',return_value=(step+2)*30):
   with recovery.session_transaction() as s:csrf3=s['csrf']
   r=recovery.post('/api/security/mfa/recovery',json={'password':'a-long-password-123','otp':code_at(secret,step+2)},headers={'X-CSRF-Token':csrf3})
   self.assertEqual(r.status_code,200);self.assertEqual(len(r.json['recovery_codes']),8)
   self.assertEqual(recovery.get('/api/me').json['recovery_remaining'],8)
   d['otp']=codes[1]
   self.assertEqual(replay.post('/api/login',json=d,headers={'X-CSRF-Token':self.token(replay)}).status_code,401)
 def test_totp_rfc_vector(self):
  from mfa import code_at
  import base64
  self.assertEqual(code_at(base64.b32encode(b'12345678901234567890').decode(),1),'287082')
 def test_email_verification_and_reset(self):
  from unittest.mock import patch
  self.app.config.update(MAIL_HOST='smtp.example.test',MAIL_USER='test',MAIL_PASSWORD='test',MAIL_FROM='test@example.test')
  t=self.signup(self.c,'mail@example.com');h={'X-CSRF-Token':t}
  self.assertFalse(self.c.get('/api/me').json['email_verified'])
  with patch('email_delivery.send_link') as send:
   self.assertEqual(self.c.post('/api/email/reset/request',json={'email':'mail@example.com'},headers=h).status_code,200)
   send.assert_not_called()
   self.assertEqual(self.c.post('/api/email/verify/request',json={},headers=h).status_code,200)
   token=send.call_args.args[3]
   self.assertEqual(self.c.post('/api/email/verify/confirm',json={'token':token},headers=h).status_code,200)
   self.assertEqual(self.c.post('/api/email/verify/confirm',json={'token':token},headers=h).status_code,400)
   self.assertTrue(self.c.get('/api/me').json['email_verified'])
   self.assertEqual(self.c.post('/api/email/reset/request',json={'email':'mail@example.com'},headers=h).status_code,200)
   reset=send.call_args.args[3]
  other=self.app.test_client();csrf=self.token(other)
  self.assertEqual(other.post('/api/email/reset/confirm',json={'token':reset,'new_password':'new-long-password-123'},headers={'X-CSRF-Token':csrf}).status_code,200)
  self.assertEqual(self.c.get('/api/me').status_code,401)
  self.assertEqual(other.post('/api/email/reset/confirm',json={'token':reset,'new_password':'new-long-password-123'},headers={'X-CSRF-Token':csrf}).status_code,400)
  self.assertEqual(other.post('/api/login',json={'email':'mail@example.com','password':'new-long-password-123'},headers={'X-CSRF-Token':csrf}).status_code,200)
 def test_mail_disabled(self):
  t=self.signup(self.c,'disabled@example.com')
  self.assertEqual(self.c.post('/api/email/verify/request',json={},headers={'X-CSRF-Token':t}).status_code,503)
 def test_brevo_https_email_adapter(self):
  import json
  from unittest.mock import patch,MagicMock
  from email_delivery import send_link
  response=MagicMock();response.status=201;response.read.return_value=b'{"messageId":"test"}'
  c=dict(MAIL_API_KEY='example-test-key',MAIL_FROM='sender@example.test')
  with patch('email_delivery._opener.open') as call:
   call.return_value.__enter__.return_value=response
   send_link(c,'user@example.test','verify','sample-token')
   req=call.call_args.args[0]
   self.assertEqual(req.full_url,'https://api.brevo.com/v3/smtp/email')
   self.assertEqual(req.get_method(),'POST')
   self.assertEqual(req.get_header('Api-key'),'example-test-key')
   payload=json.loads(req.data)
   self.assertEqual(payload['to'],[{'email':'user@example.test'}])
   self.assertIn('#action=verify&token=sample-token',payload['textContent'])
   response.status=200
   with self.assertRaises(ValueError):send_link(c,'user@example.test','verify','sample-token')
 def test_scanner_beta_shared_cap_and_verified_email(self):
  import io,time
  from PIL import Image
  from unittest.mock import patch
  self.app.config.update(CF_ACCOUNT='a'*32,CF_TOKEN='test-token')
  t=self.signup(self.c,'scanner-admin@example.com')
  with self.c.session_transaction() as s:admin=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(admin,))
  other=self.app.test_client();t2=self.signup(other,'scanner-user@example.com')
  with other.session_transaction() as s:user=s['uid']
  h={'X-CSRF-Token':t};h2={'X-CSRF-Token':t2}
  self.assertFalse(other.get('/api/me').json['scanner_ready'])
  self.assertEqual(other.put('/api/admin/scanner',json={'beta':True,'daily_cap':2},headers=h2).status_code,403)
  self.assertEqual(self.c.put('/api/admin/scanner',json={'beta':True,'daily_cap':2},headers=h).status_code,200)
  self.assertFalse(other.get('/api/me').json['scanner_ready'])
  with svc.tx() as db:db.execute('INSERT INTO verified_emails VALUES(?,?,?)',(user,'scanner-user@example.com',int(time.time())))
  self.assertTrue(other.get('/api/me').json['scanner_ready'])
  def data(rid):
   buf=io.BytesIO();Image.new('RGB',(10,10)).save(buf,'JPEG');buf.seek(0)
   return dict(photo=(buf,'item.jpg'),photo_permission='yes',request_id=rid)
  with patch('vision.identify_cloudflare',return_value='Test') as ai:
   self.assertEqual(other.post('/api/scan',data=data('a'*36),headers=h2).status_code,200)
   self.assertEqual(other.post('/api/scan',data=data('a'*36),headers=h2).status_code,200)
   self.assertEqual(self.c.post('/api/scan',data=data('b'*36),headers=h).status_code,200)
   self.assertEqual(other.post('/api/scan',data=data('c'*36),headers=h2).status_code,403)
   self.assertEqual(ai.call_count,2)
  self.assertEqual(other.get('/api/me').json['remaining'],2)
  self.assertTrue(other.get('/api/me').json['scanner_shared_limit'])
  self.assertEqual(self.c.put('/api/admin/scanner',json={'beta':False,'daily_cap':2},headers=h).status_code,200)
  self.assertFalse(other.get('/api/me').json['scanner_ready'])
 def test_item_purchase_and_sale_tracking(self):
  t=self.signup(self.c,'inventory@example.com');h={'X-CSRF-Token':t}
  r=self.c.post('/api/items',json=dict(title='Console',cost='50',resale='100',fees='10',shipping='5'),headers=h)
  self.assertEqual(r.status_code,201);item=r.json['id'];self.assertEqual(r.json['stage'],'watching')
  path='/api/items/'+item+'/lifecycle'
  sale=dict(stage='sold',actual_cost='55',actual_resale='90',actual_fees='8',actual_shipping='4')
  self.assertEqual(self.c.post(path,json=sale,headers=h).status_code,409)
  purchase=dict(stage='purchased',actual_cost='55',actual_fees='0',actual_shipping='2')
  self.assertEqual(self.c.post(path,json=purchase,headers=h).status_code,200)
  other=self.app.test_client();t2=self.signup(other,'inventory-other@example.com')
  self.assertEqual(other.post(path,json=sale,headers={'X-CSRF-Token':t2}).status_code,403)
  r=self.c.post(path,json=sale,headers=h);self.assertEqual(r.status_code,200);self.assertEqual(r.json['realised_profit'],2300);self.assertEqual(r.json['profit'],3500)
  self.assertEqual(self.c.get('/api/items').json[0]['stage'],'sold')
  self.assertEqual(self.c.post(path,json=purchase,headers=h).status_code,409)
  self.assertEqual(self.c.delete('/api/items/'+item,headers=h).status_code,200)
  with self.app.extensions['monetisation'].tx() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM item_lifecycle').fetchone()[0],0)
 def test_scan_history_isolated_and_no_extra_quota(self):
  import json
  from monetisation.core import day
  t=self.signup(self.c,'history@example.com');h={'X-CSRF-Token':t}
  with self.c.session_transaction() as s:user=s['uid']
  rid='a'*36;svc=self.app.extensions['monetisation']
  svc.reserve_scan(user,rid);svc.finish_scan_trusted(user,rid,True)
  with svc.tx() as db:db.execute('INSERT INTO scan_results VALUES(?,?,?)',(user,rid,json.dumps(dict(analysis='Console',notice='Check prices'))))
  self.assertEqual(self.c.get('/api/scan/history').json[0]['created'],None)
  self.assertEqual(self.c.put('/api/scan/history/'+rid,json={'title':'PS4'},headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/scan/history').json[0]['title'],'PS4')
  other=self.app.test_client();t2=self.signup(other,'other-history@example.com');h2={'X-CSRF-Token':t2}
  self.assertEqual(other.get('/api/scan/history').json,[])
  self.assertEqual(other.put('/api/scan/history/'+rid,json={'title':'Other'},headers=h2).status_code,403)
  other.delete('/api/scan/history/'+rid,headers=h2)
  self.assertEqual(len(self.c.get('/api/scan/history').json),1)
  self.assertEqual(self.c.delete('/api/scan/history/'+rid,headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/scan/history').json,[])
  self.assertEqual(self.c.get('/api/me').json['remaining'],2)
  self.assertFalse(svc.reserve_scan(user,rid)['new'])
 def test_saved_searches_isolated_and_validated(self):
  t=self.signup(self.c,'search@example.com');h={'X-CSRF-Token':t}
  data=dict(query=' PS4 Slim ',maximum='75.50',sort='price')
  r=self.c.post('/api/searches',json=data,headers=h)
  self.assertEqual(r.status_code,201);self.assertEqual(r.json['maximum'],7550);self.assertEqual(r.json['query'],'PS4 Slim');sid=r.json['id']
  self.assertEqual(self.c.post('/api/searches',json=data,headers=h).json['id'],sid)
  self.assertEqual(len(self.c.get('/api/searches').json),1)
  self.assertEqual(self.c.post('/api/searches',json=dict(query='x',maximum='-1'),headers=h).status_code,400)
  self.assertEqual(self.c.post('/api/searches',json=dict(query='valid',maximum='-1'),headers=h).status_code,400)
  other=self.app.test_client();t2=self.signup(other,'other-search@example.com')
  self.assertEqual(other.get('/api/searches').json,[])
  other.delete('/api/searches/'+sid,headers={'X-CSRF-Token':t2})
  self.assertEqual(len(self.c.get('/api/searches').json),1)
  self.assertEqual(self.c.delete('/api/searches/'+sid,headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/searches').json,[])
 def test_deal_targets_and_downside(self):
  from valuation import deal_analysis,target_roi
  r=deal_analysis(6000,10000,12000,5000,1000,500,2000,30)
  self.assertEqual(r['low_profit'],-500);self.assertEqual(r['high_profit'],5500)
  self.assertEqual(r['target_max_buy'],6192);self.assertEqual(r['low_target_max_buy'],2500)
  self.assertEqual(r['deal_label'],'Meets target; downside loss possible')
  self.assertTrue(r['meets_target']);self.assertEqual(r['margin'],35.0)
  impossible=deal_analysis(1000,1000,1000,0,1500,0,0,30)
  self.assertIsNone(impossible['target_max_buy']);self.assertFalse(impossible['meets_target'])
  for value in [True,'NaN',-1,501,'3.5']:
   with self.assertRaises(ValueError):target_roi(value)
 def test_pwa_manifest_icons_and_network_only_worker(self):
  import io
  from PIL import Image
  r=self.c.get('/static/manifest.json');self.assertEqual(r.status_code,200)
  m=r.json;self.assertEqual(m['display'],'standalone');self.assertEqual(m['start_url'],'/')
  for size in (180,192,512):
   r=self.c.get('/app-icons/'+str(size)+'.png');self.assertEqual(r.status_code,200);self.assertEqual(r.mimetype,'image/png')
   with Image.open(io.BytesIO(r.data)) as im:self.assertEqual(im.size,(size,size))
   self.assertEqual(r.headers['Cache-Control'],'no-store')
  self.assertEqual(self.c.get('/app-icons/100.png').status_code,404)
  r=self.c.get('/service-worker.js');self.assertEqual(r.status_code,200);self.assertEqual(r.headers['Service-Worker-Allowed'],'/');self.assertEqual(r.headers['Cache-Control'],'no-store')
  self.assertIn(b"cache:'no-store'",r.data);self.assertNotIn(b'caches.open',r.data)
  self.assertIn(b'apple-touch-icon',self.c.get('/').data)
 def test_mobile_navigation_markup(self):
  page=self.c.get('/').data
  for marker in [b'id="desktop-nav"',b'id="mobile-nav"',b'id="mobile-more-panel"',b'id="mobile-admin-nav"',b'aria-controls="mobile-more-panel"',b'viewport-fit=cover']:
   self.assertIn(marker,page)
  self.assertIn(b'id="mobile-admin-nav" data-page="admin" hidden',page)
  self.assertEqual(self.c.get('/static/app.mjs').status_code,200)
  self.assertIn(b'#mobile-nav',self.c.get('/static/style.css').data)
 def test_onboarding_private_and_optional(self):
  self.assertEqual(self.c.get('/api/onboarding').status_code,401)
  t=self.signup(self.c,'onboard@example.com');h={'X-CSRF-Token':t}
  r=self.c.get('/api/onboarding').json
  self.assertFalse(r['dismissed']);self.assertFalse(r['saved']);self.assertFalse(r['sold'])
  self.assertEqual(self.c.put('/api/onboarding',json={'dismissed':'yes'},headers=h).status_code,400)
  self.assertEqual(self.c.put('/api/onboarding',json={'dismissed':True},headers=h).status_code,200)
  self.assertTrue(self.c.get('/api/onboarding').json['dismissed'])
  other=self.app.test_client();self.signup(other,'other-onboard@example.com')
  self.assertFalse(other.get('/api/onboarding').json['dismissed'])
  self.assertEqual(self.c.put('/api/onboarding',json={'dismissed':False},headers=h).status_code,200)
  self.c.post('/api/items',json=dict(title='Test',cost='10',resale='20',fees='1',shipping='1'),headers=h)
  self.assertTrue(self.c.get('/api/onboarding').json['saved'])
  self.assertFalse(other.get('/api/onboarding').json['saved'])
 def test_account_delete_confirmation_and_isolation(self):
  t=self.signup(self.c,'delete@example.com');h={'X-CSRF-Token':t}
  with self.c.session_transaction() as s:user=s['uid']
  other=self.app.test_client();t2=self.signup(other,'keep@example.com')
  item=dict(title='Test',cost='10',resale='20',fees='1',shipping='1')
  r=self.c.post('/api/items',json=item,headers=h);iid=r.json['id']
  self.c.post('/api/items/'+iid+'/lifecycle',json=dict(stage='purchased',actual_cost='10'),headers=h)
  self.c.post('/api/searches',json=dict(query='Test'),headers=h)
  other.post('/api/items',json=item,headers={'X-CSRF-Token':t2})
  second=self.app.test_client()
  self.assertEqual(second.post('/api/login',json=dict(email='delete@example.com',password='a-long-password-123'),headers={'X-CSRF-Token':self.token(second)}).status_code,200)
  path='/api/privacy/delete-account'
  self.assertEqual(self.c.post(path,json=dict(password='a-long-password-123',confirmation='no'),headers=h).status_code,400)
  self.assertEqual(self.c.post(path,json=dict(password='wrong',confirmation='DELETE'),headers=h).status_code,400)
  self.assertEqual(self.c.post(path,json=dict(password='a-long-password-123',confirmation='DELETE'),headers=h).status_code,200)
  self.assertEqual(second.get('/api/me').status_code,401)
  self.assertEqual(self.c.get('/api/me').status_code,401)
  self.assertEqual(len(other.get('/api/items').json),1)
  with self.app.extensions['monetisation'].tx() as db:
   for table in ['identities','items','saved_searches','auth_sessions','daily','scan_results','onboarding_preferences']:
    self.assertEqual(db.execute('SELECT COUNT(*) FROM '+table+' WHERE uid=?',(user,)).fetchone()[0],0)
   self.assertEqual(db.execute('SELECT COUNT(*) FROM item_lifecycle WHERE item_id=?',(iid,)).fetchone()[0],0)
   self.assertEqual(db.execute('SELECT COUNT(*) FROM accounts WHERE id=?',(user,)).fetchone()[0],0)
  import sqlite3
  with self.assertRaises(sqlite3.IntegrityError):
   with self.app.extensions['monetisation'].tx() as db:db.execute('INSERT INTO scan_results VALUES(?,?,?)',(user,'late','{}'))
 def test_protected_account_delete_and_privacy_page(self):
  t=self.signup(self.c,'protected@example.com')
  with self.c.session_transaction() as s:user=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(user,))
  self.assertEqual(self.c.post('/api/privacy/delete-account',json=dict(password='a-long-password-123',confirmation='DELETE'),headers={'X-CSRF-Token':t}).status_code,409)
  self.assertEqual(self.c.get('/api/me').status_code,200)
  self.assertIn(b'DEVELOPMENT BUILD',self.c.get('/privacy').data)
 def test_admin_diagnostics_access_and_redaction(self):
  self.assertEqual(self.c.get('/api/admin/diagnostics').status_code,401)
  self.signup(self.c,'diagnostics@example.com')
  self.assertEqual(self.c.get('/api/admin/diagnostics').status_code,403)
  with self.c.session_transaction() as s:user=s['uid']
  with self.app.extensions['monetisation'].tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(user,))
  self.app.config.update(CF_ACCOUNT='a'*32,CF_TOKEN='private-test-token')
  r=self.c.get('/api/admin/diagnostics');self.assertEqual(r.status_code,200)
  self.assertEqual(r.json['database'],'readable');self.assertTrue(r.json['ai_configured'])
  self.assertEqual(r.json['backup']['status'],'not_checked')
  self.assertFalse(r.json['live_payments']);self.assertFalse(r.json['live_ads'])
  self.assertNotIn(b'private-test-token',r.data);self.assertNotIn(b'diagnostics@example.com',r.data)
 def test_backup_metadata_diagnostics(self):
  import time
  from pathlib import Path
  from diagnostics import backup_status
  folder=Path(self.tmp.name)/'snapshots';key=Path(self.tmp.name)/'key'
  self.assertEqual(backup_status(folder,key)['status'],'not_found')
  folder.mkdir(mode=0o700);key.write_text('placeholder');key.chmod(0o600)
  p=folder/'flipfinder-2026-01-01.sqlite3.fernet';p.write_bytes(b'not a verified backup');p.chmod(0o600)
  now=time.time()
  self.assertEqual(backup_status(folder,key,now)['status'],'recent_file')
  self.assertEqual(backup_status(folder,key,now+37*3600)['status'],'stale')
  key.unlink();self.assertEqual(backup_status(folder,key,now)['status'],'key_or_permissions_warning')
 def test_beta_invite_gate_and_single_use(self):
  t=self.signup(self.c,'beta-admin@example.com');h={'X-CSRF-Token':t}
  self.assertEqual(self.c.get('/api/admin/beta').status_code,403)
  with self.c.session_transaction() as s:user=s['uid']
  with self.app.extensions['monetisation'].tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(user,))
  self.assertFalse(self.c.get('/api/admin/beta').json['invite_only'])
  self.assertEqual(self.c.put('/api/admin/beta',json={'invite_only':True},headers=h).status_code,200)
  other=self.app.test_client();oh={'X-CSRF-Token':self.token(other)}
  data=dict(email='beta-user@example.com',password='a-long-password-123')
  self.assertEqual(other.post('/api/register',json=data,headers=oh).status_code,403)
  r=self.c.post('/api/admin/beta/invites',json={},headers=h);self.assertEqual(r.status_code,201);code=r.json['code']
  self.assertNotIn(code.encode(),self.c.get('/api/admin/beta').data)
  data['invite']=code
  self.assertEqual(other.post('/api/register',json=data,headers=oh).status_code,200)
  third=self.app.test_client();th={'X-CSRF-Token':self.token(third)}
  data['email']='second-beta@example.com'
  self.assertEqual(third.post('/api/register',json=data,headers=th).status_code,403)
  self.assertEqual(self.c.get('/api/admin/beta').json['active_invites'],0)
  self.assertEqual(other.get('/api/me').status_code,200)
  r=self.c.post('/api/admin/beta/invites',json={},headers=h)
  self.assertEqual(self.c.delete('/api/admin/beta/invites',headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/admin/beta').json['active_invites'],0)
 def test_feedback_private_status_and_delete(self):
  self.assertEqual(self.c.get('/api/feedback').status_code,401)
  t=self.signup(self.c,'feedback@example.com');h={'X-CSRF-Token':t}
  data=dict(category='bug',title='Example issue',message='The example screen did not load.')
  self.assertEqual(self.c.post('/api/feedback',json=dict(data,message='x'),headers=h).status_code,400)
  r=self.c.post('/api/feedback',json=data,headers=h);self.assertEqual(r.status_code,201);fid=r.json['id']
  self.assertEqual(self.c.get('/api/admin/feedback').status_code,403)
  self.assertEqual(self.c.get('/api/feedback').json[0]['status'],'new')
  other=self.app.test_client();ot=self.signup(other,'feedback-admin@example.com');oh={'X-CSRF-Token':ot}
  self.assertEqual(other.get('/api/feedback').json,[])
  other.delete('/api/feedback/'+fid,headers=oh)
  self.assertEqual(len(self.c.get('/api/feedback').json),1)
  self.assertEqual(other.put('/api/admin/feedback/'+fid,json={'status':'resolved'},headers=oh).status_code,403)
  with other.session_transaction() as s:user=s['uid']
  with self.app.extensions['monetisation'].tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(user,))
  self.assertEqual(other.get('/api/admin/feedback').json['items'][0]['id'],fid)
  self.assertEqual(other.put('/api/admin/feedback/'+fid,json={'status':'resolved'},headers=oh).status_code,200)
  self.assertEqual(self.c.get('/api/feedback').json[0]['status'],'resolved')
  self.assertEqual(other.get('/api/admin/feedback').json['items'],[])
  exported=self.c.post('/api/privacy/export',json={'password':'a-long-password-123'},headers=h)
  self.assertEqual(exported.json['feedback'][0]['id'],fid)
  self.assertEqual(self.c.delete('/api/feedback/'+fid,headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/feedback').json,[])
 def test_admin_user_access_suspension_and_reactivation(self):
  t=self.signup(self.c,'access-admin@example.com');h={'X-CSRF-Token':t}
  self.assertEqual(self.c.get('/api/admin/users').status_code,403)
  with self.c.session_transaction() as s:actor=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(actor,))
  other=self.app.test_client();ot=self.signup(other,'access-user@example.com')
  with other.session_transaction() as s:target=s['uid']
  r=self.c.get('/api/admin/users?q=access-user');self.assertEqual(r.status_code,200);self.assertEqual(len(r.json['items']),1)
  self.assertNotIn(b'password',r.data)
  path='/api/admin/users/'+target+'/access'
  data=dict(action='suspend',password='a-long-password-123')
  self.assertEqual(other.put(path,json=data,headers={'X-CSRF-Token':ot}).status_code,403)
  self.assertEqual(self.c.put(path,json=dict(data,password='wrong'),headers=h).status_code,400)
  self.assertEqual(self.c.put('/api/admin/users/'+actor+'/access',json=data,headers=h).status_code,409)
  self.assertEqual(self.c.put(path,json=data,headers=h).status_code,200)
  self.assertEqual(other.get('/api/me').status_code,401)
  fresh=self.app.test_client();fh={'X-CSRF-Token':self.token(fresh)}
  login=dict(email='access-user@example.com',password='a-long-password-123')
  self.assertEqual(fresh.post('/api/login',json=login,headers=fh).status_code,401)
  self.assertEqual(self.c.get('/api/admin/users?state=suspended').json['items'][0]['uid'],target)
  self.assertEqual(self.c.put(path,json=dict(data,action='reactivate'),headers=h).status_code,200)
  self.assertEqual(fresh.post('/api/login',json=login,headers=fh).status_code,200)
  with svc.tx() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM account_access_log WHERE uid=?',(target,)).fetchone()[0],2)
 def test_announcements_visibility_read_state_and_withdrawal(self):
  self.assertEqual(self.c.get('/api/announcements').status_code,401)
  t=self.signup(self.c,'announce-admin@example.com');h={'X-CSRF-Token':t}
  data=dict(title='Beta update',message='A new feature is available.',kind='update',days=7)
  self.assertEqual(self.c.post('/api/admin/announcements',json=data,headers=h).status_code,403)
  with self.c.session_transaction() as s:user=s['uid']
  with self.app.extensions['monetisation'].tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(user,))
  self.assertEqual(self.c.post('/api/admin/announcements',json=dict(data,days=31),headers=h).status_code,400)
  r=self.c.post('/api/admin/announcements',json=data,headers=h);self.assertEqual(r.status_code,201);aid=r.json['id']
  other=self.app.test_client();ot=self.signup(other,'announce-user@example.com');oh={'X-CSRF-Token':ot}
  self.assertEqual(other.get('/api/announcements').json['unread'],1)
  self.assertEqual(other.post('/api/announcements/'+aid+'/read',json={},headers=oh).status_code,200)
  self.assertEqual(other.get('/api/announcements').json['unread'],0)
  self.assertEqual(self.c.get('/api/announcements').json['unread'],1)
  self.assertEqual(other.delete('/api/admin/announcements/'+aid,headers=oh).status_code,403)
  with self.app.extensions['monetisation'].tx() as db:db.execute('UPDATE announcements SET expires=0 WHERE id=?',(aid,))
  self.assertEqual(other.get('/api/announcements').json['items'],[])
  self.assertEqual(self.c.delete('/api/admin/announcements/'+aid,headers=h).status_code,200)
  with self.app.extensions['monetisation'].tx() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM announcement_reads').fetchone()[0],0)
 def test_monthly_profit_goals_private_and_actual_sales(self):
  self.assertEqual(self.c.get('/api/goals').status_code,401)
  t=self.signup(self.c,'goal@example.com');h={'X-CSRF-Token':t}
  self.assertIsNone(self.c.get('/api/goals').json['target'])
  self.assertEqual(self.c.put('/api/goals',json={'target':'0'},headers=h).status_code,400)
  self.assertEqual(self.c.put('/api/goals',json={'target':'100'},headers=h).json['target'],10000)
  data=dict(title='Example',cost='10',resale='100',fees='1',shipping='2',source='Manual estimate')
  r=self.c.post('/api/items',json=data,headers=h);self.assertEqual(r.status_code,201);item=r.json['id']
  self.assertEqual(self.c.get('/api/goals').json['profit'],0)
  path='/api/items/'+item+'/lifecycle'
  self.assertEqual(self.c.post(path,json=dict(stage='purchased',actual_cost='20'),headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/goals').json['profit'],0)
  self.assertEqual(self.c.post(path,json=dict(stage='sold',actual_cost='20',actual_resale='60',actual_fees='5',actual_shipping='5'),headers=h).status_code,200)
  d=self.c.get('/api/goals').json;self.assertEqual((d['profit'],d['remaining'],d['sales'],d['progress']),(3000,7000,1,30.0))
  other=self.app.test_client();self.signup(other,'other-goal@example.com')
  self.assertIsNone(other.get('/api/goals').json['target']);self.assertEqual(other.get('/api/goals').json['profit'],0)
  self.assertEqual(self.c.delete('/api/goals',headers=h).json['profit'],3000)
  self.assertIsNone(self.c.get('/api/goals').json['target'])
 def test_goal_month_boundary_and_loss(self):
  from datetime import datetime,timezone
  from goals import monthly_progress
  t=self.signup(self.c,'goal-boundary@example.com')
  with self.c.session_transaction() as s:user=s['uid']
  with self.app.extensions['monetisation'].tx() as db:
   for item,stamp in [('old','2026-04-30T22:59:59+00:00'),('new','2026-04-30T23:00:00+00:00')]:
    ts=int(datetime.fromisoformat(stamp).timestamp())
    db.execute('INSERT INTO items VALUES(?,?,?,?,?,?,?,?,?)',(item,user,'Example',1000,500,100,100,'',ts))
    db.execute('INSERT INTO item_lifecycle VALUES(?,?,?,?,?,?,?,?)',(item,'sold',1000,500,100,100,ts,ts))
   d=monthly_progress(db,user,10000,datetime(2026,5,1,1,tzinfo=timezone.utc))
   self.assertEqual((d['month'],d['sales'],d['profit'],d['remaining']),('2026-05',1,-700,10700))
 def test_inventory_categories_private_and_preserve_figures(self):
  t=self.signup(self.c,'category@example.com');h={'X-CSRF-Token':t}
  r=self.c.post('/api/items',json=dict(title='Console',cost='10',resale='40',fees='2',shipping='3',source='Example'),headers=h)
  self.assertEqual(r.status_code,201);item=r.json['id'];self.assertEqual(r.json['category'],'Uncategorised')
  path='/api/items/'+item+'/category'
  self.assertEqual(self.c.put(path,json={'category':'Invalid'},headers=h).status_code,400)
  other=self.app.test_client();ot=self.signup(other,'category-other@example.com')
  self.assertEqual(other.put(path,json={'category':'Gaming'},headers={'X-CSRF-Token':ot}).status_code,404)
  r=self.c.put(path,json={'category':'Gaming'},headers=h)
  self.assertEqual(r.status_code,200);self.assertEqual(r.json['category'],'Gaming');self.assertEqual(r.json['profit'],2500)
  self.assertEqual(self.c.get('/api/items').json[0]['category'],'Gaming')
  r=self.c.post('/api/privacy/export',json={'password':'a-long-password-123'},headers=h)
  self.assertEqual(r.json['saved_items'][0]['category'],'Gaming')
  self.assertEqual(self.c.delete('/api/items/'+item,headers=h).status_code,200)
  with self.app.extensions['monetisation'].tx() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM item_categories').fetchone()[0],0)
 def test_product_details_and_purchase_budget(self):
  t=self.signup(self.c,'tools@example.com');h={'X-CSRF-Token':t}
  r=self.c.post('/api/items',json=dict(title='Console',cost='10',resale='40',fees='2',shipping='3',source='Example'),headers=h)
  self.assertEqual(r.status_code,201);item=r.json['id'];self.assertEqual(r.json['details'],{})
  path='/api/items/'+item+'/details'
  data=dict(notes='Private',tags='boxed, tested',condition='Good',channel='eBay',sku='A1',location='Shelf A',listing_status='Draft',listing_title='Console',listing_description='Tested console',review_date='2026-12-31')
  self.assertEqual(self.c.put(path,json=dict(data,condition='invalid'),headers=h).status_code,400)
  r=self.c.put(path,json=data,headers=h);self.assertEqual(r.status_code,200);self.assertEqual(r.json['details']['sku'],'A1');self.assertEqual(r.json['profit'],2500)
  other=self.app.test_client();ot=self.signup(other,'tools-other@example.com')
  self.assertEqual(other.put(path,json=data,headers={'X-CSRF-Token':ot}).status_code,404)
  self.assertIsNone(other.get('/api/purchase-budget').json['target'])
  self.assertEqual(self.c.put('/api/purchase-budget',json={'target':'50'},headers=h).json['remaining'],5000)
  self.assertEqual(self.c.post('/api/items/'+item+'/lifecycle',json=dict(stage='purchased',actual_cost='20'),headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/purchase-budget').json['remaining'],3000)
  r=self.c.post('/api/privacy/export',json={'password':'a-long-password-123'},headers=h)
  self.assertEqual(r.json['item_details'][0]['data']['notes'],'Private');self.assertEqual(r.json['purchase_budget'][0]['target'],5000)
  self.assertEqual(self.c.delete('/api/items/'+item,headers=h).status_code,200)
  with self.app.extensions['monetisation'].tx() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM item_details').fetchone()[0],0)
  self.assertEqual(self.c.delete('/api/purchase-budget',headers=h).status_code,200)
 def test_research_snapshot_private_and_recomputed(self):
  from research import uk_today
  t=self.signup(self.c,'research@example.com');h={'X-CSRF-Token':t}
  d=dict(title='Console',confirmed=True,cost='10',fees='2',shipping='3',comparables=[dict(url='https://www.ebay.co.uk/itm/'+str(123456789+n)+'?tracking=example',date=uk_today().isoformat(),price=str(30+10*n)) for n in range(3)])
  v=self.c.post('/api/valuation',json=d,headers=h)
  self.assertEqual(v.status_code,200);self.assertEqual(v.json['statistics']['mean'],4000)
  self.assertEqual(v.json['statistics']['iqr'],1000);self.assertTrue(v.json['statistics']['small_sample'])
  r=self.c.post('/api/research',json=dict(d,profit=999999),headers=h)
  self.assertEqual(r.status_code,201);rid=r.json['id'];self.assertEqual(r.json['result']['profit'],2500)
  self.assertNotIn('tracking',r.json['comparables'][0]['url'])
  other=self.app.test_client();ot=self.signup(other,'research-other@example.com')
  self.assertEqual(other.get('/api/research').json,[])
  other.delete('/api/research/'+rid,headers={'X-CSRF-Token':ot})
  self.assertEqual(len(self.c.get('/api/research').json),1)
  export=self.c.post('/api/privacy/export',json={'password':'a-long-password-123'},headers=h)
  self.assertEqual(export.json['research_snapshots'][0]['id'],rid)
  self.assertEqual(self.c.delete('/api/research/'+rid,headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/research').json,[])
 def test_marketplace_moderated_beta_and_isolation(self):
  t=self.signup(self.c,'market-admin@example.com');h={'X-CSRF-Token':t}
  with self.c.session_transaction() as s:admin=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(admin,))
  seller=self.app.test_client();st=self.signup(seller,'market-seller@example.com');sh={'X-CSRF-Token':st}
  with seller.session_transaction() as s:sid=s['uid']
  buyer=self.app.test_client();bt=self.signup(buyer,'market-buyer@example.com');bh={'X-CSRF-Token':bt}
  with buyer.session_transaction() as s:bid=s['uid']
  d=dict(title='Test console',description='A genuine tested console.',category='Gaming',condition='Good',price='100',confirmed=True)
  self.assertFalse(seller.get('/api/marketplace').json['enabled'])
  self.assertEqual(seller.put('/api/admin/marketplace',json={'enabled':True},headers=sh).status_code,403)
  self.assertEqual(self.c.put('/api/admin/marketplace',json={'enabled':True},headers=h).status_code,200)
  self.assertEqual(seller.post('/api/marketplace/mine',json=d,headers=sh).status_code,403)
  import time
  with svc.tx() as db:
   db.execute('INSERT INTO verified_emails VALUES(?,?,?)',(sid,'market-seller@example.com',int(time.time())))
   db.execute('INSERT INTO verified_emails VALUES(?,?,?)',(bid,'market-buyer@example.com',int(time.time())))
  r=seller.post('/api/marketplace/mine',json=d,headers=sh);self.assertEqual(r.status_code,201);lid=r.json['id']
  self.assertEqual(buyer.get('/api/marketplace').json['items'],[])
  path='/api/admin/marketplace/listings/'+lid
  self.assertEqual(buyer.put(path,json={'action':'approved'},headers=bh).status_code,403)
  self.assertEqual(self.c.put(path,json={'action':'approved'},headers=h).status_code,200)
  r=buyer.get('/api/marketplace');self.assertEqual(r.json['items'][0]['price'],10000);self.assertNotIn(b'market-seller@example.com',r.data)
  self.assertEqual(buyer.post('/api/marketplace/interest/'+lid,json={},headers=bh).status_code,200)
  self.assertEqual(seller.get('/api/marketplace/mine').json[0]['interest_count'],1)
  self.assertEqual(buyer.post('/api/marketplace/report/'+lid,json={'reason':'Other concern'},headers=bh).status_code,200)
  self.assertEqual(self.c.get('/api/admin/marketplace/listings?state=reported').json['items'][0]['reports'],1)
  buyer.delete('/api/marketplace/mine/'+lid,headers=bh)
  self.assertEqual(len(seller.get('/api/marketplace/mine').json),1)
  self.assertEqual(self.c.put(path,json={'action':'rejected'},headers=h).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace').json['items'],[])
  self.assertEqual(seller.delete('/api/marketplace/mine/'+lid,headers=sh).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/interests').json,[])
 def test_marketplace_photo_edit_favourite_and_pause(self):
  import io
  from PIL import Image
  t=self.signup(self.c,'market-photo-admin@example.com');h={'X-CSRF-Token':t}
  with self.c.session_transaction() as s:admin=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(admin,))
  self.assertEqual(self.c.put('/api/admin/marketplace',json={'enabled':True},headers=h).status_code,200)
  self.assertEqual(self.c.put('/api/marketplace/profile',json={'name':'Test Shop'},headers=h).status_code,200)
  d=dict(title='Test console',description='A genuine tested console.',category='Gaming',condition='Good',price='100',confirmed=True)
  lid=self.c.post('/api/marketplace/mine',json=d,headers=h).json['id']
  other=self.app.test_client();ot=self.signup(other,'market-photo-buyer@example.com');oh={'X-CSRF-Token':ot}
  buf=io.BytesIO();Image.new('RGB',(80,60),'red').save(buf,format='PNG');buf.seek(0)
  r=self.c.post('/api/marketplace/mine/'+lid+'/photos',data={'photo':(buf,'test.png')},headers=h)
  self.assertEqual(r.status_code,201);pid=r.json['id']
  photo='/api/marketplace/photos/'+pid
  self.assertEqual(other.get(photo).status_code,404)
  path='/api/admin/marketplace/listings/'+lid
  self.assertEqual(self.c.put(path,json={'action':'approved'},headers=h).status_code,200)
  self.assertEqual(other.get(photo).mimetype,'image/jpeg')
  self.assertEqual(other.post('/api/marketplace/favourites/'+lid,json={},headers=oh).status_code,200)
  self.assertEqual(len(other.get('/api/marketplace?favourites=1&condition=Good&min=90&max=110').json['items']),1)
  self.assertEqual(other.put('/api/marketplace/mine/'+lid,json=d,headers=oh).status_code,403)
  self.assertEqual(self.c.put('/api/marketplace/mine/'+lid,json=dict(d,price='90'),headers=h).status_code,200)
  self.assertEqual(other.get(photo).status_code,404)
  self.assertEqual(self.c.post('/api/marketplace/mine/'+lid+'/state',json={'action':'pause'},headers=h).status_code,200)
  self.assertEqual(self.c.get('/api/marketplace/mine').json[0]['status'],'paused')
  self.assertEqual(self.c.delete('/api/marketplace/mine/'+lid,headers=h).status_code,200)
  self.assertEqual(other.get('/api/marketplace/favourites').json,[])
  self.assertEqual(self.c.get(photo).status_code,404)
 def test_marketplace_enquiry_privacy_and_offer(self):
  import time
  t=self.signup(self.c,'enquiry-seller@example.com');h={'X-CSRF-Token':t}
  with self.c.session_transaction() as s:sid=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(sid,))
  self.assertEqual(self.c.put('/api/admin/marketplace',json={'enabled':True},headers=h).status_code,200)
  d=dict(title='Console',description='Tested genuine console.',category='Gaming',condition='Good',price='100',confirmed=True)
  lid=self.c.post('/api/marketplace/mine',json=d,headers=h).json['id']
  self.assertEqual(self.c.put('/api/admin/marketplace/listings/'+lid,json={'action':'approved'},headers=h).status_code,200)
  buyer=self.app.test_client();bt=self.signup(buyer,'enquiry-buyer@example.com');bh={'X-CSRF-Token':bt}
  with buyer.session_transaction() as s:bid=s['uid']
  with svc.tx() as db:db.execute('INSERT INTO verified_emails VALUES(?,?,?)',(bid,'enquiry-buyer@example.com',int(time.time())))
  path='/api/marketplace/enquiries/'+lid
  self.assertEqual(buyer.post(path,json={'question':'arbitrary text'},headers=bh).status_code,400)
  r=buyer.post(path,json={'question':'Make a non-binding offer','offer':'80'},headers=bh);self.assertEqual(r.status_code,201);eid=r.json['id']
  ep='/api/marketplace/enquiries/'+eid
  self.assertEqual(self.c.get('/api/marketplace/enquiries').json['unread'],1)
  self.assertEqual(buyer.put(ep,json={'action':'reply','reply':'Offer noted'},headers=bh).status_code,403)
  other=self.app.test_client();ot=self.signup(other,'enquiry-other@example.com')
  self.assertEqual(other.put(ep,json={'action':'read'},headers={'X-CSRF-Token':ot}).status_code,404)
  self.assertEqual(self.c.put(ep,json={'action':'reply','reply':'Suggest another price','counter':'90'},headers=h).status_code,200)
  r=buyer.get('/api/marketplace/enquiries').json;self.assertEqual(r['items'][0]['counter'],9000);self.assertEqual(r['unread'],1)
  self.assertEqual(buyer.put(ep,json={'action':'read'},headers=bh).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/enquiries').json['unread'],0)
  self.assertEqual(buyer.put(ep,json={'action':'report'},headers=bh).status_code,200)
  self.assertEqual(len(self.c.get('/api/admin/marketplace/enquiries').json['items']),1)
  self.assertEqual(self.c.put('/api/admin/marketplace/enquiries/'+eid,json={},headers=h).status_code,200)
  self.assertEqual(buyer.put(ep,json={'action':'block'},headers=bh).status_code,200)
  self.assertEqual(buyer.post(path,json={'question':'Is this still available?'},headers=bh).status_code,403)
  self.assertEqual(self.c.delete('/api/marketplace/mine/'+lid,headers=h).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/enquiries').json['items'],[])
 def test_marketplace_basket_price_change_and_availability(self):
  import time
  t=self.signup(self.c,'basket-admin@example.com');h={'X-CSRF-Token':t}
  with self.c.session_transaction() as s:sid=s['uid']
  svc=self.app.extensions['monetisation']
  with svc.tx() as db:db.execute('UPDATE accounts SET admin=1 WHERE id=?',(sid,))
  self.assertEqual(self.c.put('/api/admin/marketplace',json={'enabled':True},headers=h).status_code,200)
  d=dict(title='Console',description='A genuine tested console.',category='Gaming',condition='Good',price='100',confirmed=True)
  lid=self.c.post('/api/marketplace/mine',json=d,headers=h).json['id']
  self.assertEqual(self.c.put('/api/admin/marketplace/listings/'+lid,json={'action':'approved'},headers=h).status_code,200)
  buyer=self.app.test_client();bt=self.signup(buyer,'basket-buyer@example.com');bh={'X-CSRF-Token':bt}
  with buyer.session_transaction() as s:bid=s['uid']
  with svc.tx() as db:db.execute('INSERT INTO verified_emails VALUES(?,?,?)',(bid,'basket-buyer@example.com',int(time.time())))
  path='/api/marketplace/basket/'+lid
  self.assertEqual(self.c.post(path,json={},headers=h).status_code,404)
  self.assertEqual(buyer.post(path,json={},headers=bh).status_code,200)
  self.assertEqual(buyer.post(path,json={},headers=bh).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/basket').json['subtotal'],10000)
  self.assertEqual(self.c.get('/api/marketplace/basket').json['count'],0)
  self.assertEqual(self.c.put('/api/marketplace/mine/'+lid,json=dict(d,price='90'),headers=h).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/basket').json['unavailable'],1)
  self.assertEqual(self.c.put('/api/admin/marketplace/listings/'+lid,json={'action':'approved'},headers=h).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/basket').json['price_changed'],1)
  self.assertEqual(buyer.put(path,json={'price':10000},headers=bh).status_code,409)
  self.assertEqual(buyer.put(path,json={'price':9000},headers=bh).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/basket').json['price_changed'],0)
  self.assertFalse(buyer.get('/api/marketplace/basket').json['checkout_enabled'])
  self.assertEqual(self.c.delete('/api/marketplace/mine/'+lid,headers=h).status_code,200)
  self.assertEqual(buyer.get('/api/marketplace/basket').json['count'],0)
if __name__=='__main__':unittest.main()
