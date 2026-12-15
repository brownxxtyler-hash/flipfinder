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
    def verified_subscription(self,s):
        sub=s.get('subscription')
        if not isinstance(sub,dict) or s.get('livemode') is not False or sub.get('livemode') is not False:return None
        if s.get('mode')!='subscription' or s.get('status')!='complete' or s.get('payment_status')!='paid':return None
        if not re.fullmatch(r'sub_[A-Za-z0-9]+',sub.get('id','')):return None
        items=sub.get('items') or {}
        rows=items.get('data') or []
        if items.get('has_more') or len(rows)!=1:return None
        item=rows[0];price=item.get('price') or {}
        if price.get('id')!=self.price or price.get('currency')!='gbp' or price.get('unit_amount')!=1999 or item.get('quantity')!=1:return None
        recurring=price.get('recurring') or {}
        if recurring.get('interval')!='month' or recurring.get('interval_count')!=1:return None
        if not s.get('customer') or sub.get('customer')!=s.get('customer'):return None
        return sub
    def status(self,s):
        sub=self.verified_subscription(s)
        if not sub:
            return dict(checkout=s.get('status','unknown'),payment=s.get('payment_status','unknown'),subscription='unverified',confirmed=False,cancel_at_period_end=False,period_end=None)
        period_end=sub['items']['data'][0].get('current_period_end') or sub.get('current_period_end')
        return dict(checkout=s.get('status','unknown'),payment=s.get('payment_status','unknown'),subscription=sub.get('status','unknown'),confirmed=sub.get('status')=='active',cancel_at_period_end=sub.get('cancel_at_period_end') is True,period_end=period_end if isinstance(period_end,int) else None)
    def set_cancel(self,sid,uid,cancel):
        if type(cancel) is not bool:raise ValueError('Invalid cancellation choice')
        s=self.session(sid,uid)
        sub=self.verified_subscription(s)
        if not sub or sub.get('status')!='active':raise ValueError('No verified active test subscription.')
        updated=self.request('subscriptions/'+sub['id'],{'cancel_at_period_end':'true' if cancel else 'false'})
        if updated.get('livemode') is not False or updated.get('id')!=sub['id'] or updated.get('customer')!=sub['customer'] or updated.get('cancel_at_period_end') is not cancel:raise ValueError('Unexpected subscription response')
        return self.status(self.session(sid,uid))
