const el=(p,tag,text='')=>{const n=document.createElement(tag);n.textContent=text;p.append(n);return n;};
function btn(p,label,fn,notice){const b=el(p,'button',label);b.type='button';b.className='secondary';b.onclick=async()=>{b.disabled=true;try{await fn();}catch(e){notice(e.message);}finally{b.disabled=false;}};return b;}
export function mountBasket(root,api,money,notice,countChanged){
 el(root,'h2','Shopping basket');el(root,'p','Plan purchases from approved listings. Nothing is reserved. No orders, checkout or payments are available yet. Delivery and fees are not included.').className='muted';
 const status=el(root,'p');status.setAttribute('role','status');const list=el(root,'div');let seq=0;
 async function refresh(){const s=++seq;try{const d=await api('marketplace/basket');if(s!==seq)return;countChanged(d.count);list.replaceChildren();status.textContent=d.count+' item(s) · '+d.price_changed+' price change(s) · '+d.unavailable+' unavailable · Current available item subtotal '+money(d.subtotal);
 if(!d.items.length)el(list,'p','Your basket is empty.');
 for(const r of d.items){const a=el(list,'article');a.className='panel';el(a,'h3',r.available?r.title:'Unavailable listing');
 if(r.available){el(a,'p',money(r.price)+' · '+r.condition);if(r.price_changed){el(a,'p','Price when added '+money(r.added_price)+' · current '+money(r.price));btn(a,'Acknowledge new price',async()=>{await api('marketplace/basket/'+r.listing_id,'PUT',{price:r.price});await refresh();},notice);}}
 else el(a,'p','This listing is not available now. Remove it or check again later.');
 btn(a,'Remove item',async()=>{await api('marketplace/basket/'+r.listing_id,'DELETE');await refresh();},notice);
 }
 }catch(e){status.textContent=e.message;}}
 btn(root,'Refresh availability and prices',refresh,notice);btn(root,'Clear basket',async()=>{if(window.confirm('Remove all basket items?')){await api('marketplace/basket','DELETE');await refresh();}},notice);
 const checkout=el(root,'button','Checkout not available yet');checkout.disabled=true;checkout.type='button';
 return refresh;
}
