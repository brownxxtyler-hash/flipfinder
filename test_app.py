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
if __name__=='__main__':unittest.main()
