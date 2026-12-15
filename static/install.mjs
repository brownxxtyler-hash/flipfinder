const button=document.getElementById('install-app'),status=document.getElementById('install-status'),instructions=document.getElementById('install-instructions');
let promptEvent=null;
function update(){
 const installed=matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
 button.hidden=installed||!promptEvent;
 instructions.hidden=installed;
 status.textContent=installed?'FlipFinder is running in standalone app mode.':promptEvent?'Install FlipFinder on this device.':'Use your browser’s install or Add to Home Screen option when available.';
}
window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();promptEvent=event;update();});
window.addEventListener('appinstalled',()=>{promptEvent=null;update();status.textContent='FlipFinder installation completed.';});
button.addEventListener('click',async()=>{
 const p=promptEvent;if(!p)return;promptEvent=null;button.disabled=true;
 try{await p.prompt();await p.userChoice;}catch{}finally{button.disabled=false;update();}
});
update();
if('serviceWorker' in navigator&&window.isSecureContext)navigator.serviceWorker.register('/service-worker.js',{scope:'/'}).catch(()=>{status.textContent='App installation support could not initialise. You can still use FlipFinder in your browser.';});
