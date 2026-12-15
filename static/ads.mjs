// Provider-independent local preview renderer. No network requests, tracking or rewards.
export class PreviewAds {
 constructor(){this.lastBanner=new Map();}
 clear(){document.querySelectorAll('[data-ff-ad-preview]').forEach(n=>n.remove());}
 create(placement){
  const el=document.createElement('aside');el.className='ff-ad-slot ff-preview';el.dataset.ffAdPreview=placement;el.setAttribute('aria-label','Test advertisement preview');
  const label=document.createElement('strong');label.textContent='ADVERTISEMENT · TEST PREVIEW';
  const text=document.createElement('p');text.textContent='Reserved advertising space — no advertiser, tracking, payment or reward.';
  el.append(label,text);return el;
 }
 render(status,page,testMember){
  if(!status?.admin||status.pro||testMember||status.mode!=='test'){this.clear();return;}
  const placements=status.preview_placements||{};
  for(const el of document.querySelectorAll('[data-ff-ad-preview]')){
   const k=el.dataset.ffAdPreview;if(!placements[k]||!((page==='home'&&k==='home_banner')||(page==='saved'&&k==='saved_banner')||(page==='deals'&&k==='deal_feed')))el.remove();
  }
  const k=page==='home'?'home_banner':page==='saved'?'saved_banner':null;
  if(k&&placements[k]){
   const root=document.getElementById(page+'-ad-preview');
   if(root&&!root.firstElementChild&&Date.now()-(this.lastBanner.get(k)||0)>=status.banner_cooldown*1000){root.append(this.create(k));this.lastBanner.set(k,Date.now());}
  }
  if(page==='deals'&&placements.deal_feed){
   const root=document.getElementById('live-deal-results');if(!root)return;
   root.querySelectorAll('[data-ff-ad-preview]').forEach(n=>n.remove());
   const n=Math.max(5,Math.min(100,Number(status.feed_every)||8));
   const listings=[...root.querySelectorAll('[data-real-listing]')];
   listings.forEach((row,i)=>{if((i+1)%n===0)row.after(this.create('deal_feed'));});
  }
 }
}
