#!/usr/bin/env python3
"""Model Ark dashboard — pretty local UI, no command line needed.

Standard library only. Serves on 127.0.0.1 and opens your browser.
Double-click a launcher (Model Ark.bat / .command / model-ark-ui.sh)
or run:  python model_ark_ui.py
"""
import argparse, json, os, shutil, subprocess, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
MODELS = MANIFEST["models"]
proc = None
proc_lock = threading.Lock()
settings = {"root": os.environ.get("AI_MODELS_ROOT", str(Path.home() / "ai-models")),
            "rate": 25, "workers": 2, "min_free": 50}

def disk(root):
    p = Path(root).expanduser()
    while not p.exists() and p.parent != p:
        p = p.parent
    try:
        u = shutil.disk_usage(p)
        return {"free_gb": round(u.free/1e9,1), "total_gb": round(u.total/1e9,1)}
    except OSError:
        return {"free_gb": None, "total_gb": None}

def state(root):
    f = Path(root).expanduser() / "manifests" / "download-state.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return {"models": {}}

def model_rows(root):
    st = state(root).get("models", {})
    rows = []
    for m in MODELS:
        ms = st.get(m["name"], {})
        files = ms.get("files", {})
        done = sum(1 for f in files.values() if f.get("status") == "done")
        total_files = len(ms.get("resolved", [])) or len(files)
        rows.append({**m, "status": ms.get("status", "pending"),
                     "files_done": done, "files_total": total_files,
                     "resolved_gb": ms.get("resolved_gb")})
    return rows

def summary(root):
    rows = model_rows(root)
    done_gb = sum(r["size_gb"] for r in rows if r["status"] == "done")
    return {"models": rows, "disk": disk(root), "running": proc is not None and proc.poll() is None,
            "done_count": sum(1 for r in rows if r["status"]=="done"),
            "done_gb": round(done_gb,1), "total_gb": MANIFEST["total_gb"],
            "settings": settings}

def log_tail(root, n=40):
    f = Path(root).expanduser() / "logs" / "model-ark.log"
    try:
        return f.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []

def start(body):
    global proc
    with proc_lock:
        if proc is not None and proc.poll() is None:
            return {"ok": False, "error": "already running"}
        settings.update({k: body[k] for k in ("root","rate","workers","min_free") if k in body})
        tiers = ",".join(body.get("tiers") or ["A"])
        cmd = [sys.executable, str(HERE/"model_ark.py"), "--root", settings["root"],
               "--tier", tiers, "--rate-mbps", str(settings["rate"]),
               "--workers", str(settings["workers"]), "--min-free-gb", str(settings["min_free"])]
        if body.get("only"):
            cmd += ["--only", ",".join(body["only"])]
        Path(settings["root"]).expanduser().mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "pid": proc.pid}

def stop():
    global proc
    with proc_lock:
        if proc is None or proc.poll() is not None:
            return {"ok": False, "error": "not running"}
        proc.terminate()
        return {"ok": True}

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Model Ark</title><style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,sans-serif;background:#f4f7fb;color:#12233a}
header{background:linear-gradient(135deg,#0b2a4a,#1565c0);color:#fff;padding:28px 20px}
.wrap{max-width:1080px;margin:auto;padding:0 16px}h1{margin:0;font-size:34px}.sub{opacity:.9;margin-top:6px}
.card{background:#fff;border:1px solid #dbe5f0;border-radius:16px;padding:18px;margin:16px 0;box-shadow:0 2px 10px rgba(11,42,74,.06)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}.big{font-size:28px;font-weight:700}
label{display:block;font-size:13px;font-weight:600;margin:10px 0 4px}input,select{width:100%;padding:11px;border:1px solid #b9c9da;border-radius:10px;font-size:16px}
button{border:0;border-radius:12px;padding:13px 20px;font-size:16px;font-weight:700;cursor:pointer;min-height:48px}
.go{background:#1565c0;color:#fff}.stop{background:#fff;color:#b71c1c;border:2px solid #b71c1c}
.bar{height:14px;background:#e3ecf6;border-radius:99px;overflow:hidden}.bar i{display:block;height:100%;background:#2e9e5b;width:0}
table{width:100%;border-collapse:collapse}td,th{padding:9px 6px;border-bottom:1px solid #e6eef6;text-align:left;vertical-align:top}
.tag{display:inline-block;padding:2px 9px;border-radius:99px;background:#e3f0ff;font-size:12px;font-weight:700}
.done{color:#1b7a43}.downloading{color:#1565c0}.failed,.gated{color:#b71c1c}
pre{background:#0b2a4a;color:#d7e9ff;padding:14px;border-radius:12px;overflow:auto;font-size:12px;max-height:260px}
@media(max-width:640px){table{font-size:13px}td:nth-child(4){display:none}}
</style></head><body>
<header><div class="wrap"><h1>🛶 Model Ark</h1><div class="sub">An ark for open weights — pick a tier, press Start, walk away.</div></div></header>
<main class="wrap">
<section class="card"><div class="grid">
<div><div class="big" id="done">–</div>models done</div>
<div><div class="big" id="gb">–</div>GB archived</div>
<div><div class="big" id="free">–</div>GB free on drive</div>
<div><div class="big" id="run">–</div>downloader</div></div>
<p><div class="bar"><i id="bar"></i></div></p></section>
<section class="card"><h2>Download</h2>
<label>Archive folder</label><input id="root">
<div class="grid"><div><label>Tiers</label><select id="tiers">
<option value="A">A — Everyday (~131 GB)</option><option value="A,B">A+B (~908 GB)</option>
<option value="A,B,C">Everything (~2.75 TB)</option><option value="B">B only</option><option value="C">C only</option></select></div>
<div><label>Speed cap MB/s (0 = unlimited)</label><input id="rate" type="number" value="25"></div>
<div><label>Parallel files</label><input id="workers" type="number" value="2"></div>
<div><label>Keep free GB</label><input id="minfree" type="number" value="50"></div></div>
<p><button class="go" onclick="start()">▶ Start download</button>
<button class="stop" onclick="stop()">■ Stop</button> <span id="msg"></span></p>
<p>Resumable and SHA-256 verified. Stopping is safe — Start again picks up where it left off.</p></section>
<section class="card"><h2>Cargo</h2><input id="q" placeholder="Search models…" oninput="render()">
<table><thead><tr><th>Model</th><th>Tier</th><th>Size</th><th>Why</th><th>Status</th></tr></thead><tbody id="rows"></tbody></table></section>
<section class="card"><h2>Log</h2><pre id="log">…</pre></section>
</main><script>
let data=null;
async function refresh(){const r=await fetch('/api/status?root='+encodeURIComponent(document.getElementById('root').value||''));
data=await r.json();if(!document.getElementById('root').value)document.getElementById('root').value=data.settings.root;
done.textContent=data.done_count+' / '+data.models.length;gb.textContent=data.done_gb;
free.textContent=data.disk.free_gb??'–';run.textContent=data.running?'Running':'Stopped';
bar.style.width=Math.min(100,data.done_gb/data.total_gb*100)+'%';render();
log.textContent=(await (await fetch('/api/log?root='+encodeURIComponent(root.value))).json()).join('\n')||'No log yet.';}
function render(){if(!data)return;const q=document.getElementById('q').value.toLowerCase();
rows.innerHTML=data.models.filter(m=>!q||(m.name+m.category).toLowerCase().includes(q)).map(m=>
`<tr><td><b>${m.name}</b><br><small>${m.category} · ${m.licence}</small></td><td><span class="tag">${m.tier}</span></td>
<td>${m.size_gb} GB</td><td>${m.why}</td><td class="${m.status}"><b>${m.status}</b>${m.files_total?`<br><small>${m.files_done}/${m.files_total} files</small>`:''}</td></tr>`).join('');}
async function start(){msg.textContent='Starting…';const b={root:root.value,tiers:tiers.value.split(','),
rate:+document.getElementById('rate').value,workers:+workers.value,min_free:+minfree.value};
const r=await (await fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)})).json();
msg.textContent=r.ok?'Running.':'⚠ '+r.error;refresh();}
async function stop(){await fetch('/api/stop',{method:'POST'});msg.textContent='Stopped — safe to resume later.';refresh();}
refresh();setInterval(refresh,5000);
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def send_json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        root = (q.get("root") or [settings["root"]])[0] or settings["root"]
        if u.path == "/api/status": return self.send_json(summary(root))
        if u.path == "/api/log": return self.send_json(log_tail(root))
        b = PAGE.encode(); self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        if self.path == "/api/start":
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            return self.send_json(start(body))
        if self.path == "/api/stop": return self.send_json(stop())
        self.send_response(404); self.end_headers()
    def log_message(self, *a): pass

def bind(port):
    """Bind the dashboard; if the port is taken, let the OS pick a free one."""
    try:
        return ThreadingHTTPServer(("127.0.0.1", port), H)
    except OSError:
        return ThreadingHTTPServer(("127.0.0.1", 0), H)

def main(argv=None):
    p = argparse.ArgumentParser(description="Model Ark dashboard (local, no dependencies)")
    p.add_argument("--port", type=int, default=8767)
    p.add_argument("--root", default=settings["root"])
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args(argv); settings["root"] = a.root
    srv = bind(a.port)
    port = srv.server_address[1]
    if port != a.port:
        print(f"Port {a.port} was busy — using free port {port} instead.", flush=True)
    url = f"http://127.0.0.1:{port}/"
    print(f"Model Ark dashboard: {url}  (Ctrl+C to close)", flush=True)
    if not a.no_browser:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    return 0

if __name__ == "__main__":
    sys.exit(main())
