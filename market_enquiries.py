"""Non-binding, structured enquiries, without free text or contact exchange."""
import time,uuid
from flask import abort,jsonify,request
from valuation import money

QUESTIONS=('Is this still available?','Has this item been tested?','Are accessories included?','Is the condition as described?','Make a non-binding offer')
REPLIES=('Yes','No','Not sure','Offer noted','Offer declined','Suggest another price')

def register_enquiries(app,service,uid,require_user,body,throttle,gate,visible,eligible):
    def peer(row,user):return row['seller'] if row['buyer']==user else row['buyer']
    def blocked(db,a,b):
        return db.execute('SELECT 1 FROM market_blocks WHERE (uid=? AND peer=?) OR (uid=? AND peer=?)',(a,b,b,a)).fetchone() is not None
    def owned(db,eid,user):
        row=db.execute('SELECT * FROM market_enquiries WHERE id=? AND (buyer=? OR seller=?)',(eid,user,user)).fetchone()
        if not row:abort(404)
        return row
    def available(db,row):
        return bool(db.execute('SELECT 1 FROM market_listings l WHERE l.id=? AND '+visible,(row['listing_id'],int(time.time()))).fetchone())
    def live(db,row):
        return available(db,row) and eligible(db,row['buyer']) and eligible(db,row['seller']) and not blocked(db,row['buyer'],row['seller'])
    def amount(value):
        p=money(value)
        if not 1<=p<=1000000:raise ValueError('Offer must be £0.01–£10,000.')
        return p
    @app.get('/api/marketplace/enquiries')
    @require_user
    def enquiries():
        user=uid()
        with service.tx() as db:
            enabled=bool(db.execute('SELECT enabled FROM marketplace_config WHERE id=1').fetchone()[0])
            rows=db.execute('SELECT e.*,l.title,l.price FROM market_enquiries e JOIN market_listings l ON l.id=e.listing_id WHERE e.buyer=? OR e.seller=? ORDER BY e.updated DESC,e.id DESC LIMIT 200',(user,user)).fetchall()
            result=[]
            for r in rows:
                role='buyer' if r['buyer']==user else 'seller'
                can_reply=enabled and r['state']=='open' and role=='seller' and live(db,r)
                result.append(dict(id=r['id'],listing_id=r['listing_id'],title=r['title'] if available(db,r) or role=='seller' else 'Unavailable listing',price=r['price'],role=role,question=r['question'],offer=r['offer'],reply=r['reply'],counter=r['counter'],state=r['state'],created=r['created'],updated=r['updated'],unread=bool(r[role+'_unread']),can_reply=can_reply,reported=bool(r['reported'])))
            unread=sum(r['unread'] for r in result)
        return jsonify(items=result,unread=unread)
    @app.post('/api/marketplace/enquiries/<lid>')
    @require_user
    def create_enquiry(lid):
        user=uid();d=body();question=d.get('question')
        if question not in QUESTIONS:abort(400)
        try:offer=amount(d.get('offer')) if question==QUESTIONS[-1] else None
        except ValueError as exc:return jsonify(error=str(exc)),400
        if not throttle('market_enquiry:'+user,15,3600):return jsonify(error='Too many enquiries. Try later.'),429
        with service.tx() as db:
            gate(db,user,verified=True)
            listing=db.execute('SELECT l.uid FROM market_listings l WHERE l.id=? AND '+visible,(lid,int(time.time()))).fetchone()
            if not listing:abort(404)
            seller=listing['uid']
            if seller==user or blocked(db,user,seller):abort(403)
            old=db.execute('SELECT id,state,reported FROM market_enquiries WHERE listing_id=? AND buyer=?',(lid,user)).fetchone()
            if old and (old['state'] in ('open','replied') or old['reported']):return jsonify(error='An enquiry already exists. Close it before starting another.'),409
            if not old and (db.execute('SELECT COUNT(*) FROM market_enquiries WHERE buyer=? OR seller=?',(user,user)).fetchone()[0]>=200 or db.execute('SELECT COUNT(*) FROM market_enquiries WHERE buyer=? OR seller=?',(seller,seller)).fetchone()[0]>=200):return jsonify(error='Beta enquiry limit reached.'),409
            now=int(time.time());eid=old['id'] if old else uuid.uuid4().hex
            if old:db.execute("UPDATE market_enquiries SET question=?,offer=?,reply=NULL,counter=NULL,state='open',created=?,updated=?,buyer_unread=0,seller_unread=1 WHERE id=?",(question,offer,now,now,eid))
            else:db.execute("INSERT INTO market_enquiries(id,listing_id,buyer,seller,question,offer,state,created,updated) VALUES(?,?,?,?,?,?,'open',?,?)",(eid,lid,user,seller,question,offer,now,now))
        return jsonify(id=eid,state='open'),201
    @app.put('/api/marketplace/enquiries/<eid>')
    @require_user
    def update_enquiry(eid):
        user=uid();d=body();action=d.get('action')
        if action not in ('reply','close','read','block','report'):abort(400)
        if action in ('reply','report','block') and not throttle('market_enquiry_action:'+user,30,3600):return jsonify(error='Too many changes.'),429
        with service.tx() as db:
            r=owned(db,eid,user);role='buyer' if r['buyer']==user else 'seller'
            other='seller' if role=='buyer' else 'buyer';now=int(time.time())
            if action=='read':db.execute('UPDATE market_enquiries SET '+role+'_unread=0 WHERE id=?',(eid,))
            elif action=='close':
                if r['state'] in ('open','replied'):db.execute("UPDATE market_enquiries SET state='closed',updated=?,"+other+"_unread=1 WHERE id=?",(now,eid))
            elif action=='block':
                p=peer(r,user)
                if db.execute('SELECT COUNT(*) FROM market_blocks WHERE uid=?',(user,)).fetchone()[0]>=200:return jsonify(error='Block limit reached.'),409
                db.execute('INSERT OR IGNORE INTO market_blocks VALUES(?,?,?)',(user,p,now))
                db.execute("UPDATE market_enquiries SET state='closed',updated=?,buyer_unread=1,seller_unread=1 WHERE ((buyer=? AND seller=?) OR (buyer=? AND seller=?)) AND state IN ('open','replied')",(now,user,p,p,user))
            elif action=='report':
                db.execute("UPDATE market_enquiries SET reported=1,state='closed',updated=?,buyer_unread=1,seller_unread=1 WHERE id=?",(now,eid))
            else:
                gate(db,user,verified=True)
                if role!='seller' or r['state']!='open' or not live(db,r):abort(403)
                reply=d.get('reply')
                if reply not in (REPLIES[3:] if r['offer'] is not None else REPLIES[:3]):abort(400)
                try:counter=amount(d.get('counter')) if reply==REPLIES[-1] else None
                except ValueError as exc:return jsonify(error=str(exc)),400
                db.execute("UPDATE market_enquiries SET reply=?,counter=?,state='replied',updated=?,buyer_unread=1,seller_unread=0 WHERE id=?",(reply,counter,now,eid))
        return jsonify(ok=True)
    @app.delete('/api/marketplace/blocks')
    @require_user
    def unblock_all():
        with service.tx() as db:db.execute('DELETE FROM market_blocks WHERE uid=?',(uid(),))
        return jsonify(ok=True)
    @app.get('/api/admin/marketplace/enquiries')
    @require_user
    def reported_enquiries():
        with service.tx() as db:
            gate(db,uid(),admin=True)
            rows=db.execute("SELECT e.id,e.question,e.offer,e.reply,e.counter,e.updated,l.title FROM market_enquiries e JOIN market_listings l ON l.id=e.listing_id WHERE e.reported=1 ORDER BY e.updated DESC LIMIT 50").fetchall()
        return jsonify(items=[dict(r) for r in rows])
    @app.put('/api/admin/marketplace/enquiries/<eid>')
    @require_user
    def resolve_enquiry(eid):
        with service.tx() as db:
            gate(db,uid(),admin=True)
            db.execute("UPDATE market_enquiries SET reported=0,state='closed' WHERE id=?",(eid,))
        return jsonify(ok=True)
