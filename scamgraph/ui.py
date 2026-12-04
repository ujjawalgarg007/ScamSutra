"""Web interface for all four parts. One command, standard library only, runs offline.

    python -m scamgraph ui            ->  http://127.0.0.1:8765

Tabs: Graph (Part A pivot, interactive explorer), Campaigns (Part B + score),
Case file (Part C, PDF/JSON/takedown download), Business Kundli (Part D).
Listens on 127.0.0.1 only.
"""
import json
import os
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from . import cluster as C
from .graph import World, ROOT
from . import explorer as X
from . import ingest as I

OUT = I.OUT
READONLY = os.environ.get("SCAMGRAPH_READONLY") == "1"   # public demo: no uploads, no reset


class App:
    def __init__(self):
        self.extra = I.load_extra()
        self.load()

    def load(self):
        self.w = World(extra=self.extra)
        self.camps = C.cluster(self.w)
        data = X.build_data(self.w)
        blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
        self.explorer_html = X.TEMPLATE.replace("/*DATA*/", blob)
        from .kundli import Kundli
        self.kundli = Kundli()
        self.kundli.world, self.kundli.camps = self.w, self.camps
        self.kundli.dom2camp = {d: i for i, m in enumerate(self.camps) for d in m}
        self.version = getattr(self, "version", 0) + 1

    def ingest(self, text):
        rows, errs = I.parse_upload(text)
        if not rows:
            return {"error": "No valid rows found.", "problems": errs[:10]}
        before = len(self.w.domains)
        self.extra = I.merge_and_save(self.extra, rows)
        self.load()
        return {"added": len(rows), "domains_before": before, "domains_now": len(self.w.domains),
                "campaigns_now": len(self.camps), "problems": errs[:10]}

    def reset(self):
        self.extra = []
        I.clear_extra()
        self.load()
        return {"domains_now": len(self.w.domains), "campaigns_now": len(self.camps)}

    def status(self):
        return {"domains": len(self.w.domains), "extra": len(self.extra), "campaigns": len(self.camps),
                "version": self.version,
                "ai": bool(os.environ.get("GEMINI_API_KEY")), "readonly": READONLY}

    def campaigns(self):
        rows = []
        for i, m in enumerate(self.camps):
            p = C.profile(self.w, m)
            rows.append({"id": i, "domains": p["domains"], "live": p["live_domains"], "first": p["first_registered"],
                         "last": p["last_registered"], "sample": m[0]})
        s = C.score(self.w, self.camps, os.path.join(ROOT, "world", "answer_key.json"))
        return {"campaigns": rows, "extra": len(self.extra),
                "score": {"precision": s["precision"], "recall": s["recall"], "f1": s["f1"], "elements": s["elements"]}}

    def casefile(self, seed):
        from .casefile import build
        msg = build(self.w, seed, OUT)
        if msg.startswith("Wrote"):
            base = "casefile_" + "".join(c if c.isalnum() else "_" for c in seed)
            return {"message": msg.replace(ROOT + os.sep, ""), "files": [base + ".pdf", base + ".json", base + "_takedown_draft.txt"]}
        return {"error": msg}

    def kundli_check(self, text):
        res = self.kundli.check(text)
        return res


PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Scam Graph</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--paper:#f4f1ea;--card:#fffdf8;--ink:#1c2430;--mute:#6b7280;--line:#e1dccf;--rail:#17202b;--red:#b8371f;--green:#2f7d4f;--amber:#b7791f}
*{box-sizing:border-box}
body{margin:0;font:14px/1.5 -apple-system,"Segoe UI",system-ui,sans-serif;color:var(--ink);background:var(--paper);height:100vh;display:flex}
aside{width:236px;background:var(--rail);color:#d9dee7;display:flex;flex-direction:column;padding:22px 14px;flex:none}
.brand{font:700 22px Georgia,"Times New Roman",serif;color:#fff;padding:0 10px}.brand i{color:#e8745a;font-style:normal}
.tag{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#8793a6;padding:2px 10px 22px}
nav button{display:flex;width:100%;gap:11px;align-items:center;text-align:left;background:none;border:0;color:#b9c2d0;padding:10px;border-radius:8px;cursor:pointer;font-size:14px;margin-bottom:2px}
nav button:hover{background:#222d3b}
nav button.on{background:#2a3647;color:#fff}
nav .pt{width:22px;height:22px;border-radius:6px;background:#33415a;color:#fff;font-size:11px;font-weight:700;display:grid;place-items:center;flex:none}
nav button.on .pt{background:var(--red)}
.foot{margin-top:auto;font-size:12px;color:#8793a6;padding:0 10px}
.foot b{color:#fff}
main{flex:1;min-width:0;position:relative}
section{display:none;position:absolute;inset:0;overflow:auto;padding:30px 38px}section.on{display:block}
#graph{padding:0;overflow:hidden}iframe{width:100%;height:100%;border:0;display:block}
h2{font:700 28px Georgia,"Times New Roman",serif;margin:0 0 6px;letter-spacing:-.01em}
.sub{color:var(--mute);margin:0 0 22px;max-width:700px;font-size:14.5px}
.cards{display:flex;gap:14px;margin:0 0 22px;flex-wrap:wrap}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 20px;min-width:150px}
.card b{display:block;font:700 30px Georgia,serif}.card span{color:var(--mute);font-size:12px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;max-width:980px}
table{border-collapse:collapse;width:100%}
th,td{padding:11px 16px;text-align:left;border-bottom:1px solid #efeadd;font-size:13.5px}
th{font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:var(--mute);background:#f8f5ee}tr:last-child td{border-bottom:0}
.dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px;vertical-align:-1px}
.bar{height:7px;border-radius:4px;background:#ebe5d6;width:110px;display:inline-block;vertical-align:middle;margin-left:8px;overflow:hidden}.bar i{display:block;height:100%}
a{color:var(--red);cursor:pointer;text-decoration:none;font-weight:500}a:hover{text-decoration:underline}
input,textarea{padding:11px 13px;border:1px solid #cfc8b6;border-radius:9px;font:inherit;background:#fff;color:var(--ink)}
input:focus,textarea:focus{outline:2px solid #e8b4a8;border-color:var(--red)}
textarea{width:min(760px,100%);height:120px;display:block}input[type=text]{width:min(480px,100%)}
.btn{background:var(--red);color:#fff;border:0;border-radius:9px;padding:11px 20px;cursor:pointer;font:600 14px inherit;font-family:inherit}
.btn:hover{background:#a02f19}.btn.ghost{background:transparent;color:var(--ink);border:1px solid #cfc8b6}.btn.ghost:hover{background:#efe9db}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.chips{margin:12px 0 22px;color:var(--mute);font-size:12.5px}.chips a{display:inline-block;margin:0 6px 6px 0;padding:4px 11px;border:1px solid var(--line);border-radius:20px;background:var(--card);font-weight:400;color:var(--ink)}.chips a:hover{border-color:var(--red);text-decoration:none}
.dl{display:inline-flex;gap:8px;align-items:center;margin:0 10px 10px 0;padding:11px 18px;background:var(--red);border:1px solid var(--red);border-radius:10px;color:#fff;font-weight:600;cursor:pointer}
.dl:hover{background:#9a2d18;text-decoration:none}.dl small{font-weight:400;color:#f3d9d2}
.ok{color:var(--green)}.err{color:var(--red)}
.vd{display:inline-block;padding:5px 14px;border-radius:20px;font-weight:700;color:#fff;font-size:13px}
.v-ok{background:var(--green)}.v-part{background:var(--amber)}.v-bad{background:var(--red)}.v-amb{background:#5b6577}
.rep{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:14px;max-width:820px}
.rep h3{margin:0;font:700 19px Georgia,serif}
.score{height:8px;border-radius:5px;background:#ebe5d6;margin:10px 0 4px;width:240px;overflow:hidden}.score i{display:block;height:100%}
.fld{display:grid;grid-template-columns:100px 96px 1fr;gap:10px;padding:8px 0;border-top:1px solid #efeadd;font-size:13px;align-items:start}
.pill{display:inline-block;padding:1px 9px;border-radius:10px;font-size:11.5px;font-weight:600;text-align:center}
.p-Found{background:#dff0e5;color:#1f6a3f}.p-Notfound{background:#ece8dc;color:#5b5b50}.p-Notchecked{background:#f2efe6;color:#8a8a7c}
.mute{color:var(--mute)}.find{margin:10px 0 0;padding-left:18px;color:#7a2a18}
.drop{border:2px dashed #cfc8b6;border-radius:14px;padding:30px;text-align:center;background:var(--card);max-width:760px;margin-bottom:16px}
.drop.over{border-color:var(--red);background:#fbefe9}
code{background:#eee8d9;padding:1px 6px;border-radius:5px;font-size:12.5px}
</style></head><body>
<aside><div class="brand">Scam<i>Graph</i></div><div class="tag">Investigator desk</div>
<nav>
<button data-t="graph" class="on"><span class="pt">A</span>Graph explorer</button>
<button data-t="camps"><span class="pt">B</span>Campaigns</button>
<button data-t="case"><span class="pt">C</span>Case file</button>
<button data-t="kundli"><span class="pt">D</span>Business Kundli</button>
<button data-t="data"><span class="pt">+</span>Add data</button>
</nav>
<div class="foot"><b id="stat">...</b><br>Fictional world. Runs offline on this computer.</div></aside>
<main>
<section id="graph" class="on"><iframe id="fr" src="/explorer"></iframe></section>
<section id="camps"><h2>Campaigns</h2><p class="sub">Every indicator is grouped into the campaign that runs it. Shared hosting and public collection IDs are left out on purpose.</p><div id="campbody">Loading...</div></section>
<section id="case"><h2>Case file</h2><p class="sub">Pick a seed: a domain, UPI ID, phone number, tracker or certificate. You get a PDF for the report, a JSON copy and a takedown email draft.</p>
<div class="row"><input type="text" id="cseed" list="seeds" placeholder="accountlock-gov16.example"><datalist id="seeds"></datalist><button class="btn" id="cgo">Create case file</button></div>
<div class="chips">Try <a data-s="accountlock-gov16.example">accountlock-gov16.example</a><a data-s="dailyearn-gov469.example">dailyearn-gov469.example</a><a data-s="lottery-win0.example">lottery-win0.example</a></div><div id="casebody"></div></section>
<section id="kundli"><h2>Business Kundli</h2><p class="sub">Type a business name, or paste a suspicious message. Each check says Found, Not found or Not checked, and never guesses. Instructions hidden in a pasted message are ignored.</p>
<textarea id="ktext" placeholder="Business name, or paste the message you received"></textarea><div class="row" style="margin-top:10px"><button class="btn" id="kgo">Check</button></div>
<div class="chips">Try <a data-k="Meridian Capital Advisors">Meridian Capital Advisors</a><a data-k="Apex Wealth Growth">Apex Wealth Growth</a><a data-k="Sunrise Traders">Sunrise Traders</a><a data-k="Kaveri Finserv">Kaveri Finserv</a></div>
<div id="kbody"></div></section>
<section id="data"><h2>Add new data</h2><p class="sub">Drop a JSON or CSV file of domains. The graph, campaigns, case files and Kundli use it straight away, without rebuilding the world. Rows with the same domain replace the old row. The original world is never changed.</p>
<div class="drop" id="drop"><b>Drop a file here</b><div class="mute" style="margin:6px 0 12px">or</div><input type="file" id="file" accept=".json,.csv,.txt"></div>
<div class="row"><button class="btn ghost" id="sample">Download a sample CSV</button><button class="btn ghost" id="reset">Remove added data</button></div>
<div id="dbody" style="margin-top:16px"></div>
<p class="sub" style="margin-top:20px">Columns: <code>domain</code> (required), <code>registered</code> (YYYY-MM-DD, required), <code>status</code> (live/parked/down), <code>ip</code>, <code>registrar</code>, <code>nameserver</code>, <code>kit_hash</code>, <code>cert_fp</code>, <code>tracker_id</code>, <code>upi</code>, <code>phone</code>, <code>telegram</code>. JSON can be the same as <code>world/indicators.json</code>. The accuracy score only covers the original world, since new data has no answer key.</p></section>
</main>
<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const PAL=["#1f77b4","#e8710a","#2ca02c","#c2185b","#7b3fb5","#0097a7","#8d6e63","#d4a017"];
async function j(u,o){const r=await fetch(u,o);return r.json()}
function tab(t){document.querySelectorAll("nav button,section").forEach(e=>e.classList.remove("on"));document.querySelector('nav button[data-t="'+t+'"]').classList.add("on");$(t).classList.add("on");history.replaceState(null,"","#"+t)}
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>tab(b.dataset.t));
const h0=location.hash.slice(1);if(["camps","case","kundli","data"].includes(h0))tab(h0);
async function refresh(){
  const st=await j("/api/status");$("stat").textContent=(st.ai?"AI explainer on · ":"")+st.domains+" domains"+(st.extra?" ("+st.extra+" added)":"")+" · "+st.campaigns+" campaigns";
  const d=await j("/api/campaigns"),s=d.score,mx=Math.max(...d.campaigns.map(c=>c.domains));
  $("campbody").innerHTML=`<div class="cards"><div class="card"><b>${d.campaigns.length}</b><span>campaigns found</span></div><div class="card"><b>${s.precision.toFixed(3)}</b><span>precision</span></div><div class="card"><b>${s.recall.toFixed(3)}</b><span>recall</span></div><div class="card"><b>${s.f1.toFixed(3)}</b><span>F1 over ${s.elements} indicators</span></div></div>`+
  `<div class="panel"><table><tr><th>Campaign</th><th>Domains</th><th>Live</th><th>Registered</th><th>Sample</th><th></th></tr>`+d.campaigns.map(c=>`<tr><td><span class="dot" style="background:${PAL[c.id%8]}"></span>Cluster ${c.id}</td><td>${c.domains}<span class="bar"><i style="width:${c.domains/mx*100}%;background:${PAL[c.id%8]}"></i></span></td><td>${c.live}</td><td>${esc(c.first)} to ${esc(c.last)}</td><td>${esc(c.sample)}</td><td><a data-g="${esc(c.sample)}">graph</a> &nbsp; <a data-c="${esc(c.sample)}">case file</a> &nbsp; <a data-x="${c.id}">explain</a></td></tr><tr class="xrow" id="x${c.id}" style="display:none"><td colspan="6" class="mute"></td></tr>`).join("")+`</table></div>`+
  `<p class="sub" style="margin-top:14px">Known weakness: the e-challan campaign splits into 2 clusters (3 and 4), so recall is below 1. We say so in the README instead of tuning it away.${d.extra?" The score covers the original world only.":""}</p>`;
  document.querySelectorAll("[data-x]").forEach(a=>a.onclick=async()=>{const r=$("x"+a.dataset.x),c=r.firstChild;r.style.display="table-row";c.textContent="Explaining...";
    const d=await j("/api/explain?kind=campaign&id="+a.dataset.x);c.innerHTML=d.error?esc(d.error):"<b>"+(d.source==="ai"?"AI explanation: ":"Explanation: ")+"</b>"+esc(d.text)+(d.note?" <i>("+esc(d.note)+")</i>":"")});
  document.querySelectorAll("[data-g]").forEach(a=>a.onclick=()=>{$("fr").src="/explorer#seed="+encodeURIComponent(a.dataset.g);tab("graph")});
  document.querySelectorAll("[data-c]").forEach(a=>a.onclick=()=>{$("cseed").value=a.dataset.c;tab("case");mk()});
  $("seeds").innerHTML=(await j("/api/seeds")).map(v=>`<option value="${esc(v)}">`).join("");
}
refresh();
async function mk(){const s=$("cseed").value.trim();if(!s)return;$("casebody").textContent="Working...";const d=await j("/api/casefile?seed="+encodeURIComponent(s));
 if(d.error){$("casebody").innerHTML='<p class="err">'+esc(d.error)+'</p>';return}
 const nm={pdf:["PDF report","for the case"],json:["JSON","machine readable"],txt:["Takedown draft","email to the registrar"]};
 $("casebody").innerHTML='<p class="ok"><b>Ready. Download below.</b> '+esc(((d.message.match(/\(([^)]*)\)/)||[])[1])||"")+'</p>'+d.files.map(f=>{const e=f.split(".").pop();return `<a class="dl" download href="/download/${encodeURIComponent(f)}">&#8681; Download ${nm[e][0]} <small>${nm[e][1]}</small></a>`}).join("")+(/^(localhost|127\.|\[::1\])/.test(location.hostname)?'<p class="mute">Also saved in the <code>out</code> folder.</p>':'');}
$("cgo").onclick=mk;$("cseed").onkeydown=e=>{if(e.key==="Enter")mk()};
document.querySelectorAll("[data-s]").forEach(a=>a.onclick=()=>{$("cseed").value=a.dataset.s;mk()});
const vcls=v=>/impersonation/i.test(v)?"v-bad":/^verified/i.test(v)?"v-ok":/partly/i.test(v)?"v-part":"v-amb";
function fv(f){const o=[];for(const k in f){if(k==="status"||k==="source")continue;const v=f[k];o.push(typeof v==="object"?(Array.isArray(v)?v.map(x=>typeof x==="object"?Object.values(x).join(" / "):x).join(", "):JSON.stringify(v)):v)}return o.filter(x=>x!=="").join(" · ")}
async function kk(){const t=$("ktext").value.trim();if(!t)return;$("kbody").textContent="Checking...";const d=await j("/api/kundli?q="+encodeURIComponent(t));
 if(d.error){$("kbody").innerHTML='<p class="err">'+esc(d.error)+'</p>';return}
 let h=`<div style="margin:6px 0 16px"><span class="vd ${vcls(d.verdict)}">${esc(d.verdict)}</span></div>`;
 if(!d.reports.length)h+='<p class="mute">No business found in the input.</p>';
 d.reports.forEach(r=>{const c=r.trust_score>=70?"var(--green)":r.trust_score>=35?"var(--amber)":"var(--red)";
  h+=`<div class="rep"><h3>${esc(r.business)}</h3><div class="score"><i style="width:${r.trust_score}%;background:${c}"></i></div><div class="mute">trust score ${r.trust_score}/100 · <span class="vd ${vcls(r.verdict)}" style="font-size:11px;padding:2px 9px">${esc(r.verdict)}</span> · ${esc(r.matched_because||"")}</div><div style="margin-top:10px">`+
  Object.entries(r.fields).map(([k,f])=>`<div class="fld"><b>${esc(k)}</b><span><span class="pill p-${esc(f.status).replace(/ /g,"")}">${esc(f.status)}</span></span><span class="mute">${esc(f.reason||fv(f))}</span></div>`).join("")+`</div>`+
  (r.findings&&r.findings.length?'<ul class="find">'+r.findings.map(x=>"<li>"+esc(typeof x==="object"?JSON.stringify(x):x)+"</li>").join("")+"</ul>":"")+`</div>`});
 $("kbody").innerHTML=h}
$("kgo").onclick=kk;document.querySelectorAll("[data-k]").forEach(a=>a.onclick=()=>{$("ktext").value=a.dataset.k;kk()});
async function up(file){if(!file)return;$("dbody").textContent="Reading "+file.name+"...";const txt=await file.text();
 const d=await j("/api/ingest",{method:"POST",body:txt});
 if(d.error){$("dbody").innerHTML='<p class="err"><b>'+esc(d.error)+'</b></p>'+(d.problems||[]).map(p=>"<div class='mute'>"+esc(p)+"</div>").join("");return}
 $("dbody").innerHTML=`<p class="ok"><b>Added ${d.added} domains.</b> The world now has ${d.domains_now} domains (was ${d.domains_before}) and ${d.campaigns_now} campaigns.</p>`+(d.problems.length?`<div class="mute">Skipped rows:</div>`+d.problems.map(p=>"<div class='mute'>"+esc(p)+"</div>").join(""):"")+`<p><a id="seeg">Open the graph</a> &nbsp; <a id="seec">See campaigns</a></p>`;
 $("seeg").onclick=()=>{$("fr").src="/explorer";tab("graph")};$("seec").onclick=()=>tab("camps");
 $("fr").src="/explorer?v="+Date.now();refresh()}
$("file").onchange=e=>up(e.target.files[0]);
const dp=$("drop");dp.ondragover=e=>{e.preventDefault();dp.classList.add("over")};dp.ondragleave=()=>dp.classList.remove("over");dp.ondrop=e=>{e.preventDefault();dp.classList.remove("over");up(e.dataTransfer.files[0])};
$("reset").onclick=async()=>{const d=await j("/api/reset",{method:"POST"});$("dbody").innerHTML=`<p class="ok"><b>Removed added data.</b> Back to ${d.domains_now} domains.</p>`;$("fr").src="/explorer?v="+Date.now();refresh()};
$("sample").onclick=()=>{const c="domain,registered,status,ip,registrar,upi,phone\nnew-kyc-check1.example,2026-11-02,live,203.0.113.50,QuickReg,kycupd0666@fakebank,+91 99999 11111\nnew-kyc-check2.example,2026-11-03,live,203.0.113.51,QuickReg,kycupd0666@fakebank,\n";const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([c],{type:"text/csv"}));a.download="sample_domains.csv";a.click()};
const qs=new URLSearchParams(location.search);if(qs.get("k")){$("ktext").value=qs.get("k");tab("kundli");kk()}if(qs.get("c")){$("cseed").value=qs.get("c");tab("case");mk()}
if(qs.get("g"))$("fr").src="/explorer#"+qs.get("g");
</script></body></html>
'''


def make_handler(app):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype):
            if isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj):
            self._send(200, json.dumps(obj), "application/json")

        def do_POST(self):
            u = urlparse(self.path)
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if READONLY and u.path in ("/api/ingest", "/api/reset"):
                    self._json({"error": "Adding data is switched off on the public demo. Run the tool on your own computer to add data."})
                elif u.path == "/api/ingest":
                    if n > I.MAX_BYTES:
                        self._json({"error": "File too large (limit 5 MB)."})
                        return
                    body = self.rfile.read(n).decode("utf-8", "replace")
                    try:
                        self._json(app.ingest(body))
                    except ValueError as e:
                        self._json({"error": "Could not read the file as JSON or CSV: %s" % e})
                elif u.path == "/api/reset":
                    self._json(app.reset())
                else:
                    self._send(404, "not found", "text/plain")
            except Exception as e:
                self._send(500, json.dumps({"error": "%s: %s" % (type(e).__name__, e)}), "application/json")

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            try:
                if u.path == "/":
                    self._send(200, PAGE, "text/html; charset=utf-8")
                elif u.path == "/api/explain":
                    from .explain import explain
                    self._json(explain(app, q))
                elif u.path == "/api/status":
                    self._json(app.status())
                elif u.path.split("?")[0] == "/explorer":
                    self._send(200, app.explorer_html, "text/html; charset=utf-8")
                elif u.path == "/api/campaigns":
                    self._json(app.campaigns())
                elif u.path == "/api/seeds":
                    self._json(sorted(set(list(app.w.domains) + [v for (_, v) in app.w.users])))
                elif u.path == "/api/casefile":
                    self._json(app.casefile(q.get("seed", [""])[0].strip()))
                elif u.path == "/api/kundli":
                    self._json(app.kundli_check(q.get("q", [""])[0]))
                elif u.path.startswith("/download/"):
                    name = os.path.basename(u.path[len("/download/"):])
                    name = __import__("urllib.parse").parse.unquote(name)
                    p = os.path.join(OUT, os.path.basename(name))
                    if not re.match(r"^casefile_[A-Za-z0-9_]+(_takedown_draft)?\.(pdf|json|txt)$", name) or not os.path.isfile(p):
                        self._send(404, "not found", "text/plain")
                        return
                    ct = {"pdf": "application/pdf", "json": "application/json", "txt": "text/plain"}[name.rsplit(".", 1)[1]]
                    self.send_response(200)
                    data = open(p, "rb").read()
                    self.send_header("Content-Type", ct)
                    self.send_header("Content-Disposition", 'attachment; filename="%s"' % name)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self._send(404, "not found", "text/plain")
            except (BrokenPipeError, ConnectionResetError):
                pass   # the browser closed the connection
            except Exception as e:  # keep the server alive, show the error
                try:
                    self._send(500, json.dumps({"error": "%s: %s" % (type(e).__name__, e)}), "application/json")
                except OSError:
                    pass
    return H


def serve(port=8765, open_browser=True, host="127.0.0.1"):
    app = App()
    srv = ThreadingHTTPServer((host, port), make_handler(app))
    url = "http://%s:%d" % ("127.0.0.1" if host == "0.0.0.0" else host, port)
    print("Scam Graph UI running at %s  (Ctrl+C to stop)" % url)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
