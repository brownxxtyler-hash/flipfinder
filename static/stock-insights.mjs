import {monthKey,summariseSales} from './analytics.mjs';
const DAY=86400;
const valid=t=>Number.isFinite(t)&&t>0;
export function holdingDays(start,end){
 return valid(start)&&valid(end)&&end>=start?Math.floor((end-start)/DAY):null;
}
const cost=r=>r.actual_cost+r.actual_fees+r.actual_shipping;
export function stockInsights(rows,months=6,now=new Date(),threshold=30){
 if(![15,30,60,90].includes(threshold))throw new Error('Invalid stock age threshold');
 const keys=new Set(summariseSales(rows,months,now).buckets.map(b=>b.key)),end=now.getTime()/1000;
 const stock=[],sold=[],categories=new Map();
 for(const r of rows){
  const name=r.category||'Uncategorised';
  if(r.stage==='purchased'){
   stock.push({id:r.id,title:r.title,category:name,days:holdingDays(r.purchased_at,end),cost:cost(r)});
  }else if(r.stage==='sold'&&valid(r.sold_at)&&r.sold_at<=end&&keys.has(monthKey(new Date(r.sold_at*1000)))){
   const c=cost(r),profit=r.actual_resale-c,days=holdingDays(r.purchased_at,r.sold_at);
   sold.push({days,cost:c,profit});
   const entry=categories.get(name)||{name,sales:0,revenue:0,cost:0,profit:0};
   entry.sales++;entry.revenue+=r.actual_resale;entry.cost+=c;entry.profit+=profit;categories.set(name,entry);
  }
 }
 const buckets=[{label:'0–14 days',count:0,cost:0},{label:'15–29 days',count:0,cost:0},{label:'30–59 days',count:0,cost:0},{label:'60–89 days',count:0,cost:0},{label:'90+ days',count:0,cost:0},{label:'Unknown age',count:0,cost:0}];
 for(const r of stock){const i=r.days===null?5:r.days<15?0:r.days<30?1:r.days<60?2:r.days<90?3:4;buckets[i].count++;buckets[i].cost+=r.cost;}
 const slow=stock.filter(r=>r.days!==null&&r.days>=threshold).sort((a,b)=>b.days-a.days||b.cost-a.cost);
 const durations=sold.map(r=>r.days).filter(v=>v!==null).sort((a,b)=>a-b);
 const n=durations.length,median=n?(durations[Math.floor((n-1)/2)]+durations[Math.floor(n/2)])/2:null;
 const totalCost=stock.reduce((s,r)=>s+r.cost,0),slowCost=slow.reduce((s,r)=>s+r.cost,0);
 return {stockCount:stock.length,totalCost,slowCount:slow.length,slowCost,slowShare:totalCost?100*slowCost/totalCost:null,buckets,slow,undatedStock:stock.filter(r=>r.days===null).length,sales:sold.length,datedSales:n,averageDays:n?durations.reduce((a,b)=>a+b,0)/n:null,medianDays:median,categories:[...categories.values()].sort((a,b)=>b.profit-a.profit||a.name.localeCompare(b.name,'en-GB'))};
}
export function renderStockInsights(root,rows,months,money,threshold=30,now=new Date()){
 const d=stockInsights(rows,months,now,threshold);root.replaceChildren();
 const el=(tag,text,parent=root)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;};
 const section=title=>{const a=el('article','');a.className='panel';el('h2',title,a);return a;};
 const age=section('Stock age — current purchased inventory');
 if(!d.stockCount)el('p','No purchased items currently recorded.',age);
 for(const b of d.buckets){const r=el('p',b.label+': '+b.count+' item(s) · '+money(b.cost),age);if(!b.count)r.className='muted';}
 const speed=section('Time to sell — selected reporting period');
 el('p',d.datedSales?d.averageDays.toFixed(1)+' days average · '+d.medianDays.toFixed(1)+' days median':'No completed sales with valid purchase and sale dates.',speed);
 el('p',d.datedSales+' of '+d.sales+' sales have usable dates. This measures recorded holding time, not an accounting inventory turnover ratio.',speed).className='muted';
 const cat=section('Category performance — selected reporting period');
 if(!d.categories.length)el('p','No completed sales in this period.',cat);
 for(const c of d.categories){const card=el('div','',cat);el('strong',c.name,card);el('p',c.sales+' sold · '+money(c.revenue)+' revenue · '+money(c.profit)+' realised profit · '+(c.cost?(100*c.profit/c.cost).toFixed(1)+'% ROI':'ROI unavailable'),card);}
 const capital=section('Stock cost exposure — all purchased items');
 el('strong',money(d.totalCost),capital).className='big';
 el('p',money(d.slowCost)+' in stock aged '+threshold+'+ days'+(d.slowShare===null?'':' ('+d.slowShare.toFixed(1)+'% of entered stock costs)'),capital);
 if(d.undatedStock)el('p',d.undatedStock+' item(s) have unknown age and are excluded from the age threshold.',capital).className='muted';
 const actions=section('Inventory review list');
 el('p','Review stock held for '+threshold+' days or more. Check current comparable prices and listing condition before deciding whether to change anything.',actions).className='muted';
 if(!d.slow.length)el('p','No recorded stock meets this age threshold.',actions);
 for(const r of d.slow){el('p',r.title+' · '+r.days+' days · '+money(r.cost)+' entered costs',actions);}
 el('p','Age is elapsed full days since the purchase or sale was first recorded in FlipFinder. Historical category totals use current categories. All figures are user-entered, not market forecasts.',root).className='muted';
}
