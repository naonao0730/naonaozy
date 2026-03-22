#!/usr/bin/env python3
"""
Gemini Business2API 自动维护脚本
- 有效账号 < MIN_VALID 时自动注册
- 自动删除过期/无效账号
- 每 CHECK_INTERVAL 秒检查一次
"""

import requests
import time
import logging
import json
from datetime import datetime

# ====== 配置 ======
BASE_URL = "http://localhost:7860"
ADMIN_KEY = "naonao"
MIN_VALID = 100           # 有效账号最低阈值
REGISTER_COUNT = 50       # 每次注册数量
CHECK_INTERVAL = 300      # 检查间隔（秒），5分钟
MAIL_PROVIDER = "laimail" # 邮箱提供商

INVALID_STATUSES = {"已过期", "过期", "expired", "已禁用", "disabled", "error", "invalid"}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger("auto-maintain")


class GeminiMaintainer:
    def __init__(self):
        self.session = requests.Session()
        self._login()

    def _login(self):
        r = self.session.post(f"{BASE_URL}/login", data={"admin_key": ADMIN_KEY})
        r.raise_for_status()
        data = r.json()
        if not data.get("success"):
            raise RuntimeError(f"Login failed: {data}")
        log.info("Admin login success")

    def _ensure_login(self):
        try:
            r = self.session.get(f"{BASE_URL}/admin/accounts", timeout=10)
            if r.status_code == 401:
                self._login()
        except Exception:
            self._login()

    def get_accounts(self):
        self._ensure_login()
        r = self.session.get(f"{BASE_URL}/admin/accounts", timeout=30)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, dict):
            return data.get("accounts", [])
        return data

    def get_valid_count(self, accounts):
        return sum(1 for a in accounts if a.get("is_available", False))

    def get_expired_ids(self, accounts):
        ids = []
        for a in accounts:
            status = (a.get("status") or "").strip().lower()
            normalized = status.replace(" ", "")
            if any(inv in normalized for inv in INVALID_STATUSES) or a.get("is_available") is False:
                if a.get("disabled"):
                    continue
                ids.append(a["id"])
        return ids

    def delete_accounts(self, account_ids):
        if not account_ids:
            return 0
        total_deleted = 0
        for i in range(0, len(account_ids), 50):
            batch = account_ids[i:i+50]
            try:
                r = self.session.put(
                    f"{BASE_URL}/admin/accounts/bulk-delete",
                    json=batch,
                    timeout=30
                )
                r.raise_for_status()
                result = r.json()
                deleted = result.get("success_count", len(batch))
                total_deleted += deleted
                log.info(f"Deleted batch {i//50+1}: {deleted} accounts")
            except Exception as e:
                log.error(f"Delete batch failed: {e}")
        return total_deleted

    def get_current_task(self):
        try:
            r = self.session.get(f"{BASE_URL}/admin/register/current", timeout=10)
            if r.status_code == 200:
                data = r.json()
                if data and data.get("status") in ("running", "pending"):
                    return data
        except Exception:
            pass
        return None

    def start_register(self, count=None):
        count = count or REGISTER_COUNT
        self._ensure_login()
        try:
            r = self.session.post(
                f"{BASE_URL}/admin/register/start",
                json={"count": count, "mail_provider": MAIL_PROVIDER},
                timeout=30
            )
            r.raise_for_status()
            data = r.json()
            task_id = data.get("id", "unknown")
            log.info(f"Registration task started: {task_id} (count={count})")
            return data
        except Exception as e:
            log.error(f"Start register failed: {e}")
            return None

    def run_once(self):
        try:
            accounts = self.get_accounts()
            total = len(accounts)
            valid = self.get_valid_count(accounts)
            expired_ids = self.get_expired_ids(accounts)

            log.info(f"Accounts: total={total}, valid={valid}, expired/invalid={len(expired_ids)}")

            if expired_ids:
                log.info(f"Deleting {len(expired_ids)} expired/invalid accounts...")
                deleted = self.delete_accounts(expired_ids)
                log.info(f"Deleted {deleted} accounts")
                accounts = self.get_accounts()
                valid = self.get_valid_count(accounts)
                log.info(f"After cleanup: valid={valid}")

            if valid < MIN_VALID:
                current_task = self.get_current_task()
                if current_task:
                    log.info(f"Registration task already running: {current_task.get('id', '?')}, "
                             f"progress={current_task.get('progress', 0)}, "
                             f"success={current_task.get('success_count', 0)}")
                else:
                    need = MIN_VALID - valid
                    register_count = max(need, REGISTER_COUNT)
                    log.info(f"Valid accounts ({valid}) < {MIN_VALID}, starting registration for {register_count}...")
                    self.start_register(register_count)
            else:
                log.info(f"Valid accounts ({valid}) >= {MIN_VALID}, no registration needed")

        except Exception as e:
            log.error(f"Maintenance cycle error: {e}", exc_info=True)

    def run_loop(self):
        log.info(f"Auto-maintain started (min_valid={MIN_VALID}, interval={CHECK_INTERVAL}s)")
        while True:
            self.run_once()
            log.info(f"Next check in {CHECK_INTERVAL}s...")
            time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    maintainer = GeminiMaintainer()
    maintainer.run_loop()
