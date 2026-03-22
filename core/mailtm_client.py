import random
import string
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from core.mail_utils import extract_verification_code
from core.proxy_utils import request_with_proxy_fallback


class MailtmClient:
    """Mail.tm 临时邮箱客户端 (api.mail.tm)"""

    def __init__(
        self,
        base_url: str = "https://api.mail.tm",
        proxy: str = "",
        verify_ssl: bool = True,
        api_key: str = "",
        domain: str = "",
        log_callback=None,
    ) -> None:
        self.base_url = (base_url or "https://api.mail.tm").rstrip("/")
        self.verify_ssl = verify_ssl
        self.proxy_url = (proxy or "").strip()
        self.domain = (domain or "").strip()
        self.log_callback = log_callback

        self.email: Optional[str] = None
        self._password: str = ""
        self._token: Optional[str] = None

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
        headers = kwargs.pop("headers", None) or {}
        if self._token and "Authorization" not in headers:
            headers["Authorization"] = f"Bearer {self._token}"
        if "Content-Type" not in headers and method.upper() in ("POST", "PUT", "PATCH"):
            headers["Content-Type"] = "application/json"
        kwargs["headers"] = headers

        self._log("info", f"[Mail.tm] {method} {url}")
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
        self._log("info", f"[Mail.tm] HTTP {res.status_code}")
        return res

    def _get_domains(self) -> List[str]:
        try:
            res = self._request("GET", f"{self.base_url}/domains")
            if res.status_code != 200:
                self._log("error", f"[Mail.tm] get domains failed: {res.status_code}")
                return []
            data = res.json()
            domains = []
            items = data if isinstance(data, list) else data.get("hydra:member", [])
            for item in items:
                d = item.get("domain", "")
                if d and item.get("isActive", True):
                    domains.append(d)
            self._log("info", f"[Mail.tm] available domains: {domains}")
            return domains
        except Exception as exc:
            self._log("error", f"[Mail.tm] get domains error: {exc}")
            return []

    def _get_token(self, email: str, password: str) -> Optional[str]:
        try:
            res = self._request(
                "POST",
                f"{self.base_url}/token",
                json={"address": email, "password": password},
            )
            if res.status_code == 200:
                token = res.json().get("token")
                self._log("info", "[Mail.tm] token acquired")
                return token
            else:
                self._log("error", f"[Mail.tm] token failed: {res.status_code} {res.text[:200]}")
                return None
        except Exception as exc:
            self._log("error", f"[Mail.tm] token error: {exc}")
            return None

    def generate_email(self, domain: Optional[str] = None) -> Optional[str]:
        effective_domain = domain or self.domain
        if not effective_domain:
            domains = self._get_domains()
            if not domains:
                self._log("error", "[Mail.tm] no domains available")
                return None
            effective_domain = random.choice(domains)

        local = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        email = f"{local}@{effective_domain}"
        password = "".join(random.choices(string.ascii_letters + string.digits, k=16))

        try:
            res = self._request(
                "POST",
                f"{self.base_url}/accounts",
                json={"address": email, "password": password},
            )
            if res.status_code in (200, 201):
                self.email = email
                self._password = password
                token = self._get_token(email, password)
                if token:
                    self._token = token
                self._log("info", f"[Mail.tm] created: {email}")
                return email
            else:
                self._log("error", f"[Mail.tm] create failed: {res.status_code} {res.text[:300]}")
                return None
        except Exception as exc:
            self._log("error", f"[Mail.tm] create error: {exc}")
            return None

    def register_account(self, domain: Optional[str] = None) -> bool:
        return bool(self.generate_email(domain=domain))

    def fetch_verification_code(self, since_time: Optional[datetime] = None) -> Optional[str]:
        if not self.email or not self._token:
            return None

        try:
            self._log("info", f"[Mail.tm] fetching messages for {self.email}")
            res = self._request("GET", f"{self.base_url}/messages")
            if res.status_code != 200:
                self._log("info", "[Mail.tm] no messages")
                return None

            data = res.json()
            messages = data if isinstance(data, list) else data.get("hydra:member", [])
            if not messages:
                self._log("info", "[Mail.tm] mailbox empty")
                return None

            for msg in messages:
                msg_id = msg.get("id", "")
                if not msg_id:
                    continue

                created_at = msg.get("createdAt", "")
                if since_time and created_at:
                    try:
                        msg_time = datetime.fromisoformat(created_at.replace("Z", "+00:00")).replace(tzinfo=None)
                        if msg_time < since_time:
                            continue
                    except Exception:
                        pass

                preview = (msg.get("subject", "") + " " + msg.get("intro", ""))
                code = extract_verification_code(preview)
                if code:
                    self._log("info", f"[Mail.tm] found code in preview: {code}")
                    return code

                detail_res = self._request("GET", f"{self.base_url}/messages/{msg_id}")
                if detail_res.status_code != 200:
                    continue

                detail = detail_res.json()
                content = (
                    (detail.get("text", "") or "")
                    + " "
                    + (detail.get("html", "") or "")
                )
                if isinstance(detail.get("html"), list):
                    content += " ".join(detail["html"])
                code = extract_verification_code(content)
                if code:
                    self._log("info", f"[Mail.tm] found code: {code}")
                    return code

            self._log("warning", "[Mail.tm] no verification code found")
            return None
        except Exception as exc:
            self._log("error", f"[Mail.tm] fetch error: {exc}")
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
        self._log("info", f"[Mail.tm] polling (timeout={timeout}s, interval={interval}s, max={max_retries})")

        for i in range(1, max_retries + 1):
            self._log("info", f"[Mail.tm] poll {i}/{max_retries}")
            code = self.fetch_verification_code(since_time=since_time)
            if code:
                self._log("info", f"[Mail.tm] got code: {code}")
                return code
            if i < max_retries:
                time.sleep(interval)

        self._log("error", "[Mail.tm] poll timeout")
        return None
