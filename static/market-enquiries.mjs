const questions=['Is this still available?','Has this item been tested?','Are accessories included?','Is the condition as described?','Make a non-binding offer'];
const replies=['Yes','No','Not sure','Offer noted','Offer declined','Suggest another price'];
const el=(p,tag,text='')=>{const n=document.createElement(tag);n.textContent=text;p.append(n);return n;};
function select(p,label,options){const n=el(el(p,'label',label),'select');for(const v of options){const o=el(n,'option',v);o.value=v;}return n;}
function btn(p,label,fn,notice){const b=el(p,'button',label);b.type='button';b.className='secondary';b.onclick=async()=>{b.disabled=true;try{await fn();}catch(e){notice(e.message);}finally{b.disabled=false;}};return b;}
export function enquiryForm(root,r,api,notice,refresh){
 const box=el(root,'details');el(box,'summary','Ask a question / make an offer');const f=el(box,'form'),q=select(f,'Question',questions);
 const label=el(f,'label','Non-binding offer (£)'),amount=el(label,'input');amount.type='number';amount.min=.01;amount.max=10000;amount.step=.01;
 function toggle(){label.hidden=q.value!==questions[4];amount.disabled=label.hidden;amount.required=!label.hidden;}q.onchange=toggle;toggle();
 const b=el(f,'button','Send enquiry');b.type='submit';
 f.onsubmit=async e=>{e.preventDefault();b.disabled=true;try{await api('marketplace/enquiries/'+r.id,'POST',{question:q.value,offer:amount.value});f.reset();toggle();notice('Enquiry sent. This is not an order or agreement to pay.');await refresh();}catch(e){notice(e.message);}finally{b.disabled=false;}};
}
export function mountEnquiries(root,api,money,notice){
 el(root,'h2','Buyer & seller inbox');el(root,'p','Structured beta enquiries only. Offers are non-binding. No checkout, contact details or payment arrangements.').className='muted';
 const state=select(root,'Show',['All enquiries','Buying','Selling','Unread','Open / replied']);
 const summary=el(root,'p'),list=el(root,'div');let rows=[],seq=0;
 async function refresh(){const s=++seq;try{const d=await api('marketplace/enquiries');if(s!==seq)return;rows=d.items;summary.textContent=d.unread+' unread · '+rows.length+' enquiries';render();}catch(e){notice(e.message);}}
 function render(){
  list.replaceChildren();
  const filtered=rows.filter(r=>state.value==='All enquiries'||(state.value==='Buying'&&r.role==='buyer')||(state.value==='Selling'&&r.role==='seller')||(state.value==='Unread'&&r.unread)||(state.value==='Open / replied'&&['open','replied'].includes(r.state)));
  if(!filtered.length)el(list,'p','No enquiries in this view.');
  for(const r of filtered){const a=el(list,'article');a.className='panel';el(a,'h3',r.title);el(a,'p',r.role+' · '+r.state+(r.unread?' · Unread':''));el(a,'p',r.question+(r.offer===null?'':' · '+money(r.offer)));if(r.reply)el(a,'p','Seller reply: '+r.reply+(r.counter===null?'':' · '+money(r.counter)));
   const action=async(data)=>{await api('marketplace/enquiries/'+r.id,'PUT',data);await refresh();};
   if(r.unread)btn(a,'Mark read',()=>action({action:'read'}),notice);
   if(r.can_reply){const f=el(a,'form'),reply=select(f,'Reply',r.offer===null?replies.slice(0,3):replies.slice(3)),label=el(f,'label','Suggested price (£)'),counter=el(label,'input');counter.type='number';counter.min=.01;counter.max=10000;counter.step=.01;
    function toggle(){label.hidden=reply.value!==replies[5];counter.disabled=label.hidden;counter.required=!label.hidden;}reply.onchange=toggle;toggle();
    const b=el(f,'button','Send reply');b.type='submit';f.onsubmit=async e=>{e.preventDefault();b.disabled=true;try{await action({action:'reply',reply:reply.value,counter:counter.value});}catch(e){notice(e.message);}finally{b.disabled=false;}};
   }
   if(['open','replied'].includes(r.state))btn(a,'Close enquiry',()=>action({action:'close'}),notice);
   if(!r.reported)btn(a,'Report enquiry',async()=>{if(window.confirm('Report and close this enquiry?'))await action({action:'report'});},notice);
   btn(a,'Block this account',async()=>{if(window.confirm('Block future enquiries with this account?'))await action({action:'block'});},notice);
  }
 }
 state.onchange=render;btn(root,'Refresh inbox',refresh,notice);btn(root,'Clear my account blocks',async()=>{if(window.confirm('Allow previously blocked accounts to enquire again?')){await api('marketplace/blocks','DELETE');notice('Your blocks cleared.');await refresh();}},notice);
 return refresh;
}
export function mountEnquiryAdmin(root,api,money,notice){
 el(root,'h3','Reported buyer–seller enquiries');const list=el(root,'div');
 async function refresh(){const d=await api('admin/marketplace/enquiries');list.replaceChildren();if(!d.items.length)el(list,'p','No reported enquiries.');for(const r of d.items){const a=el(list,'article');a.className='panel';el(a,'h3',r.title);el(a,'p',r.question+(r.offer===null?'':' · '+money(r.offer)));if(r.reply)el(a,'p',r.reply+(r.counter===null?'':' · '+money(r.counter)));btn(a,'Resolve report (keep closed)',async()=>{if(window.confirm('Resolve this enquiry report?')){await api('admin/marketplace/enquiries/'+r.id,'PUT',{});await refresh();}},notice);}}
 btn(root,'Load enquiry reports',refresh,notice);
}
