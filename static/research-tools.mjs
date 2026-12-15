import {todayUK} from './business-tools.mjs';
const DAY=86400000;
export function evidenceAge(snapshot,now=new Date()){
 const today=todayUK(now);
 const ages=snapshot.comparables.map(r=>Math.round((Date.parse(today)-Date.parse(r.date))/DAY));
 return {oldest:Math.max(...ages),newest:Math.min(...ages),stale:ages.some(a=>a>90||a<0)};
}
export function purchasePlan({offer,low,mid,high,fees,shipping,reserve,goal,budget,quantity}){
 const vals=[offer,low,mid,high,fees,shipping,reserve,goal,budget,quantity];
 if(!vals.every(Number.isSafeInteger)||vals.some(v=>v<0)||quantity<1||quantity>200||low>mid||mid>high||vals.slice(0,-1).some(v=>v>100000000))throw Error('Enter valid figures and ordered low / middle / high prices.');
 const extra=fees+shipping+reserve,unitCost=offer+extra;
 const maxBuy=low-extra-goal;
 // Capital deliberately reserves all entered costs for each unit, including selling fees.
 return {unitCost,lowProfit:low-unitCost,midProfit:mid-unitCost,highProfit:high-unitCost,
   safeOffer:maxBuy<0?null:maxBuy,offers:[0.8,0.9,1].map(p=>maxBuy<0?null:Math.floor(maxBuy*p)),
   affordable:unitCost?Math.floor(budget/unitCost):null,capital:quantity*unitCost,
   budgetLeft:budget-quantity*unitCost,batchLow:quantity*(low-unitCost),batchMid:quantity*(mid-unitCost),batchHigh:quantity*(high-unitCost)};
}
export function showEvidence(root,v,money){
 const s=v.statistics;if(!s)return;
 const el=(tag,t)=>{const n=document.createElement(tag);n.textContent=t;root.append(n);return n;};
 el('h3','Comparable evidence details');
 for(const t of ['Average sold price: '+money(s.mean),'Middle 50% of entered prices (interpolated quartiles): '+money(s.q1)+' – '+money(s.q3)+' · IQR '+money(s.iqr),'Full observed price spread: '+money(s.spread)+' ('+s.spread_pct+'% of median)','Evidence age when calculated: '+s.newest_age+'–'+s.oldest_age+' days · '+s.recent_count+' within 30 days'])el('p',t);
 if(s.small_sample)el('p','Small sample: fewer than five comparable sales. Check more evidence before relying on the estimate.').className='muted';
 el('p','Descriptive statistics only. No confidence probability or verified market data.').className='muted';
}
export function mountResearch(root,api,money,notice,restore){
 root.replaceChildren();const el=(tag,text,p=root)=>{const n=document.createElement(tag);n.textContent=text;p.append(n);return n;};
 let rows=[],chosen=new Set(),sequence=0;
 const q=el('input','',el('label','Search saved research',root));q.type='search';q.maxLength=150;
 const sort=el('select','',el('label','Sort',root));for(const [v,t] of [['recent','Newest saved'],['oldest','Oldest saved'],['profit','Highest estimated profit'],['title','Product name']]){const o=el('option',t,sort);o.value=v;}
 const refresh=el('button','Refresh saved research');refresh.type='button';refresh.className='secondary';
 const summary=el('p','');summary.setAttribute('role','status');const comparison=el('div','');const listing=el('div','');
 function compare(){
  comparison.replaceChildren();const selected=rows.filter(r=>chosen.has(r.id));
  if(selected.length!==2){el('p','Select two saved snapshots to compare.',comparison);return;}
  const [a,b]=selected;el('h3','Snapshot comparison',comparison);
  if(a.title.trim().toLowerCase()!==b.title.trim().toLowerCase())el('p','Different product names: these figures may not be comparable.',comparison).className='muted';
  for(const r of selected){el('p',r.title+' · '+r.as_of+' · median '+money(r.result.median)+' · estimated profit '+money(r.result.profit),comparison);}
  el('p','Difference (second displayed snapshot minus first): median '+money(b.result.median-a.result.median)+' · estimated profit '+money(b.result.profit-a.result.profit),comparison);
  el('p','Different costs or evidence may explain differences; this is not a market price trend.',comparison).className='muted';
 }
 function render(){
  listing.replaceChildren();const query=q.value.trim().toLowerCase();
  const filtered=rows.filter(r=>r.title.toLowerCase().includes(query)).sort((a,b)=>({recent:()=>b.created-a.created,oldest:()=>a.created-b.created,profit:()=>b.result.profit-a.result.profit,title:()=>a.title.localeCompare(b.title,'en-GB')}[sort.value])());
  summary.textContent=filtered.length+' of '+rows.length+' saved snapshots';compare();
  for(const r of filtered){
   const a=el('article','',listing);a.className='panel';el('h3',r.title,a);const age=evidenceAge(r);
   el('p',r.as_of+' · '+r.result.count+' comparable sales · median '+money(r.result.median)+' · estimated profit '+money(r.result.profit),a);
   if(age.stale)el('p','Some evidence is now outside the 90-day research window. Refresh before relying on it.',a).className='muted';
   const check=el('input','',el('label','Select for comparison',a));check.type='checkbox';check.checked=chosen.has(r.id);
   check.onchange=()=>{if(check.checked&&chosen.size>=2){check.checked=false;notice('Select at most two snapshots.');return;}if(check.checked)chosen.add(r.id);else chosen.delete(r.id);compare();};
   const details=el('details','',a);el('summary','View saved comparable evidence',details);
   for(const c of r.comparables){const line=el('p',c.date+' · '+money(c.price)+' · ',details);const link=el('a','Open listing',line);link.href=c.url;link.target='_blank';link.rel='noopener noreferrer';}
   showEvidence(details,r.result,money);
   const load=el('button','Reuse research inputs',a);load.type='button';load.className='secondary';load.onclick=()=>restore(r);
   const download=el('button','Download snapshot JSON',a);download.type='button';download.className='secondary';download.onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='flipfinder-research-'+r.id+'.json';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);};
   const del=el('button','Delete snapshot',a);del.type='button';del.className='secondary';del.onclick=async()=>{if(!window.confirm('Delete this saved research snapshot?'))return;del.disabled=true;try{await api('research/'+r.id,'DELETE');chosen.delete(r.id);await loadRows();}catch(e){notice(e.message);}finally{del.disabled=false;}};
  }
 }
 async function loadRows(){const seq=++sequence;refresh.disabled=true;try{const next=await api('research');if(seq!==sequence)return;rows=next;chosen=new Set([...chosen].filter(id=>rows.some(r=>r.id===id)));render();}catch(e){notice(e.message);}finally{if(seq===sequence)refresh.disabled=false;}}
 q.oninput=sort.onchange=render;refresh.onclick=loadRows;loadRows();
 return loadRows;
}
export function mountPlanner(root,money){
 const el=(tag,text,p=root)=>{const n=document.createElement(tag);n.textContent=text;p.append(n);return n;};
 const form=el('form',''),fields={};
 for(const [key,label,value] of [['offer','Proposed purchase price (£)','50'],['low','Low resale assumption (£)','80'],['mid','Middle resale assumption (£)','100'],['high','High resale assumption (£)','120'],['fees','Expected selling fees (£)','10'],['shipping','Shipping and other costs (£)','5'],['reserve','Repair / contingency allowance per unit (£)','5'],['goal','Desired profit per unit at low resale (£)','10'],['budget','Available batch budget (£)','200'],['quantity','Identical units to plan','2']]){
  const n=el('input','',el('label',label,form));n.type='number';n.min=key==='quantity'?1:0;n.max=key==='quantity'?200:1000000;n.step=key==='quantity'?1:.01;n.value=value;n.required=true;fields[key]=n;
 }
 const result=el('div','',form);result.setAttribute('role','status');
 function calc(){
  result.replaceChildren();if(!form.checkValidity()){el('p','Enter valid figures.',result);return;}
  try{const d=purchasePlan(Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,Math.round(Number(n.value)*(k==='quantity'?1:100))])));
   for(const [k,v] of [['Cost allowance per unit',money(d.unitCost)],['Low / middle / high estimated profit per unit',[d.lowProfit,d.midProfit,d.highProfit].map(money).join(' / ')],['Maximum offer meeting target at low resale',d.safeOffer===null?'Not achievable':money(d.safeOffer)],['Illustrative offer ladder (80%, 90%, 100% of ceiling)',d.safeOffer===null?'Not achievable':d.offers.map(money).join(' / ')],['Affordable units at entered budget',d.affordable===null?'No positive cost entered':d.affordable],['Capital allowance for planned batch',money(d.capital)],['Budget after planned batch',money(d.budgetLeft)],['Batch low / middle / high estimated profit',[d.batchLow,d.batchMid,d.batchHigh].map(money).join(' / ')]])el('p',k+': '+v,result);
  }catch(e){el('p',e.message,result);}
 }
 form.oninput=calc;form.onsubmit=e=>{e.preventDefault();calc();};calc();
}
