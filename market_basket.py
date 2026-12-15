"""Private shopping shortlist. No reservation, checkout or payment."""
import time
from flask import abort,jsonify,request

def register_basket(app,service,uid,require_user,body,throttle,gate,visible):
    def available(db,user,lid):
        return db.execute("SELECT l.id,l.title,l.price,l.condition,l.category FROM market_listings l WHERE l.id=? AND l.uid!=? AND "+visible+" AND NOT EXISTS(SELECT 1 FROM market_blocks b WHERE (b.uid=? AND b.peer=l.uid) OR (b.uid=l.uid AND b.peer=?))",(lid,user,int(time.time()),user,user)).fetchone()

    @app.get('/api/marketplace/basket')
    @require_user
    def basket():
        user=uid()
        with service.tx() as db:
            enabled=bool(db.execute('SELECT enabled FROM marketplace_config WHERE id=1').fetchone()[0])
            items=[];subtotal=0;changed=0;unavailable=0
            for row in db.execute('SELECT listing_id,added_price,created FROM market_basket WHERE uid=? ORDER BY created DESC,listing_id',(user,)).fetchall():
                listing=available(db,user,row['listing_id']) if enabled else None
                item=dict(listing_id=row['listing_id'],added_price=row['added_price'],created=row['created'],available=bool(listing))
                if listing:
                    item.update(dict(listing));item['price_changed']=listing['price']!=row['added_price']
                    changed+=int(item['price_changed']);subtotal+=listing['price']
                else:unavailable+=1
                items.append(item)
        return jsonify(items=items,enabled=enabled,subtotal=subtotal,price_changed=changed,unavailable=unavailable,count=len(items),checkout_enabled=False)

    @app.route('/api/marketplace/basket/<lid>',methods=['POST','PUT','DELETE'])
    @require_user
    def change_basket(lid):
        user=uid()
        if request.method=='DELETE':
            with service.tx() as db:db.execute('DELETE FROM market_basket WHERE uid=? AND listing_id=?',(user,lid))
            return jsonify(ok=True)
        if not throttle('market_basket:'+user,60,3600):return jsonify(error='Too many basket changes. Try later.'),429
        with service.tx() as db:
            gate(db,user,verified=True)
            listing=available(db,user,lid)
            if not listing:abort(404)
            if request.method=='PUT':
                # Acknowledge exactly the current price shown to the buyer.
                expected=body().get('price')
                if type(expected) is not int or expected!=listing['price']:return jsonify(error='Price changed again. Refresh your basket.'),409
                if not db.execute('UPDATE market_basket SET added_price=? WHERE uid=? AND listing_id=?',(expected,user,lid)).rowcount:abort(404)
            else:
                if not db.execute('SELECT 1 FROM market_basket WHERE uid=? AND listing_id=?',(user,lid)).fetchone():
                    if db.execute('SELECT COUNT(*) FROM market_basket WHERE uid=?',(user,)).fetchone()[0]>=30:return jsonify(error='Basket limit is 30 listings.'),409
                    db.execute('INSERT INTO market_basket VALUES(?,?,?,?)',(user,lid,listing['price'],int(time.time())))
        return jsonify(ok=True)

    @app.delete('/api/marketplace/basket')
    @require_user
    def clear_basket():
        with service.tx() as db:db.execute('DELETE FROM market_basket WHERE uid=?',(uid(),))
        return jsonify(ok=True)
