"""Monthly goals use actual entered sales, grouped by UK recorded sale date."""
from datetime import datetime,timezone
from zoneinfo import ZoneInfo

def monthly_progress(db,uid,target,now=None):
    now=datetime.now(timezone.utc) if now is None else now
    local=now.astimezone(ZoneInfo('Europe/London'))
    start=local.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    row=db.execute("""SELECT COUNT(*) AS sales,COALESCE(SUM(l.actual_resale-l.actual_cost-l.actual_fees-l.actual_shipping),0) AS profit
        FROM items i JOIN item_lifecycle l ON l.item_id=i.id
        WHERE i.uid=? AND l.stage='sold' AND l.sold_at>=? AND l.sold_at<=? AND l.actual_resale IS NOT NULL""",
        (uid,int(start.timestamp()),int(now.timestamp()))).fetchone()
    profit=int(row['profit'])
    return dict(month=start.strftime('%Y-%m'),target=target,profit=profit,sales=row['sales'],
        remaining=None if target is None else max(0,target-profit),
        achieved=target is not None and profit>=target,
        progress=None if target is None else round(100*profit/target,1))
