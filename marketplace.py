"""Moderated, signed-in classifieds beta. No orders, payments or contact exchange."""
import time,uuid,io,re
from flask import abort,jsonify,request,send_file
from market_images import clean_photo,MAX_STORE,MAX_ACCOUNT
from valuation import money

CATEGORIES=('Electronics','Gaming','Phones & tablets','Computers','Clothing & shoes','Collectibles','Home & garden','Tools','Sports & outdoors','Books & media','Other')
CONDITIONS=('New','Like new','Good','Fair','For parts')
REASONS=('Prohibited item','Misleading listing','Personal information','Other concern')

def register_marketplace(app,service,uid,require_user,body,throttle):
    def gate(db,user,admin=False,verified=False):
        account=service.account(db,user)
        if db.execute('SELECT 1 FROM account_suspensions WHERE uid=?',(user,)).fetchone():abort(403)
        if admin:
            if not account['admin']:abort(403)
            return
        if not db.execute('SELECT enabled FROM marketplace_config WHERE id=1').fetchone()[0]:
            abort(403)
        if verified and not account['admin'] and not db.execute('SELECT 1 FROM verified_emails v JOIN identities i ON i.uid=v.uid AND i.email=v.email WHERE v.uid=?',(user,)).fetchone():
            abort(403)
    def eligible(db,user):
        return not db.execute('SELECT 1 FROM account_suspensions WHERE uid=?',(user,)).fetchone() and bool(db.execute('SELECT 1 FROM identities i JOIN accounts a ON a.id=i.uid LEFT JOIN verified_emails v ON v.uid=i.uid AND v.email=i.email WHERE i.uid=? AND (a.admin=1 OR v.uid IS NOT NULL)',(user,)).fetchone())
    visible="l.status='approved' AND l.expires>? AND NOT EXISTS(SELECT 1 FROM account_suspensions x WHERE x.uid=l.uid) AND EXISTS(SELECT 1 FROM identities i JOIN accounts a ON a.id=i.uid LEFT JOIN verified_emails v ON v.uid=i.uid AND v.email=i.email WHERE i.uid=l.uid AND (a.admin=1 OR v.uid IS NOT NULL))"
    def enrich(db,rows,private=False):
        result=[]
        for row in rows:
            r=dict(row);lid=r['id']
            r['photos']=[x['id'] for x in db.execute('SELECT id FROM market_photos WHERE listing_id=? ORDER BY created,id',(lid,))]
            profile=db.execute('SELECT p.public_id,p.name FROM market_profiles p JOIN market_listings l ON l.uid=p.uid WHERE l.id=?',(lid,)).fetchone()
            r['seller']=dict(profile) if profile else None
            if private:
                review=db.execute('SELECT reason,at FROM market_review WHERE listing_id=?',(lid,)).fetchone()
                r['review']=dict(review) if review else None
            result.append(r)
        return result
    def listing_data(d):
        title=d.get('title');description=d.get('description');category=d.get('category');condition=d.get('condition')
        if not isinstance(title,str) or not 3<=len(title.strip())<=100 or not isinstance(description,str) or not 10<=len(description.strip())<=1200 or category not in CATEGORIES or condition not in CONDITIONS or d.get('confirmed') is not True:raise ValueError('Complete the listing and confirm the beta rules.')
        price=money(d.get('price'))
        if not 1<=price<=1000000:raise ValueError('Enter a price from £0.01 to £10,000.')
        return title.strip(),description.strip(),category,condition,price
    @app.get('/api/marketplace')
    @require_user
    def market_feed():
        user=uid();q=request.args.get('q','').strip().lower();cat=request.args.get('category','all');sort=request.args.get('sort','recent')
        condition=request.args.get('condition','all');seller=request.args.get('seller','');favourites=request.args.get('favourites','0')
        try:
            minimum=money(request.args.get('min','0') or '0');maximum=money(request.args.get('max','10000') or '10000')
        except ValueError:abort(400)
        if minimum>maximum or (condition!='all' and condition not in CONDITIONS) or (seller and not re.fullmatch(r'[a-f0-9]{32}',seller)) or favourites not in ('0','1'):abort(400)
        if len(q)>100 or (cat!='all' and cat not in CATEGORIES) or sort not in ('recent','price','price_desc'):abort(400)
        try:offset=int(request.args.get('offset','0'))
        except ValueError:abort(400)
        if not 0<=offset<=100000:abort(400)
        with service.tx() as db:
            enabled=bool(db.execute('SELECT enabled FROM marketplace_config WHERE id=1').fetchone()[0])
            if not enabled:return jsonify(enabled=False,eligible=False,items=[],more=False)
            gate(db,user)
            where=visible+' AND l.price BETWEEN ? AND ?';params=[int(time.time()),minimum,maximum]
            if condition!='all':where+=' AND l.condition=?';params.append(condition)
            if seller:where+=' AND EXISTS(SELECT 1 FROM market_profiles p WHERE p.uid=l.uid AND p.public_id=?)';params.append(seller)
            if favourites=='1':where+=' AND EXISTS(SELECT 1 FROM market_favourites f WHERE f.uid=? AND f.listing_id=l.id)';params.append(user)
            if q:where+=" AND instr(lower(l.title||' '||l.description),?)>0";params.append(q)
            if cat!='all':where+=' AND l.category=?';params.append(cat)
            order={'recent':'l.created DESC,l.id','price':'l.price,l.id','price_desc':'l.price DESC,l.id'}[sort]
            rows=db.execute('SELECT l.id,l.title,l.description,l.category,l.condition,l.price,l.created,l.expires,(l.uid=?) AS mine,EXISTS(SELECT 1 FROM market_interest t WHERE t.listing_id=l.id AND t.uid=?) AS interested,EXISTS(SELECT 1 FROM market_favourites f WHERE f.listing_id=l.id AND f.uid=?) AS favourite FROM market_listings l WHERE '+where+' ORDER BY '+order+' LIMIT 31 OFFSET ?',(user,user,user,*params,offset)).fetchall()
            return jsonify(enabled=True,eligible=eligible(db,user),items=enrich(db,rows[:30]),more=len(rows)>30)
    @app.route('/api/marketplace/mine',methods=['GET','POST'])
    @require_user
    def market_mine():
        user=uid()
        if request.method=='GET':
            with service.tx() as db:
                rows=db.execute('SELECT l.id,l.title,l.description,l.category,l.condition,l.price,l.status,l.created,l.expires,(SELECT COUNT(*) FROM market_interest t WHERE t.listing_id=l.id AND NOT EXISTS(SELECT 1 FROM account_suspensions x WHERE x.uid=t.uid)) AS interest_count FROM market_listings l WHERE l.uid=? ORDER BY l.created DESC',(user,)).fetchall()
                return jsonify(enrich(db,rows,private=True))
        try:values=listing_data(body())
        except ValueError as e:return jsonify(error=str(e)),400
        with service.tx() as db:gate(db,user,verified=True)
        if not throttle('market_listing:'+user,10,3600):return jsonify(error='Too many submissions. Try later.'),429
        lid=uuid.uuid4().hex;now=int(time.time())
        with service.tx() as db:
            gate(db,user,verified=True)
            if db.execute('SELECT COUNT(*) FROM market_listings WHERE uid=?',(user,)).fetchone()[0]>=50:return jsonify(error='50 listings maximum. Delete an older listing first.'),409
            db.execute("INSERT INTO market_listings VALUES(?,?,?,?,?,?,?,'pending',?,?)",(lid,user,*values,now,now+30*86400))
        return jsonify(id=lid,status='pending'),201
    @app.route('/api/marketplace/profile',methods=['GET','PUT'])
    @require_user
    def market_profile():
        user=uid()
        with service.tx() as db:
            if request.method=='PUT':
                gate(db,user,verified=True)
                name=body().get('name')
                if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _-]{2,39}',name.strip()):abort(400)
                old=db.execute('SELECT name FROM market_profiles WHERE uid=?',(user,)).fetchone()
                if not old or old['name']!=name.strip():
                    db.execute('INSERT INTO market_profiles VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET name=excluded.name',(user,uuid.uuid4().hex,name.strip()))
                    db.execute("UPDATE market_listings SET status='pending' WHERE uid=? AND status='approved'",(user,))
            row=db.execute('SELECT public_id,name FROM market_profiles WHERE uid=?',(user,)).fetchone()
            return jsonify(dict(row) if row else None)
    @app.put('/api/marketplace/mine/<lid>')
    @require_user
    def market_edit(lid):
        user=uid()
        try:values=listing_data(body())
        except ValueError as exc:return jsonify(error=str(exc)),400
        if not throttle('market_edit:'+user,20,3600):return jsonify(error='Too many edits. Try later.'),429
        with service.tx() as db:
            gate(db,user,verified=True)
            if not db.execute("UPDATE market_listings SET title=?,description=?,category=?,condition=?,price=?,status='pending' WHERE uid=? AND id=?",(*values,user,lid)).rowcount:abort(404)
            db.execute('DELETE FROM market_interest WHERE listing_id=?',(lid,))
        return jsonify(ok=True)
    @app.post('/api/marketplace/mine/<lid>/state')
    @require_user
    def market_state(lid):
        user=uid();action=body().get('action')
        if action not in ('pause','renew'):abort(400)
        if not throttle('market_state:'+user,20,3600):return jsonify(error='Too many changes. Try later.'),429
        with service.tx() as db:
            if action=='renew':gate(db,user,verified=True)
            row=db.execute('SELECT status FROM market_listings WHERE uid=? AND id=?',(user,lid)).fetchone()
            if not row:abort(404)
            if action=='pause':db.execute("UPDATE market_listings SET status='paused' WHERE id=?",(lid,))
            else:db.execute("UPDATE market_listings SET status='pending',expires=? WHERE id=?",(int(time.time())+30*86400,lid))
            db.execute('DELETE FROM market_interest WHERE listing_id=?',(lid,))
        return jsonify(ok=True)
    @app.post('/api/marketplace/mine/<lid>/photos')
    @require_user
    def market_photo_upload(lid):
        user=uid()
        with service.tx() as db:
            gate(db,user,verified=True)
            if not db.execute('SELECT 1 FROM market_listings WHERE uid=? AND id=?',(user,lid)).fetchone():abort(404)
        if not throttle('market_photo:'+user,12,3600):return jsonify(error='Too many photo uploads. Try later.'),429
        f=request.files.get('photo')
        if not f:abort(400)
        try:data=clean_photo(f.stream.read(4*1024*1024+1))
        except ValueError as exc:return jsonify(error=str(exc)),400
        with service.tx() as db:
            gate(db,user,verified=True)
            if not db.execute('SELECT 1 FROM market_listings WHERE uid=? AND id=?',(user,lid)).fetchone():abort(404)
            if db.execute('SELECT COUNT(*) FROM market_photos WHERE listing_id=?',(lid,)).fetchone()[0]>=3:return jsonify(error='Three photos maximum per listing.'),409
            total=db.execute('SELECT COALESCE(SUM(length(data)),0) FROM market_photos').fetchone()[0]
            account=db.execute('SELECT COALESCE(SUM(length(p.data)),0) FROM market_photos p JOIN market_listings l ON l.id=p.listing_id WHERE l.uid=?',(user,)).fetchone()[0]
            if total+len(data)>MAX_STORE or account+len(data)>MAX_ACCOUNT:return jsonify(error='Beta photo storage limit reached.'),409
            pid=uuid.uuid4().hex
            db.execute('INSERT INTO market_photos VALUES(?,?,?,?)',(pid,lid,data,int(time.time())))
            db.execute("UPDATE market_listings SET status='pending' WHERE id=?",(lid,))
        return jsonify(id=pid),201
    @app.get('/api/marketplace/photos/<pid>')
    @require_user
    def market_photo(pid):
        user=uid()
        with service.tx() as db:
            row=db.execute('SELECT p.data,l.uid FROM market_photos p JOIN market_listings l ON l.id=p.listing_id WHERE p.id=?',(pid,)).fetchone()
            if not row:abort(404)
            if row['uid']!=user and not service.account(db,user)['admin']:
                gate(db,user)
                if not db.execute('SELECT 1 FROM market_listings l JOIN market_photos p ON p.listing_id=l.id WHERE p.id=? AND '+visible,(pid,int(time.time()))).fetchone():abort(404)
            return send_file(io.BytesIO(row['data']),mimetype='image/jpeg',download_name='product.jpg')
    @app.delete('/api/marketplace/mine/<lid>/photos/<pid>')
    @require_user
    def market_photo_delete(lid,pid):
        with service.tx() as db:
            if not db.execute('SELECT 1 FROM market_listings WHERE uid=? AND id=?',(uid(),lid)).fetchone():abort(404)
            if db.execute('DELETE FROM market_photos WHERE listing_id=? AND id=?',(lid,pid)).rowcount:db.execute("UPDATE market_listings SET status='pending' WHERE id=?",(lid,))
        return jsonify(ok=True)
    @app.route('/api/marketplace/favourites/<lid>',methods=['POST','DELETE'])
    @require_user
    def market_favourite(lid):
        user=uid()
        with service.tx() as db:
            if request.method=='DELETE':db.execute('DELETE FROM market_favourites WHERE uid=? AND listing_id=?',(user,lid))
            else:
                gate(db,user)
                if not db.execute('SELECT 1 FROM market_listings l WHERE l.id=? AND '+visible,(lid,int(time.time()))).fetchone():abort(404)
                if db.execute('SELECT COUNT(*) FROM market_favourites WHERE uid=?',(user,)).fetchone()[0]>=200:return jsonify(error='Favourite limit reached.'),409
                db.execute('INSERT OR IGNORE INTO market_favourites VALUES(?,?,?)',(user,lid,int(time.time())))
        return jsonify(ok=True)
    @app.get('/api/marketplace/favourites')
    @require_user
    def market_favourites():
        with service.tx() as db:
            # No rejected/hidden text is revealed; allow removing unavailable records.
            rows=db.execute('SELECT listing_id,created FROM market_favourites WHERE uid=? ORDER BY created DESC',(uid(),)).fetchall()
            return jsonify([dict(r) for r in rows])
    @app.delete('/api/marketplace/mine/<lid>')
    @require_user
    def market_remove(lid):
        with service.tx() as db:
            if db.execute('DELETE FROM market_listings WHERE id=? AND uid=?',(lid,uid())).rowcount:
                for table in ('market_interest','market_reports','market_photos','market_favourites','market_review'):db.execute('DELETE FROM '+table+' WHERE listing_id=?',(lid,))
        return jsonify(ok=True)
    @app.route('/api/marketplace/interest/<lid>',methods=['POST','DELETE'])
    @require_user
    def market_interest(lid):
        user=uid()
        if request.method=='DELETE':
            with service.tx() as db:db.execute('DELETE FROM market_interest WHERE uid=? AND listing_id=?',(user,lid))
            return jsonify(ok=True)
        if not throttle('market_interest:'+user,30,3600):return jsonify(error='Too many requests. Try later.'),429
        with service.tx() as db:
            gate(db,user,verified=True)
            listing=db.execute('SELECT l.uid FROM market_listings l WHERE l.id=? AND '+visible,(lid,int(time.time()))).fetchone()
            if not listing:abort(404)
            if listing['uid']==user:abort(400)
            if db.execute('SELECT COUNT(*) FROM market_interest WHERE uid=?',(user,)).fetchone()[0]>=100:return jsonify(error='Interest limit reached. Withdraw an earlier request.'),409
            db.execute('INSERT OR IGNORE INTO market_interest VALUES(?,?,?)',(user,lid,int(time.time())))
        return jsonify(ok=True)
    @app.get('/api/marketplace/interests')
    @require_user
    def market_interests():
        with service.tx() as db:
            rows=db.execute("SELECT l.id,l.title,l.price,l.status,l.expires,t.created FROM market_interest t JOIN market_listings l ON l.id=t.listing_id WHERE t.uid=? ORDER BY t.created DESC",(uid(),)).fetchall()
        return jsonify([dict(r) for r in rows])
    @app.post('/api/marketplace/report/<lid>')
    @require_user
    def market_report(lid):
        reason=body().get('reason');user=uid()
        if reason not in REASONS:abort(400)
        if not throttle('market_report:'+user,10,3600):return jsonify(error='Too many reports. Try later.'),429
        with service.tx() as db:
            gate(db,user,verified=True)
            if not db.execute('SELECT 1 FROM market_listings l WHERE l.id=? AND l.uid!=? AND '+visible,(lid,user,int(time.time()))).fetchone():abort(404)
            db.execute('INSERT OR IGNORE INTO market_reports VALUES(?,?,?,?)',(user,lid,reason,int(time.time())))
        return jsonify(ok=True)
    @app.route('/api/admin/marketplace',methods=['GET','PUT'])
    @require_user
    def admin_marketplace():
        with service.tx() as db:
            gate(db,uid(),admin=True)
            if request.method=='PUT':
                enabled=body().get('enabled')
                if type(enabled) is not bool:abort(400)
                db.execute('UPDATE marketplace_config SET enabled=? WHERE id=1',(int(enabled),))
            enabled=bool(db.execute('SELECT enabled FROM marketplace_config WHERE id=1').fetchone()[0])
            counts={r['status']:r['n'] for r in db.execute('SELECT status,COUNT(*) n FROM market_listings GROUP BY status')}
            photo_bytes=db.execute('SELECT COALESCE(SUM(length(data)),0) FROM market_photos').fetchone()[0]
            active=db.execute('SELECT COUNT(*) FROM market_listings l WHERE '+visible,(int(time.time()),)).fetchone()[0]
            interests=db.execute('SELECT COUNT(*) FROM market_interest').fetchone()[0]
        return jsonify(enabled=enabled,counts=counts,active=active,photo_bytes=photo_bytes,interests=interests)
    @app.get('/api/admin/marketplace/listings')
    @require_user
    def admin_market_listings():
        state=request.args.get('state','pending')
        if state not in ('pending','approved','rejected','reported','paused'):abort(400)
        try:offset=int(request.args.get('offset','0'))
        except ValueError:abort(400)
        if not 0<=offset<=100000:abort(400)
        with service.tx() as db:
            gate(db,uid(),admin=True)
            where='EXISTS(SELECT 1 FROM market_reports r WHERE r.listing_id=l.id)' if state=='reported' else 'l.status=?'
            args=() if state=='reported' else (state,)
            rows=db.execute('SELECT l.id,l.title,l.description,l.category,l.condition,l.price,l.status,l.expires,(SELECT COUNT(*) FROM market_reports r WHERE r.listing_id=l.id) AS reports FROM market_listings l WHERE '+where+' ORDER BY l.created DESC,l.id LIMIT 31 OFFSET ?',(*args,offset)).fetchall()
            items=[]
            for item in enrich(db,rows[:30],private=True):
                item['reasons']=[dict(r) for r in db.execute('SELECT reason,COUNT(*) count FROM market_reports WHERE listing_id=? GROUP BY reason',(item['id'],))];items.append(item)
        return jsonify(items=items,more=len(rows)>30)
    @app.put('/api/admin/marketplace/listings/<lid>')
    @require_user
    def admin_market_moderate(lid):
        d=body();action=d.get('action');reason=d.get('reason','')
        if action not in ('approved','rejected') or not isinstance(reason,str) or len(reason)>300:abort(400)
        with service.tx() as db:
            gate(db,uid(),admin=True)
            row=db.execute('SELECT uid,expires FROM market_listings WHERE id=?',(lid,)).fetchone()
            if not row:abort(404)
            if action=='approved' and (row['expires']<=int(time.time()) or not eligible(db,row['uid'])):return jsonify(error='Expired listing or seller access not eligible.'),409
            db.execute('UPDATE market_listings SET status=? WHERE id=?',(action,lid))
            db.execute('INSERT INTO market_review VALUES(?,?,?) ON CONFLICT(listing_id) DO UPDATE SET reason=excluded.reason,at=excluded.at',(lid,reason.strip(),int(time.time())))
            if action=='rejected':db.execute('DELETE FROM market_interest WHERE listing_id=?',(lid,))
        return jsonify(ok=True)
    @app.delete('/api/admin/marketplace/reports/<lid>')
    @require_user
    def clear_market_reports(lid):
        with service.tx() as db:
            gate(db,uid(),admin=True)
            db.execute('DELETE FROM market_reports WHERE listing_id=?',(lid,))
        return jsonify(ok=True)

    from market_enquiries import register_enquiries
    register_enquiries(app,service,uid,require_user,body,throttle,gate,visible,eligible)

    from market_basket import register_basket
    register_basket(app,service,uid,require_user,body,throttle,gate,visible)
