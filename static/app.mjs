import {mountAdmin} from './admin.mjs';
import {mountMarketplace,mountMarketplaceAdmin} from './marketplace.mjs';
import {showEvidence,mountResearch,mountPlanner} from './research-tools.mjs';
import {categories,inventoryView} from './inventory.mjs';
import {mountItemDetails,renderBusinessTools,channels,conditions} from './business-tools.mjs';
import {holdingDays,renderStockInsights} from './stock-insights.mjs';
import {renderAnalytics} from './analytics.mjs';
import {inventoryReport,salesReport,monthlyReport} from './reports.mjs';
import {PreviewAds} from './ads.mjs';
const previewAds=new PreviewAds();let currentPage='home';
function renderAds(){previewAds.render(me,currentPage,testMember);}
let csrf=document.querySelector('meta[name=csrf]').content, me=null, registering=false, testMember=false;
const $=id=>document.getElementById(id);
const notice=t=>$('notice').textContent=t||'';
const money=p=>new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP'}).format(p/100);
async function api(path,method='GET',data){
  const headers={'X-CSRF-Token':csrf};let body;
  if(data instanceof FormData)body=data;else if(data!==undefined){headers['Content-Type']='application/json';body=JSON.stringify(data);}
  const r=await fetch('/api/'+path,{method,headers,body,cache:'no-store'});let out;
  try{out=await r.json();}catch{throw new Error('Request failed. Try again.');}
  if(r.status===401&&!['login','register'].includes(path)){location.reload();throw new Error('Session expired. Sign in again.');}
  if(!r.ok)throw new Error(out.error||'Request failed');if(out.csrf)csrf=out.csrf;return out;
}
async function status(){
  me=await api('me');testMember=false;$('account').textContent=me.email+' · '+(me.admin_pro?'Pro (Admin)':me.pro?'Pro':'Free');$('quota').textContent=me.admin_pro?'Pro (Admin)':me.pro?'Pro':me.remaining+' / 3'+(me.earned?' + '+me.earned:'');$('admin-nav').hidden=!me.admin;$('delete-account-panel').hidden=me.admin||me.paid_pro||me.mfa_enabled;$('mobile-admin-nav').hidden=!me.admin;$('billing-test-panel').hidden=!me.admin;$('live-deal-panel').hidden=!me.admin;
  $('scan-status').textContent=!me.scanner_ready?(me.scanner_beta&&!me.email_verified?'Verify your email in Settings to access the AI scanner beta.':'AI scanning is not available for this account. Manual research is available without using scans.'):me.scanner_shared_limit?'Shared AI usage limit reached. Try again tomorrow (UTC).':me.pro?'Pro scans enabled. No daily Free cap; rate and provider limits apply.':me.remaining+' scans left today.'; $('scan-submit').disabled=!me.scanner_ready||me.scanner_shared_limit||(!me.pro&&me.remaining===0);
  $('privacy-form').elements.choice.value=me.consent;
  $('email-verification-status').textContent=me.email_verified?'Email verified.':me.mail_ready?'Email not verified. Verify your address to enable email recovery for ordinary accounts.':'Email delivery not configured yet.';$('verify-email').hidden=me.email_verified;$('verify-email').disabled=!me.mail_ready;
  $('mfa-panel').hidden=!me.admin&&!me.mfa_enabled;$('mfa-status').textContent=me.mfa_enabled?'Enabled. Use a fresh authenticator code or an unused recovery code at sign-in.':'Not enabled. Set up a free authenticator app.';$('mfa-start').hidden=me.mfa_enabled||!me.admin;$('mfa-recovery').hidden=!me.mfa_enabled;$('recovery-count').textContent=me.recovery_remaining+' unused recovery codes';if(me.mfa_enabled){$('mfa-setup').hidden=true;$('mfa-secret').textContent='';}
  $('scan-limit-info').hidden=me.pro||me.remaining!==0;
  renderAds();
}
let savedRows=[];
const itemStages={watching:'Watching',purchased:'Purchased',sold:'Sold'};
function filteredInventory(){return inventoryView(savedRows,{stage:$('saved-filter').value,category:$('saved-category').value,query:$('saved-search').value,sort:$('saved-sort').value,profitable:$('saved-profitable').checked,channel:$('saved-channel').value,condition:$('saved-condition').value});}
function renderItems(){
 const root=$('items');root.replaceChildren();
 const rows=filteredInventory();
 $('saved-result-count').textContent=rows.length+' of '+savedRows.length+' saved items';
 if(!rows.length){const p=document.createElement('p');p.textContent='No items in this view.';root.append(p);}
 const el=(tag,text,parent)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
 for(const row of rows){
  const a=el('article','',root);a.className='panel';el('h2',row.title,a).className='item-title';el('p',itemStages[row.stage]+' · '+row.category,a).className='item-stage';
  if(row.stage==='purchased'||row.stage==='sold'){const days=holdingDays(row.purchased_at,row.stage==='sold'?row.sold_at:Date.now()/1000);el('p',days===null?'Holding time unavailable':(row.stage==='sold'?'Recorded time to sell: ':'Stock age: ')+days+' full day(s)',a).className='muted';}
  el('p','Estimated profit '+money(row.profit)+' · Target sale '+money(row.resale),a).className='muted';
  if(row.stage!=='watching')el('p','Actual purchase '+money(row.actual_cost)+' · Fees '+money(row.actual_fees)+' · Shipping / other '+money(row.actual_shipping),a);
  if(row.stage==='sold'){el('p','Actual sale '+money(row.actual_resale),a);el('strong','Realised profit '+money(row.realised_profit),a).className=row.realised_profit<0?'loss':'gain';}
  el('p',row.source,a).className='muted';
  mountItemDetails(a,row,api,refreshItems,notice,money);
  const organisation=el('details','',a);el('summary','Change category',organisation);
  const categoryForm=el('form','',organisation),category=el('select','',el('label','Category',categoryForm));
  for(const name of categories){const o=el('option',name,category);o.value=name;}category.value=row.category||'Uncategorised';
  const categorySave=el('button','Save category',categoryForm);categorySave.type='submit';
  categoryForm.onsubmit=async e=>{e.preventDefault();categorySave.disabled=true;try{await api('items/'+row.id+'/category','PUT',{category:category.value});await refreshItems();notice('Category updated.');}catch(e){notice(e.message);}finally{categorySave.disabled=false;}};
  const details=el('details','',a);el('summary',row.stage==='watching'?'Record purchase':row.stage==='purchased'?'Record sale or edit purchase':'Edit actual sale',details);
  const form=el('form','',details);
  const stage=el('select','',el('label','Status',form));stage.name='stage';
  for(const value of (row.stage==='watching'?['purchased']:row.stage==='purchased'?['sold','purchased']:['sold'])){const o=el('option',itemStages[value],stage);o.value=value;}
  function amount(name,label,value){const l=el('label',label,form),n=el('input','',l);n.name=name;n.type='number';n.min='0';n.max='1000000';n.step='0.01';n.required=true;n.value=value==null?'':(value/100).toFixed(2);return l;}
  amount('actual_cost','Actual purchase cost (£)',row.actual_cost??row.cost);
  const sale=amount('actual_resale','Actual sale price (£)',row.actual_resale);
  amount('actual_fees','Actual fees (£)',row.actual_fees??0);amount('actual_shipping','Actual shipping / other costs (£)',row.actual_shipping??0);
  function toggleSale(){sale.hidden=stage.value!=='sold';sale.querySelector('input').disabled=sale.hidden;}stage.onchange=toggleSale;toggleSale();
  const save=el('button','Save actual figures',form);save.className='primary';save.type='submit';
  form.onsubmit=async e=>{e.preventDefault();save.disabled=true;try{await api('items/'+row.id+'/lifecycle','POST',Object.fromEntries(new FormData(form)));await refreshItems();notice('Item updated.');}catch(err){notice(err.message);}finally{save.disabled=false;}};
  const del=el('button','Remove',a);del.className='secondary';del.onclick=async()=>{if(!window.confirm('Remove this item and its recorded figures?'))return;try{await api('items/'+row.id,'DELETE');await refreshItems();}catch(e){notice(e.message);}};
 }
}
for(const name of categories){const o=document.createElement('option');o.value=name;o.textContent=name;$('saved-category').append(o);}
for(const [id,values] of [['saved-channel',channels],['saved-condition',conditions]])for(const name of values){const o=document.createElement('option');o.value=name;o.textContent=name;$(id).append(o);}
for(const id of ['saved-filter','saved-category','saved-sort','saved-profitable','saved-channel','saved-condition'])$(id).onchange=renderItems;
$('saved-search').oninput=renderItems;
$('reset-saved-filters').onclick=()=>{$('saved-filter').value='all';$('saved-category').value='all';$('saved-search').value='';$('saved-sort').value='recent';$('saved-profitable').checked=false;$('saved-channel').value='all';$('saved-condition').value='all';renderItems();};
async function refreshItems(){
 savedRows=await api('items');const rows=savedRows;
 $('saved-count').textContent=rows.filter(r=>r.stage!=='sold').length;
 $('profit-total').textContent=money(rows.filter(r=>r.stage!=='sold').reduce((s,r)=>s+r.profit,0));
 $('realised-total').textContent=money(rows.filter(r=>r.stage==='sold').reduce((s,r)=>s+r.realised_profit,0));
 $('stock-total').textContent=money(rows.filter(r=>r.stage==='purchased').reduce((s,r)=>s+r.actual_cost+r.actual_fees+r.actual_shipping,0));
 $('sold-count').textContent=rows.filter(r=>r.stage==='sold').length;
 renderItems();
}
function downloadCsv(content,filename){
 const url=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'}));
 const link=document.createElement('a');link.href=url;link.download=filename;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('export-filtered').onclick=()=>{downloadCsv(inventoryReport(filteredInventory()),'flipfinder-filtered-inventory.csv');notice('Filtered inventory download requested.');};
for(const [id,kind] of [['export-inventory','inventory'],['export-sales','sales'],['export-monthly','monthly']]){
 $(id).onclick=async()=>{const button=$(id);button.disabled=true;
  try{const rows=await api('items'),months=Number($('analytics-period').value),now=new Date();
   const csv=kind==='inventory'?inventoryReport(rows):kind==='sales'?salesReport(rows,months,now):monthlyReport(rows,months,now);
   downloadCsv(csv,'flipfinder-'+kind+(kind==='inventory'?'':'-'+months+'m')+'-'+now.toISOString().slice(0,10)+'.csv');notice('Report download requested.');
  }catch(e){notice(e.message);}finally{button.disabled=false;}
 };
}
async function refreshBudget(){renderBudget(await api('purchase-budget'));}
function renderBudget(d){
 $('budget-status').textContent=d.month+' · '+d.purchases+' recorded purchases · '+money(d.spent)+' spent'+(d.target===null?'':d.remaining<0?' · '+money(-d.remaining)+' over budget':' · '+money(d.remaining)+' remaining');
 $('budget-form').elements.target.value=d.target===null?'':(d.target/100).toFixed(2);$('clear-budget').hidden=d.target===null;
}
$('budget-form').onsubmit=async e=>{e.preventDefault();const f=e.target,b=f.querySelector('button');b.disabled=true;try{renderBudget(await api('purchase-budget','PUT',Object.fromEntries(new FormData(f))));notice('Purchase budget saved.');}catch(e){notice(e.message);}finally{b.disabled=false;}};
$('clear-budget').onclick=async()=>{try{renderBudget(await api('purchase-budget','DELETE'));notice('Purchase budget removed.');}catch(e){notice(e.message);}};
async function refreshGoal(){const d=await api('goals');renderGoal(d);}
function renderGoal(d){
 for(const id of ['goal-home','goal-analytics']){
  const root=$(id);root.replaceChildren();const el=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;root.append(n);return n;};
  const label=new Intl.DateTimeFormat('en-GB',{timeZone:'UTC',month:'long',year:'numeric'}).format(new Date(d.month+'-15T12:00:00Z'));
  el('p',label+' · '+d.sales+' recorded sales').className='muted';
  el('strong',money(d.profit)+(d.target===null?' realised profit':' / '+money(d.target))).className='big';
  if(d.target===null){el('p','Set an optional monthly goal to track your progress.');continue;}
  const bar=el('progress','');bar.max=100;bar.value=Math.max(0,Math.min(100,d.progress));bar.setAttribute('aria-label','Monthly profit goal progress');
  el('p',d.achieved?'Goal achieved · '+money(d.profit-d.target)+' above target':money(d.remaining)+' remaining · '+d.progress+'% of target');
 }
 $('goal-form').elements.target.value=d.target===null?'':(d.target/100).toFixed(2);$('clear-goal').hidden=d.target===null;
}
$('goal-form').onsubmit=async e=>{e.preventDefault();const f=e.target,b=f.querySelector('button');b.disabled=true;try{renderGoal(await api('goals','PUT',Object.fromEntries(new FormData(f))));notice('Monthly profit goal saved.');}catch(e){notice(e.message);}finally{b.disabled=false;}};
$('clear-goal').onclick=async()=>{const b=$('clear-goal');if(!window.confirm('Remove your monthly profit goal? Your sales records will remain.'))return;b.disabled=true;try{renderGoal(await api('goals','DELETE'));notice('Goal removed.');}catch(e){notice(e.message);}finally{b.disabled=false;}};
async function refreshAnalytics(){const rows=await api('items'),months=Number($('analytics-period').value);renderBusinessTools($('business-tools-root'),rows,months,money);renderAnalytics($('analytics-root'),rows,months,money);renderStockInsights($('stock-insights-root'),rows,months,money,Number($('stock-age-threshold').value));}
$('stock-age-threshold').onchange=()=>refreshAnalytics().catch(e=>notice(e.message));
$('analytics-period').onchange=()=>refreshAnalytics().catch(e=>notice(e.message));
const mobileMorePages=new Set(['marketplace','valuation','calculator','analytics','settings','admin']);
function toggleMore(open,restoreFocus=false){
 $('mobile-more-panel').hidden=!open;$('mobile-more').setAttribute('aria-expanded',String(open));
 if(open)$('mobile-more-panel').querySelector('button').focus();
 else if(restoreFocus)$('mobile-more').focus();
}
$('mobile-more').onclick=()=>toggleMore($('mobile-more-panel').hidden,true);
$('mobile-more-close').onclick=()=>toggleMore(false,true);
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('mobile-more-panel').hidden){toggleMore(false,true);}});
const mobileMedia=matchMedia('(max-width: 700px)');
mobileMedia.addEventListener('change',e=>{if(!e.matches)toggleMore(false);});
async function refreshOnboarding(){
 const d=await api('onboarding');
 const panel=$('onboarding-panel');panel.hidden=d.dismissed;
 const root=$('onboarding-steps');root.replaceChildren();
 if(d.dismissed)return;
 const steps=[
  {done:d.scanned||d.searched||d.saved,title:'Find a product',detail:'Scan a product when available, or save a manual search in Deal Finder.',page:me?.scanner_ready?'scan':'deals'},
  {done:d.saved,title:'Calculate and save an opportunity',detail:'Use comparable sold prices and enter your costs before deciding to buy.',page:'calculator'},
  {done:d.sold,title:'Record your first completed sale',detail:'In Saved, record the purchase and then the actual sale figures.',page:'saved'}
 ];
 const count=steps.filter(s=>s.done).length;$('onboarding-meter').value=count;$('onboarding-progress').textContent=count+' of 3 steps completed'+(count===3?' — first flip recorded!':'');
 for(const s of steps){
  const row=document.createElement('div');row.className='onboarding-step';
  const heading=document.createElement('strong');heading.textContent=(s.done?'✓ Completed: ':'○ ')+s.title;
  const detail=document.createElement('p');detail.className='muted';detail.textContent=s.detail;
  const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent=s.done?'Open tool':'Get started';b.onclick=()=>page(s.page);
  row.append(heading,detail,b);root.append(row);
 }
 if(!d.verified&&d.mail_ready){const p=document.createElement('p');p.className='muted';p.textContent='Optional: verify your email in Settings to enable account recovery and eligible AI beta access.';root.append(p);}
}
$('dismiss-onboarding').onclick=async()=>{const b=$('dismiss-onboarding');b.disabled=true;try{await api('onboarding','PUT',{dismissed:true});$('onboarding-panel').hidden=true;}catch(e){notice(e.message);}finally{b.disabled=false;}};
$('reopen-onboarding').onclick=async()=>{const b=$('reopen-onboarding');b.disabled=true;try{await api('onboarding','PUT',{dismissed:false});await page('home');}catch(e){notice(e.message);}finally{b.disabled=false;}};
async function page(id){
 if(id==='admin'&&!me?.admin)return;
 const changed=currentPage!==id;
 const fromMore=!$('mobile-more-panel').hidden;
 if(changed){previewAds.clear();hideRecoveryCodes();}currentPage=id;toggleMore(false);
 document.querySelectorAll('.page').forEach(e=>e.hidden=e.id!==id);
 document.querySelectorAll('nav button[data-page],#mobile-more-panel button[data-page]').forEach(e=>{const active=e.dataset.page===id;e.classList.toggle('active',active);if(active)e.setAttribute('aria-current','page');else e.removeAttribute('aria-current');});
 $('mobile-more').classList.toggle('active',mobileMorePages.has(id));notice('');
 if(changed||fromMore){window.scrollTo(0,0);const heading=$(id).querySelector('h1');if(heading){heading.tabIndex=-1;heading.focus({preventScroll:true});}}
 try{await status();await refreshAnnouncements().catch(()=>{$('announcements-summary').textContent='Notifications (unavailable)';$('announcements-list').replaceChildren();});if(['home','saved'].includes(id))await refreshItems();if(id==='home')await refreshOnboarding();if(['home','analytics'].includes(id))await refreshGoal();if(id==='scan')await refreshScanHistory();if(id==='deals')await refreshSearches();if(id==='marketplace')await mountMarketplace($('marketplace-root'),api,money,notice);if(id==='valuation')refreshResearch();if(id==='analytics'){await refreshBudget();await refreshAnalytics();}if(id==='settings'){await refreshFeedback();if(me.billing_test_ready)await refreshBillingTest();}if(id==='admin')await mountAdmin($('admin-root'),{adminDashboard:()=>api('admin'),marketplaceAdmin:root=>mountMarketplaceAdmin(root,api,money,notice),diagnostics:()=>api('admin/diagnostics'),announcements:()=>api('admin/announcements'),announce:data=>api('admin/announcements','POST',data),withdraw:id=>api('admin/announcements/'+id,'DELETE'),users:(q,state,offset)=>api('admin/users?'+new URLSearchParams({q,state,offset})),userAccess:(id,data)=>api('admin/users/'+id+'/access','PUT',data),feedbackList:(status,offset)=>api('admin/feedback?'+new URLSearchParams({status,offset})),feedbackUpdate:(id,status)=>api('admin/feedback/'+id,'PUT',{status}),betaSettings:()=>api('admin/beta'),betaUpdate:d=>api('admin/beta','PUT',d),betaInvite:()=>api('admin/beta/invites','POST',{}),betaRevoke:()=>api('admin/beta/invites','DELETE'),adminUpdate:async c=>{const result=await api('admin','PUT',c);await status();return result;},scannerUpdate:c=>api('admin/scanner','PUT',c)},'Last 30 days','Today');}catch(e){notice(e.message);}
}
async function enter(){await status();$('auth').hidden=true;$('workspace').hidden=false;await page('home');if(me.billing_test_ready){if(new URLSearchParams(location.search).has('billing_test'))await page('settings');else await refreshBillingTest();}}
function showAuth(){toggleMore(false);hideRecoveryCodes();previewAds.clear();$('auth').hidden=false;$('workspace').hidden=true;}
$('auth-switch').onclick=()=>{registering=!registering;$('otp-login').hidden=registering;const invite=$('auth-form').elements.invite;const needsInvite=registering&&document.body.dataset.inviteOnly==='yes';$('beta-invite-field').hidden=!needsInvite;invite.disabled=!needsInvite;invite.required=needsInvite;invite.value='';$('auth-form').elements.otp.value='';$('auth-title').textContent=registering?'Create your free account':'Sign in';$('auth-submit').textContent=registering?'Create account':'Sign in';$('auth-switch').textContent=registering?'Already registered? Sign in':'Create a free account';$('auth-form').elements.password.autocomplete=registering?'new-password':'current-password';};
$('auth-form').onsubmit=async e=>{e.preventDefault();$('auth-submit').disabled=true;try{await api(registering?'register':'login','POST',Object.fromEntries(new FormData(e.target)));e.target.reset();await enter();}catch(err){notice(err.message);}finally{$('auth-submit').disabled=false;}};
document.querySelectorAll('[data-page]').forEach(e=>e.onclick=()=>page(e.dataset.page));
$('verify-email').onclick=async()=>{const b=$('verify-email');b.disabled=true;try{await api('email/verify/request','POST',{});notice('Verification email requested. Check your inbox.');}catch(e){notice(e.message);}finally{b.disabled=!me?.mail_ready;}};
$('forgot-form').onsubmit=async e=>{e.preventDefault();const f=e.target,b=f.querySelector('button');b.disabled=true;try{await api('email/reset/request','POST',Object.fromEntries(new FormData(f)));f.reset();notice('If eligible, a password reset email has been requested.');}catch(err){notice(err.message);}finally{b.disabled=false;}};
$('logout').onclick=async()=>{try{await api('logout','POST');location.reload();}catch(e){notice(e.message);}};
$('logout-all').onclick=async()=>{if(!window.confirm('Sign out of FlipFinder on all devices, including this one?'))return;try{await api('security/logout-all','POST');location.reload();}catch(e){notice(e.message);}};
$('password-form').onsubmit=async e=>{e.preventDefault();const form=e.target,button=form.querySelector('button');const d=Object.fromEntries(new FormData(form));if(d.new_password!==d.confirm_password){notice('New passwords do not match.');return;}button.disabled=true;try{await api('security/password','POST',{current_password:d.current_password,new_password:d.new_password});form.reset();notice('Password changed. Other sessions signed out.');}catch(err){notice(err.message);}finally{button.disabled=false;}};
$('mfa-start').onsubmit=async e=>{e.preventDefault();const form=e.target,b=form.querySelector('button');b.disabled=true;try{const r=await api('security/mfa/start','POST',Object.fromEntries(new FormData(form)));form.reset();$('mfa-secret').textContent=r.secret;$('mfa-setup').hidden=false;notice('Enter this key privately in your authenticator app.');}catch(err){notice(err.message);}finally{b.disabled=false;}};
function hideRecoveryCodes(){$('recovery-codes').textContent='';$('recovery-display').hidden=true;}
function showRecoveryCodes(codes){$('recovery-codes').textContent=codes.join('\n');$('recovery-display').hidden=false;}
$('recovery-dismiss').onclick=hideRecoveryCodes;
$('mfa-confirm').onsubmit=async e=>{e.preventDefault();const form=e.target,b=form.querySelector('button');b.disabled=true;try{const r=await api('security/mfa/confirm','POST',Object.fromEntries(new FormData(form)));form.reset();$('mfa-secret').textContent='';$('mfa-setup').hidden=true;showRecoveryCodes(r.recovery_codes);await status();notice('Two-factor authentication enabled. Save your recovery codes privately.');}catch(err){notice(err.message);}finally{b.disabled=false;}};
$('recovery-form').onsubmit=async e=>{e.preventDefault();if(!window.confirm('Replace all existing recovery codes?'))return;const form=e.target,b=form.querySelector('button');b.disabled=true;try{const r=await api('security/mfa/recovery','POST',Object.fromEntries(new FormData(form)));form.reset();showRecoveryCodes(r.recovery_codes);await status();notice('New recovery codes created. Save them privately.');}catch(err){notice(err.message);}finally{b.disabled=false;}};
$('delete-account-form').onsubmit=async e=>{
 e.preventDefault();const form=e.target,b=form.querySelector('button');if(!window.confirm('Permanently delete this FlipFinder account and its saved records? This cannot be undone.'))return;
 b.disabled=true;try{await api('privacy/delete-account','POST',Object.fromEntries(new FormData(form)));form.reset();location.assign('/?account_deleted=1');}catch(err){notice(err.message);}finally{b.disabled=false;}
};
let notificationRequest=0;
async function refreshAnnouncements(){
 const requestId=++notificationRequest;
 const d=await api('announcements');if(requestId!==notificationRequest)return;
 const root=$('announcements-list');root.replaceChildren();
 $('announcements-summary').textContent='Notifications'+(d.unread?' ('+d.unread+' unread)':'');
 const el=(tag,text,parent=root)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
 if(!d.items.length)el('p','No current announcements.');
 for(const r of d.items){
  const a=el('article','');a.className='panel';el('h3',r.title,a);el('p',r.kind+' · '+new Date(r.created*1000).toLocaleDateString('en-GB')+(r.read_at?' · Read':' · Unread'),a).className='muted';
  el('p',r.message,a).className='result';
  if(!r.read_at){const b=el('button','Mark as read',a);b.type='button';b.className='secondary';b.onclick=async()=>{b.disabled=true;try{await api('announcements/'+r.id+'/read','POST',{});await refreshAnnouncements();}catch(e){notice(e.message);}finally{b.disabled=false;}};}
 }
}
$('refresh-announcements').onclick=()=>refreshAnnouncements().catch(e=>notice(e.message));
async function refreshFeedback(){
 const rows=await api('feedback'),root=$('my-feedback');root.replaceChildren();
 const el=(tag,text,parent=root)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
 if(!rows.length)el('p','No reports submitted yet.');
 for(const r of rows){
  const a=el('article','');a.className='panel';el('strong',r.title,a);
  el('p',r.category+' · '+r.status+' · '+new Date(r.created*1000).toLocaleDateString('en-GB'),a).className='muted';
  el('p',r.message,a).className='result';
  const b=el('button','Delete report',a);b.type='button';b.className='secondary';
  b.onclick=async()=>{if(!window.confirm('Delete this report from FlipFinder?'))return;b.disabled=true;try{await api('feedback/'+r.id,'DELETE');await refreshFeedback();}catch(e){notice(e.message);}finally{b.disabled=false;}};
 }
}
$('feedback-form').onsubmit=async e=>{e.preventDefault();const f=e.target,b=f.querySelector('button');b.disabled=true;try{await api('feedback','POST',Object.fromEntries(new FormData(f)));f.reset();await refreshFeedback();notice('Feedback submitted. Track its status in Settings.');}catch(e){notice(e.message);}finally{b.disabled=false;}};
$('export-form').onsubmit=async e=>{e.preventDefault();const form=e.target,button=form.querySelector('button');button.disabled=true;try{const data=await api('privacy/export','POST',Object.fromEntries(new FormData(form)));const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='flipfinder-my-data.json';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);form.reset();notice('Your data export is ready.');}catch(err){notice(err.message);}finally{button.disabled=false;}};
function searchValues(){
 const f=$('market-form');if(!f.reportValidity())return null;
 const d=Object.fromEntries(new FormData(f));d.query=d.query.trim();
 if(d.query.length<2){notice('Enter at least two characters.');return null;}return d;
}
function marketLinks(d){
 const root=$('market-links');root.replaceChildren();
 const active=new URLSearchParams({_nkw:d.query});if(d.maximum!=='')active.set('_udhi',d.maximum);if(d.sort==='price')active.set('_sop','15');
 const sold=new URLSearchParams({_nkw:d.query,LH_Sold:'1',LH_Complete:'1',_sop:'13'});
 for(const [label,url] of [['Search active eBay UK listings','https://www.ebay.co.uk/sch/i.html?'+active],['Research completed and sold eBay listings','https://www.ebay.co.uk/sch/i.html?'+sold],['Open Gumtree UK (search there)','https://www.gumtree.com/'],['Open Facebook Marketplace (search there)','https://www.facebook.com/marketplace/']]){
  const a=document.createElement('a');a.textContent=label+' ↗';a.href=url;a.target='_blank';a.rel='noopener noreferrer';root.append(a);
 }
}
$('market-form').onsubmit=e=>{e.preventDefault();const d=searchValues();if(d)marketLinks(d);};
$('market-form').oninput=()=>{$('market-links').replaceChildren();$('live-deal-results').replaceChildren();};
$('save-search').onclick=async()=>{const d=searchValues();if(!d)return;const b=$('save-search');b.disabled=true;try{await api('searches','POST',d);await refreshSearches();notice('Search saved.');}catch(e){notice(e.message);}finally{b.disabled=false;}};
async function refreshSearches(){
 const rows=await api('searches'),root=$('saved-searches');root.replaceChildren();
 if(!rows.length){const p=document.createElement('p');p.textContent='No saved searches yet.';root.append(p);}
 for(const row of rows){
  const a=document.createElement('article');a.className='panel';
  const title=document.createElement('h3');title.textContent=row.query;
  const p=document.createElement('p');p.textContent=(row.maximum===null?'Any price':'Maximum '+money(row.maximum))+' · '+(row.sort==='price'?'Lowest price first':'Best match');
  const run=document.createElement('button');run.type='button';run.className='secondary';run.textContent='Run search';run.onclick=()=>{const f=$('market-form').elements;f.query.value=row.query;f.maximum.value=row.maximum===null?'':(row.maximum/100).toFixed(2);f.sort.value=row.sort;$('live-deal-results').replaceChildren();marketLinks(searchValues());$('market-form').scrollIntoView({block:'start'});};
  const del=document.createElement('button');del.type='button';del.className='secondary';del.textContent='Remove';del.onclick=async()=>{try{await api('searches/'+row.id,'DELETE');await refreshSearches();}catch(e){notice(e.message);}};
  a.append(title,p,run,del);root.append(a);
 }
}
function calc(){
 const f=$('calc-form').elements,keys=['cost','resale','fees','shipping','minimum_profit','target_roi'];
 if(keys.some(k=>!f[k].validity.valid||f[k].value==='')){for(const id of ['calc-profit','calc-roi','calc-deal-label','calc-max-buy','calc-margin'])$(id).textContent='—';return;}
 const cents=k=>Math.round(Number(f[k].value)*100);
 const resale=cents('resale'),other=cents('fees')+cents('shipping'),c=cents('cost')+other,p=resale-c,minimum=cents('minimum_profit'),roi=Number(f.target_roi.value);
 $('calc-profit').textContent=money(p);$('calc-roi').textContent=c>0?(p/c*100).toFixed(1)+'%':'—';
 const ceiling=Math.min(resale-other-minimum,Math.floor(resale*100/(100+roi))-other);
 const meets=p>=minimum&&(roi===0||(c>0&&p*100>=roi*c));
 $('calc-deal-label').textContent=p<0?'Estimated loss':meets?'Meets your targets':'Below your targets';
 $('calc-max-buy').textContent='Maximum purchase for both targets: '+(ceiling<0?'Not achievable at this resale price':money(ceiling));
 $('calc-margin').textContent='Estimated margin: '+(resale>0?(100*p/resale).toFixed(1)+'%':'—')+' · Break-even sale: '+money(c);
}
$('calc-form').oninput=calc;$('calc-form').onsubmit=async e=>{e.preventDefault();try{await api('items','POST',Object.fromEntries(new FormData(e.target)));await refreshItems();notice('Opportunity saved.');}catch(err){notice(err.message);}};
$('privacy-form').onsubmit=async e=>{e.preventDefault();try{await api('privacy','POST',Object.fromEntries(new FormData(e.target)));await status();notice('Preference saved. No live ads are served in this development build.');}catch(err){notice(err.message);}};
let selectedScan=null;
function displayScan(row){
 selectedScan=row.request_id;$('scan-result').textContent=row.result.analysis+'\n\n'+row.result.notice;
 $('scan-research').elements.title.value=row.title||'';$('scan-research').hidden=false;
}
async function refreshScanHistory(){
 const rows=await api('scan/history'),root=$('scan-history');root.replaceChildren();
 if(!rows.length){const p=document.createElement('p');p.textContent='No previous scans.';root.append(p);}
 for(const row of rows){
  const article=document.createElement('article');article.className='panel';
  const title=document.createElement('h3');title.textContent=row.title||'Product identification';
  const date=document.createElement('p');date.className='muted';date.textContent=row.created?new Date(row.created*1000).toLocaleString('en-GB'):'Earlier scan · date not recorded';
  const excerpt=document.createElement('p');excerpt.textContent=row.result.analysis.slice(0,180)+(row.result.analysis.length>180?'…':'');
  const open=document.createElement('button');open.className='secondary';open.textContent='Open result';open.onclick=()=>{displayScan(row);$('scan-result').scrollIntoView({block:'center'});};
  const del=document.createElement('button');del.className='secondary';del.textContent='Delete result';del.onclick=async()=>{if(!window.confirm('Delete this scan result? This will not restore a scan allowance.'))return;try{await api('scan/history/'+row.request_id,'DELETE');if(selectedScan===row.request_id){selectedScan=null;$('scan-result').textContent='';$('scan-research').hidden=true;}await refreshScanHistory();}catch(e){notice(e.message);}};
  article.append(title,date,excerpt,open,del);root.append(article);
 }
}
async function researchScan(destination){
 const form=$('scan-research');if(!form.reportValidity())return;
 const title=form.elements.title.value.trim();if(!title){notice('Enter the product name.');return;}
 try{if(selectedScan)await api('scan/history/'+selectedScan,'PUT',{title});if(destination==='valuation'){$('valuation-form').elements.title.value=title;$('valuation-form').dispatchEvent(new Event('input'));}else{$('market-form').elements.query.value=title;$('market-form').elements.maximum.value='';$('market-links').replaceChildren();$('live-deal-results').replaceChildren();}await page(destination);}catch(e){notice(e.message);}
}
$('scan-research').onsubmit=e=>{e.preventDefault();researchScan('valuation');};
$('scan-research-deals').onclick=()=>researchScan('deals');
$('scan-form').onsubmit=async e=>{e.preventDefault();$('scan-submit').disabled=true;$('scan-result').textContent='Identifying product…';$('scan-research').hidden=true;selectedScan=null;const data=new FormData(e.target),rid=crypto.randomUUID();data.append('request_id',rid);try{const r=await api('scan','POST',data);displayScan({request_id:rid,result:r,title:''});await refreshScanHistory();}catch(err){$('scan-result').textContent=err.message;}finally{try{await status();}catch(err){notice(err.message);}}};
$('live-deal-form').onsubmit=async e=>{
 e.preventDefault();const q=$('market-form').elements.query.value.trim();if(q.length<2){notice('Enter a product search term first.');return;}const root=$('live-deal-results');root.textContent='Searching…';const button=e.target.querySelector('button');button.disabled=true;
 try{const f=searchValues();if(!f){root.textContent='Enter valid search filters.';return;}const params=new URLSearchParams({q,maximum:f.maximum,sort:f.sort});const d=await api('deals?'+params.toString());root.replaceChildren();
 const h=document.createElement('h3');h.textContent=d.mode==='sandbox'?'SANDBOX TEST DATA — not real deals':'Active eBay listings — asking prices only';root.append(h);
 const p=document.createElement('p');p.textContent=d.notice;root.append(p);
 if(!d.items.length){const n=document.createElement('p');n.textContent='No matching listings returned.';root.append(n);}
 for(const item of d.items){const article=document.createElement('article');article.className='panel';const title=document.createElement('h3');title.textContent=item.title;const price=document.createElement('p');price.textContent=money(item.price)+' · '+item.condition+' · '+(item.shipping===null?'Delivery cost unknown':'Delivery '+money(item.shipping));article.append(title,price);
 if(d.mode==='production'){article.dataset.realListing='yes';const a=document.createElement('a');a.href=item.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent='View on eBay ↗';article.append(a);}root.append(article);}renderAds();
 }catch(err){root.textContent=err.message;}finally{button.disabled=false;}
};
$('billing-test-start').onclick=async()=>{const b=$('billing-test-start');b.disabled=true;try{const r=await api('billing-test/checkout','POST',{});location.assign(r.url);}catch(e){$('billing-test-result').textContent=e.message;}finally{b.disabled=false;}};
let lastBillingStatus=null;
function renderBillingTest(r){
 lastBillingStatus=r;testMember=r.confirmed===true;renderAds();
 $('account').textContent=me.email+' · '+(me.admin_pro?'Pro (Admin)':me.pro?'Pro':'Free');
 $('billing-test-result').textContent='Checkout: '+r.checkout+' · Payment: '+r.payment+' · Subscription: '+r.subscription+(r.confirmed?' · Verified test subscription. Your complimentary Admin Pro access is independent of Stripe.':'');
 $('billing-test-member').hidden=!r.confirmed;
 $('billing-test-start').disabled=r.checkout==='complete';
 const when=r.period_end?new Intl.DateTimeFormat('en-GB',{dateStyle:'medium',timeZone:'Europe/London'}).format(new Date(r.period_end*1000)):'end of current billing period';
 $('billing-test-renewal').textContent=(r.cancel_at_period_end?'Scheduled to cancel: ':'Renews: ')+when+' (test only)';
 $('billing-test-cancel').textContent=r.cancel_at_period_end?'Undo scheduled cancellation (test)':'Cancel at period end (test)';
}
async function refreshBillingTest(){
 if(!me?.billing_test_ready)return;
 try{const r=await api('billing-test/status');await status();renderBillingTest(r);}catch(e){lastBillingStatus=null;try{await status();}catch{testMember=false;previewAds.clear();$('scan-submit').disabled=true;}$('billing-test-member').hidden=true;$('billing-test-result').textContent=e.message;$('account').textContent=me.email+' · '+(me.admin_pro?'Pro (Admin)':me.pro?'Pro':'Free');}
}
$('billing-test-status').onclick=refreshBillingTest;
$('billing-test-cancel').onclick=async()=>{if(!lastBillingStatus?.confirmed)return;const cancel=!lastBillingStatus.cancel_at_period_end;if(!window.confirm(cancel?'Schedule cancellation of this TEST subscription at period end?':'Keep this TEST subscription renewing?'))return;const b=$('billing-test-cancel');b.disabled=true;try{const r=await api('billing-test/cancel','POST',{cancel});await status();renderBillingTest(r);}catch(e){$('billing-test-result').textContent=e.message;}finally{b.disabled=false;}};
let valuationResult=null,researchRefresh=null,valuationGeneration=0;
function refreshResearch(){if(researchRefresh)return researchRefresh();researchRefresh=mountResearch($('research-library'),api,money,notice,restoreResearch);}
function restoreResearch(r){if(!window.confirm('Replace the current valuation form with saved research?'))return;const f=$('valuation-form').elements,v=r.result;f.title.value=r.title;for(const k of ['cost','fees','shipping','minimum_profit'])f[k].value=(v[k]/100).toFixed(2);f.target_roi.value=v.target_roi;$('comparable-rows').replaceChildren();for(const c of r.comparables){addComparable();const row=$('comparable-rows').lastElementChild;row.querySelector('[name=url]').value=c.url;row.querySelector('[name=date]').value=c.date;row.querySelector('[name=price]').value=(c.price/100).toFixed(2);}f.confirmed.checked=false;$('valuation-form').dispatchEvent(new Event('input'));notice('Research restored. Recheck sale dates and confirm before recalculating.');$('valuation-form').scrollIntoView({behavior:'smooth',block:'start'});}
mountPlanner($('purchase-planner'),money);
function addComparable(){
  const root=$('comparable-rows'); if(root.children.length>=10)return;
  const row=document.createElement('fieldset');row.className='comparable';const legend=document.createElement('legend');legend.textContent='Comparable sale '+(root.children.length+1);row.append(legend);
  for(const [name,label,type] of [['url','Individual eBay item link','url'],['date','Sold date','date'],['price','Actual sold item price (£)','number']]){
    const l=document.createElement('label');l.textContent=label;const i=document.createElement('input');i.name=name;i.type=type;i.required=true;if(type==='url')i.maxLength=500;if(type==='number'){i.min='0.01';i.max='1000000';i.step='0.01';}l.append(i);row.append(l);
  }
  if(root.children.length>=3){const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent='Remove comparable';b.onclick=()=>{row.remove();$('add-comparable').disabled=root.children.length>=10;$('valuation-form').dispatchEvent(new Event('input'));};row.append(b);}
  root.append(row);$('add-comparable').disabled=root.children.length>=10;
}
for(let i=0;i<3;i++)addComparable();
$('add-comparable').onclick=()=>{addComparable();$('valuation-form').dispatchEvent(new Event('input'));};
$('sold-search').onclick=()=>{const q=$('valuation-form').elements.title.value.trim();if(!q){notice('Enter the product name and exact model first.');return;}window.open('https://www.ebay.co.uk/sch/i.html?_nkw='+encodeURIComponent(q)+'&LH_Sold=1&LH_Complete=1','_blank','noopener,noreferrer');};
$('valuation-form').oninput=()=>{valuationGeneration++;valuationResult=null;$('save-research').hidden=true;$('valuation-transfer').hidden=true;$('valuation-result').replaceChildren();};
$('valuation-form').onsubmit=async e=>{
 e.preventDefault();const generation=++valuationGeneration;valuationResult=null;$('save-research').hidden=true;$('valuation-transfer').hidden=true;const f=e.target.elements;const rows=[...$('comparable-rows').children].map(row=>Object.fromEntries([...row.querySelectorAll('input')].map(i=>[i.name,i.value])));
 try{
  const data={title:f.title.value,cost:f.cost.value,fees:f.fees.value,shipping:f.shipping.value,minimum_profit:f.minimum_profit.value,target_roi:f.target_roi.value,confirmed:f.confirmed.checked,comparables:rows};const v=await api('valuation','POST',data);if(generation!==valuationGeneration)return;valuationResult={v,rows,data};const root=$('valuation-result');root.replaceChildren();
  for(const [label,value] of [['Estimated resale (median)',money(v.median)],['Observed range',money(v.low)+' – '+money(v.high)],['Comparable sales',v.count],['Estimated profit',money(v.profit)],['ROI',v.roi==null?'—':v.roi+'%'],['Break-even selling price',money(v.break_even)],['Maximum purchase at zero profit',money(v.maximum_buy)],['Deal assessment',v.deal_label],['Profit at lowest comparable',money(v.low_profit)],['Profit at highest comparable',money(v.high_profit)],['Estimated margin',v.margin==null?'—':v.margin+'%'],['Maximum buy for both targets (median)',v.target_max_buy==null?'Not achievable':money(v.target_max_buy)],['Maximum buy for both targets (lowest comparable)',v.low_target_max_buy==null?'Not achievable':money(v.low_target_max_buy)]]){const p=document.createElement('p');p.textContent=label+': '+value;root.append(p);}
  const note=document.createElement('p');note.className='muted';note.textContent=v.evidence;root.append(note);showEvidence(root,v,money);$('valuation-transfer').hidden=false;$('save-research').hidden=false;
 }catch(err){notice(err.message);}
};
$('save-research').onclick=async()=>{if(!valuationResult)return;const b=$('save-research'),generation=valuationGeneration;b.disabled=true;try{await api('research','POST',valuationResult.data);if(generation===valuationGeneration)notice('Research snapshot saved.');await refreshResearch();}catch(e){notice(e.message);}finally{b.disabled=false;}};
$('valuation-transfer').onclick=()=>{if(!valuationResult)return;const {v,rows}=valuationResult;const f=$('calc-form').elements;f.title.value=v.title;for(const k of ['cost','fees','shipping'])f[k].value=(v[k]/100).toFixed(2);f.resale.value=(v.median/100).toFixed(2);f.minimum_profit.value=(v.minimum_profit/100).toFixed(2);f.target_roi.value=v.target_roi;f.source.value=('User-entered sold comparables ('+v.count+'): '+rows.map(r=>r.date+' £'+r.price+' '+r.url).join('; ')).slice(0,500);calc();page('calculator');};
// Refresh policy on focus and while an eligible preview surface is visible. Fail closed.
async function refreshAdPolicy(){if(!me||document.hidden||!['home','saved','deals'].includes(currentPage))return;try{await status();}catch{previewAds.clear();}}
window.addEventListener('focus',refreshAdPolicy);setInterval(refreshAdPolicy,30000);
const emailLink=new URLSearchParams(location.hash.slice(1));
const linkAction=emailLink.get('action'),linkToken=emailLink.get('token');
if(['verify','reset'].includes(linkAction)&&linkToken){
 history.replaceState(null,'',location.pathname+location.search);
 $('auth').hidden=true;$('workspace').hidden=true;$('email-link-panel').hidden=false;
 const reset=linkAction==='reset';$('email-link-title').textContent=reset?'Reset your password':'Verify your email';
 $('reset-fields').hidden=!reset;const f=$('email-link-form');f.elements.new_password.required=reset;f.elements.confirm_password.required=reset;
 $('email-link-submit').textContent=reset?'Save new password':'Confirm email address';
 f.onsubmit=async e=>{e.preventDefault();const b=$('email-link-submit');const d=Object.fromEntries(new FormData(f));if(reset&&d.new_password!==d.confirm_password){notice('Passwords do not match.');return;}b.disabled=true;try{await api('email/'+linkAction+'/confirm','POST',{token:linkToken,...(reset?{new_password:d.new_password}:{})});f.reset();f.hidden=true;notice(reset?'Password changed. Return to sign in.':'Email verified. Return to FlipFinder.');}catch(err){notice(err.message);b.disabled=false;}};
}else if(document.body.dataset.signedIn==='yes'){enter().catch(e=>{showAuth();notice(e.message);});}else showAuth();
if(new URLSearchParams(location.search).get('account_deleted')==='1'){history.replaceState(null,'',location.pathname);notice('Your account has been deleted from FlipFinder’s active database.');}
