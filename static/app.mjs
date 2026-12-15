import {mountAdmin} from './admin.mjs';
let csrf=document.querySelector('meta[name=csrf]').content, me=null, registering=false;
const $=id=>document.getElementById(id);
const notice=t=>$('notice').textContent=t||'';
const money=p=>new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP'}).format(p/100);
async function api(path,method='GET',data){
  const headers={'X-CSRF-Token':csrf};let body;
  if(data instanceof FormData)body=data;else if(data!==undefined){headers['Content-Type']='application/json';body=JSON.stringify(data);}
  const r=await fetch('/api/'+path,{method,headers,body,cache:'no-store'});let out;
  try{out=await r.json();}catch{throw new Error('Request failed. Try again.');}
  if(!r.ok)throw new Error(out.error||'Request failed');if(out.csrf)csrf=out.csrf;return out;
}
async function status(){
  me=await api('me');$('account').textContent=me.email+' · '+(me.pro?'Pro':'Free');$('quota').textContent=me.pro?'Pro':me.remaining+' / 3'+(me.earned?' + '+me.earned:'');$('admin-nav').hidden=!me.admin;
  $('scan-status').textContent=!me.scanner_ready?'AI scanning is not available for this account. Manual research is available without using scans.':me.pro?'AI scanning enabled.':me.remaining+' scans left today.'; $('scan-submit').disabled=!me.scanner_ready||(!me.pro&&me.remaining===0);
  $('privacy-form').elements.choice.value=me.consent;
}
async function refreshItems(){
  const rows=await api('items');$('saved-count').textContent=rows.length;$('profit-total').textContent=money(rows.reduce((s,r)=>s+r.profit,0));const root=$('items');root.replaceChildren();
  if(!rows.length){const p=document.createElement('p');p.textContent='No saved opportunities yet. Use the calculator to save your first item.';root.append(p);}
  for(const row of rows){const a=document.createElement('article');a.className='panel';const h=document.createElement('h2');h.className='item-title';h.textContent=row.title;const p=document.createElement('p');p.textContent='Estimated profit '+money(row.profit)+' · Buy '+money(row.cost)+' · Sell '+money(row.resale);const note=document.createElement('p');note.className='muted';note.textContent=row.source;const del=document.createElement('button');del.className='secondary';del.textContent='Remove';del.onclick=async()=>{try{await api('items/'+row.id,'DELETE');await refreshItems();}catch(e){notice(e.message);}};a.append(h,p,note,del);root.append(a);}
}
async function page(id){
 if(id==='admin'&&!me?.admin)return;
 document.querySelectorAll('.page').forEach(e=>e.hidden=e.id!==id);document.querySelectorAll('nav button').forEach(e=>e.classList.toggle('active',e.dataset.page===id));notice('');
 try{await status();if(['home','saved'].includes(id))await refreshItems();if(id==='admin')await mountAdmin($('admin-root'),{adminDashboard:()=>api('admin'),adminUpdate:c=>api('admin','PUT',c)},'Last 30 days','Today');}catch(e){notice(e.message);}
}
async function enter(){await status();$('auth').hidden=true;$('workspace').hidden=false;await page('home');}
function showAuth(){$('auth').hidden=false;$('workspace').hidden=true;}
$('auth-switch').onclick=()=>{registering=!registering;$('auth-title').textContent=registering?'Create your free account':'Sign in';$('auth-submit').textContent=registering?'Create account':'Sign in';$('auth-switch').textContent=registering?'Already registered? Sign in':'Create a free account';$('auth-form').elements.password.autocomplete=registering?'new-password':'current-password';};
$('auth-form').onsubmit=async e=>{e.preventDefault();$('auth-submit').disabled=true;try{await api(registering?'register':'login','POST',Object.fromEntries(new FormData(e.target)));e.target.reset();await enter();}catch(err){notice(err.message);}finally{$('auth-submit').disabled=false;}};
document.querySelectorAll('[data-page]').forEach(e=>e.onclick=()=>page(e.dataset.page));
$('logout').onclick=async()=>{try{await api('logout','POST');location.reload();}catch(e){notice(e.message);}};
$('market-form').onsubmit=e=>{e.preventDefault();const q=encodeURIComponent(new FormData(e.target).get('query'));const root=$('market-links');root.replaceChildren();for(const [label,url] of [['Search active eBay UK listings','https://www.ebay.co.uk/sch/i.html?_nkw='+q],['Research completed and sold eBay listings','https://www.ebay.co.uk/sch/i.html?_nkw='+q+'&LH_Sold=1&LH_Complete=1']]){const a=document.createElement('a');a.textContent=label+' ↗';a.href=url;a.target='_blank';a.rel='noopener noreferrer';root.append(a);}};
function calc(){const f=$('calc-form').elements;const cents=k=>Math.round(Number(f[k].value||0)*100);const c=cents('cost')+cents('fees')+cents('shipping');const p=cents('resale')-c;$('calc-profit').textContent=money(p);$('calc-roi').textContent=c>0?(p/c*100).toFixed(1)+'%':'—';}
$('calc-form').oninput=calc;$('calc-form').onsubmit=async e=>{e.preventDefault();try{await api('items','POST',Object.fromEntries(new FormData(e.target)));await refreshItems();notice('Opportunity saved.');}catch(err){notice(err.message);}};
$('privacy-form').onsubmit=async e=>{e.preventDefault();try{await api('privacy','POST',Object.fromEntries(new FormData(e.target)));notice('Preference saved. No ads are served in this development build.');}catch(err){notice(err.message);}};
$('scan-form').onsubmit=async e=>{e.preventDefault();$('scan-submit').disabled=true;$('scan-result').textContent='Identifying product…';const data=new FormData(e.target);data.append('request_id',crypto.randomUUID());try{const r=await api('scan','POST',data);$('scan-result').textContent=r.analysis+'\n\n'+r.notice;}catch(err){$('scan-result').textContent=err.message;}finally{try{await status();}catch(err){notice(err.message);}}};
if(document.body.dataset.signedIn==='yes'){enter().catch(e=>{showAuth();notice(e.message);});}else showAuth();
