"""Validated private product details, separate from financial records."""
from datetime import date,datetime,timezone
from zoneinfo import ZoneInfo

CONDITIONS=('Unknown','New','Like new','Good','Fair','For parts')
CHANNELS=('Unspecified','eBay','Vinted','Facebook Marketplace','Gumtree','Depop','Other')
STATUSES=('Not listed','Draft','Listed','Ended')

def validate_details(d):
    if not isinstance(d,dict):raise ValueError('Invalid product details.')
    out={}
    for field,maxlen in [('notes',1000),('tags',200),('sku',60),('location',120),('listing_title',160),('listing_description',2000)]:
        v=d.get(field,'')
        if not isinstance(v,str) or len(v)>maxlen:raise ValueError('Invalid '+field+'.')
        out[field]=v.strip()
    for field,options in [('condition',CONDITIONS),('channel',CHANNELS),('listing_status',STATUSES)]:
        v=d.get(field,options[0])
        if v not in options:raise ValueError('Invalid '+field+'.')
        out[field]=v
    for field in ('listed_date','review_date'):
        v=d.get(field,'')
        if not isinstance(v,str) or len(v)>10:raise ValueError('Invalid '+field+'.')
        if v:
            parsed=date.fromisoformat(v)
            if parsed.isoformat()!=v or not 2000<=parsed.year<=2100:raise ValueError('Invalid '+field+'.')
        out[field]=v
    return out

def budget_progress(db,uid,target,now=None):
    now=datetime.now(timezone.utc) if now is None else now
    local=now.astimezone(ZoneInfo('Europe/London'))
    start=local.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    row=db.execute("""SELECT COUNT(*) AS purchases,COALESCE(SUM(l.actual_cost),0) AS spent
      FROM items i JOIN item_lifecycle l ON i.id=l.item_id
      WHERE i.uid=? AND l.stage IN ('purchased','sold') AND l.purchased_at>=? AND l.purchased_at<=?""",
      (uid,int(start.timestamp()),int(now.timestamp()))).fetchone()
    spent=int(row['spent'])
    return dict(month=start.strftime('%Y-%m'),target=target,spent=spent,purchases=row['purchases'],remaining=None if target is None else target-spent)
