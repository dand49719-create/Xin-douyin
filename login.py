import os, time
from playwright.sync_api import sync_playwright
BASE = os.path.dirname(os.path.abspath(__file__))
STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
window.chrome = {runtime: {}};
"""
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        os.path.join(BASE, "profile"), headless=False,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
              "--headless=new", "--disable-blink-features=AutomationControlled"],
        viewport={"width": 1280, "height": 800}, locale="zh-CN",
        user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
    ctx.add_init_script(STEALTH)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.douyin.com/", wait_until="domcontentloaded", timeout=60000)
    for i in range(60):
        page.wait_for_timeout(4000)
        txt = page.inner_text("body")
        if "扫码登录" not in txt:
            print("LOGGED_IN")
            break
        page.screenshot(path=os.path.join(BASE, "qr.png"))
        print("qr saved, scan with char account", i, flush=True)
    ctx.close()
