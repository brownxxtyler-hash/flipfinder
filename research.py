"""Evidence statistics and immutable private research snapshots."""
from datetime import date,datetime
from decimal import Decimal,ROUND_HALF_UP
from zoneinfo import ZoneInfo
from valuation import calculate,money,item_id

def uk_today():
    return datetime.now(ZoneInfo('Europe/London')).date()

def evidence_stats(prices,dates,today):
    prices=sorted(prices);n=len(prices)
    def percentile(p):
        pos=Decimal(n-1)*Decimal(str(p));lo=int(pos);hi=min(n-1,lo+1)
        return int((Decimal(prices[lo])+(prices[hi]-prices[lo])*(pos-lo)).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    median=percentile(.5);q1=percentile(.25);q3=percentile(.75)
    return dict(mean=int((Decimal(sum(prices))/n).quantize(Decimal('1'),rounding=ROUND_HALF_UP)),
        q1=q1,q3=q3,iqr=q3-q1,spread=prices[-1]-prices[0],
        spread_pct=round(100*(prices[-1]-prices[0])/median,1),
        newest_age=min((today-d).days for d in dates),oldest_age=max((today-d).days for d in dates),
        recent_count=sum((today-d).days<=30 for d in dates),small_sample=n<5)

def make_snapshot(data,today=None):
    today=today or uk_today()
    result=calculate(data,today=today)
    rows=[]
    for r in data['comparables']:
        # Canonical listing URL; strip tracking parameters and arbitrary query text.
        rows.append(dict(url='https://www.ebay.co.uk/itm/'+item_id(r['url']),date=date.fromisoformat(r['date']).isoformat(),price=money(r['price'])))
    result['statistics']=evidence_stats([r['price'] for r in rows],[date.fromisoformat(r['date']) for r in rows],today)
    return dict(title=result['title'],as_of=today.isoformat(),comparables=rows,result=result)
