import random
import secrets
import string
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import requests

from core.mail_utils import extract_verification_code
from core.proxy_utils import request_with_proxy_fallback


class LaimailClient:
    """Laimail 临时邮箱客户端 (laimail.com)"""

    def __init__(
        self,
        base_url: str = "http://laimail.com/api",
        proxy: str = "",
        verify_ssl: bool = True,
        api_key: str = "",
        domain: str = "nao.laimail.com",
        log_callback=None,
    ) -> None:
        self.base_url = (base_url or "http://laimail.com/api").rstrip("/")
        self.verify_ssl = verify_ssl
        self.proxy_url = (proxy or "").strip()
        self.api_key = (api_key or "").strip()
        self.domain = (domain or "nao.laimail.com").strip()
        self.log_callback = log_callback

        self.email: Optional[str] = None
        self._password: str = "a12345"

    def set_credentials(self, email: str, password: Optional[str] = None) -> None:
        self.email = email
        if password:
            self._password = password

    def _log(self, level: str, message: str) -> None:
        if self.log_callback:
            try:
                self.log_callback(level, message)
            except Exception:
                pass

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        self._log("info", f"[Laimail] {method} {url}")
        proxies = {"http": self.proxy_url, "https": self.proxy_url} if self.proxy_url else None
        res = request_with_proxy_fallback(
            requests.request,
            method,
            url,
            proxies=proxies,
            verify=self.verify_ssl,
            timeout=kwargs.pop("timeout", 15),
            **kwargs,
        )
        self._log("info", f"[Laimail] HTTP {res.status_code}")
        return res

    def generate_email(self, domain: Optional[str] = None) -> Optional[str]:
        if not self.api_key:
            self._log("error", "[Laimail] api_key (LAIMAIL_KEY) is empty")
            return None

        effective_domain = domain or self.domain
        local = f"gk{secrets.token_hex(5)}"
        email = f"{local}@{effective_domain}"
        password = self._password

        try:
            res = self._request(
                "POST",
                f"{self.base_url}/addmail.php",
                data={"address": email, "password": password, "key": self.api_key},
            )
            if res.status_code == 200:
                self.email = email
                self._log("info", f"[Laimail] created: {email}")
                return email
            else:
                self._log("error", f"[Laimail] create failed: {res.status_code} {res.text[:200]}")
                return None
        except Exception as exc:
            self._log("error", f"[Laimail] create error: {exc}")
            return None

    def register_account(self, domain: Optional[str] = None) -> bool:
        return bool(self.generate_email(domain=domain))

    def fetch_verification_code(self, since_time: Optional[datetime] = None) -> Optional[str]:
        if not self.email:
            return None

        try:
            url = (
                f"{self.base_url}/mail_onek.php"
                f"?email={quote(self.email)}&pass={self._password}&json=1"
            )
            self._log("info", f"[Laimail] fetching mail for {self.email}")
            res = self._request("GET", url)
            if res.status_code != 200:
                self._log("info", "[Laimail] no mail yet")
                return None

            data = res.json()
            if not data.get("has_mail"):
                self._log("info", "[Laimail] mailbox empty")
                return None

            mail = data.get("mail", {})
            body_html = mail.get("body_html", "")
            subject = mail.get("subject", "")
            content = f"{subject}\n{body_html}"

            code = extract_verification_code(content)
            if code:
                self._log("info", f"[Laimail] found code: {code}")
                return code

            self._log("warning", "[Laimail] mail found but no verification code")
            return None
        except Exception as exc:
            self._log("error", f"[Laimail] fetch error: {exc}")
            return None

    def poll_for_code(
        self,
        timeout: int = 120,
        interval: int = 4,
        since_time: Optional[datetime] = None,
    ) -> Optional[str]:
        if not self.email:
            return None

        max_retries = max(1, timeout // interval)
        self._log("info", f"[Laimail] polling (timeout={timeout}s, interval={interval}s, max={max_retries})")

        for i in range(1, max_retries + 1):
            self._log("info", f"[Laimail] poll {i}/{max_retries}")
            code = self.fetch_verification_code(since_time=since_time)
            if code:
                self._log("info", f"[Laimail] got code: {code}")
                return code
            if i < max_retries:
                time.sleep(interval)

        self._log("error", "[Laimail] poll timeout")
        return None
