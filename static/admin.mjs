// Mount only on an authenticated administrator route; backend rechecks every call.
export async function mountAdmin(root, api, start, end) {
  const d=await api.adminDashboard(start,end);
  const config=structuredClone(d.config);
  const el=(tag,text,parent=root)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
  root.replaceChildren();el('h1','Admin dashboard');const market=el('section','');market.className='panel';await api.marketplaceAdmin(market);
  const health=el('section','');health.className='panel';el('h2','System diagnostics',health);
  el('p','Local checks only. Configured does not mean an external service is working.',health).className='muted';
  const refresh=el('button','Check system health',health);refresh.type='button';refresh.className='secondary';
  const output=el('div','',health);output.setAttribute('role','status');
  refresh.onclick=async()=>{refresh.disabled=true;output.textContent='Checking…';try{
    const h=await api.diagnostics();output.replaceChildren();
    const bytes=n=>n==null?'Not available':(n/1048576).toFixed(1)+' MiB';
    const configured=b=>b?'Configured (not tested)':'Not configured';
    const labels={recent_file:'Recent snapshot file found (integrity not checked)',stale:'Snapshot older than 36 hours',not_found:'No snapshot found',key_or_permissions_warning:'Backup key or file permissions need review',permissions_warning:'Backup directory permissions need review',empty_file:'Empty snapshot file',unavailable:'Unavailable',not_checked:'Not checked'};
    for(const [k,v] of Object.entries({'Database':h.database==='readable'?'Readable; expected tables present':h.database,'Database size':bytes(h.database_bytes),'Host filesystem free (not your account quota)':bytes(h.filesystem_free_bytes),'Backup':labels[h.backup.status]||'Unknown','Snapshot count':h.backup.count??'Not available','Latest snapshot UTC':h.backup.latest??'Not available','AI provider':configured(h.ai_configured),'AI beta':h.ai_beta?'Enabled':'Disabled','Shared Cloudflare requests today (UTC)':h.ai_attempted+' / '+h.ai_cap,'Email':configured(h.email_configured),'eBay':h.ebay_configured?'Configured — '+h.ebay_mode:'Not configured','Stripe test':configured(h.stripe_test_configured),'Live ads / payments / rewards':'Disabled'}))el('p',k+': '+v,output);
    el('p','Checked '+new Date(h.checked_at*1000).toLocaleString('en-GB')+'. Verify encrypted backups in the Bash console. No external requests or continuous monitoring are performed.',output).className='muted';
  }catch(e){output.textContent=e.message;}finally{refresh.disabled=false;}};
  const ann=el('section','');ann.className='panel';el('h2','Announcements',ann);
  el('p','Publish an update for all signed-in accounts, including Free and Admin. No email or push notifications. Do not include confidential or personal information.',ann).className='muted';
  const af=el('form','',ann),at=el('input','',el('label','Title',af)),am=el('textarea','',el('label','Message',af));at.required=am.required=true;at.maxLength=100;am.maxLength=1500;am.rows=4;
  const ak=el('select','',el('label','Category',af));for(const v of ['update','maintenance','general']){const o=el('option',v,ak);o.value=v;}
  const ad=el('input','',el('label','Visible for (days)',af));ad.type='number';ad.min=1;ad.max=30;ad.value=7;ad.required=true;
  const publish=el('button','Publish announcement',af);publish.type='submit';
  const annMsg=el('p','',ann);annMsg.setAttribute('role','status');
  const annList=el('div','',ann),annLoad=el('button','Load active announcements',ann);annLoad.type='button';annLoad.className='secondary';
  async function loadAnnouncements(){
   annLoad.disabled=true;annList.replaceChildren();
   try{const d=await api.announcements();if(!d.items.length)el('p','No active announcements.',annList);
    for(const r of d.items){const a=el('article','',annList);a.className='panel';el('h3',r.title,a);el('p',r.message,a).className='result';el('p','Expires '+new Date(r.expires*1000).toLocaleString('en-GB'),a).className='muted';
     const b=el('button','Withdraw announcement',a);b.type='button';b.className='secondary';b.onclick=async()=>{if(!window.confirm('Withdraw this announcement for all users?'))return;b.disabled=true;try{await api.withdraw(r.id);annMsg.textContent='Announcement withdrawn.';await loadAnnouncements();}catch(e){annMsg.textContent=e.message;}finally{b.disabled=false;}};
    }
   }catch(e){annMsg.textContent=e.message;}finally{annLoad.disabled=false;}
  }
  annLoad.onclick=loadAnnouncements;
  af.onsubmit=async e=>{e.preventDefault();if(!window.confirm('Publish this announcement to all signed-in accounts?'))return;publish.disabled=true;try{await api.announce({title:at.value,message:am.value,kind:ak.value,days:Number(ad.value)});af.reset();annMsg.textContent='Announcement published.';await loadAnnouncements();}catch(e){annMsg.textContent=e.message;}finally{publish.disabled=false;}};
  const users=el('section','');users.className='panel';el('h2','User management',users);
  el('p','Search registered accounts. Suspension blocks new sign-ins and revokes sessions without deleting inventory. Administrators and paid-entitled accounts are protected.',users).className='muted';
  const searchForm=el('form','',users),query=el('input','',el('label','Email search (optional)',searchForm));query.type='search';query.maxLength=254;
  const state=el('select','',el('label','Access status',searchForm));for(const v of ['all','active','suspended']){const o=el('option',v,state);o.value=v;}
  const search=el('button','Search accounts',searchForm);search.type='submit';
  const userMsg=el('p','',users);userMsg.setAttribute('role','status');
  const userRows=el('div','',users),previous=el('button','Previous page',users),following=el('button','Next page',users);
  previous.type=following.type='button';previous.disabled=following.disabled=true;
  let userOffset=0,loadedQuery='',loadedState='all';
  async function loadUsers(){
   search.disabled=previous.disabled=following.disabled=true;userRows.replaceChildren();userMsg.textContent='Loading…';
   try{
    const data=await api.users(loadedQuery,loadedState,userOffset);userMsg.textContent=data.items.length+' account(s) on this page';
    for(const u of data.items){
     const a=el('article','',userRows);a.className='panel';el('h3',u.email,a).className='item-title';
     el('p',(u.admin?'Admin Pro':u.pro?'Paid Pro':'Free')+' · '+(u.verified?'Verified email':'Unverified email')+' · '+(u.suspended_at?'Suspended':'Access enabled'),a);
     el('p','Last recorded activity: '+(u.active_at?new Date(u.active_at*1000).toLocaleString('en-GB'):'Not recorded'),a).className='muted';
     if(u.admin||u.pro){el('p','Protected account',a);continue;}
     const f=el('form','',a),pw=el('input','',el('label','Your current administrator password',f));pw.type='password';pw.autocomplete='current-password';pw.required=true;pw.maxLength=256;
     const action=u.suspended_at?'reactivate':'suspend',b=el('button',action==='suspend'?'Suspend account':'Reactivate account',f);b.type='submit';b.className=action==='suspend'?'danger':'secondary';
     f.onsubmit=async e=>{e.preventDefault();if(!window.confirm(action+' access for '+u.email+'?'))return;b.disabled=true;const password=pw.value;pw.value='';try{await api.userAccess(u.uid,{action,password});await loadUsers();}catch(e){userMsg.textContent=e.message;}finally{b.disabled=false;}};
    }
    previous.disabled=userOffset===0;following.disabled=!data.more;
   }catch(e){userMsg.textContent=e.message;}finally{search.disabled=false;}
  }
  searchForm.onsubmit=e=>{e.preventDefault();loadedQuery=query.value.trim();loadedState=state.value;userOffset=0;loadUsers();};
  previous.onclick=()=>{userOffset=Math.max(0,userOffset-50);loadUsers();};following.onclick=()=>{userOffset+=50;loadUsers();};
  const betaPanel=el('section','');betaPanel.className='panel';el('h2','Private beta access',betaPanel);
  el('p','Invite-only mode restricts new sign-ups, not existing accounts. Each code works once and expires after seven days. Share codes privately.',betaPanel).className='muted';
  const toggle=el('input','',el('label','Require a beta invitation ',betaPanel));toggle.type='checkbox';toggle.disabled=true;
  const apply=el('button','Save access mode',betaPanel);apply.type='button';apply.disabled=true;
  const issue=el('button','Generate single-use invite',betaPanel);issue.type='button';
  const revoke=el('button','Revoke all unused invites',betaPanel);revoke.type='button';revoke.className='secondary';
  const betaStatus=el('p','',betaPanel);betaStatus.setAttribute('role','status');
  const secretBox=el('div','',betaPanel);secretBox.hidden=true;
  const secret=el('p','',secretBox);secret.className='result';
  const copy=el('button','Copy invitation',secretBox);copy.type='button';
  const clear=el('button','Hide invitation',secretBox);clear.type='button';
  clear.onclick=()=>{secret.textContent='';secretBox.hidden=true;};
  copy.onclick=async()=>{try{await navigator.clipboard.writeText(secret.textContent);betaStatus.textContent='Invitation copied.';}catch{betaStatus.textContent='Select and copy the displayed code manually.';}};
  function betaRender(b){toggle.checked=b.invite_only;toggle.disabled=false;apply.disabled=false;betaStatus.textContent=(b.invite_only?'Invite-only':'Open registration')+' · '+b.active_invites+' unused invitations';}
  try{betaRender(await api.betaSettings());}catch(e){betaStatus.textContent=e.message;}
  apply.onclick=async()=>{apply.disabled=true;try{betaRender(await api.betaUpdate({invite_only:toggle.checked}));}catch(e){betaStatus.textContent=e.message;}finally{apply.disabled=false;}};
  issue.onclick=async()=>{issue.disabled=true;clear.onclick();try{const r=await api.betaInvite();secret.textContent=r.code;secretBox.hidden=false;betaStatus.textContent='Copy this code now. Expires '+new Date(r.expires*1000).toLocaleString('en-GB')+'. It will not be displayed again.';}catch(e){betaStatus.textContent=e.message;}finally{issue.disabled=false;}};
  revoke.onclick=async()=>{if(!window.confirm('Revoke every unused beta invitation?'))return;revoke.disabled=true;try{await api.betaRevoke();clear.onclick();betaRender(await api.betaSettings());}catch(e){betaStatus.textContent=e.message;}finally{revoke.disabled=false;}};
  const inbox=el('section','');inbox.className='panel';el('h2','Beta feedback inbox',inbox);
  el('p','Reports are user-submitted and unverified. Review before acting. No email replies or attachments are sent.',inbox).className='muted';
  const filter=el('select','',el('label','Report status',inbox));
  for(const v of ['new','reviewing','resolved','all']){const option=el('option',v,filter);option.value=v;}
  const load=el('button','Load reports',inbox);load.type='button';
  const summary=el('p','',inbox);summary.setAttribute('role','status');
  const listing=el('div','',inbox);
  const prev=el('button','Previous page',inbox),next=el('button','Next page',inbox);prev.type=next.type='button';prev.disabled=next.disabled=true;
  let offset=0;
  async function loadReports(){
   load.disabled=prev.disabled=next.disabled=true;listing.replaceChildren();summary.textContent='Loading…';
   try{
    const d=await api.feedbackList(filter.value,offset);
    summary.textContent='New: '+(d.counts.new||0)+' · Reviewing: '+(d.counts.reviewing||0)+' · Resolved: '+(d.counts.resolved||0);
    if(!d.items.length)el('p','No reports on this page.',listing);
    for(const r of d.items){
     const card=el('article','',listing);card.className='panel';
     el('h3',r.title,card);el('p',r.category+' · '+new Date(r.created*1000).toLocaleString('en-GB'),card).className='muted';
     el('p',r.message,card).className='result';
     const select=el('select','',el('label','Status',card));for(const v of ['new','reviewing','resolved']){const opt=el('option',v,select);opt.value=v;}select.value=r.status;
     const save=el('button','Update status',card);save.type='button';
     save.onclick=async()=>{save.disabled=true;try{await api.feedbackUpdate(r.id,select.value);await loadReports();}catch(e){summary.textContent=e.message;}finally{save.disabled=false;}};
    }
    prev.disabled=offset===0;next.disabled=!d.more;
   }catch(e){summary.textContent=e.message;}finally{load.disabled=false;}
  }
  load.onclick=()=>{offset=0;loadReports();};filter.onchange=load.onclick;
  prev.onclick=()=>{offset=Math.max(0,offset-50);loadReports();};next.onclick=()=>{offset+=50;loadReports();};
  el('h2','Advertising & monetisation');el('p','Local test previews for eligible Free accounts, including non-administrators. Live providers, rewards, and reporting are not connected. No test impressions or earnings are recorded.');el('p','Reporting: '+start+' to '+end+'. '+d.coverage);
  const form=el('form','');
  function field(label,value,onChange,range){const row=el('p','',form), l=el('label',label+' ',row), input=el('input','',l);input.type=range?'number':'checkbox';if(range){input.min=range[0];input.max=range[1];input.value=value;}else input.checked=value;input.addEventListener('change',()=>onChange(range?Number(input.value):input.checked));}
  field('Enable advertising globally',config.enabled,v=>config.enabled=v);
  for(const [key,label] of Object.entries({deal_feed:'Deal Finder native',home_banner:'Home banner',saved_banner:'Saved deals banner',rewarded:'Rewarded scans (future provider; disabled at runtime)'}))field(label,config.placements[key],v=>config.placements[key]=v);
  field('Genuine listings per ad',config.feed_every,v=>config.feed_every=v,[5,100]);field('Banner cooldown (seconds)',config.banner_cooldown,v=>config.banner_cooldown=v,[60,3600]);field('Daily rewarded scan cap',config.rewarded_limit,v=>config.rewarded_limit=v,[0,2]);
  const mode=el('select','',el('label','Ad environment ',form));for(const v of ['test']){const option=el('option',v,mode);option.value=v;}mode.value='test';config.mode='test';mode.onchange=()=>config.mode=mode.value;
  const submit=el('button','Save settings',form);submit.type='submit';const msg=el('p','',form);msg.setAttribute('role','status');
  form.onsubmit=async e=>{e.preventDefault();submit.disabled=true;try{await api.adminUpdate(config);msg.textContent='Settings saved.';}catch(e){msg.textContent='Not saved. '+(e.message||'Check access and settings.');}finally{submit.disabled=false;}};
  el('h2','AI scanner controls');
  el('p','Cloudflare: '+(d.scanner.provider_ready?'Configured':'Not configured')+'. Today (UTC): '+d.scanner.attempted+' / '+d.scanner.daily_cap+' attempted provider calls. This is a request limit, not a guaranteed provider spending cap.');
  const sf=el('form',''), beta=el('input','',el('label','Enable scanner beta for verified email accounts ',sf));beta.type='checkbox';beta.checked=d.scanner.beta;
  const cap=el('input','',el('label','Shared daily request cap (including administrators) ',sf));cap.type='number';cap.min=1;cap.max=200;cap.required=true;cap.value=d.scanner.daily_cap;
  const save=el('button','Save scanner settings',sf);save.type='submit';const sm=el('p','',sf);sm.setAttribute('role','status');
  sf.onsubmit=async e=>{e.preventDefault();save.disabled=true;try{await api.scannerUpdate({beta:beta.checked,daily_cap:Number(cap.value)});sm.textContent='Scanner settings saved.';}catch(e){sm.textContent=e.message;}finally{save.disabled=false;}};
  el('h2','Revenue and usage');const money=v=>v==null?'Not available':new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP'}).format(v/100);const pct=v=>v==null?'Not available':(100*v).toFixed(1)+'%';const m=d.metrics;
  for(const [name,value] of Object.entries({'Ad impressions':m.impressions??'Not available','Reported ad revenue':money(m.ad_revenue),'Reported subscription revenue':money(m.subscription_revenue),'Combined reported revenue':money(d.combined_reported_revenue),'Active Free (30 days)':d.active_free_30d,'Active paying-plan Pro (30 days)':d.active_pro_30d,'Active administrators (complimentary Pro, 30 days)':d.active_admin_30d,'Active Pro share':pct(d.active_pro_share),'Lifetime Free-to-Pro conversion':pct(d.lifetime_free_to_pro_conversion),'Reported revenue per active user (30-day denominator)':money(d.reported_revenue_per_active_user),'AI processing cost':money(m.ai_cost),'Advertising cost':money(m.ad_cost),'Reported revenue minus AI and advertising costs':money([d.combined_reported_revenue,m.ai_cost,m.ad_cost].some(v=>v==null)?null:d.combined_reported_revenue-m.ai_cost-m.ad_cost)}))el('p',name+': '+value);
}
