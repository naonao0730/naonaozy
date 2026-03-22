#!/usr/bin/env python3
"""
Gemini Business2API 自动维护脚本
- 有效账号 < MIN_VALID 时自动注册
- 支持并发注册（同时运行多个注册任务）
- 自动删除过期/无效账号
- 可通过环境变量配置所有参数
"""

import os
import requests
import time
import logging
import json
import threading
from datetime import datetime

# ====== 配置（支持环境变量覆盖）======
BASE_URL = os.getenv("MAINTAIN_BASE_URL", "http://localhost:7860")
ADMIN_KEY = os.getenv("MAINTAIN_ADMIN_KEY", os.getenv("ADMIN_KEY", "naonao"))
MIN_VALID = int(os.getenv("MAINTAIN_MIN_VALID", "2000"))
REGISTER_COUNT = int(os.getenv("MAINTAIN_REGISTER_COUNT", "50"))
REGISTER_CONCURRENCY = int(os.getenv("MAINTAIN_CONCURRENCY", "1"))
CHECK_INTERVAL = int(os.getenv("MAINTAIN_CHECK_INTERVAL", "300"))
MAIL_PROVIDER = os.getenv("MAINTAIN_MAIL_PROVIDER", "laimail")
STARTUP_DELAY = int(os.getenv("MAINTAIN_STARTUP_DELAY", "30"))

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

    def wait_for_task(self, timeout=3600):
        """Wait for the current registration task to complete."""
        start = time.time()
        while time.time() - start < timeout:
            task = self.get_current_task()
            if not task:
                return True
            progress = task.get("progress", 0)
            total = task.get("count", task.get("total", "?"))
            success = task.get("success_count", 0)
            log.info(f"Task running: progress={progress}/{total}, success={success}")
            time.sleep(30)
        log.warning("Task wait timeout")
        return False

    def start_concurrent_register(self, total_count, concurrency):
        """Start registration with concurrency by splitting into batches.

        The API server processes one register task at a time, so we split
        the total into sequential batches. Each batch registers
        ``REGISTER_COUNT`` accounts. Between batches we wait for the
        current task to finish before starting the next.
        """
        remaining = total_count
        batch_num = 0

        while remaining > 0:
            batch_size = min(remaining, REGISTER_COUNT)
            batch_num += 1
            log.info(f"=== Batch {batch_num}: registering {batch_size} accounts (remaining: {remaining}) ===")

            task = self.start_register(batch_size)
            if not task:
                log.error("Failed to start registration batch, retrying in 60s...")
                time.sleep(60)
                continue

            self.wait_for_task()
            remaining -= batch_size

            if remaining > 0:
                log.info(f"Batch {batch_num} complete, next batch in 5s...")
                time.sleep(5)

        log.info(f"All {total_count} registrations dispatched across {batch_num} batches")

    def run_once(self):
        try:
            accounts = self.get_accounts()
            total = len(accounts)
            valid = self.get_valid_count(accounts)
            expired_ids = self.get_expired_ids(accounts)

            log.info(f"Accounts: total={total}, valid={valid}, expired/invalid={len(expired_ids)}")

            # Step 1: Delete expired/invalid accounts
            if expired_ids:
                log.info(f"Deleting {len(expired_ids)} expired/invalid accounts...")
                deleted = self.delete_accounts(expired_ids)
                log.info(f"Deleted {deleted} accounts")
                accounts = self.get_accounts()
                valid = self.get_valid_count(accounts)
                log.info(f"After cleanup: valid={valid}")

            # Step 2: Register new accounts if below threshold
            if valid < MIN_VALID:
                current_task = self.get_current_task()
                if current_task:
                    log.info(f"Registration task already running: {current_task.get('id', '?')}, "
                             f"progress={current_task.get('progress', 0)}, "
                             f"success={current_task.get('success_count', 0)}")
                else:
                    need = MIN_VALID - valid
                    register_count = max(need, REGISTER_COUNT)
                    log.info(f"Valid accounts ({valid}) < {MIN_VALID}, need to register {register_count}...")

                    if REGISTER_CONCURRENCY > 1:
                        self.start_concurrent_register(register_count, REGISTER_CONCURRENCY)
                    else:
                        self.start_register(register_count)
            else:
                log.info(f"Valid accounts ({valid}) >= {MIN_VALID}, no registration needed")

        except Exception as e:
            log.error(f"Maintenance cycle error: {e}", exc_info=True)

    def run_loop(self):
        log.info("=" * 50)
        log.info(f"Auto-maintain started")
        log.info(f"  MIN_VALID       = {MIN_VALID}")
        log.info(f"  REGISTER_COUNT  = {REGISTER_COUNT}")
        log.info(f"  CONCURRENCY     = {REGISTER_CONCURRENCY}")
        log.info(f"  CHECK_INTERVAL  = {CHECK_INTERVAL}s")
        log.info(f"  MAIL_PROVIDER   = {MAIL_PROVIDER}")
        log.info("=" * 50)

        while True:
            self.run_once()
            log.info(f"Next check in {CHECK_INTERVAL}s...")
            time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    if STARTUP_DELAY > 0:
        log.info(f"Waiting {STARTUP_DELAY}s for main service to start...")
        time.sleep(STARTUP_DELAY)

    maintainer = GeminiMaintainer()
    maintainer.run_loop()
