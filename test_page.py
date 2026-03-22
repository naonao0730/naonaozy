"""Quick test to see what the login page actually shows"""
import time
from DrissionPage import ChromiumPage, ChromiumOptions

options = ChromiumOptions()
options.set_argument("--no-sandbox")
options.set_argument("--disable-dev-shm-usage")
options.set_argument("--headless=new")
options.set_argument("--disable-gpu")
options.set_argument("--disable-blink-features=AutomationControlled")
options.set_argument("--window-size=1280,800")
options.auto_port()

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
        text = (body.text or "")[:500]
        print(f"Page text:\n{text}")
    else:
        print("No body element found")

    html = (page.html or "")[:3000]
    print(f"\nPage HTML (first 3000 chars):\n{html}")

    # Look for all input elements
    inputs = page.eles("tag:input")
    print(f"\nFound {len(inputs)} input elements:")
    for i, inp in enumerate(inputs):
        try:
            attrs = f"type={inp.attr('type')}, name={inp.attr('name')}, id={inp.attr('id')}, placeholder={inp.attr('placeholder')}"
            print(f"  [{i}] {attrs}")
        except Exception as e:
            print(f"  [{i}] error: {e}")

    # Look for all buttons
    buttons = page.eles("tag:button")
    print(f"\nFound {len(buttons)} buttons:")
    for i, btn in enumerate(buttons):
        try:
            print(f"  [{i}] text='{btn.text}', type={btn.attr('type')}")
        except Exception as e:
            print(f"  [{i}] error: {e}")

    # Look for form elements
    forms = page.eles("tag:form")
    print(f"\nFound {len(forms)} forms:")
    for i, form in enumerate(forms):
        try:
            print(f"  [{i}] action={form.attr('action')}, method={form.attr('method')}")
        except Exception as e:
            print(f"  [{i}] error: {e}")

    page.get_screenshot(path="/tmp/login_page_debug.png")
    print("\nScreenshot saved to /tmp/login_page_debug.png")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    page.quit()
