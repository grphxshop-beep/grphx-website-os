(()=>{function init(root){if(root.dataset.gxReady)return;root.dataset.gxReady='1';const stage=root.querySelector('[data-gx-stage]'),track=root.querySelector('[data-gx-track]'),models=[...root.querySelectorAll('[data-gx-model]')],detail=root.querySelector('[data-gx-detail]'),menu=root.querySelector('.gx-menu'),menuButton=root.querySelector('[data-gx-menu]');let lastFocus=null,dragging=false,dragX=0,dragScroll=0,moved=false;
function arrange(){const mobile=matchMedia('(max-width:749px)').matches;const height=stage.clientHeight;const cell=mobile?125:Math.max(130,Math.min(205,innerWidth/7));const cols=Math.ceil(models.length/2);const width=Math.max(stage.clientWidth,cols*cell+cell);track.style.width=width+'px';models.forEach((el,i)=>{const col=Math.floor(i/2),row=i%2;const jitter=Math.sin(i*2.39);const x=cell*.65+col*cell+(row?cell*.26:0);const y=height*(row?.68:.34)+jitter*height*.095;el.style.left=x+'px';el.style.top=y+'px';el.style.zIndex=String(2+(i%3));el.style.setProperty('--gx-duration',(7+(i%5)*1.7)+'s');el.style.setProperty('--gx-delay',(-i*.8)+'s');el.style.opacity=String(.72+(i%4)*.09)})}arrange();window.addEventListener('resize',arrange);

// GRPHX cursor-responsive showroom movement
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const parallaxEnabled = window.matchMedia('(hover: hover) and (pointer: fine)');
let cursorX = 0, cursorY = 0;
let smoothX = 0, smoothY = 0;
let parallaxFrame = null;

function updateParallax() {
  smoothX += (cursorX - smoothX) * 0.055;
  smoothY += (cursorY - smoothY) * 0.055;

  models.forEach((model, index) => {
    const depth = 0.55 + (index % 5) * 0.22;
    const direction = index % 3 === 0 ? -1 : 1;

    model.style.setProperty('--gx-cursor-x',
      (smoothX * depth * direction * 24).toFixed(2) + 'px');

    model.style.setProperty('--gx-cursor-y',
      (smoothY * depth * direction * 18).toFixed(2) + 'px');
  });

  parallaxFrame = requestAnimationFrame(updateParallax);
}

if (parallaxEnabled.matches && !reducedMotion.matches) {
  stage.addEventListener('pointermove', event => {
    if (event.pointerType !== 'mouse' || dragging || !detail.hidden) return;

    const rect = stage.getBoundingClientRect();
    cursorX = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
    cursorY = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
  });

  stage.addEventListener('pointerleave', () => {
    cursorX = 0;
    cursorY = 0;
  });

  parallaxFrame = requestAnimationFrame(updateParallax);
}

function close(){detail.hidden=true;document.body.style.overflow='';lastFocus?.focus()}function open(i){const template=root.querySelector('[data-gx-look-template="'+i+'"]');if(!template)return;lastFocus=models[i];const frag=template.content.cloneNode(true),info=frag.querySelector('.gx-look-data'),visual=frag.querySelector('.gx-selected-image');root.querySelector('[data-gx-detail-visual]').replaceChildren(visual);root.querySelector('[data-gx-look-title]').textContent=info.dataset.title;root.querySelector('[data-gx-look-index]').textContent='THE LOOK / '+String(info.dataset.number).padStart(3,'0');root.querySelector('[data-gx-look-description]').textContent=info.dataset.description;const products=root.querySelector('[data-gx-products]');products.replaceChildren(...[...info.children]);root.querySelector('[data-gx-feedback]').textContent='';detail.hidden=false;root.querySelector('.gx-detail-close').focus()}
models.forEach((m,i)=>m.addEventListener('click',()=>{if(!moved)open(i);moved=false}));root.querySelectorAll('[data-gx-close]').forEach(b=>b.addEventListener('click',close));document.addEventListener('keydown',e=>{if(detail.hidden)return;if(e.key==='Escape'){close();return}if(e.key==='Tab'){const focusable=[...detail.querySelectorAll('button:not([disabled]),a[href],select:not([disabled]),input:not([disabled])')].filter(x=>x.getClientRects().length);if(!focusable.length)return;const first=focusable[0],last=focusable[focusable.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}});
menuButton.addEventListener('click',()=>{menu.hidden=!menu.hidden;menuButton.setAttribute('aria-expanded',String(!menu.hidden))});root.querySelector('[data-gx-close-menu]').addEventListener('click',()=>{menu.hidden=true;menuButton.setAttribute('aria-expanded','false');menuButton.focus()});root.querySelector('[data-gx-prev]').addEventListener('click',()=>stage.scrollBy({left:-stage.clientWidth*.7,behavior:'smooth'}));root.querySelector('[data-gx-next]').addEventListener('click',()=>stage.scrollBy({left:stage.clientWidth*.7,behavior:'smooth'}));
stage.addEventListener('pointerdown',e=>{if(e.pointerType==='touch'||e.target.closest('button'))return;dragging=true;dragX=e.clientX;dragScroll=stage.scrollLeft;moved=false});stage.addEventListener('pointermove',e=>{if(!dragging)return;const dx=e.clientX-dragX;if(Math.abs(dx)>8)moved=true;stage.scrollLeft=dragScroll-dx});window.addEventListener('pointerup',()=>{dragging=false;setTimeout(()=>{moved=false},80)});
root.querySelector('[data-gx-add]').addEventListener('click',async e=>{const button=e.currentTarget,feedback=root.querySelector('[data-gx-feedback]');const items=[...root.querySelectorAll('[data-gx-product]')].filter(p=>p.querySelector('[data-gx-include]').checked).map(p=>({id:Number(p.querySelector('[data-gx-variant]').value),quantity:1})).filter(x=>Number.isSafeInteger(x.id)&&x.id>0);if(!items.length){feedback.textContent='Select at least one available product and size.';return}button.disabled=true;feedback.textContent='Adding to bag…';try{const res=await fetch((window.Shopify?.routes?.root||'/')+'cart/add.js',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({items})});const data=await res.json();if(!res.ok)throw new Error(data.description||data.message||'Could not add items');feedback.textContent='Added to bag. Open your bag to review the items.';document.dispatchEvent(new CustomEvent('cart:refresh'))}catch(err){feedback.textContent=err.message||'Unable to add products. Please try again.'}finally{button.disabled=false}})}
document.querySelectorAll('[data-gx-showroom]').forEach(init);document.addEventListener('shopify:section:load',e=>e.target.querySelectorAll('[data-gx-showroom]').forEach(init));})();
