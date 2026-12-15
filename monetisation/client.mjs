// UI adapters must expose supports(format), load(format, options), destroy().
// Only initialise provider SDK after the server and certified CMP permit ads.
export class Advertising {
  constructor({api, adapter, cmp}) { Object.assign(this,{api,adapter,cmp}); this.lastBanner=0; this.generation=0; this.slots=new Set(); }
  clear(){ this.generation++; this.adapter.destroy(); for(const slot of this.slots) slot.remove(); this.slots.clear(); }
  async mount(container, placement, genuineIndex=0) {
    const generation=this.generation;
    try {
      const status=await this.api.status();
      if(generation!==this.generation || status.pro || !status.ad_allowed || !status.placements[placement]) return;
      const format=placement==='deal_feed'?'native':(['home_banner','saved_banner'].includes(placement)?'banner':null);
      if(!format || !this.adapter.supports(format)) return;
      if(format==='native' && (genuineIndex<status.feed_every || genuineIndex%status.feed_every!==0)) return;
      if(format==='banner' && Date.now()-this.lastBanner<status.banner_cooldown*1000) return;
      if(!await this.cmp.canRequestAds(status.consent) || generation!==this.generation) return;
      const ad=await this.adapter.load(format,{mode:status.mode,consent:status.consent,placement});
      if(generation!==this.generation){ad?.destroy?.();return;}
      if(!ad) return;
      const slot=document.createElement('aside'); slot.className='ff-ad-slot'; slot.setAttribute('aria-label','Advertisement');
      const label=document.createElement('div');label.textContent='Advertisement';slot.append(label);slot.append(ad.element);container.append(slot);this.slots.add(slot);
      if(format==='banner') this.lastBanner=Date.now();
    } catch { /* no-fill/network errors must not block core functionality */ }
  }
  async reward(){
    try {
      const s=await this.api.status();
      if(!s.reward_available || !this.adapter.supports('verified_reward') || !await this.cmp.canRequestAds(s.consent)) return 'unavailable';
      const ticket=await this.api.startReward();
      await this.adapter.showRewarded({customData:ticket.token, mode:s.mode});
      // SDK callback is NOT proof. UI refreshes status from server only.
      return 'pending_verification';
    } catch { return 'unavailable'; }
  }
}
