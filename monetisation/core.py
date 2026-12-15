"""Reference server-side monetisation module. Never expose trusted methods directly to clients."""
import sqlite3, json, secrets, hashlib, time
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

PLACEMENTS = ('deal_feed','home_banner','saved_banner','rewarded')
DEFAULT = dict(enabled=False, placements={p:False for p in PLACEMENTS}, feed_every=8, rewarded_limit=2, banner_cooldown=120, mode='test')
class Denied(Exception): pass

def day(): return datetime.now(ZoneInfo('Europe/London')).date().isoformat()
def digest(s): return hashlib.sha256(s.encode()).hexdigest()

class Monetisation:
    def __init__(self, path):
        self.path=path
        with self.tx() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, pro INTEGER NOT NULL DEFAULT 0, admin INTEGER NOT NULL DEFAULT 0, consent TEXT NOT NULL DEFAULT 'none', consent_version TEXT, active_at INTEGER, first_free_at INTEGER);
            CREATE TABLE IF NOT EXISTS consent_log(id INTEGER PRIMARY KEY, uid TEXT, choice TEXT, version TEXT, at INTEGER);
            CREATE TABLE IF NOT EXISTS daily(uid TEXT, day TEXT, used INTEGER NOT NULL DEFAULT 0, earned INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(uid,day));
            CREATE TABLE IF NOT EXISTS attempts(uid TEXT, request_id TEXT, day TEXT, state TEXT, charged INTEGER, PRIMARY KEY(uid,request_id));
            CREATE TABLE IF NOT EXISTS tickets(token_hash TEXT PRIMARY KEY, uid TEXT, day TEXT, provider TEXT, unit TEXT, mode TEXT, expires INTEGER, consumed INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS rewards(provider TEXT, transaction_id TEXT, uid TEXT, day TEXT, PRIMARY KEY(provider,transaction_id));
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, uid TEXT, at INTEGER, config TEXT);
            CREATE TABLE IF NOT EXISTS reports(source TEXT, day TEXT, metric TEXT, value INTEGER NOT NULL, PRIMARY KEY(source,day,metric));
            CREATE TABLE IF NOT EXISTS conversions(uid TEXT PRIMARY KEY, at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS scanner_config(id INTEGER PRIMARY KEY CHECK(id=1), beta INTEGER NOT NULL, daily_cap INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS scanner_daily(day TEXT PRIMARY KEY, attempted INTEGER NOT NULL);
            INSERT OR IGNORE INTO scanner_config VALUES(1,0,30);
            ''')
            db.execute('INSERT OR IGNORE INTO settings VALUES(1,?)',(json.dumps(DEFAULT),))
    @contextmanager
    def tx(self):
        db=sqlite3.connect(self.path,timeout=10,isolation_level=None); db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE'); yield db; db.commit()
        except BaseException: db.rollback(); raise
        finally: db.close()
    def account(self,db,uid):
        a=db.execute('SELECT * FROM accounts WHERE id=?',(uid,)).fetchone()
        if not a: raise Denied('authenticated account required')
        return a
    def config(self,db): return json.loads(db.execute('SELECT config FROM settings WHERE id=1').fetchone()[0])
    def register_trusted(self,uid,pro=False,admin=False):
        """Call only from verified identity, role and billing sync; never request body."""
        with self.tx() as db:
            old=db.execute('SELECT pro FROM accounts WHERE id=?',(uid,)).fetchone()
            db.execute('INSERT INTO accounts(id,pro,admin,active_at,first_free_at) VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET pro=excluded.pro,admin=excluded.admin,first_free_at=COALESCE(accounts.first_free_at,excluded.first_free_at)',(uid,int(pro),int(admin),int(time.time()),None if pro or admin else int(time.time())))
            if old and not old[0] and pro and not admin: db.execute('INSERT OR IGNORE INTO conversions VALUES(?,?)',(uid,int(time.time())))
    def touch(self,uid):
        with self.tx() as db:
            self.account(db,uid); db.execute('UPDATE accounts SET active_at=? WHERE id=?',(int(time.time()),uid))
    def consent(self,uid,choice,version):
        if choice not in ('none','non_personalised','personalised') or not version: raise ValueError('invalid consent')
        with self.tx() as db:
            self.account(db,uid); db.execute('UPDATE accounts SET consent=?,consent_version=? WHERE id=?',(choice,version,uid)); db.execute('INSERT INTO consent_log(uid,choice,version,at) VALUES(?,?,?,?)',(uid,choice,version,int(time.time())))
            if choice=='none': db.execute('DELETE FROM tickets WHERE uid=? AND consumed=0',(uid,))
    def admin_update(self,uid,c):
        if set(c)!=set(DEFAULT) or set(c['placements'])!=set(PLACEMENTS): raise ValueError('invalid configuration')
        if type(c['enabled']) is not bool or any(type(v) is not bool for v in c['placements'].values()): raise ValueError('invalid flag')
        for k,lo,hi in [('feed_every',5,100),('rewarded_limit',0,2),('banner_cooldown',60,3600)]:
            if type(c[k]) is not int or not lo<=c[k]<=hi: raise ValueError(k)
        if c['mode'] not in ('test','live'): raise ValueError('mode')
        with self.tx() as db:
            if not self.account(db,uid)['admin']: raise Denied('admin required')
            blob=json.dumps(c); db.execute('UPDATE settings SET config=? WHERE id=1',(blob,)); db.execute('INSERT INTO audit(uid,at,config) VALUES(?,?,?)',(uid,int(time.time()),blob))
    def usage(self,db,uid,d):
        db.execute('INSERT OR IGNORE INTO daily(uid,day) VALUES(?,?)',(uid,d))
        return db.execute('SELECT * FROM daily WHERE uid=? AND day=?',(uid,d)).fetchone()
    def status(self,uid):
        with self.tx() as db:
            a=self.account(db,uid); c=self.config(db); u=self.usage(db,uid,day()); effective_pro=bool(a['pro'] or a['admin']); show=bool(not effective_pro and c['enabled'] and a['consent']!='none')
            return dict(pro=effective_pro, paid_pro=bool(a['pro']), admin_pro=bool(a['admin']), ad_allowed=show, consent=a['consent'], placements={p:show and c['placements'][p] for p in PLACEMENTS}, feed_every=c['feed_every'], banner_cooldown=c['banner_cooldown'], mode=c['mode'], remaining=None if effective_pro else max(0,3+u['earned']-u['used']), earned=u['earned'], reward_available=bool(show and c['placements']['rewarded'] and u['used']>=3 and u['used']>=3+u['earned'] and u['earned']<c['rewarded_limit']))
    def scanner_policy(self,db):
        c=db.execute('SELECT beta,daily_cap FROM scanner_config WHERE id=1').fetchone()
        today=time.strftime('%Y-%m-%d',time.gmtime())
        u=db.execute('SELECT attempted FROM scanner_daily WHERE day=?',(today,)).fetchone()
        return dict(beta=bool(c['beta']),daily_cap=c['daily_cap'],attempted=u['attempted'] if u else 0)
    def scanner_update(self,uid,beta,cap):
        if type(beta) is not bool or type(cap) is not int or not 1<=cap<=200:raise ValueError('invalid scanner settings')
        with self.tx() as db:
            if not self.account(db,uid)['admin']:raise Denied('admin required')
            db.execute('UPDATE scanner_config SET beta=?,daily_cap=? WHERE id=1',(int(beta),cap))
    def reserve_scan(self,uid,request_id,*,cloud=False):
        """Trusted server only: administrators and paid Pro bypass the daily Free cap. Host rate limits still apply."""
        if not isinstance(request_id,str) or not 1<=len(request_id)<=128: raise ValueError('request ID')
        with self.tx() as db:
            a=self.account(db,uid); d=day(); u=self.usage(db,uid,d)
            old=db.execute('SELECT state FROM attempts WHERE uid=? AND request_id=?',(uid,request_id)).fetchone()
            if old: return {'new':False,'state':old['state']}
            exempt=bool(a['pro'] or a['admin'])
            if not exempt and u['used']>=3+u['earned']: raise Denied('daily scan limit reached')
            if cloud:
                p=self.scanner_policy(db)
                if not a['admin'] and (not p['beta'] or not db.execute('SELECT 1 FROM verified_emails v JOIN identities i ON i.uid=v.uid AND i.email=v.email WHERE v.uid=?',(uid,)).fetchone()):raise Denied('AI scanner beta requires a verified email and administrator approval')
                if p['attempted']>=p['daily_cap']:raise Denied('Shared AI scan limit reached. Try again tomorrow (UTC).')
                db.execute('INSERT INTO scanner_daily VALUES(?,1) ON CONFLICT(day) DO UPDATE SET attempted=attempted+1',(time.strftime('%Y-%m-%d',time.gmtime()),))
            charged=int(not exempt); db.execute('INSERT INTO attempts VALUES(?,?,?,?,?)',(uid,request_id,d,'reserved',charged))
            if charged: db.execute('UPDATE daily SET used=used+1 WHERE uid=? AND day=?',(uid,d))
            return {'new':True,'state':'reserved'}
    def finish_scan_trusted(self,uid,request_id,success):
        """Refund only a confirmed server-side failure; never on client cancellation."""
        with self.tx() as db:
            a=db.execute('SELECT * FROM attempts WHERE uid=? AND request_id=?',(uid,request_id)).fetchone()
            if not a or a['state']!='reserved': return False
            db.execute('UPDATE attempts SET state=? WHERE uid=? AND request_id=?',('complete' if success else 'failed',uid,request_id))
            if not success and a['charged']: db.execute('UPDATE daily SET used=used-1 WHERE uid=? AND day=?',(uid,a['day']))
            return True
    def start_reward(self,uid,provider,unit,verified_units):
        """verified_units is a server-owned set of (mode, provider, ad_unit) tuples."""
        with self.tx() as db:
            a=self.account(db,uid); c=self.config(db); d=day(); u=self.usage(db,uid,d)
            if (c['mode'],provider,unit) not in verified_units or not unit: raise Denied('verified rewards unavailable')
            if a['pro'] or a['admin'] or a['consent']=='none' or not c['enabled'] or not c['placements']['rewarded'] or u['used']<3+u['earned'] or u['earned']>=c['rewarded_limit']: raise Denied('reward unavailable')
            now=int(time.time()); db.execute('DELETE FROM tickets WHERE uid=? AND consumed=0 AND expires<?',(uid,now))
            if db.execute('SELECT 1 FROM tickets WHERE uid=? AND consumed=0 AND expires>=?',(uid,now)).fetchone(): raise Denied('reward already pending')
            token=secrets.token_urlsafe(32); db.execute('INSERT INTO tickets(token_hash,uid,day,provider,unit,mode,expires) VALUES(?,?,?,?,?,?,?)',(digest(token),uid,d,provider,unit,c['mode'],now+900)); return token
    def reward_verified_trusted(self,provider,transaction,token,unit,mode):
        """Only call AFTER provider signature, reward amount/type and unit verification."""
        with self.tx() as db:
            if db.execute('SELECT 1 FROM rewards WHERE provider=? AND transaction_id=?',(provider,transaction)).fetchone(): return 'duplicate'
            t=db.execute('SELECT * FROM tickets WHERE token_hash=?',(digest(token),)).fetchone()
            if not t or t['consumed'] or t['provider']!=provider or t['unit']!=unit or t['mode']!=mode or t['expires']<time.time() or t['day']!=day(): raise Denied('invalid reward ticket')
            a=self.account(db,t['uid']); c=self.config(db); u=self.usage(db,t['uid'],t['day'])
            if mode!=c['mode'] or a['pro'] or a['admin'] or a['consent']=='none' or not c['enabled'] or not c['placements']['rewarded'] or u['earned']>=c['rewarded_limit']: raise Denied('reward no longer available')
            db.execute('INSERT INTO rewards VALUES(?,?,?,?)',(provider,transaction,t['uid'],t['day'])); db.execute('UPDATE tickets SET consumed=1 WHERE token_hash=?',(digest(token),)); db.execute('UPDATE daily SET earned=earned+1 WHERE uid=? AND day=?',(t['uid'],t['day'])); return 'granted'
    def import_report_trusted(self,source,d,metric,value):
        """Trusted reconciliation job only; GBP minor units, except impressions. Test data excluded."""
        if metric not in ('impressions','ad_revenue','subscription_revenue','ai_cost','ad_cost') or type(value) is not int or (metric=='impressions' and value<0): raise ValueError('report')
        with self.tx() as db: db.execute('INSERT INTO reports VALUES(?,?,?,?) ON CONFLICT(source,day,metric) DO UPDATE SET value=excluded.value',(source,d,metric,value))
    def admin_dashboard(self,uid,start,end):
        """Revenue totals are reported amounts; absent data remains None, not zero."""
        with self.tx() as db:
            if not self.account(db,uid)['admin']: raise Denied('admin required')
            rows=db.execute('SELECT metric,SUM(value) v FROM reports WHERE day BETWEEN ? AND ? GROUP BY metric',(start,end)).fetchall(); metrics={k:None for k in ('impressions','ad_revenue','subscription_revenue','ai_cost','ad_cost')}; metrics.update({r['metric']:r['v'] for r in rows})
            users={r['pro']:r['n'] for r in db.execute('SELECT pro,COUNT(*) n FROM accounts WHERE active_at>=? AND admin=0 GROUP BY pro',(int(time.time())-30*86400,))}; free,pro=users.get(0,0),users.get(1,0); total=free+pro; admins=db.execute('SELECT COUNT(*) FROM accounts WHERE admin=1 AND active_at>=?',(int(time.time())-30*86400,)).fetchone()[0]
            revenue=metrics['ad_revenue']+metrics['subscription_revenue'] if metrics['ad_revenue'] is not None and metrics['subscription_revenue'] is not None else None
            cohort,converted=db.execute('SELECT COUNT(*),COUNT(c.uid) FROM accounts a LEFT JOIN conversions c ON c.uid=a.id WHERE a.first_free_at IS NOT NULL AND a.admin=0').fetchone()
            return dict(lifetime_free_to_pro_conversion=converted/cohort if cohort else None,config=self.config(db),metrics=metrics,active_free_30d=free,active_pro_30d=pro,active_admin_30d=admins,active_pro_share=pro/total if total else None,combined_reported_revenue=revenue,reported_revenue_per_active_user=revenue/total if revenue is not None and total else None,coverage='Imported rows only; reconciliation coverage must be checked; customer counts are rolling 30 days and exclude administrators; administrator access is not paid conversion.')
