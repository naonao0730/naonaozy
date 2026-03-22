"""
Gemini自动化登录模块（用于新账号注册）
"""
import os
import random
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import requests as _requests
from DrissionPage import ChromiumPage, ChromiumOptions
from core.base_task_service import TaskCancelledError


# 常量
GEMINI_BUSINESS_URL = "https://business.gemini.google/"
_FALLBACK_LOGIN_URL = (
    "https://auth.business.gemini.google/login"
    "?continueUrl=https:%2F%2Fbusiness.gemini.google%2F"
    "&wiffid=CAoSJDIwNTlhYzBjLTVlMmMtNGUxZS1hY2JkLThmOGY2ZDE0ODM1Mg"
)


def _fetch_fresh_login_url(proxy: str = "") -> str:
    """Fetch a fresh login URL with a new wiffid from Google."""
    for attempt in range(3):
        try:
            resp = _requests.get(
                GEMINI_BUSINESS_URL,
                allow_redirects=False,
                timeout=15,
            )
            location = resp.headers.get("Location", "")
            if "wiffid=" in location:
                if not location.startswith("http"):
                    location = "https://auth.business.gemini.google" + location
                return location
        except Exception:
            pass
    return _FALLBACK_LOGIN_URL

# XPath 定位（与 Gemini-Business 注册脚本一致）
XPATH = {
    "email_input": "/html/body/c-wiz/div/div/div[1]/div/div/div/form/div[1]/div[1]/div/span[2]/input",
    "continue_btn": "/html/body/c-wiz/div/div/div[1]/div/div/div/form/div[2]/div/button",
    "verify_btn": "/html/body/c-wiz/div/div/div[1]/div/div/div/form/div[2]/div/div[1]/span/div[1]/button",
}

# Linux 下常见的 Chromium 路径
CHROMIUM_PATHS = [
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
]

WINDOW_SIZES = [
    (1366, 768), (1440, 900), (1536, 864), (1600, 900),
    (1920, 1080), (1680, 1050), (1280, 800), (1280, 1024),
    (1360, 768), (1600, 1200), (1920, 1200), (2560, 1440),
]

LANGUAGES = [
    "en-US,en;q=0.9",
    "en-US,en;q=0.9,zh-CN;q=0.8",
    "en-GB,en;q=0.9,en-US;q=0.8",
    "en-US,en;q=0.9,fr;q=0.8",
    "en-US,en;q=0.9,de;q=0.8",
    "en-US,en;q=0.9,ja;q=0.8",
    "en-US,en;q=0.9,es;q=0.8",
]

TIMEZONES = [
    "America/New_York", "America/Chicago", "America/Denver",
    "America/Los_Angeles", "America/Phoenix", "America/Detroit",
    "America/Indiana/Indianapolis", "America/Kentucky/Louisville",
]

WEBGL_VENDORS = [
    ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce GTX 1060 6GB Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce RTX 2060 SUPER Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce GTX 1650 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    ("Google Inc. (AMD)", "ANGLE (AMD, AMD Radeon RX 580 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    ("Google Inc. (AMD)", "ANGLE (AMD, AMD Radeon RX 5700 XT Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    ("Google Inc. (Intel)", "ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    ("Google Inc. (Intel)", "ANGLE (Intel, Intel(R) Iris(R) Xe Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)"),
]

PLATFORMS = ["Win32", "Linux x86_64", "MacIntel"]

FINGERPRINT_SPOOF_JS = '''
(function() {
    const tz = '__TIMEZONE__';
    const lang = '__LANG__';
    const platform = '__PLATFORM__';
    const vendor = '__WEBGL_VENDOR__';
    const renderer = '__WEBGL_RENDERER__';
    const screenW = __SCREEN_W__;
    const screenH = __SCREEN_H__;
    const seed = __CANVAS_SEED__;

    // Timezone
    const origDateTimeFormat = Intl.DateTimeFormat;
    const handler = {
        construct(target, args) {
            if (args.length > 1 && args[1]) args[1].timeZone = tz;
            else args[1] = { timeZone: tz };
            return new target(...args);
        }
    };
    Intl.DateTimeFormat = new Proxy(origDateTimeFormat, handler);

    // Platform & Language
    Object.defineProperty(navigator, 'platform', { get: () => platform });
    Object.defineProperty(navigator, 'language', { get: () => lang.split(',')[0].split(';')[0] });
    Object.defineProperty(navigator, 'languages', { get: () => lang.split(',').map(l => l.split(';')[0].trim()) });

    // Screen
    Object.defineProperty(screen, 'width', { get: () => screenW });
    Object.defineProperty(screen, 'height', { get: () => screenH });
    Object.defineProperty(screen, 'availWidth', { get: () => screenW });
    Object.defineProperty(screen, 'availHeight', { get: () => screenH - 40 });

    // Hardware concurrency & device memory
    Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => [4, 8, 12, 16][Math.floor(seed % 4)] });
    Object.defineProperty(navigator, 'deviceMemory', { get: () => [4, 8, 16][Math.floor(seed % 3)] });

    // WebGL
    const getParamOrig = WebGLRenderingContext.prototype.getParameter;
    WebGLRenderingContext.prototype.getParameter = function(param) {
        if (param === 0x9245) return vendor;
        if (param === 0x9246) return renderer;
        return getParamOrig.call(this, param);
    };
    if (typeof WebGL2RenderingContext !== 'undefined') {
        const getParam2Orig = WebGL2RenderingContext.prototype.getParameter;
        WebGL2RenderingContext.prototype.getParameter = function(param) {
            if (param === 0x9245) return vendor;
            if (param === 0x9246) return renderer;
            return getParam2Orig.call(this, param);
        };
    }

    // Canvas fingerprint noise
    const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
    HTMLCanvasElement.prototype.toDataURL = function(type) {
        const ctx = this.getContext('2d');
        if (ctx) {
            const style = ctx.fillStyle;
            ctx.fillStyle = 'rgba(' + (seed % 10) + ',' + ((seed * 3) % 10) + ',' + ((seed * 7) % 10) + ',0.01)';
            ctx.fillRect(0, 0, 1, 1);
            ctx.fillStyle = style;
        }
        return origToDataURL.apply(this, arguments);
    };

    // Webdriver flag
    Object.defineProperty(navigator, 'webdriver', { get: () => false });
})();
'''

# 注册时随机使用的真实英文姓名（避免明显的机器人特征）
REGISTER_NAMES = [
    "James Smith", "John Johnson", "Robert Williams", "Michael Brown", "William Jones",
    "David Garcia", "Mary Miller", "Patricia Davis", "Jennifer Rodriguez", "Linda Martinez",
    "Barbara Anderson", "Susan Thomas", "Jessica Jackson", "Sarah White", "Karen Harris",
    "Lisa Martin", "Nancy Thompson", "Betty Garcia", "Margaret Martinez", "Sandra Robinson",
    "Ashley Clark", "Dorothy Rodriguez", "Emma Lewis", "Olivia Lee", "Ava Walker",
    "Emily Hall", "Abigail Allen", "Madison Young", "Elizabeth Hernandez", "Charlotte King",
]


def _find_chromium_path() -> Optional[str]:
    """查找可用的 Chromium/Chrome 浏览器路径"""
    for path in CHROMIUM_PATHS:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


class GeminiAutomation:
    """Gemini自动化登录"""

    def __init__(
        self,
        user_agent: str = "",
        proxy: str = "",
        headless: bool = True,
        timeout: int = 60,
        log_callback=None,
    ) -> None:
        self.user_agent = user_agent or self._get_ua()
        self.proxy = proxy
        self.headless = headless
        self.timeout = timeout
        self.log_callback = log_callback
        self._page = None
        self._user_data_dir = None

    def stop(self) -> None:
        """外部请求停止：尽力关闭浏览器实例。"""
        page = self._page
        if page:
            try:
                page.quit()
            except Exception:
                pass

    def _rotate_proxy_node(self) -> None:
        """切换 xray Trojan 代理到随机节点（每次注册使用不同 IP）"""
        try:
            import subprocess
            result = subprocess.run(
                ["python3", "/root/rotate_proxy.py"],
                capture_output=True, text=True, timeout=30
            )
            if result.stdout:
                for line in result.stdout.strip().split('\n'):
                    self._log("info", f"[PROXY] {line}")
        except Exception as e:
            self._log("warning", f"节点轮换失败: {e}")

    def login_and_extract(self, email: str, mail_client, is_new_account: bool = False) -> dict:
        """执行登录并提取配置"""
        self._rotate_proxy_node()

        page = None
        user_data_dir = None
        try:
            page = self._create_page()
            user_data_dir = getattr(page, 'user_data_dir', None)
            self._page = page
            self._user_data_dir = user_data_dir
            return self._run_flow(page, email, mail_client, is_new_account=is_new_account)
        except TaskCancelledError:
            raise
        except Exception as exc:
            self._log("error", f"automation error: {exc}")
            return {"success": False, "error": str(exc)}
        finally:
            if page:
                try:
                    page.quit()
                except Exception:
                    pass
            self._page = None
            self._cleanup_user_data(user_data_dir)
            self._user_data_dir = None

    def _generate_fingerprint(self) -> dict:
        """生成随机浏览器指纹"""
        w, h = random.choice(WINDOW_SIZES)
        webgl_vendor, webgl_renderer = random.choice(WEBGL_VENDORS)
        return {
            "window_size": (w, h),
            "language": random.choice(LANGUAGES),
            "timezone": random.choice(TIMEZONES),
            "platform": random.choice(PLATFORMS),
            "webgl_vendor": webgl_vendor,
            "webgl_renderer": webgl_renderer,
            "canvas_seed": random.randint(1, 99999),
        }

    def _create_page(self) -> ChromiumPage:
        """创建带随机指纹的浏览器页面"""
        fp = self._generate_fingerprint()
        self._current_fingerprint = fp
        self._log("info", f"Browser fingerprint: {fp['window_size'][0]}x{fp['window_size'][1]}, "
                          f"{fp['platform']}, {fp['timezone']}")

        options = ChromiumOptions()

        chromium_path = _find_chromium_path()
        if chromium_path:
            options.set_browser_path(chromium_path)

        options.set_argument("--no-sandbox")
        options.set_argument("--disable-dev-shm-usage")
        options.set_argument("--disable-blink-features=AutomationControlled")
        options.set_argument(f"--lang={fp['language'].split(',')[0].split(';')[0]}")
        options.set_argument(f"--window-size={fp['window_size'][0]},{fp['window_size'][1]}")

        if self.proxy:
            options.set_argument(f"--proxy-server={self.proxy}")

        if self.headless:
            options.set_argument("--headless=new")
            options.set_argument("--disable-gpu")

        options.auto_port()
        page = ChromiumPage(options)
        page.set.timeouts(self.timeout)

        spoof_js = FINGERPRINT_SPOOF_JS \
            .replace("__TIMEZONE__", fp["timezone"]) \
            .replace("__LANG__", fp["language"]) \
            .replace("__PLATFORM__", fp["platform"]) \
            .replace("__WEBGL_VENDOR__", fp["webgl_vendor"]) \
            .replace("__WEBGL_RENDERER__", fp["webgl_renderer"]) \
            .replace("__SCREEN_W__", str(fp["window_size"][0])) \
            .replace("__SCREEN_H__", str(fp["window_size"][1])) \
            .replace("__CANVAS_SEED__", str(fp["canvas_seed"]))

        # 指纹伪装暂时禁用——reCAPTCHA 会检测 Object.defineProperty 覆盖
        # try:
        #     page.run_cdp("Page.addScriptToEvaluateOnNewDocument", source=spoof_js)
        # except Exception:
        #     pass

        return page

    def _fast_type(self, element, text: str, delay: float = 0.02) -> None:
        """快速逐字符输入文本（与 Gemini-Business 脚本一致）"""
        for c in text:
            element.input(c)
            time.sleep(delay)

    def _human_type(self, element, text: str) -> None:
        """模拟真人打字节奏：速度不均匀，偶尔停顿"""
        for i, c in enumerate(text):
            element.input(c)
            if c in ('@', '.'):
                time.sleep(random.uniform(0.15, 0.35))
            elif random.random() < 0.1:
                time.sleep(random.uniform(0.2, 0.5))
            else:
                time.sleep(random.uniform(0.04, 0.12))

    def _human_interact(self, page) -> None:
        """模拟自然用户行为：随机移动鼠标、小幅滚动"""
        try:
            w = page.rect.size[0] if hasattr(page, 'rect') else 1280
            h = page.rect.size[1] if hasattr(page, 'rect') else 800
            x = random.randint(int(w * 0.2), int(w * 0.8))
            y = random.randint(int(h * 0.2), int(h * 0.8))
            page.actions.move(x, y, duration=random.uniform(0.3, 0.8))
            time.sleep(random.uniform(0.3, 0.8))
        except Exception:
            pass
        try:
            page.actions.scroll(0, random.randint(-50, 50))
            time.sleep(random.uniform(0.2, 0.5))
        except Exception:
            pass

    def _run_flow(self, page, email: str, mail_client, is_new_account: bool = False) -> dict:
        """执行登录流程（与 Gemini-Business 注册脚本一致的 XPath + 直接输入方式）"""

        # 记录任务开始时间，用于邮件时间过滤
        from datetime import datetime
        task_start_time = datetime.now()

        # Step 0.5: 预热浏览器（先访问 Google 主页让 reCAPTCHA 预加载）
        try:
            page.get("https://www.google.com/", timeout=15)
            time.sleep(random.uniform(1.5, 3))
        except Exception:
            pass

        # Step 1: 获取新的 wiffid 并导航到登录页面
        self._log("info", f"打开登录页面: {email}")
        login_url = _fetch_fresh_login_url(proxy=self.proxy)
        wiffid_short = login_url.split("wiffid=")[-1][:20] if "wiffid=" in login_url else "none"
        self._log("info", f"获取新 wiffid: {wiffid_short}...")
        page.get(login_url, timeout=self.timeout)
        time.sleep(random.uniform(3, 5))

        # Step 2: 等待页面可能的重定向（/submit → /login）
        for _ in range(10):
            current_url = page.url
            if "/login" in current_url or "signin-error" in current_url or "/cid/" in current_url:
                break
            time.sleep(1)

        current_url = page.url
        self._log("info", f"当前 URL: {current_url}")

        if "signin-error" in current_url:
            self._log("error", "进入 signin-error 页面，可能是代理或网络问题")
            self._save_screenshot(page, "signin_error")
            return {"success": False, "error": "signin-error: token rejected by Google, try changing proxy"}

        has_business_params = "business.gemini.google" in current_url and "csesidx=" in current_url and "/cid/" in current_url
        if has_business_params:
            self._log("info", "已登录，提取配置")
            return self._extract_config(page, email)

        # 检测 403 Access Restricted
        access_error = self._check_access_restricted(page, email)
        if access_error:
            return access_error

        # Step 2.5: 处理 Cookie 同意页面（Google AuthPortalCookiesUi）
        self._handle_cookie_consent(page)

        # Step 3: 输入邮箱（XPath 定位输入框，含重试）
        self._log("info", f"输入邮箱: {email}")
        self._log("info", f"查找输入框前 URL: {page.url}")

        # 列出所有 input 元素辅助调试
        try:
            all_inputs = page.eles("tag:input", timeout=3)
            self._log("info", f"页面共有 {len(all_inputs)} 个 input 元素")
            for idx, inp in enumerate(all_inputs[:5]):
                inp_type = inp.attr("type") or ""
                inp_name = inp.attr("name") or ""
                inp_id = inp.attr("id") or ""
                self._log("info", f"  input[{idx}]: type={inp_type}, name={inp_name}, id={inp_id}")
        except Exception:
            pass

        email_input = self._find_email_input(page)
        if not email_input:
            self._log("error", "未找到邮箱输入框")
            try:
                page_title = page.title or ""
                page_text = (page.ele("tag:body").text or "")[:300] if page.ele("tag:body") else ""
                self._log("error", f"页面标题: {page_title}")
                self._log("error", f"页面内容片段: {page_text[:200]}")
            except Exception:
                pass
            self._save_screenshot(page, "email_input_missing")
            return {"success": False, "error": "email input not found"}

        # 模拟真人交互：先随意移动鼠标再点击输入框
        self._human_interact(page)
        time.sleep(random.uniform(0.5, 1.5))

        email_input.click()
        time.sleep(random.uniform(0.3, 0.8))
        email_input.clear()
        self._human_type(email_input, email)

        # 输入完成后稍作停顿（真人会检查一下输入的内容）
        time.sleep(random.uniform(0.8, 2.0))

        # Step 4: 点击继续按钮
        continue_btn = page.ele("css:button[type='submit']", timeout=5)
        if not continue_btn:
            continue_btn = page.ele(f"xpath:{XPATH['continue_btn']}", timeout=5)
        if not continue_btn:
            try:
                for btn in page.eles("tag:button"):
                    text = (btn.text or "").strip().lower()
                    if text and any(kw in text for kw in ["继续", "continue", "next", "下一步", "continue with email"]):
                        continue_btn = btn
                        break
            except Exception:
                pass
        if not continue_btn:
            self._log("error", "未找到继续按钮")
            self._save_screenshot(page, "continue_btn_missing")
            return {"success": False, "error": "continue button not found"}

        # 先移动鼠标到按钮附近再点击（模拟真人）
        try:
            page.actions.move_to(continue_btn, duration=random.uniform(0.2, 0.5))
            time.sleep(random.uniform(0.2, 0.5))
        except Exception:
            pass

        continue_btn.click()
        self._log("info", "点击继续")

        # Step 5: 等待页面跳转
        time.sleep(3)
        current_url = page.url
        self._log("info", f"点击继续后页面: {current_url}")

        # 检测 signin-error（邮箱被拒绝、风控触发等）
        if "signin-error" in current_url:
            self._log("error", "点击继续后进入 signin-error 页面，可能是代理或域名问题")
            self._save_screenshot(page, "signin_error_after_continue")
            return {"success": False, "error": "signin-error after continue: email rejected, try changing proxy or domain"}

        # 检查是否直接进入了工作台（无需验证码，刷新场景可能出现）
        if "business.gemini.google" in current_url and "/cid/" in current_url:
            self._log("info", "直接进入工作台，无需验证码")
            return self._extract_config(page, email)

        # 检测 403 Access Restricted
        access_error = self._check_access_restricted(page, email)
        if access_error:
            return access_error

        # Step 6: 等待邮箱验证码（同时监控浏览器 URL，检测 signin-error 提前终止）
        self._log("info", "等待邮箱验证码...")
        code = None
        poll_start = time.time()
        poll_timeout = 90
        while time.time() - poll_start < poll_timeout:
            elapsed = int(time.time() - poll_start)

            # 监控浏览器 URL：如果中途跳转到 signin-error 则立即终止
            try:
                browser_url = page.url
                if "signin-error" in browser_url:
                    self._log("error", f"等待验证码期间浏览器跳转到 signin-error ({elapsed}s)")
                    self._save_screenshot(page, "signin_error_during_poll")
                    return {"success": False, "error": "signin-error during code wait: Google rejected the request"}
            except Exception:
                pass

            # 单次轮询验证码（短超时，不长时间阻塞）
            code = mail_client.poll_for_code(timeout=3, interval=3, since_time=task_start_time)
            if code:
                break

        if not code:
            self._log("error", "验证码超时")
            self._save_screenshot(page, "code_timeout")
            return {"success": False, "error": "verification code timeout"}

        self._log("info", f"收到验证码: {code}")

        # Step 7: 输入验证码
        time.sleep(1)
        self._log("info", f"输入验证码: {code}")

        # 尝试多种选择器查找验证码输入框
        code_input = page.ele("css:input[name='pinInput']", timeout=5)
        if not code_input:
            code_input = page.ele("css:input[jsname='ovqh0b']", timeout=3) or \
                         page.ele("css:input[type='tel']", timeout=2) or \
                         page.ele("css:input[autocomplete='one-time-code']", timeout=2)

        if code_input:
            code_input.click()
            time.sleep(0.1)
            self._fast_type(code_input, code, delay=0.05)
        else:
            # 降级：尝试 span[data-index='0'] 方式
            try:
                span = page.ele("css:span[data-index='0']", timeout=3)
                if span:
                    span.click()
                    time.sleep(0.2)
                    page.actions.type(code)
                else:
                    self._log("error", "验证码输入框未找到")
                    self._save_screenshot(page, "code_input_missing")
                    return {"success": False, "error": "code input not found"}
            except Exception as e:
                self._log("error", f"验证码输入失败: {e}")
                return {"success": False, "error": f"code input failed: {e}"}

        # Step 8: 点击验证按钮
        time.sleep(0.5)
        verify_clicked = False
        try:
            vbtn = page.ele(f"xpath:{XPATH['verify_btn']}", timeout=5)
            if vbtn:
                try:
                    page.run_js("arguments[0].click();", vbtn)
                    verify_clicked = True
                except Exception:
                    vbtn.click()
                    verify_clicked = True
        except Exception:
            pass

        if not verify_clicked:
            # 降级：搜索所有按钮找验证按钮
            try:
                for btn in page.eles("tag:button"):
                    text = (btn.text or "").strip()
                    if text and any(kw in text for kw in ["验证", "Verify", "verify", "确认"]):
                        try:
                            page.run_js("arguments[0].click();", btn)
                            verify_clicked = True
                        except Exception:
                            btn.click()
                            verify_clicked = True
                        break
            except Exception:
                pass

        if verify_clicked:
            self._log("info", "点击验证")
        else:
            # 最后兜底：回车提交
            self._log("info", "未找到验证按钮，尝试回车提交")
            if code_input:
                code_input.input("\n")

        # Step 9: 注册场景 - 处理姓名输入
        if is_new_account:
            time.sleep(3)
            access_error = self._check_access_restricted(page, email)
            if access_error:
                return access_error
            self._log("info", "[注册] 验证码已提交，等待姓名输入页面...")
            if self._handle_username_setup(page, is_new_account=True):
                self._log("info", "姓名填写完成，等待工作台 URL...")
                if self._wait_for_business_params(page, timeout=45):
                    self._log("info", "注册成功，提取配置...")
                    return self._extract_config(page, email)
            # 姓名步骤失败或未出现，继续走通用流程兜底
            self._log("info", "姓名步骤未完成，走通用流程兜底...")

        # Step 10: 等待页面自动重定向
        self._log("info", "等待验证后跳转...")
        for _ in range(30):
            time.sleep(1)
            try:
                url = page.url
            except Exception:
                continue
            if "business.gemini.google" in url and "/cid/" in url:
                self._log("info", f"已进入工作台: {url}")
                break
        else:
            try:
                self._log("warning", f"未跳转到工作台，当前: {page.url}")
            except Exception:
                self._log("warning", "未跳转到工作台，且浏览器状态异常")

        # 检查验证码提交状态
        current_url = page.url
        self._log("info", f"验证后 URL: {current_url}")

        if "verify-oob-code" in current_url:
            self._log("error", "验证码提交失败")
            self._save_screenshot(page, "verification_submit_failed")
            return {"success": False, "error": "verification code submission failed"}

        # Step 11: 处理协议页面（如果有）
        self._handle_agreement_page(page)

        # 检测 403 Access Restricted 页面
        access_error = self._check_access_restricted(page, email)
        if access_error:
            return access_error

        # Step 12: 检查是否已经在正确的页面
        current_url = page.url
        has_business_params = "business.gemini.google" in current_url and "csesidx=" in current_url and "/cid/" in current_url
        if has_business_params:
            return self._extract_config(page, email)

        # Step 13: 如果不在正确的页面，尝试导航
        if "business.gemini.google" not in current_url:
            page.get("https://business.gemini.google/", timeout=self.timeout)
            time.sleep(random.uniform(4, 7))

        # 检查是否需要设置用户名（仅登录刷新走此路径，注册已在早期处理）
        if not is_new_account and "cid" not in page.url:
            if self._handle_username_setup(page):
                time.sleep(random.uniform(4, 7))

        # 再次检测 403
        access_error = self._check_access_restricted(page, email)
        if access_error:
            return access_error

        # 等待 URL 参数生成（csesidx 和 cid）
        if not self._wait_for_business_params(page):
            page.refresh()
            time.sleep(random.uniform(4, 7))
            if not self._wait_for_business_params(page):
                self._log("error", "URL 参数生成失败")
                self._save_screenshot(page, "params_missing")
                return {"success": False, "error": "URL parameters not found"}

        # 提取配置
        self._log("info", "登录成功，提取配置...")
        return self._extract_config(page, email)

    def _handle_cookie_consent(self, page) -> None:
        """处理 Google Cookie 同意页面（AuthPortalCookiesUi）。
        Google 登录页可能先弹出 Cookie 同意层，阻止登录表单渲染。"""
        consent_button_texts = [
            "accept all", "accept", "i agree", "agree", "got it",
            "接受全部", "接受", "同意", "全部接受",
            "reject all", "reject",
        ]
        try:
            for btn in page.eles("tag:button", timeout=3):
                btn_text = (btn.text or "").strip().lower()
                if btn_text and any(kw in btn_text for kw in consent_button_texts):
                    self._log("info", f"检测到 Cookie 同意按钮: '{btn.text.strip()}'，点击...")
                    try:
                        page.run_js("arguments[0].click();", btn)
                    except Exception:
                        btn.click()
                    time.sleep(random.uniform(1.5, 3))
                    return
        except Exception:
            pass

        # 降级：查找常见 Google 同意页面的特殊选择器
        consent_selectors = [
            "css:button[jsname='LgbsSe']",
            "css:button[id='L2AGLb']",
            "css:button.tHlp8d",
            "css:form[action*='consent'] button",
        ]
        for sel in consent_selectors:
            try:
                el = page.ele(sel, timeout=2)
                if el:
                    self._log("info", f"通过选择器 {sel} 找到 Cookie 同意按钮，点击...")
                    try:
                        page.run_js("arguments[0].click();", el)
                    except Exception:
                        el.click()
                    time.sleep(random.uniform(1.5, 3))
                    return
            except Exception:
                continue

    def _find_email_input(self, page):
        """带重试的邮箱输入框查找，兼容新旧两版 Google 登录页"""
        selectors = [
            ("css:input#email-input", 5),
            ("css:input[name='loginHint']", 5),
            (f"xpath:{XPATH['email_input']}", 5),
            ("css:input[type='email']", 3),
            ("css:input[name='email']", 3),
            ("css:input[name='identifier']", 3),
            ("css:input[autocomplete='email']", 2),
            ("css:input[autocomplete='username']", 2),
        ]

        for attempt in range(3):
            for sel, timeout in selectors:
                try:
                    el = page.ele(sel, timeout=timeout)
                    if el:
                        self._log("info", f"找到邮箱输入框: {sel}")
                        return el
                except Exception:
                    continue

            if attempt < 2:
                self._log("info", f"第 {attempt+1} 次未找到邮箱输入框，等待后重试...")
                self._handle_cookie_consent(page)
                time.sleep(2)

        return None

    def _check_access_restricted(self, page, email: str = "") -> dict | None:
        """检测 403 Access Restricted 页面，返回错误 dict 或 None"""
        domain = email.split("@")[1] if "@" in email else "unknown"
        error_msg = f"403 域名封禁 ({domain})"

        # 方法1: 搜索 h1 标签
        try:
            h1 = page.ele("tag:h1", timeout=2)
            h1_text = h1.text if h1 else ""
            if h1_text and "Access Restricted" in h1_text:
                self._log("error", "⛔ 403 Access Restricted: email banned by Google")
                self._log("error", f"⛔ 403 访问受限，域名 {domain} 可能已被 Google 封禁")
                self._save_screenshot(page, "access_restricted_403")
                return {"success": False, "error": error_msg}
        except Exception:
            pass

        # 方法2: body 文本
        try:
            body = page.ele("tag:body", timeout=2)
            body_text = (body.text or "")[:500] if body else ""
            if "Access Restricted" in body_text:
                self._log("error", "⛔ 403 Access Restricted: email banned by Google")
                self._log("error", f"⛔ 403 访问受限，域名 {domain} 可能已被 Google 封禁")
                self._save_screenshot(page, "access_restricted_403")
                return {"success": False, "error": error_msg}
        except Exception:
            pass

        # 方法3: page.html 源码
        try:
            html = (page.html or "")[:2000]
            if "Access Restricted" in html:
                self._log("error", "⛔ 403 Access Restricted: email banned by Google")
                self._log("error", f"⛔ 403 访问受限，域名 {domain} 可能已被 Google 封禁")
                self._save_screenshot(page, "access_restricted_403")
                return {"success": False, "error": error_msg}
        except Exception:
            pass

        return None

    def _handle_agreement_page(self, page) -> None:
        """处理协议页面"""
        if "/admin/create" in page.url:
            agree_btn = page.ele("css:button.agree-button", timeout=5)
            if agree_btn:
                agree_btn.click()
                time.sleep(random.uniform(2, 4))

    def _wait_for_cid(self, page, timeout: int = 10) -> bool:
        """等待URL包含cid"""
        for _ in range(timeout):
            if "cid" in page.url:
                return True
            time.sleep(1)
        return False

    def _wait_for_business_params(self, page, timeout: int = 30) -> bool:
        """等待业务页面参数生成（csesidx 和 cid）"""
        for _ in range(timeout):
            url = page.url
            if "csesidx=" in url and "/cid/" in url:
                return True
            time.sleep(1)
        return False

    def _handle_username_setup(self, page, is_new_account: bool = False) -> bool:
        """处理用户名设置页面（is_new_account=True 时启用按钮兜底和延长超时）"""
        current_url = page.url

        if "auth.business.gemini.google/login" in current_url:
            return False

        # 精准选择器（参考实际页面 DOM，优先级从高到低）
        selectors = [
            "css:input[formcontrolname='fullName']",
            "css:input#mat-input-0",
            "css:input[placeholder='全名']",
            "css:input[placeholder='Full name']",
            "css:input[name='displayName']",
            "css:input[aria-label*='用户名' i]",
            "css:input[aria-label*='display name' i]",
            "css:input[type='text']",
        ]

        # 轮询等待输入框出现（最多30秒，每秒检查一次）
        # 与参考代码对齐：页面加载慢时不会过早放弃
        username_input = None
        self._log("info", "⏳ 等待用户名输入框出现（最多30秒）...")
        for i in range(30):
            for selector in selectors:
                try:
                    el = page.ele(selector, timeout=1)
                    if el:
                        username_input = el
                        self._log("info", f"✅ 找到用户名输入框: {selector}")
                        break
                except Exception:
                    continue
            if username_input:
                break
            time.sleep(1)

        if not username_input:
            self._log("warning", "⚠️ 30秒内未找到用户名输入框，跳过此步骤")
            return False

        name = random.choice(REGISTER_NAMES)
        self._log("info", f"输入姓名: {name}")

        try:
            # 清空输入框
            username_input.click()
            time.sleep(0.2)
            username_input.clear()
            time.sleep(0.1)

            # 逐字符输入姓名（与 Gemini-Business 脚本一致）
            self._fast_type(username_input, name)

            # 回车提交
            time.sleep(0.3)
            username_input.input("\n")

            if is_new_account:
                # 注册专用：回车后等待1.5秒，若未跳转则用按钮兜底
                time.sleep(random.uniform(1.5, 3))
                if "cid" not in page.url:
                    self._log("info", "⌨️ 回车未跳转，尝试点击提交按钮...")
                    try:
                        for btn in page.eles("tag:button"):
                            try:
                                if btn.is_displayed() and btn.is_enabled():
                                    btn.click()
                                    self._log("info", "✅ 已点击提交按钮（兜底）")
                                    time.sleep(1)
                                    break
                            except Exception:
                                continue
                    except Exception as e:
                        self._log("warning", f"⚠️ 按钮兜底失败: {e}")

                # 注册专用：等待45秒，失败则刷新再等15秒
                if not self._wait_for_cid(page, timeout=45):
                    self._log("warning", "⚠️ 用户名提交后未检测到 cid 参数，尝试刷新...")
                    page.refresh()
                    time.sleep(random.uniform(2, 4))
                    if not self._wait_for_cid(page, timeout=15):
                        self._log("error", "❌ 刷新后仍未检测到 cid 参数")
                        self._save_screenshot(page, "step7_after_verify")
                        return False
            else:
                # 登录刷新：原有30秒逻辑
                if not self._wait_for_cid(page, timeout=30):
                    self._log("warning", "⚠️ 用户名提交后未检测到 cid 参数")
                    return False

            return True
        except Exception as e:
            self._log("warning", f"⚠️ 用户名设置异常: {e}")
            return False

    def _extract_config(self, page, email: str) -> dict:
        """提取配置（轮询等待 cookie 到位）"""
        try:
            if "cid/" not in page.url:
                page.get("https://business.gemini.google/", timeout=self.timeout)
                time.sleep(random.uniform(2, 4))

            url = page.url
            if "cid/" not in url:
                return {"success": False, "error": "cid not found"}

            config_id = url.split("cid/")[1].split("?")[0].split("/")[0]
            csesidx = url.split("csesidx=")[1].split("&")[0] if "csesidx=" in url else ""

            # 轮询等待关键 cookie 到位（最多10秒）
            ses = None
            host = None
            ses_obj = None
            for _ in range(10):
                cookies = page.cookies()
                ses = next((c["value"] for c in cookies if c["name"] == "__Secure-C_SES"), None)
                host = next((c["value"] for c in cookies if c["name"] == "__Host-C_OSES"), None)
                ses_obj = next((c for c in cookies if c["name"] == "__Secure-C_SES"), None)
                if ses and host:
                    break
                time.sleep(1)

            if not ses or not host:
                self._log("warning", f"⚠️ Cookie 不完整 (ses={'有' if ses else '无'}, host={'有' if host else '无'})")

            # 使用北京时区，确保时间计算正确（Cookie expiry 是 UTC 时间戳）
            beijing_tz = timezone(timedelta(hours=8))
            if ses_obj and "expiry" in ses_obj:
                cookie_expire_beijing = datetime.fromtimestamp(ses_obj["expiry"], tz=beijing_tz)
                expires_at = (cookie_expire_beijing - timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")
            else:
                expires_at = (datetime.now(beijing_tz) + timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")

            config = {
                "id": email,
                "csesidx": csesidx,
                "config_id": config_id,
                "secure_c_ses": ses,
                "host_c_oses": host,
                "expires_at": expires_at,
            }

            # 提取试用期信息
            trial_end = self._extract_trial_end(page, csesidx, config_id)
            if trial_end:
                config["trial_end"] = trial_end

            return {"success": True, "config": config}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _extract_trial_end(self, page, csesidx: str, config_id: str) -> Optional[str]:
        """从页面中提取试用期到期日期，不跳转到可能 400 的深层路径"""
        # re 已在文件顶部导入
        try:
            self._log("info", "📅 获取试用期信息...")

            def _days_to_end_date(days: int) -> str:
                end_date = (datetime.now(timezone(timedelta(hours=8))) + timedelta(days=days)).strftime("%Y-%m-%d")
                self._log("info", f"📅 试用期剩余 {days} 天，到期日: {end_date}")
                return end_date

            def _search_page_source(source: str) -> Optional[str]:
                """在页面源码中搜索试用期信息"""
                # 格式1: "daysLeft":29 (JSON数据)
                m = re.search(r'"daysLeft"\s*:\s*(\d+)', source)
                if m:
                    return _days_to_end_date(int(m.group(1)))
                # 格式2: "trialDaysRemaining":29
                m = re.search(r'"trialDaysRemaining"\s*:\s*(\d+)', source)
                if m:
                    return _days_to_end_date(int(m.group(1)))
                # 格式3: 日期数组 "[2026,3,25]" 形式 (batchexecute格式)
                m = re.search(r'\[(\d{4}),(\d{1,2}),(\d{1,2})\].*?\[(\d{4}),(\d{1,2}),(\d{1,2})\]', source)
                if m:
                    # 取第二个日期（结束日期）
                    try:
                        end_date = f"{m.group(4):0>4}-{int(m.group(5)):02d}-{int(m.group(6)):02d}"
                        # 简单校验年份合理
                        if 2025 <= int(m.group(4)) <= 2030:
                            self._log("info", f"📅 试用期到期日: {end_date}")
                            return end_date
                    except Exception:
                        pass
                # 格式4: "29 days left" 或 "还剩29天"
                m = re.search(r'(\d+)\s*days?\s*left', source, re.IGNORECASE)
                if m:
                    return _days_to_end_date(int(m.group(1)))
                m = re.search(r'还剩\s*(\d+)\s*天', source)
                if m:
                    return _days_to_end_date(int(m.group(1)))
                return None

            # ——— 方式1: 当前页面（刚登录完，不需要跳转）———
            try:
                source = page.html
                result = _search_page_source(source or "")
                if result:
                    return result
            except Exception:
                pass

            # ——— 方式2: 跳转到 /settings（不带 billing/plans 后缀，SPA可以处理）———
            try:
                settings_url = f"https://business.gemini.google/cid/{config_id}/settings?csesidx={csesidx}"
                page.get(settings_url, timeout=self.timeout)
                time.sleep(random.uniform(1.5, 3))
                source = page.html
                result = _search_page_source(source or "")
                if result:
                    return result
            except Exception:
                pass

            # ——— 方式3: 跳转到主页（最保险）———
            try:
                main_url = f"https://business.gemini.google/cid/{config_id}?csesidx={csesidx}"
                page.get(main_url, timeout=self.timeout)
                time.sleep(random.uniform(1.5, 3))
                source = page.html
                result = _search_page_source(source or "")
                if result:
                    return result
            except Exception:
                pass

            self._log("warning", "⚠️ 未能获取试用期信息（页面中未找到相关数据）")
            return None
        except Exception as e:
            self._log("warning", f"⚠️ 获取试用期失败: {e}")
            return None

    def _save_screenshot(self, page, name: str) -> None:
        """保存截图"""
        try:
            from core.storage import _data_file_path
            screenshot_dir = _data_file_path("automation")
            os.makedirs(screenshot_dir, exist_ok=True)
            path = os.path.join(screenshot_dir, f"{name}_{int(time.time())}.png")
            page.get_screenshot(path=path)
        except Exception:
            pass

    def _log(self, level: str, message: str) -> None:
        """记录日志"""
        if self.log_callback:
            try:
                self.log_callback(level, message)
            except TaskCancelledError:
                raise
            except Exception:
                pass

    def _cleanup_user_data(self, user_data_dir: Optional[str]) -> None:
        """清理浏览器用户数据目录"""
        if not user_data_dir:
            return
        try:
            import shutil
            if os.path.exists(user_data_dir):
                shutil.rmtree(user_data_dir, ignore_errors=True)
        except Exception:
            pass

    @staticmethod
    def _get_ua() -> str:
        """返回空字符串，让浏览器使用原生 User-Agent（与参考项目一致）。
        伪造 UA 版本与实际浏览器不匹配会被 Google 检测到。"""
        return ""
