"""Opt-in eBay Browse integration: active asking prices, never sold prices."""
import base64,json,time
from decimal import Decimal,InvalidOperation
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlsplit

class Ebay:
    def __init__(self,client,secret,mode):
        if mode not in ('sandbox','production'): raise ValueError('Invalid mode')
        self.client=client;self.secret=secret;self.mode=mode
        self.host='https://api.sandbox.ebay.com' if mode=='sandbox' else 'https://api.ebay.com'
        self.token='';self.expiry=0
    def request(self,req):
        with urlopen(req,timeout=15) as response: return json.loads(response.read(2000000))
    def access_token(self):
        if self.token and time.monotonic()<self.expiry:return self.token
        auth=base64.b64encode((self.client+':'+self.secret).encode()).decode()
        data=urlencode({'grant_type':'client_credentials','scope':'https://api.ebay.com/oauth/api_scope'}).encode()
        r=self.request(Request(self.host+'/identity/v1/oauth2/token',data=data,headers={'Authorization':'Basic '+auth,'Content-Type':'application/x-www-form-urlencoded'}))
        self.token=r['access_token'];self.expiry=time.monotonic()+max(0,int(r['expires_in'])-60)
        return self.token
    def search(self,q,maximum=None,sort='relevance'):
        params={'q':q,'limit':20,'filter':'buyingOptions:{FIXED_PRICE},priceCurrency:GBP'}
        if maximum is not None:params['filter']+=',price:[0..'+format(Decimal(maximum)/100,'.2f')+']'
        if sort=='price':params['sort']='price'
        req=Request(self.host+'/buy/browse/v1/item_summary/search?'+urlencode(params),headers={'Authorization':'Bearer '+self.access_token(),'X-EBAY-C-MARKETPLACE-ID':'EBAY_GB'})
        data=self.request(req);items=[]
        for r in data.get('itemSummaries',[])[:20]:
            try:
                p=r['price'];url=r['itemWebUrl'];parts=urlsplit(url)
                allowed=('www.ebay.co.uk','ebay.co.uk','www.ebay.com','ebay.com') if self.mode=='production' else ('www.sandbox.ebay.com','sandbox.ebay.com','www.sandbox.ebay.co.uk')
                if p['currency']!='GBP' or parts.scheme!='https' or parts.netloc.lower() not in allowed:continue
                price=Decimal(p['value'])
                if not price.is_finite() or not 0<=price<=1000000:continue
                shipping=None
                opts=r.get('shippingOptions') or []
                if opts:
                    sp=opts[0].get('shippingCost') or {}
                    if sp.get('currency')=='GBP':
                        amount=Decimal(sp['value'])
                        if amount.is_finite() and 0<=amount<=1000000:shipping=int(amount*100)
                items.append(dict(title=str(r['title'])[:250],url=url,condition=str(r.get('condition','Not supplied'))[:100],price=int(price*100),shipping=shipping))
            except (KeyError,ValueError,TypeError,InvalidOperation):continue
        return items
