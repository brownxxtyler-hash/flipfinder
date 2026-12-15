// Mount only on an authenticated administrator route; backend rechecks every call.
export async function mountAdmin(root, api, start, end) {
  const d=await api.adminDashboard(start,end);
  const config=structuredClone(d.config);
  const el=(tag,text,parent=root)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
  root.replaceChildren();el('h1','Advertising & monetisation');el('p','Local test previews for eligible Free accounts, including non-administrators. Live providers, rewards, and reporting are not connected. No test impressions or earnings are recorded.');el('p','Reporting: '+start+' to '+end+'. '+d.coverage);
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
