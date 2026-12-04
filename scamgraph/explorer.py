"""Bonus: interactive graph explorer. One command writes a single offline HTML file.

    python -m scamgraph explore            ->  out/explorer.html

Everything is precomputed with the same pivot engine and clustering as Parts A and B
(no answer key is read) and embedded in the page. Plain HTML + JavaScript, no libraries, works offline.
"""
import json
import os

from . import cluster as C
from .graph import World, pivot, ROOT, label

FIELDS = ["domain", "ip", "kit_hash", "cert_fp", "tracker_id", "upi", "phone", "telegram"]
SHORT = {"domain": "domain", "ip": "IP", "kit_hash": "kit", "cert_fp": "cert", "tracker_id": "tracker",
         "upi": "UPI", "phone": "phone", "telegram": "telegram"}


def build_data(w):
    camps = C.cluster(w)
    assign = C.assign_indicators(w, camps)
    camp_info = []
    for i, m in enumerate(camps):
        p = C.profile(w, m)
        camp_info.append({"id": i, "size": p["domains"], "first": p["first_registered"], "last": p["last_registered"],
                          "live": p["live_domains"], "sample": m[0]})
    nodes = {}

    def add_node(kind, value):
        key = value
        if key in nodes:
            return
        n = {"k": kind, "c": assign.get("%s:%s" % (kind, value))}
        if kind == "domain":
            d = w.domains[value]
            n["rec"] = {k: d[k] for k in ("registered", "registrar", "status", "ip") if d.get(k)}
        else:
            n["deg"] = w.degree(kind, value)
            n["hub"] = w.is_hub(kind, value)
        nodes[key] = n

    for d in w.domains:
        add_node("domain", d)
    for (f, v) in w.users:
        add_node(f, v)
    pivots = {}
    for key, n in nodes.items():
        r = pivot(w, key)
        if "error" in r:
            continue
        rel = []
        for x in r["related"]:
            h = x["path"][-1]
            rel.append([x["value"], x["confidence"], h["from"], h["reason"], h["link_confidence"]])
        weak = [[x["value"], x["confidence"], x["note"]] for x in r["not_followed_weak_clues"][:12]]
        doms = [x["value"] for x in r["related"] if x["kind"] == "domain"]
        if n["k"] == "domain":
            doms.append(key)
        live = sum(1 for d in set(doms) if w.domains[d]["status"] == "live")
        regs = sorted(w.domains[d]["registered"] for d in set(doms))
        pivots[key] = {"rel": rel, "weak": weak, "weak_total": r["weak_clue_count"],
                       "summary": {"domains": len(set(doms)), "live": live,
                                   "first": regs[0] if regs else None, "last": regs[-1] if regs else None}}
    for key in nodes:
        for x in pivots.get(key, {}).get("rel", []):
            pass
    # nodes referenced by pivots must carry their kind for the page
    return {"camps": camp_info, "nodes": nodes, "pivots": pivots, "kinds": SHORT}


def build(out_dir=None):
    out_dir = out_dir or os.path.join(ROOT, "out")
    os.makedirs(out_dir, exist_ok=True)
    w = World()
    data = build_data(w)
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.replace("/*DATA*/", blob)
    path = os.path.join(out_dir, "explorer.html")
    with open(path, "w") as f:
        f.write(html)
    return "Wrote %s (%d KB). Open it in any browser." % (path, len(html) // 1024)


TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Scam Graph Explorer</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{margin:0;overflow:hidden;font:14px/1.4 system-ui,Segoe UI,Arial,sans-serif;color:#1c2430;background:#f4f1ea;display:flex;height:100vh}
#side{width:330px;background:#fbf9f4;border-right:1px solid #e1dccf;padding:14px;overflow:auto}
#main{flex:1;position:relative}
h1{font-family:Georgia,'Times New Roman',serif;font-size:19px;margin:0 0 2px}h2{font-size:13px;margin:16px 0 6px;text-transform:uppercase;letter-spacing:.04em;color:#5b6577}
.sub{color:#5b6577;font-size:12px;margin-bottom:10px}
input,select{width:100%;padding:8px;border:1px solid #bfc6d3;border-radius:6px;font-size:13px;margin-bottom:6px}
button{cursor:pointer;border:1px solid #bfc6d3;background:#fff;border-radius:6px;padding:5px 9px;font-size:12px}
button.pri{background:#b8371f;color:#fff;border-color:#b8371f}
.camp{display:flex;align-items:center;gap:8px;padding:4px 6px;border-radius:6px;cursor:pointer;font-size:12px}.camp:hover{background:#eef1f6}
.dot{width:12px;height:12px;border-radius:50%;flex:none}
#svg{width:100%;height:100%;background:#f4f1ea}
#panel{position:absolute;right:12px;top:12px;width:340px;max-height:calc(100% - 24px);overflow:auto;background:#fff;border:1px solid #dde1e8;border-radius:10px;padding:12px;box-shadow:0 2px 10px rgba(0,0,0,.08);font-size:13px}
#panel h3{margin:0 0 4px;font-size:14px;word-break:break-all}
.kv{color:#5b6577}.pill{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px;background:#eef1f6;margin-right:4px}
.hop{border-left:3px solid #c9d1e0;padding-left:8px;margin:6px 0;font-size:12px}
.legend{font-size:12px;color:#5b6577}.legend div{margin:3px 0}
code{background:#eef1f6;padding:1px 4px;border-radius:4px;font-size:12px;word-break:break-all}
.hi{background:#fff4d6;padding:8px;border-radius:6px;margin-top:8px;font-size:12px}
text{pointer-events:none;font-size:10px;fill:#2b3446}
.node{cursor:pointer}.node:hover circle,.node:hover rect{stroke:#000;stroke-width:2}
</style></head><body>
<div id="side">
<h1>Scam Graph Explorer</h1>
<div class="sub">Fictional world. Pick a seed, see everything connected, with a reason and confidence for every link.</div>
<h2>Seed</h2>
<input id="q" list="all" placeholder="Type a domain, UPI ID, phone, tracker, cert..." autocomplete="off">
<datalist id="all"></datalist>
<button class="pri" id="go">Show connections</button>
<select id="ex" style="margin-top:8px"><option value="">Example seeds...</option></select>
<h2>Campaigns found (Part B)</h2>
<div id="camps"></div>
<h2>How to read it</h2>
<div class="legend">
<div><b>Colour</b> = campaign cluster. Grey = not part of any campaign (hub or unclustered).</div>
<div><b>Circle</b> = domain, <b>square</b> = other indicator (UPI, phone, tracker, cert, kit, IP).</div>
<div><b>Solid line</b> = link we trust (>= 0.5), thicker = stronger. Number = link confidence.</div>
<div><b>Dashed grey line</b> = weak clue, <u>not followed</u> (e.g. shared hosting).</div>
<div>Node ring label = confidence the node belongs to the seed's operation (product of links on its path).</div>
</div>
<div class="hi">Case file: pick a seed, then run <code id="cmd">python -m scamgraph casefile SEED</code> for the PDF + JSON + takedown draft.</div>
</div>
<div id="main"><svg id="svg"></svg><div id="panel"></div></div>
<script>
const D = /*DATA*/;
const EXQ=location.hash.match(/ex=(link|campaign)/);
const PAL=["#1f77b4","#e8710a","#2ca02c","#c2185b","#7b3fb5","#0097a7","#8d6e63","#d4a017"];
const GREY="#aab2c0";
const SHORT=D.kinds;
const $=id=>document.getElementById(id);
const col=c=>c==null?GREY:PAL[c%PAL.length];
const kindOf=v=>D.nodes[v]?D.nodes[v].k:"?";
let seed=null,sel=null,showWeak=true,G=null,lastEx=null;

// sidebar
const all=Object.keys(D.nodes).sort();
$("all").innerHTML=all.map(v=>`<option value="${v}">${SHORT[kindOf(v)]}</option>`).join("");
$("camps").innerHTML=D.camps.map(c=>`<div class="camp" data-s="${c.sample}"><span class="dot" style="background:${col(c.id)}"></span><span><b>Cluster ${c.id}</b>: ${c.size} domains, ${c.live} live<br><span class="kv">registered ${c.first} to ${c.last}</span></span></div>`).join("");
document.querySelectorAll(".camp").forEach(e=>e.onclick=()=>setSeed(e.dataset.s));
// example seeds
const ex=[];
D.camps.forEach(c=>ex.push(["Cluster "+c.id+" sample domain",c.sample]));
for(const v of all){const n=D.nodes[v];if(n.k==="upi"&&n.hub)ex.push(["Public collection UPI (hub, should not link)",v]);if(n.k==="ip"&&n.hub&&ex.length<14)ex.push(["Shared hosting IP (weak clue)",v]);}
for(const c of D.camps){const dd=all.find(v=>D.nodes[v].k==="upi"&&D.nodes[v].c===c.id);if(dd)ex.push(["Cluster "+c.id+" UPI ID",dd]);}
$("ex").innerHTML+=ex.map(e=>`<option value="${e[1]}">${e[0]}</option>`).join("");
$("ex").onchange=e=>{if(e.target.value)setSeed(e.target.value)};
$("go").onclick=()=>{const v=$("q").value.trim();if(D.pivots[v])setSeed(v);else alert("Not in this world: "+v)};
$("q").onkeydown=e=>{if(e.key==="Enter")$("go").click()};

function setSeed(v,s){seed=v;sel=s||v;$("q").value=v;$("cmd").textContent="python -m scamgraph casefile "+v;location.hash="seed="+encodeURIComponent(v)+(s?"&sel="+encodeURIComponent(s):"");draw();}
window.onhashchange=()=>{};

function build(){
  const P=D.pivots[seed];const nodes=new Map(),edges=[];
  nodes.set(seed,{id:seed,conf:1,depth:0,parent:null});
  P.rel.forEach(r=>{nodes.set(r[0],{id:r[0],conf:r[1],depth:0,parent:r[2],reason:r[3],link:r[4]});});
  P.rel.forEach(r=>{edges.push({a:r[2],b:r[0],conf:r[4],reason:r[3],weak:false});});
  if(showWeak){let n=0;P.weak.forEach(w=>{if(nodes.has(w[0])||n>=10)return;const m=w[2].match(/^(.*?) -> /);const from=m&&nodes.has(m[1])?m[1]:seed;nodes.set(w[0],{id:w[0],conf:w[1],weak:true,parent:from,reason:w[2]});edges.push({a:from,b:w[0],conf:w[1],reason:w[2],weak:true});n++;});}
  // depth
  nodes.forEach(n=>{let d=0,c=n;while(c.parent&&nodes.has(c.parent)&&d<20){c=nodes.get(c.parent);d++}n.depth=d;});
  return {nodes:[...nodes.values()],edges,map:nodes,P};
}
function layout(G,W,H){
  const byD={};G.nodes.forEach(n=>{(byD[n.depth]=byD[n.depth]||[]).push(n)});
  const cx=W/2,cy=H/2;
  Object.keys(byD).forEach(d=>{const arr=byD[d];arr.forEach((n,i)=>{const ang=(i/arr.length)*6.283+d*0.7;const r=d==0?0:70+d*110;n.x=cx+Math.cos(ang)*r;n.y=cy+Math.sin(ang)*r;n.vx=0;n.vy=0;});});
  const idx=new Map(G.nodes.map(n=>[n.id,n]));
  for(let it=0;it<350;it++){
    for(let i=0;i<G.nodes.length;i++)for(let j=i+1;j<G.nodes.length;j++){const a=G.nodes[i],b=G.nodes[j];let dx=a.x-b.x,dy=a.y-b.y,d2=dx*dx+dy*dy+.01;if(d2>90000)continue;const f=2600/d2,d=Math.sqrt(d2);dx/=d;dy/=d;a.vx+=dx*f;a.vy+=dy*f;b.vx-=dx*f;b.vy-=dy*f;}
    G.edges.forEach(e=>{const a=idx.get(e.a),b=idx.get(e.b);if(!a||!b)return;let dx=b.x-a.x,dy=b.y-a.y,d=Math.sqrt(dx*dx+dy*dy)+.01;const L=e.weak?150:95;const f=(d-L)*0.02;dx/=d;dy/=d;a.vx+=dx*f;a.vy+=dy*f;b.vx-=dx*f;b.vy-=dy*f;});
    G.nodes.forEach(n=>{n.vx+=(cx-n.x)*0.002;n.vy+=(cy-n.y)*0.002;n.x+=n.vx*.6;n.y+=n.vy*.6;n.vx*=.55;n.vy*=.55;if(n.id===seed){n.x=cx;n.y=cy}n.x=Math.max(90,Math.min(W-90,n.x));n.y=Math.max(40,Math.min(H-40,n.y));});
  }
  return idx;
}
function short(v){return v.length>22?v.slice(0,20)+"..":v}
function draw(){
  const svg=$("svg"),W=svg.clientWidth,H=svg.clientHeight;G=build();const idx=layout(G,W-340,H);
  let h="";
  G.edges.forEach(e=>{const a=idx.get(e.a),b=idx.get(e.b);if(!a||!b)return;
    const w=e.weak?1.2:1+e.conf*3.5;
    h+=`<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="${e.weak?"#9aa3b5":"#5b6577"}" stroke-width="${w}" ${e.weak?'stroke-dasharray="5 4"':''} opacity="${e.weak?.8:.7}"><title>${e.reason} (confidence ${e.conf})</title></line>`;
    h+=`<text x="${(a.x+b.x)/2}" y="${(a.y+b.y)/2}" text-anchor="middle" style="font-size:9px;fill:${e.weak?"#7b8497":"#3b4560"}">${e.conf}</text>`;});
  G.nodes.forEach(n=>{const info=D.nodes[n.id]||{k:"?"};const c=info.hub?GREY:col(info.c);const isSeed=n.id===seed;const r=isSeed?15:(info.k==="domain"?9:8);
    const stroke=n.id===sel?"#000":(n.weak?"#9aa3b5":"#fff");const sw=n.id===sel?3:(isSeed?3:1.5);
    const dash=n.weak?'stroke-dasharray="3 2"':"";
    const shape=info.k==="domain"?`<circle r="${r}" fill="${n.weak?"#fff":c}" stroke="${n.weak?"#9aa3b5":stroke}" stroke-width="${sw}" ${dash}/>`:`<rect x="${-r}" y="${-r}" width="${2*r}" height="${2*r}" rx="3" fill="${n.weak?"#fff":c}" stroke="${n.weak?"#9aa3b5":stroke}" stroke-width="${sw}" ${dash}/>`;
    const lab=(info.k!=="domain"||isSeed||n.id===sel)?`<text y="${r+11}" text-anchor="middle">${SHORT[info.k]}: ${short(n.id)}</text>`:"";
    h+=`<g class="node" data-id="${n.id}" transform="translate(${n.x},${n.y})"><title>${n.id}</title>${shape}${lab}${n.id!==seed?`<text y="3" text-anchor="middle" style="font-size:8px;fill:#fff;font-weight:600">${n.weak?"":Math.round(n.conf*100)}</text>`:""}</g>`;});
  svg.innerHTML=h;
  svg.querySelectorAll(".node").forEach(g=>g.onclick=()=>{sel=g.dataset.id;location.hash="seed="+encodeURIComponent(seed)+"&sel="+encodeURIComponent(sel);draw();});
  panel();
}
function pathTo(id){const out=[];let c=G.map.get(id);let g=0;while(c&&c.parent&&g++<20){out.unshift(c);c=G.map.get(c.parent)}return out;}
function panel(){
  const P=D.pivots[seed],S=P.summary,n=D.nodes[sel]||{k:"?"},gn=G.map.get(sel);
  let h=`<h3>${sel}</h3><div><span class="pill">${SHORT[n.k]}</span>`;
  if(n.c!=null)h+=`<span class="pill" style="background:${col(n.c)};color:#fff">cluster ${n.c}</span>`;else h+=`<span class="pill">no campaign</span>`;
  if(n.hub)h+=`<span class="pill">hub: shared by ${n.deg} domains</span>`;h+=`</div>`;
  if(n.rec)h+=`<div class="kv" style="margin-top:6px">registered ${n.rec.registered} &middot; ${n.rec.registrar||""} &middot; status ${n.rec.status}${n.rec.ip?" &middot; IP "+n.rec.ip:""}</div>`;
  else if(n.deg)h+=`<div class="kv" style="margin-top:6px">used on ${n.deg} domain(s)</div>`;
  if(gn&&sel!==seed){
    h+=`<h2>Why it is linked (${gn.weak?"weak, not followed":"confidence "+gn.conf})</h2>`;
    if(gn.weak)h+=`<div class="hop">${gn.reason}</div>`;
    else pathTo(sel).forEach(x=>{h+=`<div class="hop"><b>${x.parent}</b> &rarr; <b>${x.id}</b><br>${x.reason}<br><span class="kv">link confidence ${x.link}</span></div>`;});
    h+=`<div class="kv">Confidence is the product of the link confidences, so every extra step is weaker.</div>`;
  }else if(sel===seed){h+=`<h2>This is the seed</h2><div class="kv">${P.rel.length} connected indicators at confidence 0.5 or more. ${P.weak_total} weak clue(s) were not followed.</div>`;}
  if(location.protocol.startsWith("http")){h+=`<div style="margin-top:8px"><button class="pri" onclick="explain('link')">Explain this link</button>`+(n.c!=null?` <button onclick="explain('campaign')">Explain this campaign</button>`:"")+`<div id="exbox" class="hi" style="display:none"></div></div>`;}
  h+=`<div style="margin-top:8px"><button onclick="setSeed(sel)">Use as seed</button> <button onclick="showWeak=!showWeak;draw()">${showWeak?"Hide":"Show"} weak clues</button></div>`;
  h+=`<h2>Case file for seed</h2><div class="kv"><b>${S.domains}</b> domains tied to <code>${seed}</code>, <b>${S.live}</b> live${S.first?", registered "+S.first+" to "+S.last:""}.<br>Who acts: registrars (suspend live domains), bank/UPI provider (freeze UPI IDs), telecom (block numbers), police via 1930 / cybercrime.gov.in.<br>Full PDF + JSON: <code>python -m scamgraph casefile ${seed}</code></div>`;
  $("panel").innerHTML=h;
  if(lastEx&&lastEx.sel===sel&&$("exbox")){$("exbox").style.display="block";$("exbox").innerHTML=lastEx.html}
}
async function explain(kind){const b=$("exbox");b.style.display="block";b.textContent="Explaining...";
  const n=D.nodes[sel]||{};
  const u=kind==="link"?"/api/explain?kind=link&seed="+encodeURIComponent(seed)+"&target="+encodeURIComponent(sel):"/api/explain?kind=campaign&id="+n.c;
  try{const d=await (await fetch(u)).json();if(d.error){b.textContent=d.error;return}
   b.innerHTML="<b>"+(d.source==="ai"?"AI explanation":"Explanation")+"</b><br>"+esc(d.text)+(d.note?'<div class="kv" style="margin-top:6px">'+esc(d.note)+"</div>":"");lastEx={sel:sel,html:b.innerHTML};
  }catch(e){b.textContent="Could not load the explanation."}}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]))}
const m=location.hash.match(/seed=([^&]+)(?:&sel=([^&]+))?/);
const first=m&&D.pivots[decodeURIComponent(m[1])]?decodeURIComponent(m[1]):D.camps[0].sample;
setSeed(first,m&&m[2]?decodeURIComponent(m[2]):undefined);
window.onresize=draw;
if(EXQ&&$("exbox"))explain(EXQ[1]);
</script></body></html>
'''
