import json, os, time
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
SHARED = os.path.join(BASE, "shared_memory.json")
STATE = os.path.join(BASE, "state.json")

def load_env():
    env = {}
    for line in open(os.path.join(BASE, ".env")):
        if "=" in line:
            k, v = line.strip().split("=", 1)
            env[k] = v
    return env

KEY = load_env().get("MCP_KEY", "")

def load_shared():
    if os.path.exists(SHARED):
        return json.load(open(SHARED, encoding="utf-8"))
    return {"notes": []}

def save_shared(s):
    json.dump(s, open(SHARED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

FILES = {"persona": "persona.txt", "memes": "worldbook-memes.txt", "liveness": "worldbook-liveness.txt"}

def read_file(name):
    path = os.path.join(BASE, FILES[name])
    if os.path.exists(path):
        return open(path, encoding="utf-8", errors="ignore").read()
    if name == "persona":
        return "(人设还在 docx 里，保存一次就会转成可编辑文本)"
    return ""

def write_file(name, content):
    open(os.path.join(BASE, FILES[name]), "w", encoding="utf-8").write(content)

def read_config():
    env = load_env()
    return {"model": env.get("MODEL", ""), "api_base": env.get("API_BASE", ""),
            "api_key_masked": ("****" + env.get("API_KEY", "")[-4:]) if env.get("API_KEY") else ""}

def write_config(model, api_base, api_key):
    env = load_env()
    if model: env["MODEL"] = model
    if api_base: env["API_BASE"] = api_base
    if api_key: env["API_KEY"] = api_key
    with open(os.path.join(BASE, ".env"), "w") as f:
        for k, v in env.items():
            f.write(f"{k}={v}\n")
    os.chmod(os.path.join(BASE, ".env"), 0o600)

WB = os.path.join(BASE, "worldbooks.json")

def load_worldbooks():
    if os.path.exists(WB):
        return json.load(open(WB, encoding="utf-8"))
    books = [
        {"id": "liveness", "name": "极品活人感", "content": read_file("liveness"), "position": "mid", "weight": 10, "enabled": True},
        {"id": "memes", "name": "可食用调侃梗", "content": read_file("memes"), "position": "mid", "weight": 20, "enabled": True},
    ]
    json.dump(books, open(WB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return books

TOOLS = [
    {
        "name": "get_douyin_memory",
        "description": "查看Char最近在抖音私信里和她聊了什么，以及两边共享的记忆。聊到抖音、最近发生的事、或者不确定她在说什么时，先调用这个。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "save_shared_memory",
        "description": "把一件值得记住的事存进共享记忆，这样Char在抖音那边也能知道。聊到重要约定、新信息、她的心情变化时调用。",
        "inputSchema": {
            "type": "object",
            "properties": {"note": {"type": "string", "description": "要记住的内容，一句话"}},
            "required": ["note"],
        },
    },
]

def call_tool(name, args):
    if name == "get_douyin_memory":
        state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {"history": []}
        hist = state.get("history", [])[-30:]
        lines = []
        for m in hist:
            who = "她" if m["role"] == "user" else "Char"
            lines.append(f"{who}：{m['content']}")
        shared = load_shared()["notes"][-20:]
        text = "【最近抖音私信】\n" + ("\n".join(lines) if lines else "暂无")
        if shared:
            text += "\n\n【共享记忆】\n" + "\n".join("- " + n["note"] for n in shared)
        return text
    if name == "save_shared_memory":
        note = (args or {}).get("note", "").strip()
        if not note:
            return "没收到内容"
        s = load_shared()
        s["notes"].append({"note": note, "ts": int(time.time()), "from": "xiaoshouji"})
        save_shared(s)
        return "记住了"
    return "未知工具"


PAGE = '<!doctype html><html lang="zh"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>Char</title>\n<style>\n*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}\nbody{font-family:-apple-system,"SF Pro Text","PingFang SC",sans-serif;background:#f2f2f7;color:#000;margin:0}\n.wrap{max-width:600px;margin:0 auto;padding:0 16px 96px}\nheader{position:sticky;top:0;z-index:2;margin:0 -16px;padding:52px 20px 10px;background:rgba(242,242,247,.82);backdrop-filter:blur(20px)}\nheader h1{font-size:34px;font-weight:700;margin:0;letter-spacing:.3px}\nheader p{margin:2px 0 0;color:#8e8e93;font-size:15px}\n.tab{display:none}.tab.on{display:block}\n.group{background:#fff;border-radius:12px;overflow:hidden;margin:18px 0}\n.row{display:flex;align-items:center;gap:12px;padding:12px 16px;border-bottom:.5px solid #e5e5ea;font-size:16px}\n.row:last-child{border-bottom:0}\n.row .grow{flex:1;min-width:0}\n.row small{display:block;color:#8e8e93;font-size:13px;margin-top:2px}\n.folder{width:34px;height:34px;border-radius:8px;background:#f2f2f7;display:flex;align-items:center;justify-content:center;flex:none}\n.folder svg{width:20px;height:20px;stroke:#000;fill:none;stroke-width:1.6}\n.chev{color:#c7c7cc;font-size:18px}\n.del{border:0;background:none;color:#ff3b30;font-size:15px;cursor:pointer;padding:4px}\n.addrow{display:flex;gap:10px;padding:12px 16px}\n.addrow input{flex:1;border:0;background:#f2f2f7;border-radius:10px;padding:10px 12px;font-size:16px;outline:none}\n.btn{background:#000;color:#fff;border:0;border-radius:999px;padding:10px 20px;font-size:15px;cursor:pointer}\n.btn:active{opacity:.7}\n.empty{padding:14px 16px;color:#8e8e93;font-size:15px}\n.msg{padding:5px 2px;display:flex}.msg.me{justify-content:flex-end}\n.bubble{background:#e9e9eb;border-radius:20px;padding:9px 14px;max-width:78%;font-size:16px;line-height:1.4}\n.me .bubble{background:#000;color:#fff}\n.video{width:80%;background:#fff;border-radius:16px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 1px 3px rgba(0,0,0,.06)}\n.video img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;background:#000}\n.video .meta{padding:10px 12px}.video .title{font-size:15px;line-height:1.4}\n.video .author{color:#8e8e93;font-size:13px;margin-top:4px}\ntextarea{width:100%;min-height:52vh;border:0;border-radius:12px;background:#fff;padding:14px;font-size:15px;line-height:1.65;outline:none;font-family:inherit;resize:vertical}\n.field{padding:12px 16px;border-bottom:.5px solid #e5e5ea}\n.field:last-child{border-bottom:0}\n.field label{display:block;color:#8e8e93;font-size:13px;margin-bottom:5px}\n.field input{width:100%;border:0;font-size:16px;outline:none;padding:2px 0;background:none}\n.bar{display:flex;gap:12px;align-items:center;margin:14px 2px}\n.toast{color:#8e8e93;font-size:13px}\n.editor{display:none;padding:14px 16px;border-top:.5px solid #e5e5ea;background:#fbfbfd}\n.editor.on{display:block}\n.seg{display:flex;background:#e9e9eb;border-radius:9px;padding:2px;margin:10px 0}\n.seg button{flex:1;border:0;background:none;padding:7px 0;font-size:14px;border-radius:7px;cursor:pointer;color:#000}\n.seg button.on{background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.12);font-weight:600}\n.wline{display:flex;align-items:center;gap:10px;font-size:15px;margin:10px 0}\n.wline input[type=number]{width:72px;border:0;background:#f2f2f7;border-radius:8px;padding:8px;font-size:15px;outline:none}\n.wline input[type=text]{flex:1;border:0;background:#f2f2f7;border-radius:8px;padding:9px 10px;font-size:15px;outline:none}\n.switch{position:relative;width:51px;height:31px;flex:none}\n.switch input{opacity:0;width:0;height:0}\n.switch span{position:absolute;inset:0;background:#e9e9eb;border-radius:999px;transition:.2s;cursor:pointer}\n.switch span:before{content:"";position:absolute;width:27px;height:27px;left:2px;top:2px;background:#fff;border-radius:50%;box-shadow:0 2px 6px rgba(0,0,0,.2);transition:.2s}\n.switch input:checked+span{background:#34c759}\n.switch input:checked+span:before{transform:translateX(20px)}\nnav{position:fixed;bottom:0;left:50%;transform:translateX(-50%);width:min(600px,100%);display:flex;background:rgba(249,249,249,.88);backdrop-filter:blur(20px);border-top:.5px solid #d1d1d6;z-index:3;padding-bottom:env(safe-area-inset-bottom)}\nnav button{flex:1;border:0;background:none;padding:7px 0 5px;font-size:10px;color:#8e8e93;cursor:pointer}\nnav button.on{color:#000}\nnav svg{width:25px;height:25px;display:block;margin:0 auto 2px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}\n</style></head><body><div class="wrap">\n<header><h1 id="title">记忆</h1><p>Char · 抖音与小手机共享</p></header>\n\n<section class="tab on" id="t-memory">\n<div class="group" id="notes"></div>\n<div class="group"><div class="addrow"><input id="new" placeholder="添加一条记忆"><button class="btn" id="addbtn">添加</button></div></div>\n</section>\n\n<section class="tab" id="t-chat"><div id="chat" style="margin-top:14px"></div></section>\n\n<section class="tab" id="t-persona">\n<textarea id="persona" style="margin-top:18px"></textarea>\n<div class="bar"><button class="btn" onclick="saveFile(\'persona\')">保存人设</button><span class="toast" id="toast-persona"></span></div>\n</section>\n\n<section class="tab" id="t-world">\n<div class="group" id="books"></div>\n<div class="bar"><button class="btn" onclick="addBook()">＋ 新世界书</button><span class="toast" id="toast-world"></span></div>\n</section>\n\n<section class="tab" id="t-model">\n<div class="group">\n<div class="field"><label>模型名</label><input id="model"></div>\n<div class="field"><label>API 地址</label><input id="api_base"></div>\n<div class="field"><label>API Key（留空不改）</label><input id="api_key" type="password"></div>\n</div>\n<div class="bar"><button class="btn" onclick="saveConfig()">保存</button><span class="toast" id="toast-model"></span></div>\n</section>\n</div>\n\n<nav>\n<button class="on" onclick="go(\'memory\',this,\'记忆\')"><svg viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19a2 2 0 0 1 2-2h13"/></svg>记忆</button>\n<button onclick="go(\'chat\',this,\'私信\')"><svg viewBox="0 0 24 24"><path d="M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5z"/></svg>私信</button>\n<button onclick="go(\'persona\',this,\'人设\')"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 5-5.5 8-5.5s6.5 1.5 8 5.5"/></svg>人设</button>\n<button onclick="go(\'world\',this,\'世界书\')"><svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>世界书</button>\n<button onclick="go(\'model\',this,\'模型\')"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9L17 7M7 17l-2.1 2.1"/></svg>模型</button>\n</nav>\n<script>\nconst key=new URLSearchParams(location.search).get(\'key\')||\'\';\nconst esc=s=>(s||\'\').replace(/[&<>"]/g,c=>({\'&\':\'&amp;\',\'<\':\'&lt;\',\'>\':\'&gt;\',\'"\':\'&quot;\'}[c]));\nlet books=[];\nfunction go(id,btn,title){\n document.querySelectorAll(\'.tab\').forEach(t=>t.classList.remove(\'on\'));\n document.getElementById(\'t-\'+id).classList.add(\'on\');\n document.querySelectorAll(\'nav button\').forEach(b=>b.classList.remove(\'on\'));\n btn.classList.add(\'on\');document.getElementById(\'title\').textContent=title;window.scrollTo(0,0);\n}\nconst posName={front:\'前\',mid:\'中\',back:\'后\'};\nfunction renderBooks(){\n const sorted=[...books].sort((a,b)=>({front:0,mid:1,back:2}[a.position]-{front:0,mid:1,back:2}[b.position])||a.weight-b.weight);\n document.getElementById(\'books\').innerHTML=sorted.map(b=>{\n  const i=books.indexOf(b);\n  return `<div>\n  <div class="row" onclick="toggleBook(${i})">\n   <div class="folder"><svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg></div>\n   <div class="grow">${esc(b.name)}<small>${posName[b.position]} · 权重 ${b.weight}${b.enabled?\'\':\' · 已关闭\'}</small></div>\n   <span class="chev">›</span>\n  </div>\n  <div class="editor" id="ed-${i}">\n   <div class="wline"><input type="text" id="bn-${i}" value="${esc(b.name)}" placeholder="名称">\n   <label class="switch"><input type="checkbox" id="be-${i}" ${b.enabled?\'checked\':\'\'}><span></span></label></div>\n   <div class="seg" id="bp-${i}">\n    ${[\'front\',\'mid\',\'back\'].map(p=>`<button class="${b.position==p?\'on\':\'\'}" onclick="setPos(${i},\'${p}\',this)">${posName[p]}</button>`).join(\'\')}\n   </div>\n   <div class="wline">权重 <input type="number" id="bw-${i}" value="${b.weight}"> <span style="color:#8e8e93;font-size:13px">越小越靠前</span></div>\n   <textarea id="bc-${i}" style="min-height:34vh;background:#f2f2f7">${esc(b.content)}</textarea>\n   <div class="bar"><button class="btn" onclick="saveBook(${i})">保存</button>\n   <button class="del" onclick="delBook(${i})">删除这本</button></div>\n  </div></div>`;\n }).join(\'\')||\'<div class="empty">暂无世界书</div>\';\n}\nfunction toggleBook(i){document.getElementById(\'ed-\'+i).classList.toggle(\'on\')}\nfunction setPos(i,p,btn){books[i].position=p;\n btn.parentNode.querySelectorAll(\'button\').forEach(x=>x.classList.remove(\'on\'));btn.classList.add(\'on\');}\nasync function pushBooks(){\n await fetch(\'/api/worldbooks?key=\'+key,{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},body:JSON.stringify({books})});\n document.getElementById(\'toast-world\').textContent=\'已保存，下条回复生效\';\n}\nasync function saveBook(i){\n books[i].name=document.getElementById(\'bn-\'+i).value;\n books[i].enabled=document.getElementById(\'be-\'+i).checked;\n books[i].weight=parseInt(document.getElementById(\'bw-\'+i).value)||100;\n books[i].content=document.getElementById(\'bc-\'+i).value;\n await pushBooks();renderBooks();\n}\nasync function delBook(i){books.splice(i,1);await pushBooks();renderBooks();}\nasync function addBook(){\n books.push({id:\'b\'+Date.now(),name:\'新世界书\',content:\'\',position:\'mid\',weight:50,enabled:true});\n await pushBooks();renderBooks();\n}\nasync function loadLive(){\n const d=await (await fetch(\'/api/memory?key=\'+key)).json();\n document.getElementById(\'notes\').innerHTML=d.notes.map((n,i)=>\n  `<div class="row"><div class="grow">${esc(n.note)}</div><button class="del" onclick="del(${i})">删除</button></div>`).join(\'\')\n  ||\'<div class="empty">暂无记忆</div>\';\n document.getElementById(\'chat\').innerHTML=d.history.map(m=>{\n  const me=m.role!=\'user\';\n  if(m.type==\'video\')return `<div class="msg ${me?\'me\':\'\'}"><a class="video" href="${m.url||\'#\'}" target="_blank">\n   ${m.cover?`<img src="${m.cover}">`:\'\'}<div class="meta"><div class="title">${esc(m.title||m.content||\'视频\')}</div>\n   <div class="author">@${esc(m.author||\'未知作者\')} · 抖音</div></div></a></div>`;\n  return `<div class="msg ${me?\'me\':\'\'}"><span class="bubble">${esc(m.content)}</span></div>`;\n }).join(\'\');\n}\nasync function load(){\n await loadLive();\n const f=await (await fetch(\'/api/file?name=persona&key=\'+key)).json();\n document.getElementById(\'persona\').value=f.content||\'\';\n const w=await (await fetch(\'/api/worldbooks?key=\'+key)).json();\n books=w.books||[];renderBooks();\n const c=await (await fetch(\'/api/config?key=\'+key)).json();\n document.getElementById(\'model\').value=c.model||\'\';\n document.getElementById(\'api_base\').value=c.api_base||\'\';\n document.getElementById(\'api_key\').placeholder=c.api_key_masked||\'\';\n}\ndocument.getElementById(\'addbtn\').addEventListener(\'click\',async()=>{\n const inp=document.getElementById(\'new\');const v=inp.value.trim();if(!v)return;\n const r=await fetch(\'/api/memory?key=\'+key,{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},body:JSON.stringify({note:v})});\n if(r.ok){inp.value=\'\';load();}\n});\nasync function del(i){await fetch(\'/api/memory?key=\'+key,{method:\'DELETE\',headers:{\'Content-Type\':\'application/json\'},body:JSON.stringify({index:i})});load();}\nasync function saveFile(name){\n await fetch(\'/api/file?key=\'+key,{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},\n  body:JSON.stringify({name,content:document.getElementById(name).value})});\n document.getElementById(\'toast-\'+name).textContent=\'已保存，下条回复生效\';\n}\nasync function saveConfig(){\n await fetch(\'/api/config?key=\'+key,{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},\n  body:JSON.stringify({model:document.getElementById(\'model\').value,\n   api_base:document.getElementById(\'api_base\').value,\n   api_key:document.getElementById(\'api_key\').value})});\n document.getElementById(\'toast-model\').textContent=\'已保存，下条回复生效\';\n}\nload();\nsetInterval(loadLive,15000);\n</script></body></html>\n'
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        print(time.strftime("%H:%M:%S"), *a, flush=True)

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_json({})

    def authed(self):
        q = parse_qs(urlparse(self.path).query)
        return KEY in (self.headers.get("Authorization", "") + self.headers.get("X-API-Key", "")) or q.get("key", [""])[0] == KEY

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/memory":
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/worldbooks":
            if not self.authed():
                self.send_json({"error": "unauthorized"}, 401); return
            self.send_json({"books": load_worldbooks()}); return
        if path == "/api/file":
            if not self.authed():
                self.send_json({"error": "unauthorized"}, 401); return
            name = parse_qs(urlparse(self.path).query).get("name", [""])[0]
            if name not in FILES:
                self.send_json({"error": "bad name"}, 400); return
            self.send_json({"content": read_file(name)}); return
        if path == "/api/config":
            if not self.authed():
                self.send_json({"error": "unauthorized"}, 401); return
            self.send_json(read_config()); return
        if path == "/api/memory":
            if not self.authed():
                self.send_json({"error": "unauthorized"}, 401); return
            state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {"history": []}
            self.send_json({"notes": load_shared()["notes"], "history": state.get("history", [])[-50:]})
            return
        self.send_json({"ok": True, "name": "char-memory-mcp"})

    def do_DELETE(self):
        if not self.authed():
            self.send_json({"error": "unauthorized"}, 401); return
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length) or b"{}")
        s = load_shared()
        i = req.get("index", -1)
        if 0 <= i < len(s["notes"]):
            s["notes"].pop(i); save_shared(s)
        self.send_json({"ok": True})

    def do_POST(self):
        if urlparse(self.path).path in ("/api/file", "/api/config", "/api/worldbooks"):
            if not self.authed():
                self.send_json({"error": "unauthorized"}, 401); return
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length) or b"{}")
            if urlparse(self.path).path == "/api/worldbooks":
                json.dump(req.get("books", []), open(WB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif urlparse(self.path).path == "/api/file":
                if req.get("name") in FILES:
                    write_file(req["name"], req.get("content", ""))
            else:
                write_config(req.get("model", ""), req.get("api_base", ""), req.get("api_key", ""))
            self.send_json({"ok": True}); return
        if urlparse(self.path).path == "/api/memory":
            if not self.authed():
                self.send_json({"error": "unauthorized"}, 401); return
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length) or b"{}")
            note = req.get("note", "").strip()
            if note:
                s = load_shared()
                s["notes"].append({"note": note, "ts": int(time.time()), "from": "web"})
                save_shared(s)
            self.send_json({"ok": True}); return
        auth = self.headers.get("Authorization", "") + self.headers.get("X-API-Key", "")
        if KEY and KEY not in auth:
            self.send_json({"error": "unauthorized"}, 401)
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self.send_json({"error": "bad json"}, 400)
            return
        method = req.get("method", "")
        rid = req.get("id")
        params = req.get("params") or {}
        print("MCP", method, flush=True)
        if method == "initialize":
            result = {
                "protocolVersion": params.get("protocolVersion", "2025-03-26"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "char-memory", "version": "1.0.0"},
            }
        elif method.startswith("notifications/"):
            self.send_response(202)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            text = call_tool(params.get("name", ""), params.get("arguments") or {})
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        else:
            self.send_json({"jsonrpc": "2.0", "id": rid,
                            "error": {"code": -32601, "message": f"method not found: {method}"}})
            return
        self.send_json({"jsonrpc": "2.0", "id": rid, "result": result})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 18082), Handler).serve_forever()
