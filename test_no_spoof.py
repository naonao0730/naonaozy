
import time
import random
import requests
from DrissionPage import ChromiumPage, ChromiumOptions

PROXY = "socks5://172.17.0.1:1180"

print("Checking proxy IP...")
import subprocess
r = subprocess.run(['curl','-s','--proxy','socks5h://172.17.0.1:1180','--max-time','10','https://api.ipify.org'], capture_output=True, text=True)
print(f"IP: {r.stdout.strip()}")

options = ChromiumOptions()
options.set_argument("--no-sandbox")
options.set_argument("--disable-dev-shm-usage")
options.set_argument("--disable-blink-features=AutomationControlled")
options.set_argument("--window-size=1366,768")
options.set_argument(f"--proxy-server={PROXY}")
options.set_argument("--lang=en-US")
options.auto_port()
# NO fingerprint spoofing

page = ChromiumPage(options)
page.set.timeouts(60)

try:
    # Pre-warm
    page.get("https://www.google.com/", timeout=15)
    time.sleep(2)
    
    resp = requests.get("https://business.gemini.google/", allow_redirects=False, timeout=15)
    login_url = resp.headers.get("Location", "")
    if not login_url.startswith("http"):
        login_url = "https://auth.business.gemini.google" + login_url
    
    page.get(login_url, timeout=60)
    time.sleep(5)
    
    for i in range(15):
        if "/login" in page.url:
            break
        time.sleep(1)
    
    print(f"URL: {page.url}")
    
    email_input = page.ele("css:input#email-input", timeout=10)
    if not email_input:
        email_input = page.ele("css:input[name='loginHint']", timeout=5)
    
    if email_input:
        email = "testnospy@sharebot.net"
        email_input.click()
        time.sleep(0.5)
        email_input.clear()
        for c in email:
            email_input.input(c)
            time.sleep(random.uniform(0.05, 0.15))
        print(f"Typed: {email}")
        
        time.sleep(1.5)
        
        btn = page.ele("css:button[type='submit']", timeout=5)
        if btn:
            btn.click()
            print("Clicked continue")
            time.sleep(5)
            
            url_after = page.url
            print(f"After: {url_after}")
            page.get_screenshot(path="/tmp/no_spoof_result.png")
            
            if "signin-error" in url_after:
                print("RESULT: signin-error (STILL blocked)")
            elif "verify" in url_after or "email" in url_after:
                print("RESULT: Moved to next step!")
                body = page.ele("tag:body")
                if body:
                    print(f"Page: {(body.text or '')[:200]}")
            else:
                print(f"RESULT: Unknown state")
                body = page.ele("tag:body")
                if body:
                    print(f"Page: {(body.text or '')[:200]}")
    else:
        print("Email input not found!")
        page.get_screenshot(path="/tmp/no_spoof_result.png")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    page.quit()
