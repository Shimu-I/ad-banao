/* oxlint-disable */
// @ts-nocheck
/* The behaviour of the old create.html page, copied unchanged. It is replaced piece by piece with React components. */
export function run(): void {

  tailwind.config = { darkMode: 'class', theme: { extend: {
    fontFamily: { sans: ['"DM Sans"', '"Hind Siliguri"', 'sans-serif'], serif: ['"Source Serif 4"', 'Georgia', 'serif'] },
    colors: { cream: '#f6f0e4', forest: '#1d4a37', sage: '#8cc9a2', ink: '#12221b' } } } };
  try { if (localStorage.getItem('theme') === 'dark') document.documentElement.classList.add('dark'); } catch (e) {}


const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

/* ---------- nav behaviour (same as /next/profile) ---------- */
const btn = $('avatarBtn'), menu = $('menu');
btn.addEventListener('click', e => { e.stopPropagation(); const o = menu.classList.toggle('hidden') === false; btn.setAttribute('aria-expanded', o); });
document.addEventListener('click', e => { if (!$('menuWrap').contains(e.target)) { menu.classList.add('hidden'); btn.setAttribute('aria-expanded', false); } });
document.addEventListener('keydown', e => { if (e.key === 'Escape') menu.classList.add('hidden'); });
$('themeBtn').addEventListener('click', () => { const d = document.documentElement.classList.toggle('dark'); try { localStorage.setItem('theme', d ? 'dark' : 'light'); } catch (e) {} });

/* ---------- sign-in guard: only signed-in users can open this page ---------- */
AdBanaoAuth.requireUser('/next/#signin').then(u => {
  $('menuName').textContent = u.display_name || u.email;
  $('menuEmail').textContent = u.email;
  $('navInitial').textContent = (Array.from(u.display_name || u.email)[0] || 'U').toUpperCase();
  document.body.style.visibility = 'visible';
  window.__pageReady = true;  // the guide script may load before or after this line runs
  if (window.AdBanaoGuide) AdBanaoGuide.maybeOpen();
}).catch(err => { if (err.status !== 401) document.body.style.visibility = 'visible'; });
$('logout').addEventListener('click', () => {
  AdBanaoAuth.logout().catch(() => {}).finally(() => { window.location.href = '/next/#signin'; });
});

/* ---------- mock data ---------- */
const SZ = { fb:{w:1200,h:630,n:'Facebook post'}, ig:{w:1080,h:1080,n:'Instagram square'}, story:{w:1080,h:1920,n:'Instagram story'}, banner:{w:1200,h:300,n:'Banner'} };
const L = {
  fb:{photo:[0,0,44,100],logo:[50,8],headline:[50,22,46],tagline:[50,55,46],price:[50,70],button:[74,74]},
  ig:{photo:[0,0,100,56],logo:[6,4],headline:[6,60,88],tagline:[6,75,88],price:[6,85],button:[62,86]},
  story:{photo:[0,0,100,50],logo:[8,3],headline:[8,54,84],tagline:[8,69,84],price:[8,80],button:[8,90]},
  banner:{photo:[0,0,24,100],logo:[27,10],headline:[27,28,42],tagline:[27,64,42],price:[74,18],button:[74,60]} };
const S = { fb:{logo:2.4,headline:4.2,tagline:2.4,price:3.4,button:2.2}, ig:{logo:3.4,headline:6,tagline:3.4,price:5,button:3.2},
  story:{logo:4,headline:7.4,tagline:4,price:6,button:4}, banner:{logo:1.8,headline:3,tagline:1.8,price:3,button:1.8} };
const TPL = [ {n:'Forest',bg:'#1d4a37',fg:'#f6f0e4',ac:'#8cc9a2'}, {n:'Cream',bg:'#f6f0e4',fg:'#12221b',ac:'#1d4a37'},
  {n:'Sunrise',bg:'#f4c95d',fg:'#3b2300',ac:'#b4440e'}, {n:'Midnight',bg:'#101f2e',fg:'#f3f6fa',ac:'#6fb7ff'}, {n:'Sage',bg:'#dcebe0',fg:'#12221b',ac:'#2f6b4f'} ];
const TXT = {
  en:{ claim:{headline:'Best in Bangladesh: pure mustard oil'}, headline:'Pure mustard oil, cold pressed', tagline:'Cold pressed. No added colour.', button:'Order now',
       desc:'Pure mustard oil in a 500 g bottle. Cold pressed with no added colour.' },
  bn:{ claim:{headline:'বাংলাদেশের সেরা খাঁটি সরিষার তেল'}, headline:'খাঁটি সরিষার তেল, কোল্ড প্রেসড', tagline:'কোল্ড প্রেসড। কোনো রং নেই।', button:'এখনই অর্ডার করুন',
       desc:'৫০০ গ্রামের বোতলে খাঁটি সরিষার তেল। কোল্ড প্রেসড, কোনো রং মেশানো নেই।' } };
const ALT = { en:{headline:['Cold pressed pure mustard oil','Pure mustard oil in a glass bottle'],tagline:['Pure. Cold pressed. No added colour.','Mustard oil with no added colour.'],button:['Buy now','Shop now'],desc:['A 500 g bottle of cold pressed mustard oil with no added colour.']},
  bn:{headline:['কোল্ড প্রেসড খাঁটি সরিষার তেল'],tagline:['খাঁটি। কোনো রং নেই।'],button:['এখনই কিনুন'],desc:['৫০০ গ্রামের কোল্ড প্রেসড সরিষার তেল, কোনো রং নেই।']} };
const UNSUP = ['best in bangladesh','বাংলাদেশের সেরা','number 1','#1','cheapest'];
const SYM = {BDT:'৳',USD:'$',EUR:'€',GBP:'£',INR:'₹'};
const FIELDS = [['desc','Description',true],['headline','Headline'],['tagline','Tagline'],['button','Button text']];
const DEMOS = [['empty','Empty'],['generating','Generating'],['ready','Ready'],['attention','Needs attention'],['approved','Approved'],['limit','AI limit reached']];

/* ---------- state ---------- */
let lang='en', size='fb', tpl=0, zoom=1, sel=null, phase='done', hasPhoto=true, photoUrl=null, approved=false, aiLimit=false, ocrAck=false, demoName='attention';
let txt = {}, els = {}, hist = [], hi = -1, prog = null, progStep = 0, altIdx = {};
const feat = ['Cold pressed','No added colour','500 g bottle','Glass bottle'], claims = ['Cold pressed','No added colour'];

const defaults = (l, withClaim) => { const t = TXT[l]; return {headline: withClaim ? t.claim.headline : t.headline, tagline:t.tagline, button:t.button, desc:t.desc}; };
const digits = s => lang === 'bn' ? String(s).replace(/\d/g, d => '০১২৩৪৫৬৭৮৯'[d]) : String(s);
const priceStr = () => SYM[$('cur').value] + digits($('price').value.trim());
function initEls(){ const l=L[size], s=S[size]; els={photo:{x:l.photo[0],y:l.photo[1],w:l.photo[2],h:l.photo[3]}};
  ['logo','headline','tagline','price','button'].forEach(k => els[k]={x:l[k][0],y:l[k][1],w:l[k][2]||null,fs:s[k]}); }
const photoSVG = () => photoUrl ? `<img src="${photoUrl}" alt="Your product photo" style="width:100%;height:100%;object-fit:cover">` :
  `<svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" style="width:100%;height:100%" role="img" aria-label="Product photo placeholder"><rect width="100" height="100" fill="#e9dfc4"/><rect y="68" width="100" height="32" fill="#cdb98a"/><rect x="40" y="26" width="20" height="46" rx="6" fill="#c8841a"/><rect x="45" y="14" width="10" height="14" rx="2" fill="#8a5a10"/><rect x="42" y="42" width="16" height="18" rx="2" fill="#f6f0e4"/><ellipse cx="50" cy="74" rx="16" ry="3" fill="rgba(0,0,0,.15)"/></svg>`;

/* ---------- history ---------- */
const snap = () => JSON.stringify({els, txt, size, tpl});
function commit(){ hist = hist.slice(0, hi+1); hist.push(snap()); hi = hist.length-1; renderTools(); }
function restore(i){ const s = JSON.parse(hist[i]); els=s.els; txt=s.txt; size=s.size; tpl=s.tpl; hi=i; edited(true); renderAll(); }
$('undo').onclick = () => hi>0 && restore(hi-1);
$('redo').onclick = () => hi<hist.length-1 && restore(hi+1);
function renderTools(){ $('undo').disabled = hi<=0; $('redo').disabled = hi>=hist.length-1; $('zv').textContent = Math.round(zoom*100)+'%'; }
$('zin').onclick = () => { zoom=Math.min(2,zoom+.25); renderCanvas(); renderTools(); };
$('zout').onclick = () => { zoom=Math.max(.5,zoom-.25); renderCanvas(); renderTools(); };
$('ver').onchange = e => toast('Showing “' + e.target.value + '” (mock only)'); // TODO: GET /ads/{id}/versions/{n}

/* ---------- canvas ---------- */
function renderCanvas(){
  const c=$('canvas'), s=SZ[size], t=TPL[tpl], r=s.w/s.h;
  c.style.aspectRatio = s.w+'/'+s.h; c.style.width = `min(${zoom*100}%, ${zoom*68*r}vh)`; c.style.fontFamily = lang==='bn' ? "'Hind Siliguri'" : "'DM Sans'";
  if (phase==='empty') { c.innerHTML = `<div class="grid h-full place-items-center bg-white/60 p-4 text-center text-sm text-ink dark:bg-[#0c1511] dark:text-[#e8efe9]" style="font-size:14px"><div><b class="block text-base">Add a product photo to start</b><span class="sec">Then press “Create my ad”.</span></div></div>`; return; }
  if (phase==='generating') { c.innerHTML = `<div class="h-full animate-pulse bg-forest/15 p-[5%]"><div class="h-[55%] w-[40%] rounded bg-forest/20"></div><div class="mt-[3%] h-[8%] w-[60%] rounded bg-forest/20"></div><div class="mt-[2%] h-[5%] w-[45%] rounded bg-forest/20"></div></div>`; return; }
  const p = els.photo, box = (k, inner, st='') => { const e=els[k], on=sel===k, tx=['headline','tagline','button'].includes(k);
    return `<div data-el="${k}" tabindex="0" role="button" aria-label="${k}${tx?', '+esc(txt[k]):''}. Arrow keys move it." style="left:${e.x}%;top:${e.y}%;width:${e.w?e.w+'%':'max-content'};font-size:${e.fs}cqw;${st}${on?`outline:2px dashed ${t.ac};outline-offset:5px;`:''}">${inner}${on?`<i class="hd" style="left:-7px;top:-7px"></i><i class="hd" style="right:-7px;top:-7px"></i><i class="hd" style="left:-7px;bottom:-7px"></i>${e.w?`<i class="hd" data-h="1" style="right:-7px;bottom:-7px;pointer-events:auto;cursor:nwse-resize"></i>`:`<i class="hd" style="right:-7px;bottom:-7px"></i>`}`:''}</div>`; };
  const col = k => els[k].color || t.fg, fnt = k => els[k].font ? `font-family:'${els[k].font}';` : '';
  c.innerHTML = `<div style="position:absolute;inset:0;background:${t.bg}"></div>
    <div style="position:absolute;left:${p.x}%;top:${p.y}%;width:${p.w}%;height:${p.h}%;overflow:hidden">${photoSVG()}</div>` +
    box('logo', `<span style="display:inline-flex;align-items:center;gap:.4em;background:${t.bg};color:${t.fg};padding:.3em .6em .3em .3em;border-radius:.6em;font-weight:700"><b style="background:${t.ac};color:${t.bg};border-radius:.4em;padding:.1em .45em">a.</b>${esc($('brand').value)}</span>`) +
    box('headline', esc(txt.headline), `color:${col('headline')};${fnt('headline')}font-weight:700;line-height:1.15;`) +
    box('tagline', esc(txt.tagline), `color:${col('tagline')};${fnt('tagline')}line-height:1.3;`) +
    box('price', `${$('orig').value.trim()?`<s style="font-size:.6em;opacity:.75;margin-right:.4em">${SYM[$('cur').value]}${digits($('orig').value.trim())}</s>`:''}${priceStr()}<small style="font-size:.5em;margin-left:.4em;font-weight:500">${esc($('unit').value)}</small>`, `background:${t.ac};color:${t.bg};padding:.3em .7em;border-radius:.5em;font-weight:700;`) +
    box('button', esc(txt.button), `background:${els.button.color||t.ac};color:${t.bg};${fnt('button')}padding:.5em 1.1em;border-radius:.6em;font-weight:700;`);
  renderPanel();
}
function renderPanel(){ const tp=$('tpanel'), tx=['headline','tagline','button'].includes(sel); tp.classList.toggle('hidden', !tx || phase!=='done'); if(!tx) return;
  const e=els[sel]; if(document.activeElement!==$('tpText')) $('tpText').value=txt[sel]; $('tpFont').value=e.font||(lang==='bn'?'Hind Siliguri':'DM Sans'); $('tpSize').value=e.fs; $('tpColor').value=e.color||TPL[tpl].fg; }
$('tpText').oninput = e => { txt[sel]=e.target.value; edited(); renderCanvas(); syncFields(); };
$('tpFont').onchange = e => { els[sel].font=e.target.value; edited(); renderCanvas(); commit(); };
$('tpSize').oninput = e => { els[sel].fs=+e.target.value; edited(); renderCanvas(); };
$('tpSize').onchange = commit;
$('tpColor').oninput = e => { els[sel].color=e.target.value; edited(); renderCanvas(); };
$('tpColor').onchange = commit;

/* drag, resize, select (mock only) */
let drag=null;
$('canvas').addEventListener('pointerdown', e => {
  if (phase!=='done') return; const el=e.target.closest('[data-el]');
  if (!el) { sel=null; renderCanvas(); return; }
  const k=el.dataset.el, r=$('canvas').getBoundingClientRect(); sel=k;
  drag={k, rs:!!e.target.closest('[data-h]'), sx:e.clientX, sy:e.clientY, ox:els[k].x, oy:els[k].y, ow:els[k].w, r, moved:false};
  $('canvas').setPointerCapture(e.pointerId); renderCanvas(); e.preventDefault();
});
$('canvas').addEventListener('pointermove', e => { if(!drag) return; const k=drag.k, dx=(e.clientX-drag.sx)/drag.r.width*100, dy=(e.clientY-drag.sy)/drag.r.height*100; drag.moved=true;
  if (drag.rs) els[k].w=Math.max(15,Math.min(100-els[k].x,drag.ow+dx)); else { els[k].x=Math.max(0,Math.min(95,drag.ox+dx)); els[k].y=Math.max(0,Math.min(95,drag.oy+dy)); }
  const n=$('canvas').querySelector(`[data-el="${k}"]`); n.style.left=els[k].x+'%'; n.style.top=els[k].y+'%'; if(els[k].w) n.style.width=els[k].w+'%'; });
$('canvas').addEventListener('pointerup', () => { if(drag&&drag.moved){ edited(); commit(); } drag=null; });
$('canvas').addEventListener('keydown', e => { const el=e.target.closest('[data-el]'); if(!el) return; const k=el.dataset.el, st=e.shiftKey?5:1, m={ArrowLeft:[-st,0],ArrowRight:[st,0],ArrowUp:[0,-st],ArrowDown:[0,st]}[e.key];
  if (m) { e.preventDefault(); sel=k; els[k].x=Math.max(0,Math.min(95,els[k].x+m[0])); els[k].y=Math.max(0,Math.min(95,els[k].y+m[1])); edited(); renderCanvas(); $('canvas').querySelector(`[data-el="${k}"]`).focus(); commit(); }
  else if ((e.key==='Enter'||e.key===' ') && sel!==k) { sel=k; renderCanvas(); $('canvas').querySelector(`[data-el="${k}"]`).focus(); } });

/* templates and sizes */
function renderPickers(){
  $('tpls').innerHTML = TPL.map((t,i) => `<button type="button" data-t="${i}" aria-pressed="${i===tpl}" aria-label="${t.n} template" class="grid h-11 w-11 place-items-center rounded-lg border-2 ${i===tpl?'border-forest dark:border-sage':'border-transparent'}" style="background:${t.bg}"><b style="background:${t.ac}" class="block h-2 w-5 rounded"></b></button>`).join('');
  $('sizes').innerHTML = Object.entries(SZ).map(([k,s]) => `<button type="button" class="pill" data-s="${k}" aria-pressed="${k===size}">${s.n} ${s.w}×${s.h}</button>`).join(''); }
$('tpls').onclick = e => { const b=e.target.closest('[data-t]'); if(!b) return; tpl=+b.dataset.t; Object.values(els).forEach(x=>delete x.color); edited(); renderPickers(); renderCanvas(); commit(); };
$('sizes').onclick = e => { const b=e.target.closest('[data-s]'); if(!b) return; size=b.dataset.s; initEls(); sel=null; edited(); renderPickers(); renderCanvas(); commit(); };

/* ---------- checks ---------- */
const findClaim = () => { const all=(txt.headline+' '+txt.tagline+' '+txt.desc).toLowerCase(), ok=claims.map(c=>c.toLowerCase()); return UNSUP.find(u => all.includes(u) && !ok.includes(u)); };
function stripClaims(){ const re = new RegExp('('+UNSUP.map(u=>u.replace(/[.*+?^${}()|[\]\\#]/g,'\\$&')).join('|')+')[:,.]?\\s*','gi');
  ['headline','tagline','desc'].forEach(k => { const v=txt[k].replace(re,'').trim(); txt[k]=v.charAt(0).toUpperCase()+v.slice(1); }); }
function computeChecks(){ const bad=findClaim();
  return [ {id:'price',s:'pass',t:'Price matches',r:`The ad shows ${priceStr()}, the same as your form.`},
    {id:'spell',s:'pass',t:'Text spelling',r:'No spelling mistakes found.'},
    bad ? {id:'claim',s:'attn',t:'Unsupported claim found',r:`“${bad.replace(/^./,c=>c.toUpperCase())}” is not in your allowed claims. Remove it or add it as an allowed claim.`,fix:true}
        : {id:'claim',s:'pass',t:'Claims',r:'Every claim in the ad is in your allowed list.'},
    {id:'brand',s:'pass',t:'Brand colors and logo',r:'Your logo and brand colors are used correctly.'},
    {id:'photo',s:'pass',t:'Photo unchanged',r:'The photo is identical to the one you uploaded.',h:'a3f9…c21'},
    {id:'ocr',s:'unk',t:'OCR text check',r:'We could not read this text, so we cannot confirm it matches.',ack:true} ]; }
const ICON = { pass:['text-green-700 dark:text-green-400','Passed','<path d="M5 12l4 4 10-10"/>'], attn:['text-amber-700 dark:text-amber-400','Needs attention','<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/>'], unk:['text-slate-600 dark:text-slate-300','Cannot verify','<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 114 2c-.9.6-1.5 1-1.5 2M12 17v.5"/>'] };
const counts = () => { const c=computeChecks(), n=s=>c.filter(x=>x.s===s).length; return {p:n('pass'),a:n('attn'),u:n('unk')}; };
const canApprove = () => phase==='done' && counts().a===0 && ocrAck;
function renderChecks(){
  const box=$('checks'); if(phase!=='done'){ box.innerHTML=`<p class="sec text-sm">${phase==='generating'?'Checking your ad…':'Checks appear after you create your ad.'}</p>`; return; }
  const n=counts();
  box.innerHTML = `<p class="rounded-lg bg-forest/10 px-3 py-2 text-sm font-medium dark:bg-white/10">${n.p} passed, ${n.a} needs attention, ${n.u} cannot verify</p><ul class="mt-3 divide-y divide-forest/10 dark:divide-white/10">` +
   computeChecks().map(c => { const [cl,lb,path]=ICON[c.s]; return `<li class="flex gap-3 py-3"><svg class="mt-0.5 h-5 w-5 shrink-0 ${cl}" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true">${path}</svg>
    <div class="min-w-0 flex-1 text-sm"><p class="font-semibold">${c.t} <span class="${cl} text-xs font-medium">· ${lb}</span></p><p class="sec">${c.r}${c.h?` <code class="rounded bg-forest/10 px-1 dark:bg-white/10">${c.h}</code>`:''}</p>
    ${c.fix?`<button class="btn btn-o mt-2 !min-h-[44px]" data-fix>Fix it</button>`:''}${c.ack?(ocrAck?`<p class="mt-1 text-xs font-medium">You checked this yourself.</p>`:`<button class="btn btn-o mt-2" data-ack>I checked it myself</button>`):''}</div></li>`; }).join('') + '</ul>'; }
$('checks').onclick = e => { if(e.target.closest('[data-fix]')){ stripClaims(); edited(); renderAll(); commit(); toast('Claim removed.'); } // TODO: POST /ads/{id}/checks/claim/fix
  if(e.target.closest('[data-ack]')){ ocrAck=true; edited(true); renderChecks(); renderApprove(); } };

/* ---------- text results ---------- */
$('texts').innerHTML = FIELDS.map(([k,l,area]) => `<div><div class="mb-1 flex items-center gap-2"><label class="text-sm font-medium" for="f_${k}">${l}</label><span data-badge class="rounded-full bg-forest/10 px-2 py-0.5 text-xs dark:bg-white/10"></span>
  <button type="button" class="btn btn-o ml-auto !min-h-[44px] !px-3 !text-sm" data-regen="${k}" aria-label="Regenerate ${l}">Regenerate</button></div>
  ${area?`<textarea id="f_${k}" rows="3" class="fld"></textarea>`:`<input id="f_${k}" class="fld">`}</div>`).join('');
FIELDS.forEach(([k]) => $('f_'+k).addEventListener('input', e => { txt[k]=e.target.value; edited(); renderCanvas(); }));
FIELDS.forEach(([k]) => $('f_'+k).addEventListener('change', commit));
$('texts').onclick = e => { const b=e.target.closest('[data-regen]'); if(!b) return; const k=b.dataset.regen;
  if (aiLimit) { toast('Free AI limit reached, using basic text.'); return; }
  const a=ALT[lang][k]; altIdx[k]=((altIdx[k]||0)+1)%(a.length+1); txt[k]= altIdx[k]===0 ? defaults(lang,false)[k] : a[altIdx[k]-1]; // TODO: POST /ads/{id}/text/{field}/regenerate
  edited(); renderAll(); commit(); };
function syncFields(){ const dis = phase!=='done'; FIELDS.forEach(([k]) => { const f=$('f_'+k); if(f.value!==(txt[k]||'')&&document.activeElement!==f) f.value = dis?'':txt[k]; f.disabled=dis; f.placeholder=dis?'Appears after you create your ad':''; f.style.fontFamily = lang==='bn'?"'Hind Siliguri'":''; });
  document.querySelectorAll('[data-badge]').forEach(b => b.textContent = aiLimit ? 'Basic text' : 'Written by AI'); document.querySelectorAll('[data-regen]').forEach(b => b.disabled = dis); }

/* ---------- approval, banners, stepper ---------- */
function renderApprove(){ const ok=canApprove(); $('approve').disabled = !ok && !approved; $('approve').textContent = approved ? 'Approved ✓' : 'Approve ad'; $('export').disabled = !approved;
  $('appHint').textContent = approved ? 'Approved. You can export now.' : phase!=='done' ? 'Create your ad first.' : ok ? 'Everything is checked. You can approve now.' : 'Fix or acknowledge every check to approve.'; }
$('approve').onclick = () => { if(!canApprove()) return; approved=true; renderAll(); toast('Ad approved.'); }; // TODO: POST /ads/{id}/approve
$('export').onclick = () => toast('Export would start here.'); // TODO: GET /ads/{id}/export?format=png
function edited(silent){ if(approved){ approved=false; if(!silent) toast('Approval cancelled because you edited the ad.'); } if(phase==='done'){ renderChecks(); renderApprove(); renderBanners(); renderStepper(); } }
function renderBanners(){ $('banners').innerHTML = (approved?`<div class="rounded-xl border border-green-700/30 bg-green-100 px-4 py-3 text-sm font-medium text-green-900 dark:bg-green-900/30 dark:text-green-200">Approved. Your ad is ready to export.</div>`:'') +
  (aiLimit?`<div class="rounded-xl border border-amber-700/30 bg-amber-100 px-4 py-3 text-sm text-amber-900 dark:bg-amber-900/30 dark:text-amber-100">Free AI limit reached, using basic text.</div>`:''); }
function renderStepper(){ const names=['Details','Create','Edit & check','Approve & export'], act = approved?[4]: phase==='empty'?[1]: phase==='generating'?[2]:[2,3];
  $('stepper').innerHTML = names.map((n,i) => { const s=i+1, on=act.includes(s), done=s<Math.min(...act);
    return `<li class="flex shrink-0 items-center gap-2" ${on?'aria-current="step"':''}><span class="grid h-8 w-8 place-items-center rounded-full border text-sm font-bold ${on?'border-forest bg-forest text-white dark:border-sage dark:bg-sage dark:text-ink':done?'border-forest bg-forest/15':'border-forest/30'}">${done?'✓':s}</span><span class="${on?'font-semibold':'sec'}">${n}</span>${s<4?'<span class="mx-1 h-px w-6 bg-forest/25 dark:bg-white/25"></span>':''}</li>`; }).join(''); }

/* ---------- states ---------- */
function startProgress(){ const m=['Reading your details…','Writing your headline…','Writing the description…','Running checks…']; progStep=0; clearInterval(prog); const p=$('progress'); p.classList.remove('hidden'); p.textContent=m[0]+' (1 of 4)';
  prog=setInterval(() => { progStep=(progStep+1)%4; p.textContent=m[progStep]+` (${progStep+1} of 4)`; }, 650); }
function demo(n){ demoName=n; clearInterval(prog); sel=null; approved=false; aiLimit=false; ocrAck=false;
  if(n==='empty'){ hasPhoto=false; photoUrl=null; phase='empty'; txt=defaults(lang,false); }
  else if(n==='generating'){ hasPhoto=true; phase='generating'; txt=defaults(lang,false); startProgress(); }
  else { hasPhoto=true; phase='done'; txt=defaults(lang,n==='attention'); if(n!=='attention') ocrAck=true; approved=n==='approved'; aiLimit=n==='limit'; }
  $('progress').classList.toggle('hidden', n!=='generating'); initEls(); hist=[]; hi=-1; renderAll(); if(phase==='done') commit(); }
$('demo').innerHTML = DEMOS.map(([k,l]) => `<button type="button" class="pill !min-h-[44px]" data-d="${k}">${l}</button>`).join('');
$('demo').onclick = e => { const b=e.target.closest('[data-d]'); if(b) demo(b.dataset.d); };
$('createBtn').onclick = () => { if(!hasPhoto){ toast('Add a product photo first.'); $('photo').focus(); return; }
  phase='generating'; approved=false; sel=null; demoName=''; startProgress(); renderAll(); // TODO: POST /products/{id}/generate
  setTimeout(() => { clearInterval(prog); $('progress').classList.add('hidden'); phase='done'; txt=defaults(lang,true); ocrAck=false; initEls(); hist=[]; hi=-1; renderAll(); commit(); toast('Your ad is ready to check.'); }, 2600); };

/* ---------- form ---------- */
function setThumb(){ $('thumb').innerHTML = hasPhoto ? photoSVG() : `<svg class="m-auto mt-5 h-6 w-6 opacity-60" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path d="M12 16V5M7 9l5-5 5 5M5 19h14"/></svg>`; }
function takeFile(f){ if(!f||!f.type.startsWith('image/')) return; photoUrl=URL.createObjectURL(f); hasPhoto=true; setThumb(); if(phase==='done'){ edited(); } renderCanvas(); /* TODO: POST /products/{id}/photo */ }
$('photo').onchange = e => takeFile(e.target.files[0]);
['dragover','drop'].forEach(ev => $('drop').addEventListener(ev, e => { e.preventDefault(); if(ev==='drop') takeFile(e.dataTransfer.files[0]); }));
$('form').addEventListener('input', e => { if(['price','cur','orig','unit','brand','pname'].includes(e.target.id)){ edited(); renderCanvas(); } });
document.querySelectorAll('[data-lang]').forEach(b => b.onclick = () => { const had=!!findClaim(); lang=b.dataset.lang; document.querySelectorAll('[data-lang]').forEach(x=>x.setAttribute('aria-pressed',x===b)); document.documentElement.lang = lang==='bn'?'bn':'en';
  if(phase==='done'){ txt=defaults(lang,had); edited(); } renderAll(); });
function chips(id, list, max, input, after){ const w=$(id), inp=$(input);
  const draw=()=>{ w.querySelectorAll('.chip').forEach(x=>x.remove()); list.forEach((t,i) => { const s=document.createElement('span'); s.className='chip'; s.innerHTML=`${esc(t)}<button type="button" data-i="${i}" aria-label="Remove ${esc(t)}">×</button>`; w.insertBefore(s,inp); }); after(); };
  inp.addEventListener('keydown', e => { if((e.key==='Enter'||e.key===',')&&inp.value.trim()){ e.preventDefault(); if(list.length>=max){ toast('You can add up to '+max+'.'); return; } list.push(inp.value.trim()); inp.value=''; draw(); }
    else if(e.key==='Backspace'&&!inp.value&&list.length){ list.pop(); draw(); } });
  w.addEventListener('click', e => { const b=e.target.closest('[data-i]'); if(b){ list.splice(+b.dataset.i,1); draw(); inp.focus(); } }); draw(); }
chips('feat', feat, 20, 'featIn', () => $('featCnt').textContent = feat.length+'/20');
chips('claims', claims, 20, 'clIn', () => { if(phase==='done') edited(); });

/* ---------- tabs, toast, boot ---------- */
function setTab(t){ $('pDetails').classList.toggle('max-md:hidden', t!=='details'); $('pChecks').classList.toggle('max-md:hidden', t!=='checks');
  document.querySelectorAll('[data-tab]').forEach(b => { b.setAttribute('aria-selected', b.dataset.tab===t); b.setAttribute('aria-pressed', b.dataset.tab===t); }); }
document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => setTab(b.dataset.tab));
let tt; function toast(m){ const t=$('toast'); t.textContent=m; t.classList.remove('hidden'); clearTimeout(tt); tt=setTimeout(() => t.classList.add('hidden'), 2600); }
function renderAll(){ renderStepper(); renderBanners(); renderPickers(); renderCanvas(); renderChecks(); syncFields(); renderApprove(); renderTools(); setThumb();
  document.querySelectorAll('[data-d]').forEach(b => b.setAttribute('aria-pressed', b.dataset.d===demoName)); }
initEls(); txt=defaults(lang,true); setTab('details'); renderAll(); commit();


(function () {
  var KEY = 'adbanao-guide-hidden', back = document.getElementById('guide'), lastFocus = null, asked = false;
  function get() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function set(v) { try { localStorage.setItem(KEY, v); } catch (e) { /* storage unavailable */ } }
  var STEPS = [
    ['Add your product details once', 'Photo, name, brand, price, key features and the claims you allow. Everything else is built from these facts.'],
    ['AI writes and designs', 'Press "Create my ad". The AI writes the headline, tagline and description and proposes a design. It never changes your photo or your price.'],
    ['Edit and check', 'Drag, resize and edit anything. After every edit the ad is checked again: price, text, claims, brand and photo. Fix problems with one click.'],
    ['Approve and export', 'Only you can approve. If you edit the ad afterwards, the approval is cancelled. Then export the image.']
  ];
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function build() {
    back.textContent = '';
    var dlg = el('div', 'gd-dlg'), never = el('input'), close = function () { set(never.checked ? '1' : '0'); hide(); };
    dlg.setAttribute('role', 'dialog'); dlg.setAttribute('aria-modal', 'true'); dlg.setAttribute('aria-labelledby', 'gdT');
    var h = el('h2', null, 'How to start'); h.id = 'gdT';
    dlg.appendChild(h);
    dlg.appendChild(el('p', 'gd-sub', 'Four steps, about three minutes. This page is a prototype: nothing you type is saved or sent anywhere.'));
    var ol = el('ol', 'gd-list');
    STEPS.forEach(function (s, i) { var li = el('li'), d = el('div'), b = el('b', null, s[0]); d.appendChild(b); d.appendChild(el('span', 't', s[1])); li.appendChild(el('span', 'gd-n', String(i + 1))); li.appendChild(d); ol.appendChild(li); });
    dlg.appendChild(ol);
    dlg.appendChild(el('p', 'gd-note', 'The “Demo state” buttons let you preview every situation (empty, generating, ready, needs attention, approved, AI limit reached). They will be removed when the backend is connected.'));
    var foot = el('div', 'gd-foot'), lab = el('label', 'gd-chk');
    never.type = 'checkbox'; never.id = 'gdNever'; never.checked = get() === '1'; lab.appendChild(never); lab.appendChild(el('span', null, 'Don’t show this again'));
    var btns = el('div', 'gd-btns'), skip = el('button', 'btn btn-o', 'Skip'), go = el('button', 'btn btn-p', 'Start'); skip.type = 'button'; go.type = 'button'; go.id = 'gdGo';
    skip.addEventListener('click', close); go.addEventListener('click', close);
    btns.appendChild(skip); btns.appendChild(go); foot.appendChild(lab); foot.appendChild(btns); dlg.appendChild(foot);
    back.appendChild(dlg);
    back.onclick = function (e) { if (e.target === back) close(); };
    back.onkeydown = function (e) {
      if (e.key === 'Escape') { e.preventDefault(); close(); }
      if (e.key === 'Tab') { var f = dlg.querySelectorAll('button, input'), a = f[0], z = f[f.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); } }
    };
  }
  function hide() { back.hidden = true; if (lastFocus && document.contains(lastFocus)) lastFocus.focus(); }
  function open() { lastFocus = document.activeElement; build(); back.hidden = false; document.getElementById('gdGo').focus(); }
  window.AdBanaoGuide = { open: open, maybeOpen: function () { if (asked) return; asked = true; if (get() !== '1') open(); } };
  document.getElementById('guideBtn').addEventListener('click', open);
  if (window.__pageReady) window.AdBanaoGuide.maybeOpen();
})();

}
