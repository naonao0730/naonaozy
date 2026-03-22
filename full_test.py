"""Full automation test with gost proxy, step by step screenshots"""
import time
import random
import requests
from DrissionPage import ChromiumPage, ChromiumOptions

PROXY = "socks5://172.17.0.1:1180"

print(f"=== Step 0: Check proxy IP ===")
import subprocess
result = subprocess.run(
    ['curl', '-s', '--proxy', 'socks5h://172.17.0.1:1180', '--max-time', '10', 'https://api.ipify.org'],
    capture_output=True, text=True
)
print(f"Proxy IP: {result.stdout.strip()}")

print(f"\n=== Step 1: Create browser with proxy ===")
options = ChromiumOptions()
options.set_argument("--no-sandbox")
options.set_argument("--disable-dev-shm-usage")
options.set_argument("--disable-blink-features=AutomationControlled")
options.set_argument("--window-size=1280,800")
options.set_argument(f"--proxy-server={PROXY}")
options.set_argument("--lang=en-US")
options.auto_port()

page = ChromiumPage(options)
page.set.timeouts(60)

try:
    print(f"\n=== Step 2: Fetch login URL ===")
    resp = requests.get("https://business.gemini.google/", allow_redirects=False, timeout=15)
    login_url = resp.headers.get("Location", "")
    if not login_url.startswith("http"):
        login_url = "https://auth.business.gemini.google" + login_url
    print(f"Login URL: {login_url}")

    print(f"\n=== Step 3: Navigate to login page ===")
    page.get(login_url, timeout=60)
    time.sleep(5)

    # Wait for possible redirect
    for i in range(15):
        url = page.url
        if "/login" in url:
            break
        time.sleep(1)

    print(f"Current URL: {page.url}")
    print(f"Page title: {page.title}")
    page.get_screenshot(path="/tmp/test_step3.png")

    print(f"\n=== Step 4: Find email input ===")
    email_input = page.ele("css:input#email-input", timeout=10)
    if not email_input:
        email_input = page.ele("css:input[name='loginHint']", timeout=5)
    if not email_input:
        email_input = page.ele("css:input[type='text']", timeout=3)

    if email_input:
        print(f"Found email input: type={email_input.attr('type')}, name={email_input.attr('name')}")
    else:
        print("Email input NOT found!")
        page.get_screenshot(path="/tmp/test_step4_fail.png")
        raise Exception("email input not found")

    print(f"\n=== Step 5: Type email ===")
    test_email = "testuser123@sharebot.net"
    email_input.click()
    time.sleep(0.2)
    email_input.clear()
    for c in test_email:
        email_input.input(c)
        time.sleep(0.02)
    print(f"Typed: {test_email}")
    page.get_screenshot(path="/tmp/test_step5.png")

    print(f"\n=== Step 6: Click continue ===")
    continue_btn = page.ele("css:button[type='submit']", timeout=5)
    if continue_btn:
        print(f"Found button: '{continue_btn.text}'")
        try:
            page.run_js("arguments[0].click();", continue_btn)
        except Exception:
            continue_btn.click()
    else:
        print("Continue button NOT found!")

    print(f"\n=== Step 7: Wait and check result ===")
    time.sleep(5)
    url_after = page.url
    print(f"URL after continue: {url_after}")
    page.get_screenshot(path="/tmp/test_step7.png")

    if "signin-error" in url_after:
        print("RESULT: signin-error! Google rejected the request.")
        body = page.ele("tag:body")
        if body:
            print(f"Error page text: {(body.text or '')[:300]}")
    elif "verify" in url_after or "code" in url_after:
        print("RESULT: Verification code page - SUCCESS!")
    else:
        print(f"RESULT: Unknown page state")
        body = page.ele("tag:body")
        if body:
            print(f"Page text: {(body.text or '')[:300]}")

except Exception as e:
    print(f"\nERROR: {e}")
    import traceback
    traceback.print_exc()
finally:
    page.quit()
    print("\nDone!")
