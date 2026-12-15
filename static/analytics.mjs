// Local aggregation of authenticated, user-entered inventory records.
const monthFormat=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',year:'numeric',month:'2-digit'});
export function monthKey(date){
 const parts=monthFormat.formatToParts(date);
 return parts.find(p=>p.type==='year').value+'-'+parts.find(p=>p.type==='month').value;
}
export function summariseSales(rows,months=6,now=new Date()){
 if(![3,6,12].includes(months))throw new Error('Invalid reporting period');
 const [year,month]=monthKey(now).split('-').map(Number);
 const buckets=Array.from({length:months},(_,i)=>{
  const d=new Date(Date.UTC(year,month-1-months+1+i,15));
  return {key:d.toISOString().slice(0,7),label:new Intl.DateTimeFormat('en-GB',{timeZone:'UTC',month:'short',year:'2-digit'}).format(d),sales:0,revenue:0,cost:0,profit:0};
 });
 const byMonth=new Map(buckets.map(b=>[b.key,b]));
 let stock=0,stockCount=0,watching=0,undated=0;
 const sales=[];
 for(const row of rows){
  if(row.stage==='watching'){watching++;continue;}
  if(row.stage==='purchased'){stock+=row.actual_cost+row.actual_fees+row.actual_shipping;stockCount++;continue;}
  if(row.stage!=='sold')continue;
  if(!Number.isFinite(row.sold_at)||row.sold_at<=0){undated++;continue;}
  const date=new Date(row.sold_at*1000);
  if(!Number.isFinite(date.getTime())){undated++;continue;}
  if(date>now)continue;
  const b=byMonth.get(monthKey(date));if(!b)continue;
  const cost=row.actual_cost+row.actual_fees+row.actual_shipping,profit=row.actual_resale-cost;
  b.sales++;b.revenue+=row.actual_resale;b.cost+=cost;b.profit+=profit;
  sales.push({title:row.title,profit,date:row.sold_at});
 }
 const totals=buckets.reduce((t,b)=>({sales:t.sales+b.sales,revenue:t.revenue+b.revenue,cost:t.cost+b.cost,profit:t.profit+b.profit}),{sales:0,revenue:0,cost:0,profit:0});
 return {...totals,buckets,stock,stockCount,watching,undated,average:totals.sales?Math.round(totals.profit/totals.sales):null,roi:totals.cost?100*totals.profit/totals.cost:null,margin:totals.revenue?100*totals.profit/totals.revenue:null,topSales:sales.sort((a,b)=>b.profit-a.profit).slice(0,5)};
}

export function renderAnalytics(root,rows,months,money){
 const d=summariseSales(rows,months);
 root.replaceChildren();
 const el=(tag,content,parent=root)=>{const n=document.createElement(tag);n.textContent=content;parent.append(n);return n;};
 const stats=el('div','');stats.className='cards';
 const pct=n=>n==null?'Not available':n.toFixed(1)+'%';
 for(const [label,value] of [['Recorded sales revenue',money(d.revenue)],['Recorded costs',money(d.cost)],['Realised profit',money(d.profit)],['Completed sales',String(d.sales)],['Average profit per sale',d.average==null?'Not available':money(d.average)],['ROI on sold items',pct(d.roi)],['Profit margin',pct(d.margin)]]){
  const card=el('article','',stats);card.className='panel';el('p',label,card).className='muted';el('strong',value,card).className='big';
 }
 const chart=el('article','');chart.className='panel';el('h2','Monthly realised profit',chart);
 if(!d.sales)el('p','No recorded sales in this period. Record a sale in Saved to begin.',chart);
 const max=Math.max(1,...d.buckets.map(b=>Math.abs(b.profit)));
 for(const b of d.buckets){
  const line=el('div','',chart);line.className='analytics-line';
  el('span',b.label,line);
  const track=el('div','',line);track.className='analytics-track';track.setAttribute('aria-hidden','true');
  const bar=el('div','',track);bar.className='analytics-bar '+(b.profit<0?'negative':'positive');
  bar.style.width=(50*Math.abs(b.profit)/max)+'%';
  el('strong',money(b.profit),line);
 }
 el('p','Losses extend left of zero; profits extend right. Months without sales show £0.',chart).className='muted';
 const table=el('table','',chart);table.className='analytics-table';const caption=el('caption','Monthly breakdown',table);caption.className='muted';
 const hr=el('tr','',el('thead','',table));for(const label of ['Month','Sales','Revenue','Costs','Profit']){const th=el('th',label,hr);th.scope='col';}
 const body=el('tbody','',table);
 for(const b of d.buckets){const tr=el('tr','',body);for(const value of [b.label,String(b.sales),money(b.revenue),money(b.cost),money(b.profit)])el('td',value,tr);}
 const stock=el('article','');stock.className='panel';el('h2','Current stock (all dates)',stock);el('p',money(d.stock)+' invested across '+d.stockCount+' purchased items.',stock);el('p',d.watching+' opportunities still being watched.',stock);
 const best=el('article','');best.className='panel';el('h2','Highest recorded profit per sale',best);
 if(!d.topSales.length)el('p','No sales in this period.',best);
 for(const row of d.topSales)el('p',row.title+' · '+money(row.profit),best);
 if(d.undated)el('p',d.undated+' sold record(s) have no valid recorded date and are excluded from period totals.');
 el('p','Based on figures entered in Saved, grouped by the date the sale was first recorded in FlipFinder (UK time). Corrections and deletions change these totals. Not accounting or tax records.').className='muted';
}
