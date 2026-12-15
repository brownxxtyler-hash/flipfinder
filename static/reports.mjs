// CSV reports from the signed-in user's inventory; no third-party upload.
import {summariseSales,monthKey} from './analytics.mjs';

function cell(value){
 return '"'+String(value??'').replace(/"/g,'""')+'"';
}
// Prefix untrusted text that spreadsheet applications may interpret as formulas.
function textCell(value){
 const s=String(value??'');
 return /^[\s\u0000-\u001f\u007f\ufeff]*[=+\-@＝＋－＠]/u.test(s)||/^[\t\r\n]/.test(s)?"'"+s:s;
}
function csv(rows){return '\ufeff'+rows.map(row=>row.map(cell).join(',')).join('\r\n')+'\r\n';}
function gbp(pence){return pence==null?'':(pence/100).toFixed(2);}
function timestamp(value){
 if(!Number.isFinite(value)||value<=0)return '';
 const d=new Date(value*1000);return Number.isFinite(d.getTime())?d.toISOString():'';
}
export function inventoryReport(rows){
 return csv([['Product','Status','Estimated purchase GBP','Estimated resale GBP','Estimated fees GBP','Estimated shipping and other GBP','Estimated profit GBP','Actual purchase GBP','Actual sale GBP','Actual fees GBP','Actual shipping and other GBP','Realised profit GBP','Saved UTC','Purchase recorded UTC','Sale recorded UTC','Notes','Category','Private notes','Tags','Condition','Marketplace','SKU','Storage location','Listing status','Listed date','Review date','Listing title','Listing description'],
 ...rows.map(r=>[textCell(r.title),r.stage,gbp(r.cost),gbp(r.resale),gbp(r.fees),gbp(r.shipping),gbp(r.profit),gbp(r.actual_cost),gbp(r.actual_resale),gbp(r.actual_fees),gbp(r.actual_shipping),gbp(r.realised_profit),timestamp(r.created),timestamp(r.purchased_at),timestamp(r.sold_at),textCell(r.source),textCell(r.category||'Uncategorised'),...['notes','tags','condition','channel','sku','location','listing_status','listed_date','review_date','listing_title','listing_description'].map(k=>textCell(r.details?.[k]))])]);
}
export function salesReport(rows,months,now=new Date()){
 const summary=summariseSales(rows,months,now),keys=new Set(summary.buckets.map(b=>b.key));
 const sold=rows.filter(r=>r.stage==='sold'&&timestamp(r.sold_at)&&new Date(r.sold_at*1000)<=now&&keys.has(monthKey(new Date(r.sold_at*1000)))).sort((a,b)=>b.sold_at-a.sold_at);
 return csv([['Product','Recorded sale month UK','Sale recorded UTC','Purchase recorded UTC','Sale GBP','Purchase GBP','Fees GBP','Shipping and other GBP','Total costs GBP','Realised profit GBP','ROI percent'],
 ...sold.map(r=>{const c=r.actual_cost+r.actual_fees+r.actual_shipping,p=r.actual_resale-c;return [textCell(r.title),monthKey(new Date(r.sold_at*1000)),timestamp(r.sold_at),timestamp(r.purchased_at),gbp(r.actual_resale),gbp(r.actual_cost),gbp(r.actual_fees),gbp(r.actual_shipping),gbp(c),gbp(p),c?(100*p/c).toFixed(1):''];})]);
}
export function monthlyReport(rows,months,now=new Date()){
 const s=summariseSales(rows,months,now);
 return csv([['Calendar month UK','Sales','Revenue GBP','Costs GBP','Realised profit GBP'],...s.buckets.map(b=>[b.key,b.sales,gbp(b.revenue),gbp(b.cost),gbp(b.profit)]),['Period total',s.sales,gbp(s.revenue),gbp(s.cost),gbp(s.profit)]]);
}
