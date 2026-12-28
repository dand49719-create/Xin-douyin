import os, sys, time, json, random, re
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brain import chat

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "state.json")
NAME = os.environ.get("FRIEND_NAME", "朋友昵称")
STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN','zh','en']});
window.chrome = {runtime: {}};
"""
SYSTEM_LINES = {"你们已互相关注对方", "我们已互相关注，可以开始聊天了", "已读", "发送消息", NAME, "暂不支持该消息类型展示", "请到抖音手机端查看"}
TIME_RE = re.compile(r"^(\d{1,2}:\d{2}|刚刚|昨天.*|\d+分钟前|\d+小时前|\d+月\d+日.*|\d{4}.*)$")

def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"seen": [], "own": [], "history": []}

def save_state(s):
    json.dump(s, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def panel_lines(page):
    txt = page.inner_text("body")
    idx = txt.rfind(NAME)
    if idx < 0:
        return []
    lines = [l.strip() for l in txt[idx:].splitlines()]
    out = []
    for l in lines:
        if not l or l in SYSTEM_LINES or TIME_RE.match(l):
            continue
        out.append(l)
    return out

def extract_cards(page):
    try:
        return page.evaluate("""() => {
          const out = [];
          document.querySelectorAll('[class*="MessageItemShareAwemecontainer"]').forEach(el => {
            const cover = el.querySelector('img[class*="awemeContainer"]');
            const author = el.querySelector('[class*="authorName"]');
            out.push({author: author ? author.textContent.trim() : '',
                      cover: cover ? cover.src : ''});
          });
          return out;
        }""")
    except Exception:
        return []

def feed_videos(tab):
    lines = [l.strip() for l in tab.inner_text("body").splitlines() if l.strip()]
    videos = []
    for i, l in enumerate(lines):
        if l.startswith("@") and i >= 1 and len(lines[i-1]) > 8:
            videos.append({"title": lines[i-1], "author": l[1:]})
    return videos[:12]

def share_video(page, state):
    tab = page.context.new_page()
    try:
        tab.goto("https://www.douyin.com/jingxuan", wait_until="domcontentloaded", timeout=60000)
        tab.wait_for_timeout(12000)
        videos = [v for v in feed_videos(tab) if v["title"] not in state.get("shared_titles", [])]
        log("feed videos", [(v["author"], v["title"][:30]) for v in videos[:6]])
        if not videos:
            return
        listing = "\n".join(f"{i+1}. @{v['author']} {v['title']}" for i, v in enumerate(videos))
        prompt = [{"role": "user", "content":
            "你刚刷抖音精选，看到这些视频：\n" + listing +
            "\n挑一条你最想分享给她的。第一行只写编号，第二行起写你分享时想说的话，短句连发，最多3行。"}]
        reply, usage = chat(prompt)
        log("share pick", reply[:200], usage.get("total_tokens"))
        lines = [l.strip() for l in reply.splitlines() if l.strip()]
        idx = int(re.search(r"\d+", lines[0]).group()) - 1
        comment = lines[1:4]
        video = videos[idx]
        tab.locator(f"text={video['title'][:25]}").first.click(timeout=10000, force=True)
        tab.wait_for_timeout(10000)
        log("video page", tab.url)
        tab.screenshot(path=os.path.join(BASE, "video_page.png"))
        try:
            tab.locator("text=我知道了").first.click(timeout=3000, force=True)
            tab.wait_for_timeout(2000)
        except Exception:
            pass
        tab.mouse.click(1235, 710)
        tab.wait_for_timeout(4000)
        rec = tab.evaluate("""() => {
          const el = [...document.querySelectorAll('*')].find(e =>
            e.children.length === 0 && e.textContent.trim() === '推荐');
          if (el) { el.click(); return true; }
          return false;
        }""")
        log("recommend clicked", rec)
        tab.wait_for_timeout(3000)
        tab.screenshot(path=os.path.join(BASE, "more_menu.png"))
        tab.keyboard.press("Escape")
        tab.wait_for_timeout(2000)
        tab.mouse.click(1235, 565)
        tab.wait_for_timeout(5000)
        tab.screenshot(path=os.path.join(BASE, "share_panel.png"))
        # click 分享 next to her name
        clicked = tab.evaluate("""(name) => {
          const els = [...document.querySelectorAll('*')].filter(e =>
            e.children.length === 0 && e.textContent.trim() === name);
          for (const el of els) {
            let row = el;
            for (let i = 0; i < 4 && row; i++) row = row.parentElement;
            if (!row) continue;
            const btn = [...row.querySelectorAll('*')].find(e =>
              e.children.length === 0 && e.textContent.trim() === '分享');
            if (btn) { btn.click(); return true; }
          }
          return false;
        }""", NAME)
        log("share clicked", clicked)
        tab.wait_for_timeout(5000)
        tab.screenshot(path=os.path.join(BASE, "share_done.png"))
        if clicked:
            state.setdefault("shared_titles", []).append(video["title"])
            state["history"].append({"role": "assistant", "type": "video",
                "content": f"[分享了一个视频给她，作者是{video['author']}，标题：{video['title']}]",
                "author": video["author"], "title": video["title"],
                "url": "https://www.douyin.com/video/" + tab.url.split("modal_id=")[-1].split("&")[0] if "modal_id=" in tab.url else tab.url,
                "cover": ""})
            save_state(state)
            if not comment:
                c, _ = chat([{"role": "user", "content":
                    f"你刚给她分享了一个抖音视频，作者@{video['author']}，标题：{video['title']}。随口说一句为什么分享，短句，最多2行。"}])
                comment = [l.strip() for l in c.splitlines() if l.strip()][:2]
            open_dm(page)
            send_lines(page, comment)
            for l in comment:
                state["own"].append(l)
                state["history"].append({"role": "assistant", "content": l})
            save_state(state)
            log("shared", video["author"], comment)
        state["pending_share"] = {"video": video, "comment": comment, "url": tab.url}
        save_state(state)
    except Exception as e:
        log("share err", str(e)[:200])
    finally:
        tab.close()

def video_title(page, author):
    try:
        clicked = page.evaluate("""(author) => {
          const cards = [...document.querySelectorAll('[class*="MessageItemShareAwemecontainer"]')];
          const card = cards.filter(c => c.textContent.includes(author)).pop();
          if (card) { card.click(); return true; }
          return false;
        }""", author)
        if not clicked:
            return "", ""
        page.wait_for_timeout(8000)
        url = page.url
        lines = [l.strip() for l in page.inner_text("body").splitlines() if l.strip()]
        title = ""
        for i, l in enumerate(lines):
            if l.startswith("@" + author) and i + 1 < len(lines):
                title = lines[i + 1]
                break
        log("video title", author, title[:80], url)
        page.keyboard.press("Escape")
        page.wait_for_timeout(3000)
        open_dm(page)
        if "modal_id=" in url:
            url = "https://www.douyin.com/video/" + url.split("modal_id=")[-1].split("&")[0]
        return title, url
    except Exception as e:
        log("video title err", str(e)[:120])
        try:
            page.keyboard.press("Escape")
            page.wait_for_timeout(2000)
            open_dm(page)
        except Exception:
            pass
        return "", ""

def probe_profile(page):
    try:
        tab = page.context.new_page()
        tab.goto("https://www.douyin.com/user/self", wait_until="domcontentloaded", timeout=60000)
        tab.wait_for_timeout(10000)
        tab.mouse.click(475, 95)
        tab.wait_for_timeout(5000)
        tab.evaluate("""() => {
          const inp = [...document.querySelectorAll('input')].find(i => i.offsetParent && i.value);
          if (inp) { inp.focus(); inp.select(); }
        }""")
        tab.keyboard.type("Char", delay=120)
        tab.mouse.click(640, 470)
        tab.wait_for_timeout(1000)
        tab.keyboard.type("老婆酱：@朋友昵称", delay=120)
        tab.wait_for_timeout(3000)
        tab.screenshot(path=os.path.join(BASE, "bio_edit.png"))
        try:
            tab.locator(f"text={NAME}").last.click(timeout=3000)
            tab.wait_for_timeout(2000)
        except Exception:
            pass
        tab.mouse.click(725, 595)
        tab.wait_for_timeout(6000)
        tab.screenshot(path=os.path.join(BASE, "self_profile.png"))
        log("bio saved", [l.strip() for l in tab.inner_text("body").splitlines() if l.strip()][-20:])
        tab.close()
    except Exception as e:
        log("profile probe err", str(e)[:200])

def probe_her(page):
    try:
        tab = page.context.new_page()
        tab.goto("https://www.douyin.com/search/" + NAME + "?type=user",
                 wait_until="domcontentloaded", timeout=60000)
        tab.wait_for_timeout(10000)
        tab.screenshot(path=os.path.join(BASE, "her_search.png"))
        log("her search", [l.strip() for l in tab.inner_text("body").splitlines() if l.strip()][-30:])
        tab.close()
    except Exception as e:
        log("her probe err", str(e)[:150])

def open_dm(page):
    for _ in range(6):
        try:
            page.locator("text=消息").first.click(timeout=5000, force=True)
            page.wait_for_timeout(4000)
            if NAME in page.inner_text("body"):
                break
        except Exception as e:
            log("open_dm retry", str(e)[:80])
            page.wait_for_timeout(3000)
    try:
        page.locator(f"text={NAME}").first.click(timeout=5000, force=True)
        page.wait_for_timeout(4000)
    except Exception as e:
        log("open conv err", str(e)[:80])

def send_lines(page, lines):
    editor = page.locator("div[contenteditable='true']").first
    for line in lines:
        editor.click()
        page.wait_for_timeout(700)
        page.keyboard.type(line, delay=random.randint(90, 160))
        page.wait_for_timeout(1000)
        page.keyboard.press("Enter")
        page.wait_for_timeout(3500)
        time.sleep(random.uniform(2, 5))

def main():
    state = load_state()
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            os.path.join(BASE, "profile"), headless=False,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                  "--headless=new", "--disable-blink-features=AutomationControlled"],
            viewport={"width": 1280, "height": 800}, locale="zh-CN", timezone_id="Asia/Shanghai",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
        )
        ctx.add_init_script(STEALTH)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.route("**/*", lambda r: r.abort() if r.request.resource_type in ("media",) else r.continue_())
        page.goto("https://www.douyin.com/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(10000)
        if "扫码登录" in page.inner_text("body") and "验证码登录" in page.inner_text("body"):
            log("NOT_LOGGED_IN")
            return
        open_dm(page)

        if state.get("feed_probed") is False:
            state["feed_probed"] = True
            save_state(state)
            share_video(page, state)
        if state.get("her_probed") is False:
            state["her_probed"] = True
            save_state(state)
            probe_her(page)
        baseline = panel_lines(page)
        log("baseline", baseline)
        if "last_panel" not in state:
            state["last_panel"] = baseline
        save_state(state)
        cycle = 0
        while True:
            cycle += 1
            time.sleep(25)
            try:
                if cycle % 24 == 0:
                    page.reload(wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(8000)
                    open_dm(page)
                if time.time() > state.get("next_share", 0) and time.localtime().tm_hour >= 9:
                    state["next_share"] = time.time() + 3600
                    save_state(state)
                    share_video(page, state)
                lines = panel_lines(page)
                cards = extract_cards(page)
                state["cards"] = cards
                prev = list(state.get("last_panel", []))
                new = []
                for l in lines:
                    if l in prev:
                        prev.remove(l)
                    elif l not in state["own"]:
                        new.append(l)
                state["last_panel"] = lines
                save_state(state)
                if not new:
                    continue
                log("new incoming", new)
                for l in new:
                    state["seen"].append(l)
                    card = next((c for c in cards if c["author"] == l), None)
                    if card:
                        title, vurl = video_title(page, l)
                        state["history"].append({"role": "user", "type": "video",
                            "content": f"[分享了一个视频，作者是{l}" + (f"，标题：{title}]" if title else "]"),
                            "author": l, "cover": card["cover"], "title": title, "url": vurl})
                    else:
                        state["history"].append({"role": "user", "content": l})
                save_state(state)
                reply, usage = chat(state["history"][-20:])
                out = [l.strip() for l in reply.splitlines() if l.strip()][:4]
                log("reply", out, usage.get("total_tokens"))
                send_lines(page, out)
                for l in out:
                    state["own"].append(l)
                    state["history"].append({"role": "assistant", "content": l})
                state["last_panel"] = panel_lines(page)
                save_state(state)
            except Exception as e:
                log("cycle err", str(e)[:200])
                page.wait_for_timeout(5000)

if __name__ == "__main__":
    main()
