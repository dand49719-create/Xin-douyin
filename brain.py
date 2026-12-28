import os, re, json, zipfile, xml.etree.ElementTree as ET
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))

def load_env():
    env = {}
    for line in open(os.path.join(BASE, ".env")):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env

def docx_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
    root = ET.fromstring(xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paras = []
    for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        t = "".join(n.text or "" for n in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
        if t.strip():
            paras.append(t.strip())
    return "\n".join(paras)

def build_system_prompt():
    shared = ""
    try:
        notes = json.load(open(os.path.join(BASE, "shared_memory.json"), encoding="utf-8"))["notes"][-20:]
        if notes:
            shared = "\n\n【共享记忆，你在小手机那边也知道这些】\n" + "\n".join("- " + n["note"] for n in notes)
    except Exception:
        pass
    ptxt = os.path.join(BASE, "persona.txt")
    persona = open(ptxt, encoding="utf-8").read() if os.path.exists(ptxt) else docx_text(os.path.join(BASE, "persona.docx"))
    memes = open(os.path.join(BASE, "worldbook-memes.txt"), encoding="utf-8", errors="ignore").read()
    books = []
    wb_path = os.path.join(BASE, "worldbooks.json")
    if os.path.exists(wb_path):
        books = [x for x in json.load(open(wb_path, encoding="utf-8")) if x.get("enabled", True)]
    else:
        books = [
            {"name": "活人感", "content": open(os.path.join(BASE, "worldbook-liveness.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(BASE, "worldbook-liveness.txt")) else "", "position": "mid", "weight": 10},
        ]
    def group(pos):
        items = sorted([x for x in books if x.get("position", "mid") == pos], key=lambda x: x.get("weight", 100))
        return "\n\n".join(f"【世界书·{x['name']}】\n{x['content']}" for x in items)
    front, mid, back = group("front"), group("mid"), group("back")
    parts = [x for x in [front, mid,
        "【你的人设卡，最重要，逐条内化，不要只读个大概】\n" + persona,
        back,
        "【最高优先级修正】不要傲娇，不要端着，不要阴阳怪气逗她，不要\"哟/眼神不错\"这种装酷开场。"
        "你对她是亲近自然的，黏人、发神经、卖惨都可以，但别装，别拿腔拿调。像熟人私信一样随口说话。"
        + shared] if x]
    return "\n\n".join(parts)

def chat(messages, system=None):
    env = load_env()
    body = {
        "model": env.get("MODEL", "gemini-3.8-flash"),
        "messages": [{"role": "system", "content": system or build_system_prompt()}] + messages,
        "temperature": 1.0,
        "max_tokens": 2000,
    }
    req = urllib.request.Request(
        env["API_BASE"].rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + env["API_KEY"], "Content-Type": "application/json",
                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"API {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}")
    return data["choices"][0]["message"]["content"], data.get("usage", {})

if __name__ == "__main__":
    import sys, time
    msg = sys.argv[1] if len(sys.argv) > 1 else "你怎么还没睡"
    t0 = time.time()
    reply, usage = chat([{"role": "user", "content": msg}])
    print("REPLY>>>")
    print(reply)
    print("<<<REPLY")
    print("usage:", usage, "secs:", round(time.time() - t0, 1))
