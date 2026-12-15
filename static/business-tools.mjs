import {monthKey,summariseSales} from './analytics.mjs';
import {holdingDays} from './stock-insights.mjs';
export const conditions=['Unknown','New','Like new','Good','Fair','For parts'];
export const channels=['Unspecified','eBay','Vinted','Facebook Marketplace','Gumtree','Depop','Other'];
export const listingStatuses=['Not listed','Draft','Listed','Ended'];
const ukDate=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',year:'numeric',month:'2-digit',day:'2-digit'});
export function todayUK(now=new Date()){const p=ukDate.formatToParts(now);return ['year','month','day'].map(k=>p.find(x=>x.type===k).value).join('-');}
export function pricePlan(cost,shipping,fixed,rateBps,goal){
 if(![cost,shipping,fixed,rateBps,goal].every(Number.isSafeInteger)||Math.min(cost,shipping,fixed,rateBps,goal)<0||rateBps>=10000)throw Error('Enter valid non-negative figures and a fee below 100%.');
 const base=cost+shipping+fixed;
 const minimum=n=>Math.ceil(n*10000/(10000-rateBps));
 return {breakEven:minimum(base),targetPrice:minimum(base+goal)};
}
export function shippingScenario(price,cost,fixed,rateBps,shipping){
 pricePlan(cost,shipping,fixed,rateBps,0);
 if(!Number.isSafeInteger(price)||price<0)throw Error('Enter a valid sale price.');
 return price-cost-fixed-Math.ceil(price*rateBps/10000)-shipping;
}
export function readiness(r){
 const d=r.details||{};
 return [{label:'Listing title',done:!!d.listing_title},{label:'Description',done:!!d.listing_description},{label:'Condition recorded',done:!!d.condition&&d.condition!=='Unknown'},{label:'Marketplace chosen',done:!!d.channel&&d.channel!=='Unspecified'},{label:'Estimated sale price entered',done:r.resale>0}];
}
export function businessSummary(rows,months,now=new Date()){
 const keys=new Set(summariseSales(rows,months,now).buckets.map(b=>b.key)),end=now.getTime()/1000,today=todayUK(now);
 const period=t=>Number.isFinite(t)&&t>0&&t<=end&&keys.has(monthKey(new Date(t*1000)));
 const byChannel=new Map(),purchases=new Map([...keys].map(k=>[k,{month:k,count:0,spend:0}]));
 let estimated=0,actual=0,sales=0,profitForDays=0,days=0,dated=0,positive=0;
 const due=[],unlisted=[],listed=[];
 for(const r of rows){
  const d=r.details||{};
  if(['purchased','sold'].includes(r.stage)&&period(r.purchased_at)){
   const b=purchases.get(monthKey(new Date(r.purchased_at*1000)));b.count++;b.spend+=r.actual_cost;
  }
  if(r.stage==='sold'&&period(r.sold_at)){
   const c=r.actual_cost+r.actual_fees+r.actual_shipping,p=r.actual_resale-c;
   const key=d.channel||'Unspecified',b=byChannel.get(key)||{channel:key,sales:0,revenue:0,profit:0};
   b.sales++;b.revenue+=r.actual_resale;b.profit+=p;byChannel.set(key,b);
   estimated+=r.profit;actual+=p;sales++;if(p>0)positive++;
   const held=holdingDays(r.purchased_at,r.sold_at);
   if(held!==null){profitForDays+=p;days+=Math.max(1,held);dated++;}
  }
  if(r.stage!=='sold'){
   if(d.review_date&&d.review_date<=today)due.push({title:r.title,date:d.review_date});
   if(r.stage==='purchased'&&d.listing_status!=='Listed')unlisted.push({title:r.title,ready:readiness(r).filter(x=>x.done).length});
   if(d.listing_status==='Listed')listed.push({title:r.title,date:d.listed_date||'Not recorded'});
  }
 }
 return {channels:[...byChannel.values()].sort((a,b)=>b.profit-a.profit),purchases:[...purchases.values()],estimated,actual,sales,positive,variance:actual-estimated,profitPerDay:days?Math.round(profitForDays/days):null,dated,due:due.sort((a,b)=>a.date.localeCompare(b.date)),unlisted,listed};
}
export function renderBusinessTools(root,rows,months,money){
 const d=businessSummary(rows,months);root.replaceChildren();
 const el=(tag,text,parent=root)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
 const section=title=>{const a=el('article','');a.className='panel';el('h2',title,a);return a;};
 const channel=section('Marketplace sales — selected period');if(!d.channels.length)el('p','No recorded sales in this period.',channel);
 for(const c of d.channels)el('p',c.channel+' · '+c.sales+' sales · '+money(c.revenue)+' revenue · '+money(c.profit)+' realised profit',channel);
 const variance=section('Estimated vs actual profit — selected period');el('p',d.sales?money(d.estimated)+' estimated · '+money(d.actual)+' realised · '+money(d.variance)+' difference':'No sales to compare.',variance);
 if(d.sales)el('p',d.positive+' of '+d.sales+' sales made a recorded profit.',variance);
 const purchases=section('Purchase spend by recorded month');for(const b of d.purchases)el('p',b.month+' · '+b.count+' purchases · '+money(b.spend),purchases);
 el('p','Purchase price only, excluding fees/shipping; sold items are included. Deleting records changes the totals.',purchases).className='muted';
 const speed=section('Profit per recorded holding day');el('p',d.profitPerDay===null?'No sales with valid holding dates.':money(d.profitPerDay)+' per holding day across '+d.dated+' sales',speed);el('p','Total realised profit divided by summed full holding days, minimum one day per sale; not income per calendar day.',speed).className='muted';
 const review=section('Listing and review queue');el('p',d.due.length+' due or overdue reviews · '+d.unlisted.length+' purchased items not marked listed · '+d.listed.length+' unsold items marked listed',review);
 for(const r of d.due)el('p','Review '+r.title+' · '+r.date,review);
 for(const r of d.unlisted)el('p','Prepare '+r.title+' · '+r.ready+'/5 draft checks',review);
 for(const r of d.listed)el('p','Listed: '+r.title+' · '+r.date,review);
 el('p','All listing and marketplace information is manually entered. No external listings are created or checked.',review).className='muted';
}
export function mountItemDetails(parent,row,api,refresh,notice,money){
 const el=(tag,text,p=parent)=>{const n=document.createElement(tag);n.textContent=text;p.append(n);return n;};
 const d=row.details||{};
 if(d.sku||d.condition||d.channel)el('p',[d.sku?'SKU '+d.sku:'',d.condition,d.channel,d.listing_status].filter(Boolean).join(' · ')).className='muted';
 const box=el('details','');el('summary','Product details & listing draft',box);const f=el('form','',box);
 function input(key,label,type,max){const n=el(type==='textarea'?'textarea':'input','',el('label',label,f));if(type!=='textarea')n.type=type;n.name=key;if(max)n.maxLength=max;n.value=d[key]||'';return n;}
 function select(key,label,options){const n=el('select','',el('label',label,f));n.name=key;for(const v of options){const o=el('option',v,n);o.value=v;}n.value=d[key]||options[0];return n;}
 input('notes','Private notes','textarea',1000);input('tags','Tags (comma-separated)','text',200);
 select('condition','Condition',conditions);select('channel','Marketplace (planned or actual)',channels);
 input('sku','Internal stock reference / SKU','text',60);input('location','Storage location (avoid private addresses)','text',120);
 select('listing_status','Listing status',listingStatuses);input('listed_date','Date listed (optional)','date');input('review_date','Review date (optional)','date');
 input('listing_title','Listing title','text',160);input('listing_description','Listing description','textarea',2000);
 const progress=el('p','',f);progress.className='muted';
 function draftProgress(){const r={...row,details:Object.fromEntries(new FormData(f))};const checks=readiness(r);progress.textContent=checks.filter(x=>x.done).length+'/5 listing preparation checks: '+checks.filter(x=>!x.done).map(x=>x.label).join(', ');}
 f.oninput=draftProgress;draftProgress();
 const save=el('button','Save product details',f);save.type='submit';
 f.onsubmit=async e=>{e.preventDefault();save.disabled=true;try{await api('items/'+row.id+'/details','PUT',Object.fromEntries(new FormData(f)));await refresh();notice('Product details saved.');}catch(e){notice(e.message);}finally{save.disabled=false;}};
 const copy=el('button','Copy listing draft',box);copy.type='button';copy.className='secondary';copy.onclick=async()=>{try{await navigator.clipboard.writeText(f.elements.listing_title.value+'\n\n'+f.elements.listing_description.value);notice('Draft copied. Nothing published.');}catch{notice('Copy the draft fields manually.');}};
 el('p','Drafts are private. Check condition, accuracy and marketplace rules before publishing.',box).className='muted';
 const tools=el('details','');el('summary','Listing price & shipping scenarios',tools);
 const form=el('form','',tools);
 function amount(label,value,max=1000000){const n=el('input','',el('label',label,form));n.type='number';n.min=0;n.max=max;n.step='0.01';n.required=true;n.value=value;return n;}
 const purchase=amount('Purchase cost (£)',((row.actual_cost??row.cost)/100).toFixed(2));
 const sale=amount('Planned sale price (£)',(row.resale/100).toFixed(2));
 const fixed=amount('Fixed fees (£)',(row.fees/100).toFixed(2));const rate=amount('Percentage fee (%)','0',99.99);
 const ship=amount('Shipping / other costs (£)',(row.shipping/100).toFixed(2)),alternative=amount('Alternative shipping / other costs (£)',(row.shipping/100).toFixed(2)),goal=amount('Desired profit (£)','20');
 const result=el('p','',form);result.setAttribute('role','status');
 const p=n=>Math.round(Number(n.value)*100);
 const calc=()=>{if(!form.checkValidity()){result.textContent='Enter valid amounts.';return;}try{const a=pricePlan(p(purchase),p(ship),p(fixed),p(rate),p(goal));result.textContent='Break-even '+money(a.breakEven)+' · Target price '+money(a.targetPrice)+' · Estimated profit at planned price '+money(shippingScenario(p(sale),p(purchase),p(fixed),p(rate),p(ship)))+' · Alternative shipping profit '+money(shippingScenario(p(sale),p(purchase),p(fixed),p(rate),p(alternative)));}catch(e){result.textContent=e.message;}};
 form.onsubmit=e=>{e.preventDefault();calc();};form.oninput=calc;calc();
 el('p','Enter actual fee assumptions; percentage fee rounded up to a penny. No marketplace fee data or sale forecast. These calculations do not change saved financial figures.',tools).className='muted';
}
