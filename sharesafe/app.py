"""Local web UI (stdlib http.server only): drag-drop, before/after,
findings table with per-finding toggles, download redacted PNG.

Run: python -m sharesafe.app   ->  http://127.0.0.1:8765
Binds localhost only. The image never leaves the device: VisionPsy2 runs in
a local llama-server, OCR (if installed) runs in-process.
"""
import base64
import io
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from PIL import Image

from .client import VisionPsyClient
from .core import redact_image
from .pipeline import run_pipeline

_state = {}  # single-user local session: last image + findings


def _png_b64(img):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


PAGE = """<!doctype html><html><head><meta charset=utf-8>
<title>ShareSafe Psy — redact before you share, 100% local</title>
<style>body{font-family:system-ui;margin:2rem auto;max-width:1100px;padding:0 1rem}
#drop{border:2px dashed #888;border-radius:12px;padding:2.5rem;text-align:center}
#drop.over{border-color:#0a7;background:#eafff5}img{max-width:100%;border:1px solid #ccc}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
.badge{font-weight:700;padding:.3rem .7rem;border-radius:999px;color:#fff}
.SAFE_TO_SHARE{background:#0a7}.BLOCKED{background:#c00}.NEEDS_REVIEW{background:#e80}
table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.35rem .6rem}</style></head>
<body><h1>ShareSafe Psy</h1>
<p>Redact private info from a screenshot <b>before you share it</b> — VisionPsy2
runs 100% on this device. Nothing is uploaded.</p>
<div id=drop>Drop an image here or <input type=file id=file accept=image/*></div>
<p id=status></p><div class=cols><div><h3>Before</h3><img id=before></div>
<div><h3>After (solid redaction, metadata stripped)</h3><img id=after>
<p><a id=dl download=sharesafe-redacted.png>Download redacted PNG</a></p></div></div>
<h3>Findings — untick to keep something (you stay in control)</h3>
<table id=findings><tr><th>Hide?</th><th>Type</th><th>Text</th><th>Source</th><th>Why</th></tr></table>
<h3>Kept public</h3><ul id=keep></ul>
<script>
const $=id=>document.getElementById(id);
async function send(b64){$('status').textContent='VisionPsy2 is reading the image locally…';
 const r=await fetch('/api/redact',{method:'POST',body:JSON.stringify({image:b64})});
 render(await r.json());}
function render(d){$('status').innerHTML='<span class="badge '+d.status+'">'+d.status+'</span> '
 +d.total_elapsed_s+'s, verify pass: '+d.verify_elapsed_s+'s';
 $('after').src='data:image/png;base64,'+d.redacted;
 $('dl').href='data:image/png;base64,'+d.redacted;
 const t=$('findings');t.querySelectorAll('tr:not(:first-child)').forEach(e=>e.remove());
 d.findings.forEach((f,i)=>{const tr=t.insertRow();
  tr.innerHTML='<td><input type=checkbox data-i='+i+' '+(f.enabled?'checked':'')+'></td><td>'
  +f.type+'</td><td>'+f.exact_text+'</td><td>'+f.source+'</td><td>'+f.reason+'</td>';});
 t.querySelectorAll('input').forEach(cb=>cb.onchange=async()=>{
  const off=[...t.querySelectorAll('input:not(:checked)')].map(c=>d.findings[c.dataset.i].exact_text);
  const r=await fetch('/api/reredact',{method:'POST',body:JSON.stringify({disabled:off})});
  render(await r.json());});
 $('keep').innerHTML=d.public_keep.map(k=>'<li>'+k.exact_text+' — '+k.reason+'</li>').join('');}
function load(file){const rd=new FileReader();rd.onload=()=>{
 $('before').src=rd.result;send(rd.result.split(',')[1]);};rd.readAsDataURL(file);}
$('file').onchange=e=>load(e.target.files[0]);
const drop=$('drop');drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
drop.ondragleave=()=>drop.classList.remove('over');
drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');load(e.dataTransfer.files[0]);};
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    client = VisionPsyClient()

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/":
            return self._json({"error": "not found"}, 404)
        body = PAGE.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/redact":
            img = Image.open(io.BytesIO(base64.b64decode(data["image"])))
            result = run_pipeline(img, self.client)
            _state.update(img=img, findings=result["findings"],
                          public_keep=result["public_keep"])
            return self._json(self._payload(result))
        if self.path == "/api/reredact":
            if "img" not in _state:
                return self._json({"error": "no image yet"}, 400)
            disabled = set(data.get("disabled", []))
            for f in _state["findings"]:
                f.enabled = f.exact_text not in disabled
            redacted, _applied, unlocated = redact_image(_state["img"], _state["findings"])
            ver = self.client.verify(redacted)  # fail-closed re-check after toggles
            status = ("BLOCKED" if ver["remaining"] or unlocated else
                      "SAFE_TO_SHARE" if ver["parse_ok"] else "NEEDS_REVIEW")
            return self._json({
                "status": status, "redacted": _png_b64(redacted),
                "findings": [f.to_dict() for f in _state["findings"]],
                "public_keep": _state["public_keep"],
                "total_elapsed_s": ver["elapsed_s"],
                "verify_elapsed_s": ver["elapsed_s"]})
        return self._json({"error": "not found"}, 404)

    @staticmethod
    def _payload(result):
        return {"status": result["status"], "redacted": _png_b64(result["redacted"]),
                "findings": [f.to_dict() for f in result["findings"]],
                "public_keep": result["public_keep"],
                "total_elapsed_s": result["total_elapsed_s"],
                "verify_elapsed_s": result["verify_elapsed_s"]}


def main():
    server = HTTPServer(("127.0.0.1", 8765), Handler)
    print("ShareSafe Psy UI: http://127.0.0.1:8765  (localhost only)")
    server.serve_forever()


if __name__ == "__main__":
    main()
