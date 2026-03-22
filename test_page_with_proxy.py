"""Test login page with proxy (same as actual automation)"""
import time
from DrissionPage import ChromiumPage, ChromiumOptions

options = ChromiumOptions()
options.set_argument("--no-sandbox")
options.set_argument("--disable-dev-shm-usage")
options.set_argument("--disable-blink-features=AutomationControlled")
options.set_argument("--window-size=1280,800")
options.set_argument("--proxy-server=socks5://warp:1080")
options.auto_port()
# NO headless - same as actual code

page = ChromiumPage(options)

try:
    import requests
    resp = requests.get("https://business.gemini.google/", allow_redirects=False, timeout=15)
    login_url = resp.headers.get("Location", "")
    if not login_url.startswith("http"):
        login_url = "https://auth.business.gemini.google" + login_url
    print(f"Login URL: {login_url}")

    page.get(login_url, timeout=30)
    time.sleep(5)

    print(f"Current URL: {page.url}")
    print(f"Page title: {page.title}")

    body = page.ele("tag:body")
    if body:
        text = (body.text or "")[:800]
        print(f"Page text:\n{text}")

    inputs = page.eles("tag:input")
    print(f"\nFound {len(inputs)} input elements:")
    for i, inp in enumerate(inputs):
        try:
            attrs = f"type={inp.attr('type')}, name={inp.attr('name')}, id={inp.attr('id')}"
            print(f"  [{i}] {attrs}")
        except Exception as e:
            print(f"  [{i}] error: {e}")

    buttons = page.eles("tag:button")
    print(f"\nFound {len(buttons)} buttons:")
    for i, btn in enumerate(buttons):
        try:
            print(f"  [{i}] text='{btn.text}', type={btn.attr('type')}")
        except Exception as e:
            print(f"  [{i}] error: {e}")

    # Try all potential selectors
    test_selectors = [
        "css:input#email-input",
        "css:input[name='loginHint']",
        "css:input[type='email']",
        "css:input[name='email']",
        "css:input[type='text']",
        "css:span input",
        "css:form input:not([type='hidden'])",
    ]
    print("\nSelector test:")
    for sel in test_selectors:
        try:
            el = page.ele(sel, timeout=2)
            print(f"  {sel}: {'FOUND' if el else 'not found'}")
            if el:
                print(f"    -> type={el.attr('type')}, name={el.attr('name')}, id={el.attr('id')}")
        except Exception:
            print(f"  {sel}: not found")

    page.get_screenshot(path="/tmp/login_page_proxy.png")
    print("\nScreenshot saved")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    page.quit()
