export const categories=["Uncategorised","Electronics","Gaming","Phones & tablets","Computers","Clothing & shoes","Collectibles","Home & garden","Tools","Sports & outdoors","Books & media","Other"];
export function inventoryView(rows,{stage='all',category='all',query='',sort='recent',profitable=false,channel='all',condition='all'}={}){
 const q=query.trim().toLowerCase();
 const profit=r=>r.stage==='sold'?r.realised_profit:r.profit;
 const result=rows.filter(r=>(stage==='all'||r.stage===stage)&&(category==='all'||(r.category||'Uncategorised')===category)&&(!q||[r.title,r.source,r.category||'Uncategorised',r.details?.notes,r.details?.tags,r.details?.sku,r.details?.location,r.details?.listing_title].some(v=>String(v??'').toLowerCase().includes(q)))&&(!profitable||profit(r)>0)&&(channel==='all'||(r.details?.channel||'Unspecified')===channel)&&(condition==='all'||(r.details?.condition||'Unknown')===condition));
 const cmp={recent:(a,b)=>b.created-a.created,oldest:(a,b)=>a.created-b.created,profit:(a,b)=>profit(b)-profit(a),title:(a,b)=>a.title.localeCompare(b.title,'en-GB'),cost:(a,b)=>(a.actual_cost??a.cost)-(b.actual_cost??b.cost)};
 return result.sort((a,b)=>(cmp[sort]||cmp.recent)(a,b)||String(a.id).localeCompare(String(b.id)));
}
