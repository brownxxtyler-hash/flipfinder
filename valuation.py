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

def target_roi(value):
    if isinstance(value,bool) or not isinstance(value,(str,int,float)):raise ValueError('Enter a whole-number ROI target from 0 to 500%.')
    try:
        n=Decimal(str(value))
        if not n.is_finite() or not 0<=n<=500 or n!=n.to_integral_value():raise ValueError('Enter a whole-number ROI target from 0 to 500%.')
        return int(n)
    except InvalidOperation:raise ValueError('Invalid ROI target.')

def deal_analysis(low,median,high,cost,fees,shipping,minimum_profit,roi_target):
    other=fees+shipping;total=cost+other;profit=median-total
    # Floor to a penny so the price cannot exceed either target.
    ceiling=min(median-other-minimum_profit,median*100//(100+roi_target)-other)
    low_ceiling=min(low-other-minimum_profit,low*100//(100+roi_target)-other)
    meets=profit>=minimum_profit and (roi_target==0 or (total>0 and profit*100>=roi_target*total))
    if profit<0:label='Estimated loss'
    elif not meets:label='Below target'
    elif low<total:label='Meets target; downside loss possible'
    else:label='Meets target'
    return dict(deal_label=label,minimum_profit=minimum_profit,target_roi=roi_target,target_max_buy=ceiling if ceiling>=0 else None,low_target_max_buy=low_ceiling if low_ceiling>=0 else None,low_profit=low-total,high_profit=high-total,margin=round(100*profit/median,1) if median else None,meets_target=meets)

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
    targets=deal_analysis(prices[0],median,prices[-1],cost,fees,shipping,money(data.get('minimum_profit',20)),target_roi(data.get('target_roi',30)))
    return dict(title=title.strip(),count=n,low=prices[0],median=median,high=prices[-1],cost=cost,fees=fees,shipping=shipping,profit=profit,roi=round(100*profit/total,1) if total else None,break_even=total,maximum_buy=max(0,median-fees-shipping),evidence='User-entered completed sales; dates, prices and sold status not independently verified.',**targets)
