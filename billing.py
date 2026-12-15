"""Stripe checkout sandbox only; never grants a paid entitlement."""
import json,re
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlsplit

ORIGIN='https://flipfinder.eu.pythonanywhere.com'
class TestStripe:
    def __init__(self,key,price):
        if not key.startswith('sk_test_') or not re.fullmatch(r'price_[A-Za-z0-9]+',price):
            raise ValueError('Test secret key and price ID required.')
        self.key=key;self.price=price
    def request(self,path,params=None,idempotency=None):
        headers={'Authorization':'Bearer '+self.key}
        if params is not None:headers['Content-Type']='application/x-www-form-urlencoded'
        if idempotency:headers['Idempotency-Key']=idempotency
        req=Request('https://api.stripe.com/v1/'+path,data=urlencode(params).encode() if params is not None else None,headers=headers)
        with urlopen(req,timeout=15) as response:return json.loads(response.read(1000000))
    def checkout(self,uid,attempt):
        p=self.request('prices/'+self.price);r=p.get('recurring') or {}
        if not (p.get('livemode') is False and p.get('active') is True and p.get('currency')=='gbp' and p.get('unit_amount')==1999 and r.get('interval')=='month' and r.get('interval_count')==1 and r.get('usage_type')=='licensed'):
            raise ValueError('Expected active test price of GBP 19.99 per month.')
        s=self.request('checkout/sessions',{'mode':'subscription','line_items[0][price]':self.price,'line_items[0][quantity]':'1','success_url':ORIGIN+'/?billing_test=complete','cancel_url':ORIGIN+'/?billing_test=cancelled','client_reference_id':uid,'allowed_payment_method_types[0]':'card'},'checkout-v2-'+attempt)
        if s.get('livemode') is not False or s.get('client_reference_id')!=uid or not re.fullmatch(r'cs_test_[A-Za-z0-9_]+',s.get('id','')):raise ValueError('Unexpected checkout session.')
        self.checkout_url(s);return s
    def checkout_url(self,s):
        url=s.get('url') or '';p=urlsplit(url)
        if p.scheme!='https' or p.netloc!='checkout.stripe.com':raise ValueError('Invalid checkout URL')
        return url
    def session(self,sid,uid):
        if not re.fullmatch(r'cs_test_[A-Za-z0-9_]+',sid):raise ValueError('Invalid session')
        s=self.request('checkout/sessions/'+sid+'?expand%5B%5D=subscription')
        if s.get('livemode') is not False or s.get('client_reference_id')!=uid:raise ValueError('Invalid session ownership')
        return s
    def status(self,s):
        sub=s.get('subscription')
        if not isinstance(sub,dict):sub={}
        return dict(checkout=s.get('status','unknown'),payment=s.get('payment_status','unknown'),subscription=sub.get('status','not_started'),confirmed=bool(s.get('status')=='complete' and s.get('payment_status')=='paid' and sub.get('livemode') is False and sub.get('status')=='active'))
