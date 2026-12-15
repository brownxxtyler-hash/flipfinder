"""Valuation from user-entered completed-sale comparables, not live API data."""
import re
from datetime import date,timedelta
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP
from urllib.parse import urlsplit

def money(value):
    if isinstance(value,bool) or not isinstance(value,(str,int,float)): raise ValueError('Enter valid GBP amounts.')
    try:
        n=Decimal(str(value))
        if not n.is_finite() or not 0<=n<=1000000: raise ValueError('Amounts must be between £0 and £1,000,000.')
        return int((n*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    except InvalidOperation: raise ValueError('Enter valid GBP amounts.')

def item_id(url):
    if not isinstance(url,str) or len(url)>500: raise ValueError('Use an eBay item link.')
    p=urlsplit(url.strip())
    if p.scheme!='https' or p.netloc.lower() not in ('www.ebay.co.uk','ebay.co.uk','www.ebay.com','ebay.com'): raise ValueError('Use a full eBay item link.')
    m=re.fullmatch(r'/itm/(?:[^/]+/)?([0-9]{9,15})/?',p.path)
    if not m: raise ValueError('Use the individual eBay item link, not a search link.')
    return m.group(1)

def calculate(data,today=None):
    if not isinstance(data,dict): raise ValueError('Invalid valuation request.')
    today=today or date.today()
    title=data.get('title','')
    if not isinstance(title,str) or not title.strip() or len(title)>150: raise ValueError('Enter a product name and exact model.')
    rows=data.get('comparables')
    if not isinstance(rows,list) or not 3<=len(rows)<=10: raise ValueError('Enter 3 to 10 comparable sold items.')
    if data.get('confirmed') is not True: raise ValueError('Confirm the comparables are completed sales.')
    seen=set(); prices=[]
    for row in rows:
        if not isinstance(row,dict): raise ValueError('Invalid comparable.')
        ident=item_id(row.get('url'))
        if ident in seen: raise ValueError('Each comparable must be a different listing.')
        seen.add(ident)
        try: sold=date.fromisoformat(row.get('date',''))
        except (ValueError,TypeError): raise ValueError('Enter the sold date for every listing.')
        if not today-timedelta(days=90)<=sold<=today: raise ValueError('Use completed sales from the last 90 days.')
        price=money(row.get('price'))
        if price<=0: raise ValueError('Comparable sale prices must be greater than zero.')
        prices.append(price)
    prices.sort()
    n=len(prices); median=(prices[(n-1)//2]+prices[n//2]+1)//2
    cost,fees,shipping=(money(data.get(k,0)) for k in ('cost','fees','shipping'))
    total=cost+fees+shipping; profit=median-total
    return dict(title=title.strip(),count=n,low=prices[0],median=median,high=prices[-1],cost=cost,fees=fees,shipping=shipping,profit=profit,roi=round(100*profit/total,1) if total else None,break_even=total,maximum_buy=max(0,median-fees-shipping),evidence='User-entered completed sales; dates, prices and sold status not independently verified.')
