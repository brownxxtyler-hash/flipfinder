const categories=['Electronics','Gaming','Phones & tablets','Computers','Clothing & shoes','Collectibles','Home & garden','Tools','Sports & outdoors','Books & media','Other'];
const conditions=['New','Like new','Good','Fair','For parts'];
const reasons=['Prohibited item','Misleading listing','Personal information','Other concern'];
const add=(p,tag,text='')=>{const n=document.createElement(tag);n.textContent=text;p.append(n);return n;};
const button=(p,text,fn)=>{const b=add(p,'button',text);b.type='button';b.className='secondary';b.onclick=async()=>{b.disabled=true;try{await fn();}finally{b.disabled=false;}};return b;};
function select(p,label,values){const n=add(add(p,'label',label),'select');for(const v of values){const o=add(n,'option',v);o.value=v;}return n;}
function field(p,label,type,max){const n=add(add(p,'label',label),type==='textarea'?'textarea':'input');if(type!=='textarea')n.type=type;if(max)n.maxLength=max;return n;}
function card(p,r,money){const a=add(p,'article');a.className='panel';add(a,'h3',r.title);add(a,'strong',money(r.price));add(a,'p',r.category+' · '+r.condition).className='muted';add(a,'p',r.description);if(r.seller)add(a,'p','Seller: '+r.seller.name).className='muted';if(r.photos?.length){const gallery=add(a,'div');gallery.className='market-gallery';for(const id of r.photos){const img=add(gallery,'img');img.src='/api/marketplace/photos/'+id;img.alt='Product photo for '+r.title;img.loading='lazy';}}return a;}
export async function mountMarketplace(root,api,money,notice){
 root.replaceChildren();add(root,'p','Moderated classifieds beta. Expressing interest is not an order. No checkout, payment, delivery, contact exchange or buyer protection is available. Do not send money or arrange purchases through this beta.').className='muted';
 const status=add(root,'p');status.setAttribute('role','status');
 const shop=add(root,'section'),seller=add(root,'section');seller.className='panel';
 const search=add(shop,'form'),q=field(search,'Search listings','search',100),cat=select(search,'Category',['all',...categories]),sort=select(search,'Sort',['recent','price','price_desc']);
 const cond=select(search,'Condition',['all',...conditions]),min=field(search,'Minimum price (£)','number'),max=field(search,'Maximum price (£)','number');for(const n of [min,max]){n.min=0;n.max=10000;n.step=.01;}
 const fav=add(add(search,'label','Favourites only '),'input');fav.type='checkbox';let sellerFilter='';
 const find=add(search,'button','Search');find.type='submit';
 const list=add(shop,'div'),paging=add(shop,'div');let offset=0,sequence=0,filters={q:'',category:'all',sort:'recent'};
 const prev=button(paging,'Previous',async()=>{offset=Math.max(0,offset-30);await feed();}),next=button(paging,'Next',async()=>{offset+=30;await feed();});
 const fail=e=>notice(e.message);
 const form=add(seller,'form');add(seller,'h2','Your listings and interests');seller.insertBefore(seller.lastChild,form);
 const title=field(form,'Listing title','text',100),description=field(form,'Description (no personal or payment details)','textarea',1200),category=select(form,'Category',categories),condition=select(form,'Condition',conditions),price=field(form,'Asking price (£)','number');
 title.required=description.required=price.required=true;title.minLength=3;description.minLength=10;price.min=.01;price.max=10000;price.step=.01;
 const terms=add(form,'label','Only lawful, genuine items you own. No weapons, drugs, alcohol, counterfeit goods, recalled or unsafe products, personal details or external payment links. Listings require moderation. ');const confirm=add(terms,'input');confirm.type='checkbox';confirm.required=true;
 const submit=add(form,'button','Submit for review');submit.type='submit';submit.className='primary';
 const profile=add(seller,'form');add(profile,'h3','Seller display name');const alias=field(profile,'Shop name (no contact details)','text',40);alias.required=true;alias.minLength=3;const ps=add(profile,'button','Save seller name');ps.type='submit';profile.onsubmit=async e=>{e.preventDefault();ps.disabled=true;try{await api('marketplace/profile','PUT',{name:alias.value});notice('Seller name saved. Approved listings return to moderation.');await own();await feed();}catch(e){fail(e);}finally{ps.disabled=false;}};
 const mine=add(seller,'div'),interests=add(seller,'div');
 async function own(){
  const [rows,requests,p,favourites]=await Promise.all([api('marketplace/mine'),api('marketplace/interests'),api('marketplace/profile'),api('marketplace/favourites')]);alias.value=p?.name||'';mine.replaceChildren();interests.replaceChildren();add(mine,'h3','My listings');
  if(!rows.length)add(mine,'p','No listings yet.');
  for(const r of rows){const a=card(mine,r,money);add(a,'p',r.expires<=Date.now()/1000?'Expired':r.status+' · '+r.interest_count+' interested account(s)');if(r.review?.reason)add(a,'p','Moderation note: '+r.review.reason);const edit=add(a,'details');add(edit,'summary','Edit listing');const ef=add(edit,'form'),et=field(ef,'Title','text',100),ed=field(ef,'Description','textarea',1200),ec=select(ef,'Category',categories),en=select(ef,'Condition',conditions),ep=field(ef,'Price (£)','number');et.value=r.title;ed.value=r.description;ec.value=r.category;en.value=r.condition;ep.value=(r.price/100).toFixed(2);ep.min=.01;ep.max=10000;ep.step=.01;et.required=ed.required=ep.required=true;const ok=add(add(ef,'label','Confirm beta listing rules again '),'input');ok.type='checkbox';ok.required=true;const es=add(ef,'button','Save and resubmit');es.type='submit';ef.onsubmit=async e=>{e.preventDefault();es.disabled=true;try{await api('marketplace/mine/'+r.id,'PUT',{title:et.value,description:ed.value,category:ec.value,condition:en.value,price:ep.value,confirmed:ok.checked});await own();await feed();}catch(e){fail(e);}finally{es.disabled=false;}};
 const photo=add(a,'form');const file=field(photo,'Add photo (JPEG, PNG or WebP, max 4 MiB)','file');file.accept='image/jpeg,image/png,image/webp';file.required=true;const upload=add(photo,'button','Upload photo for review');upload.type='submit';photo.onsubmit=async e=>{e.preventDefault();upload.disabled=true;try{const f=new FormData();f.append('photo',file.files[0]);await api('marketplace/mine/'+r.id+'/photos','POST',f);await own();await feed();}catch(e){fail(e);}finally{upload.disabled=false;}};for(const [i,id] of (r.photos||[]).entries())button(a,'Remove photo '+(i+1),async()=>{try{await api('marketplace/mine/'+r.id+'/photos/'+id,'DELETE');await own();await feed();}catch(e){fail(e);}});
 for(const action of ['pause','renew'])button(a,action==='pause'?'Pause listing':'Renew for 30 days / resubmit',async()=>{if(!window.confirm('Change listing availability? Existing expressions of interest will be cleared.'))return;try{await api('marketplace/mine/'+r.id+'/state','POST',{action});await own();await feed();}catch(e){fail(e);}});
 button(a,'Withdraw and delete listing',async()=>{if(!window.confirm('Remove this listing and its interest records?'))return;try{await api('marketplace/mine/'+r.id,'DELETE');await own();await feed();}catch(e){fail(e);}});}
  add(interests,'h3','Saved favourites');add(interests,'p',favourites.length+' saved · use Favourites only to browse available listings.');if(favourites.length)button(interests,'Clear all saved favourites',async()=>{if(!window.confirm('Remove all saved favourites?'))return;try{for(const r of favourites)await api('marketplace/favourites/'+r.listing_id,'DELETE');await own();await feed();}catch(e){fail(e);}});
  add(interests,'h3','My expressions of interest');if(!requests.length)add(interests,'p','No interests yet.');
  for(const r of requests){const a=add(interests,'article');a.className='panel';add(a,'p',r.title+' · '+money(r.price)+' · non-binding interest');button(a,'Withdraw interest',async()=>{try{await api('marketplace/interest/'+r.id,'DELETE');await own();await feed();}catch(e){fail(e);}});}
 }
 async function feed(){
  const seq=++sequence;find.disabled=true;prev.disabled=next.disabled=true;
  try{const d=await api('marketplace?'+new URLSearchParams({...filters,offset}));if(seq!==sequence)return;list.replaceChildren();form.hidden=profile.hidden=!d.enabled||!d.eligible;search.hidden=paging.hidden=!d.enabled;status.textContent=!d.enabled?'Marketplace beta is currently closed. Existing listings and interests can still be removed.':d.eligible?'Marketplace beta is open.':'Verify your email in Settings to submit listings or express interest.';
   if(!d.enabled)return;
   if(!d.items.length)add(list,'p','No approved listings match this search.');
   for(const r of d.items){const a=card(list,r,money);if(r.seller)button(a,'View seller listings',async()=>{sellerFilter=r.seller.public_id;filters={q:'',category:'all',sort:'recent',seller:sellerFilter};offset=0;await feed();});button(a,r.favourite?'Remove favourite':'Save favourite',async()=>{try{await api('marketplace/favourites/'+r.id,r.favourite?'DELETE':'POST',r.favourite?undefined:{});await feed();await own();}catch(e){fail(e);}});if(r.mine){add(a,'p','Your listing');continue;}if(!d.eligible)continue;
    button(a,r.interested?'Withdraw interest':'Express interest',async()=>{try{await api('marketplace/interest/'+r.id,r.interested?'DELETE':'POST',r.interested?undefined:{});await feed();await own();}catch(e){fail(e);}});
    const report=add(a,'details');add(report,'summary','Report listing');const reason=select(report,'Reason',reasons);button(report,'Send report',async()=>{try{await api('marketplace/report/'+r.id,'POST',{reason:reason.value});notice('Report submitted for administrator review.');}catch(e){fail(e);}});
   }
   prev.disabled=offset===0;next.disabled=!d.more;
  }catch(e){status.textContent=e.message;}finally{if(seq===sequence)find.disabled=false;}
 }
 search.onsubmit=e=>{e.preventDefault();offset=0;sellerFilter='';filters={q:q.value,category:cat.value,sort:sort.value,condition:cond.value,min:min.value,max:max.value,favourites:fav.checked?'1':'0'};feed();};
 form.onsubmit=async e=>{e.preventDefault();submit.disabled=true;try{await api('marketplace/mine','POST',{title:title.value,description:description.value,category:category.value,condition:condition.value,price:price.value,confirmed:confirm.checked});form.reset();notice('Listing submitted for administrator review.');await own();}catch(e){fail(e);}finally{submit.disabled=false;}};
 await Promise.all([feed(),own()]);
}
export async function mountMarketplaceAdmin(root,api,money,notice){
 add(root,'h2','Marketplace beta management');add(root,'p','Enable only for trusted beta testers. No checkout or seller payouts. Review every listing before approval and remove prohibited, misleading or personal content.').className='muted';
 const toggle=add(add(root,'label','Enable marketplace beta '),'input');toggle.type='checkbox';toggle.disabled=true;
 const status=add(root,'p');status.setAttribute('role','status');
 const save=button(root,'Save marketplace access',async()=>{try{await api('admin/marketplace','PUT',{enabled:toggle.checked});await config();}catch(e){status.textContent=e.message;}});save.disabled=true;
 async function config(){const d=await api('admin/marketplace');toggle.checked=d.enabled;toggle.disabled=save.disabled=false;status.textContent=(d.enabled?'Open':'Closed')+' · '+(d.counts.pending||0)+' pending · '+(d.counts.approved||0)+' approved (may include expired) · '+d.active+' visible · '+d.interests+' recorded interests · '+(d.photo_bytes/1048576).toFixed(2)+' MiB photo storage';}
 const state=select(root,'Moderation queue',['pending','approved','reported','rejected','paused']),list=add(root,'div');let offset=0;
 const load=button(root,'Load listings',async()=>{offset=0;await refresh();});
 const prev=button(root,'Previous',async()=>{offset=Math.max(0,offset-30);await refresh();}),next=button(root,'Next',async()=>{offset+=30;await refresh();});prev.disabled=next.disabled=true;
 async function refresh(){list.replaceChildren();try{const d=await api('admin/marketplace/listings?'+new URLSearchParams({state:state.value,offset}));if(!d.items.length)add(list,'p','No listings in this view.');
 for(const r of d.items){const a=card(list,r,money);add(a,'p',r.status+' · '+r.reports+' report(s)');for(const reason of r.reasons)add(a,'p',reason.reason+': '+reason.count);
 const note=field(a,'Seller-facing moderation note (optional)','text',300);if(r.review?.reason)note.value=r.review.reason;if(r.reports)button(a,'Clear reviewed reports',async()=>{if(!window.confirm('Clear all reports on this listing after review?'))return;try{await api('admin/marketplace/reports/'+r.id,'DELETE');await refresh();}catch(e){notice(e.message);}});
 for(const action of ['approved','rejected']){if(action===r.status)continue;button(a,action==='approved'?'Approve listing':'Reject / hide listing',async()=>{if(!window.confirm(action==='approved'?'Approve this listing for beta users?':'Hide this listing?'))return;try{await api('admin/marketplace/listings/'+r.id,'PUT',{action,reason:note.value});await config();await refresh();}catch(e){notice(e.message);}});}
 }prev.disabled=offset===0;next.disabled=!d.more;}catch(e){status.textContent=e.message;}}
 state.onchange=()=>{offset=0;refresh();};try{await config();}catch(e){status.textContent=e.message;}
}
