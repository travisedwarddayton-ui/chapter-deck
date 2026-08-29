"""Build the OBS chapter overlay: light medallion theme + real Azure service icons.

Reads a STACK spec (data-flow stages, each mapped to an Azure service name),
resolves each to a real icon from the Azure_Public_Service_Icons set via
azure_icons.embed(), and writes a self-contained obs_chapter_overlay.html
(icons inlined, no runtime file loads — robust inside OBS' CEF browser source).

The deck is data-driven: change STACK (or feed it from chapter-deck's per-chapter
graphic_spec later) and rebuild. Services with no icon render as honest text tiles.
"""
from __future__ import annotations
import json, pathlib
import azure_icons

OUT = pathlib.Path(__file__).parent / "obs_chapter_overlay.html"

# vertical medallion (lakehouse) data flow. accent = Azure brand-ish per stage.
# `service` is the real Azure service name the resolver looks up; `label` is what we show.
STACK = [
    {"id": "src",    "zone": "SOURCES",     "role": "operational data", "accent": "#0078D4",
     "service": "Azure SQL",                "label": "Azure SQL",        "sub": "apps · line-of-business DBs"},
    {"id": "ingest", "zone": "INGEST",      "role": "batch · stream",   "accent": "#0E6FB8",
     "service": "Data Factories",           "label": "Data Factory",     "sub": "pipelines + Event Hubs"},
    {"id": "bronze", "zone": "BRONZE",      "role": "raw / ingested",   "accent": "#C77B30",
     "service": "Storage Accounts",         "label": "ADLS Gen2",        "sub": "landed as-is · immutable"},
    {"id": "silver", "zone": "SILVER",      "role": "cleaned / conformed", "accent": "#8A929D",
     "service": "Azure Databricks",         "label": "Databricks",       "sub": "validated · joined · dedup"},
    {"id": "gold",   "zone": "GOLD",        "role": "curated / business", "accent": "#C9A227",
     "service": "Azure Synapse Analytics",  "label": "Synapse",          "sub": "marts · KPIs · serving"},
    {"id": "serve",  "zone": "CONSUMPTION", "role": "products",         "accent": "#01A88D",
     "service": "Power BI",                 "label": "Power BI + ML",    "sub": "dashboards · models"},
]

# resolve icons (unique id-prefix per layer so gradients can't collide)
AZ_ICONS = {}
print("resolving icons:")
for i, L in enumerate(STACK):
    em = azure_icons.embed(L["service"], prefix=f"az{i}_")
    AZ_ICONS[L["id"]] = em  # None if unresolved -> JS renders a text tile
    print(f"  {L['zone']:12} {L['service']:26} -> {em['file'] if em else 'TEXT TILE (no icon)'}")

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Architecture overlay — OBS (Azure medallion, light)</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet" />
<style>
  :root {
    --ink:#1A1F27; --muted:#5C6470; --faint:#8A93A0; --line:#E2E6EB;
    --paper:#F6F7F9; --card:#FFFFFF; --arrow:#7A828E;
    --disp:"Space Grotesk",ui-sans-serif,system-ui,sans-serif;
    --body:"Inter",ui-sans-serif,system-ui,sans-serif;
    --mono:"JetBrains Mono",ui-monospace,"SFMono-Regular",monospace;
  }
  * { box-sizing:border-box; }
  html,body { height:100%; width:100%; margin:0; padding:0; }
  body { color:var(--ink); font-family:var(--body); background:transparent; overflow:hidden; }

  .frame { position:fixed; inset:0; width:100%; height:100%; container-type:size; overflow:hidden; background:transparent; }

  /* light paper background — a transparent rounded hole is masked out for the cam (set in JS). */
  #bg { position:absolute; inset:0; z-index:0;
    background:
      radial-gradient(1400px 900px at 16% -8%, #FFFFFF 0%, transparent 55%),
      radial-gradient(1100px 800px at 90% 115%, #EEF1F6 0%, transparent 60%),
      linear-gradient(180deg,#F8F9FB 0%,#EEF1F5 100%); }
  #bg::before { content:""; position:absolute; inset:0;
    background-image:linear-gradient(#00000007 1px,transparent 1px),linear-gradient(90deg,#00000007 1px,transparent 1px);
    background-size:5cqmin 5cqmin;
    -webkit-mask:radial-gradient(120% 90% at 40% 40%,#000 45%,transparent 100%); mask:radial-gradient(120% 90% at 40% 40%,#000 45%,transparent 100%); }

  .stagehead { position:absolute; top:0; left:0; right:0; z-index:6;
    display:flex; align-items:center; justify-content:space-between; padding:3cqmin 3.4cqmin 0; }
  .wordmark { font-family:var(--mono); font-size:2cqmin; letter-spacing:.04em; color:var(--muted); }
  .wordmark b { color:var(--ink); font-weight:600; }
  .chapter { font-family:var(--mono); font-size:1.8cqmin; color:var(--faint); letter-spacing:.04em; }
  .chapter b { color:#0E6FB8; font-weight:600; }

  .stage { position:absolute; top:8cqmin; left:3.4cqmin; right:3.4cqmin; bottom:3.4cqmin; z-index:2; display:flex; gap:3cqmin; }
  .canvas { flex:1.5; position:relative; display:flex; }
  .camera { flex:1; position:relative; }
  .deck { flex:1; width:100%; display:flex; flex-direction:column; gap:1.6cqmin; }

  .layer {
    position:relative; flex:1; border-radius:1.8cqmin; padding:1.2cqmin 1.6cqmin 1.2cqmin 2.4cqmin;
    display:flex; flex-direction:column; justify-content:center;
    background:var(--card); border:1px solid var(--line);
    box-shadow:0 1.2cqmin 3cqmin -1.4cqmin rgba(20,30,55,.25);
    opacity:0; transform:translateY(2cqmin); will-change:opacity,transform; overflow:hidden;
  }
  .layer::before { content:""; position:absolute; left:0; top:0; bottom:0; width:.7cqmin; background:var(--c); }
  .layer::after  { content:""; position:absolute; left:0; right:0; top:0; height:.28cqmin;
    background:linear-gradient(90deg,var(--c),color-mix(in srgb,var(--c) 10%,transparent)); opacity:.9; }
  .eyebrow { display:flex; align-items:baseline; gap:1cqmin; font-family:var(--mono); font-size:1.4cqmin;
    letter-spacing:.14em; text-transform:uppercase; color:var(--c); margin-bottom:.7cqmin; }
  .eyebrow .idx { color:var(--c); font-weight:600; }
  .eyebrow .zone { color:var(--ink); font-weight:600; letter-spacing:.1em; }
  .eyebrow .role { color:var(--faint); letter-spacing:.04em; text-transform:none; margin-left:auto; font-weight:400; }
  .row { display:flex; align-items:center; gap:1.6cqmin; }
  .ic { width:6.4cqmin; height:6.4cqmin; flex:0 0 auto; display:grid; place-items:center;
    background:color-mix(in srgb,var(--c) 9%,#fff); border:1px solid color-mix(in srgb,var(--c) 22%,var(--line));
    border-radius:1.3cqmin; }
  .ic svg { width:4.6cqmin; height:4.6cqmin; display:block; }
  .ic.tile { font-family:var(--mono); font-size:1.5cqmin; font-weight:600; color:var(--c); }
  .txt { min-width:0; }
  .nm { font-family:var(--disp); font-weight:600; font-size:2.5cqmin; line-height:1.05; color:var(--ink); }
  .nm .svc { font-family:var(--mono); font-weight:400; font-size:1.5cqmin; color:var(--muted); margin-left:.8cqmin; }
  .sub { font-size:1.6cqmin; color:var(--muted); margin-top:.45cqmin; }

  /* camera region — transparent hole; cam comes from a v4l2 source BEHIND this browser source. */
  .feed { position:absolute; inset:0; border-radius:2.4cqmin; overflow:hidden; background:transparent;
    border:1.5px solid #cfd6e0; box-shadow:0 2cqmin 5cqmin -2cqmin rgba(20,30,55,.4); }
  .tc { position:absolute; top:2cqmin; right:2cqmin; display:inline-flex; align-items:center; gap:.9cqmin;
    font-family:var(--mono); font-size:1.7cqmin; color:#fff; background:#1A1F27cc; padding:.5cqmin 1.2cqmin;
    border-radius:1cqmin; backdrop-filter:blur(2px); letter-spacing:.05em; }
  .tc i { width:1.3cqmin; height:1.3cqmin; border-radius:50%; background:#ff5d73; box-shadow:0 0 8px #ff5d73; animation:blink 1.4s steps(1) infinite; }
  @keyframes blink { 50% { opacity:.2; } }
  .lower3 { position:absolute; left:2cqmin; bottom:2cqmin; padding:1.1cqmin 1.6cqmin; border-radius:1.4cqmin;
    background:#ffffffe6; border:1px solid var(--line); box-shadow:0 1cqmin 3cqmin -1cqmin rgba(20,30,55,.35); }
  .lower3 .nm2 { font-family:var(--disp); font-weight:700; font-size:2.3cqmin; line-height:1; color:var(--ink); }
  .lower3 .rl { font-family:var(--mono); font-size:1.5cqmin; color:var(--muted); margin-top:.6cqmin; letter-spacing:.03em; }

  .wires { position:absolute; inset:0; z-index:5; pointer-events:none; overflow:visible; }
  .wire { fill:none; stroke-linecap:round; }
  .flowlabel { font-family:var(--mono); font-size:1.4cqmin; fill:var(--muted); letter-spacing:.04em; }

  .hud { position:absolute; left:.4cqmin; bottom:-.2cqmin; z-index:1; font-family:var(--mono); font-size:1.5cqmin; color:var(--faint); }
  .hud .val { color:var(--muted); } .hud .val b { color:#0E6FB8; font-weight:600; }
  @media (prefers-reduced-motion: reduce) { .tc i { animation:none; } }
</style>
</head>
<body>
  <div class="frame" id="frame">
    <div id="bg"></div>
    <div class="stagehead">
      <div class="wordmark">▸ realtimedata · <b>data architecture</b></div>
      <div class="chapter">ch.02 · <b>the medallion lakehouse</b></div>
    </div>
    <svg class="wires" id="wires" preserveAspectRatio="none"><defs id="wiredefs"></defs></svg>
    <div class="stage">
      <div class="canvas">
        <div class="deck" id="deck"></div>
        <div class="hud"><span class="val">azure · <b>medallion</b> data flow</span></div>
      </div>
      <div class="camera">
        <div class="feed" id="feed">
          <div class="tc"><i></i><span id="tcval">00:00:00</span></div>
          <div class="lower3"><div class="nm2">Travis</div><div class="rl">· building in public</div></div>
        </div>
      </div>
    </div>
  </div>
<script>
const STACK = __STACK__;
const AZ_ICONS = __ICONS__;
(() => {
  const frame=document.getElementById('frame'), deck=document.getElementById('deck'), bg=document.getElementById('bg');
  const svg=document.getElementById('wires'), defs=document.getElementById('wiredefs'), feed=document.getElementById('feed');
  const tcEl=document.getElementById('tcval');
  const reduce=window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const layerEls=[];
  STACK.slice().reverse().forEach(L=>{
    const pos=STACK.findIndex(s=>s.id===L.id);
    const ic=AZ_ICONS[L.id];
    const icHtml = ic ? `<svg viewBox="${ic.viewBox}" xmlns="http://www.w3.org/2000/svg">${ic.svg}</svg>`
                      : `<span>${(L.label||'').slice(0,4)}</span>`;
    const el=document.createElement('div'); el.className='layer'; el.style.setProperty('--c',L.accent); el.dataset.pos=pos;
    el.innerHTML=`<div class="eyebrow"><span class="idx">${String(pos+1).padStart(2,'0')}</span><span class="zone">${L.zone}</span><span class="role">${L.role}</span></div>
      <div class="row"><span class="ic${ic?'':' tile'}">${icHtml}</span>
        <div class="txt"><div class="nm">${L.label}<span class="svc">${L.service}</span></div><div class="sub">${L.sub}</div></div></div>`;
    deck.appendChild(el); layerEls[pos]=el;
  });

  STACK.forEach(L=>{
    const m=document.createElementNS('http://www.w3.org/2000/svg','marker');
    m.setAttribute('id',`arw-${L.id}`); m.setAttribute('viewBox','0 0 10 10'); m.setAttribute('refX','6'); m.setAttribute('refY','5');
    m.setAttribute('markerWidth','5'); m.setAttribute('markerHeight','5'); m.setAttribute('orient','auto-start-reverse');
    const p=document.createElementNS('http://www.w3.org/2000/svg','path'); p.setAttribute('d','M0,0 L10,5 L0,10 z'); p.setAttribute('fill',L.accent); m.appendChild(p); defs.appendChild(m);
  });
  (()=>{ const m=document.createElementNS('http://www.w3.org/2000/svg','marker'); m.setAttribute('id','arw-you'); m.setAttribute('viewBox','0 0 10 10'); m.setAttribute('refX','6'); m.setAttribute('refY','5'); m.setAttribute('markerWidth','5'); m.setAttribute('markerHeight','5'); m.setAttribute('orient','auto-start-reverse'); const p=document.createElementNS('http://www.w3.org/2000/svg','path'); p.setAttribute('d','M0,0 L10,5 L0,10 z'); p.setAttribute('fill','#7A828E'); m.appendChild(p); defs.appendChild(m); })();
  (()=>{ const f=document.createElementNS('http://www.w3.org/2000/svg','filter'); f.setAttribute('id','glow'); f.setAttribute('x','-200%'); f.setAttribute('y','-200%'); f.setAttribute('width','500%'); f.setAttribute('height','500%'); const b=document.createElementNS('http://www.w3.org/2000/svg','feGaussianBlur'); b.setAttribute('stdDeviation','2.2'); b.setAttribute('result','b'); const mg=document.createElementNS('http://www.w3.org/2000/svg','feMerge'); ['b','SourceGraphic'].forEach(s=>{const n=document.createElementNS('http://www.w3.org/2000/svg','feMergeNode'); n.setAttribute('in',s); mg.appendChild(n);}); f.appendChild(b); f.appendChild(mg); defs.appendChild(f); })();

  function applyHole(){
    const fb=frame.getBoundingClientRect(), r=feed.getBoundingClientRect();
    const x=r.left-fb.left, y=r.top-fb.top, w=r.width, h=r.height, rad=Math.min(w,h)*0.027;
    const W=fb.width, H=fb.height;
    const outer=`M0 0 H${W} V${H} H0 Z`;
    const inner=`M${x+rad} ${y} h${w-2*rad} a${rad} ${rad} 0 0 1 ${rad} ${rad} v${h-2*rad} a${rad} ${rad} 0 0 1 ${-rad} ${rad} h${-(w-2*rad)} a${rad} ${rad} 0 0 1 ${-rad} ${-rad} v${-(h-2*rad)} a${rad} ${rad} 0 0 1 ${rad} ${-rad} Z`;
    const s=`<svg xmlns='http://www.w3.org/2000/svg' width='${W}' height='${H}' viewBox='0 0 ${W} ${H}'><path fill='#fff' fill-rule='evenodd' d='${outer} ${inner}'/></svg>`;
    const uri="url(\"data:image/svg+xml;utf8,"+encodeURIComponent(s)+"\")";
    bg.style.webkitMaskImage=bg.style.maskImage=uri;
    bg.style.webkitMaskRepeat=bg.style.maskRepeat="no-repeat";
    bg.style.webkitMaskSize=bg.style.maskSize="100% 100%";
  }
  const fu=()=>{ const fb=frame.getBoundingClientRect(); return Math.min(fb.width,fb.height)/100; };

  let wires=[];
  function buildWires(){
    wires.forEach(w=>{ w.path.remove(); if(w.label) w.label.remove(); }); wires=[];
    const fb=frame.getBoundingClientRect(); svg.setAttribute('viewBox',`0 0 ${fb.width} ${fb.height}`);
    for(let i=0;i<STACK.length-1;i++){
      const lo=layerEls[i].getBoundingClientRect(), up=layerEls[i+1].getBoundingClientRect();
      const sx=lo.left+lo.width/2-fb.left, sy=lo.top+lo.height/2-fb.top;
      const ex=up.left+up.width/2-fb.left, ey=up.bottom-fb.top, my=(sy+ey)/2;
      const d=`M ${sx} ${sy} C ${sx} ${my}, ${ex} ${my}, ${ex} ${ey}`;
      const dest=STACK[i+1];
      const path=document.createElementNS('http://www.w3.org/2000/svg','path');
      path.setAttribute('d',d); path.setAttribute('class','wire'); path.setAttribute('stroke',dest.accent);
      path.setAttribute('stroke-opacity','0.55'); path.setAttribute('stroke-width','2.4'); path.setAttribute('marker-end',`url(#arw-${dest.id})`);
      svg.appendChild(path);
      wires.push({path,label:null,dest,len:path.getTotalLength(),accent:dest.accent});
    }
    const top=layerEls[STACK.length-1].getBoundingClientRect(), cam=feed.getBoundingClientRect();
    const sx2=top.right-fb.left, sy2=top.top+top.height/2-fb.top, ex2=cam.left-fb.left, ey2=cam.top+cam.height/2-fb.top, mx2=(sx2+ex2)/2;
    const d2=`M ${sx2} ${sy2} C ${mx2} ${sy2}, ${mx2} ${ey2}, ${ex2} ${ey2}`;
    const ap=document.createElementNS('http://www.w3.org/2000/svg','path');
    ap.setAttribute('d',d2); ap.setAttribute('class','wire'); ap.setAttribute('stroke','#7A828E'); ap.setAttribute('stroke-opacity','0.5'); ap.setAttribute('stroke-width','1.8'); ap.setAttribute('stroke-dasharray','1 6'); ap.setAttribute('marker-end','url(#arw-you)');
    svg.appendChild(ap);
    const al=document.createElementNS('http://www.w3.org/2000/svg','text'); al.setAttribute('class','flowlabel'); al.setAttribute('x',mx2); al.setAttribute('y',(sy2+ey2)/2-1.2*fb.height/100); al.setAttribute('text-anchor','middle'); al.textContent='served live'; svg.appendChild(al);
    wires.push({path:ap,label:al,dest:{id:'you'},len:ap.getTotalLength(),accent:'#7A828E',arc:true});
  }

  const PKT={perWire:2,speed:0.30}; const pktEls=[];
  function buildPackets(){
    pktEls.forEach(g=>g.remove()); pktEls.length=0;
    wires.forEach((w,wi)=>{ const count=w.arc?1:PKT.perWire;
      for(let k=0;k<count;k++){ const g=document.createElementNS('http://www.w3.org/2000/svg','g');
        for(let t=3;t>=0;t--){ const c=document.createElementNS('http://www.w3.org/2000/svg','circle'); const head=t===0; c.setAttribute('r',(head?0.7:0.7-t*0.15)*fu()); c.setAttribute('fill',w.accent); c.setAttribute('opacity',head?1:(0.45-t*0.1)); if(head) c.setAttribute('filter','url(#glow)'); g.appendChild(c); }
        svg.appendChild(g); pktEls.push(g); g._wire=wi; g._phase=(k/count)+wi*0.13; } });
  }

  const LOOP=11,STAGGER=0.26,APPEAR=0.7,FADE=0.8; let start=performance.now()/1000, lastTick=start, tcBase=14;
  const ease=x=>x<0?0:x>1?1:1-Math.pow(1-x,3);
  function loop(nowMs){
    const now=nowMs/1000, t=now-start, lt=t%LOOP;
    const dop=lt>(LOOP-FADE)?Math.max(0,1-(lt-(LOOP-FADE))/FADE):1;
    deck.style.opacity=svg.style.opacity=reduce?1:dop;
    layerEls.forEach((el,pos)=>{ const p=reduce?1:ease((lt-pos*STAGGER)/APPEAR); el.style.opacity=p; el.style.transform=`translateY(${(1-p)*2}cqmin)`; });
    wires.forEach((w,i)=>{ const order=w.arc?STACK.length:i; const drawn=reduce?1:ease((lt-(order*STAGGER+0.35))/0.5); if(!w.arc){ w.path.style.strokeDasharray=w.len; w.path.style.strokeDashoffset=w.len*(1-drawn); } else { w.path.style.opacity=drawn; } w._drawn=drawn; if(w.label) w.label.style.opacity=drawn*0.9; });
    pktEls.forEach(g=>{ const w=wires[g._wire]; if(!w||w._drawn<0.999){ g.style.opacity=0; return; } g.style.opacity=1; const ph=(t*PKT.speed+g._phase)%1, total=w.len, kids=g.childNodes; for(let n=0;n<kids.length;n++){ const back=(kids.length-1-n)*0.022; const pp=Math.max(0,ph-back); const pt=w.path.getPointAtLength(pp*total); kids[n].setAttribute('cx',pt.x); kids[n].setAttribute('cy',pt.y); } });
    if(now-lastTick>=0.5){ const secs=Math.floor(tcBase+t); tcEl.textContent=`00:${String(Math.floor(secs/60)).padStart(2,'0')}:${String(secs%60).padStart(2,'0')}`; lastTick=now; }
    requestAnimationFrame(loop);
  }
  function rebuild(){ buildWires(); buildPackets(); applyHole(); }
  window.addEventListener('resize',()=>{ clearTimeout(window._rz); window._rz=setTimeout(rebuild,140); });
  if(document.fonts&&document.fonts.ready) document.fonts.ready.then(rebuild);
  requestAnimationFrame(()=>{ rebuild(); requestAnimationFrame(loop); });
})();
</script>
</body>
</html>
"""

html = (TEMPLATE
        .replace("__STACK__", json.dumps(STACK))
        .replace("__ICONS__", json.dumps(AZ_ICONS)))
OUT.write_text(html)
print(f"\nwrote {OUT}  ({len(html)//1024} KB)")
