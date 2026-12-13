from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import json5

LogCallback = Callable[[str, str], None]  # (level, message)


class ConfigService:
    """處理本地 JSON5 / JSON 設定檔之查詢與寫入（DB 連線、Redis、Server SSL）。"""

    @staticmethod
    def _load_json5(filepath: str) -> dict:
        path = Path(filepath.strip())
        if not path.is_file():
            raise FileNotFoundError(f"找不到設定檔: {filepath}")
        content = path.read_text(encoding="utf-8-sig")
        return json5.loads(content)

    @staticmethod
    def _save_json(filepath: str, data: dict) -> None:
        path = Path(filepath.strip())
        if not path.parent.exists():
            raise FileNotFoundError(f"目錄不存在: {path.parent}")
        path.write_text(json.dumps(data, indent=4, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def get_db_configs(
        cls,
        web_path: str,
        cs_path: str,
        radius_path: str,
        log_cb: LogCallback | None = None,
    ) -> Dict[str, Tuple[bool, str]]:
        """讀取三個服務設定檔中的 PIXIS 與 PIXIS_EventLog 連線字串。"""
        targets = [
            ("Web", web_path),
            ("CoreService", cs_path),
            ("Radius", radius_path),
        ]
        results: Dict[str, Tuple[bool, str]] = {}
        for label, path in targets:
            try:
                cfg = cls._load_json5(path)
                conn = cfg.get("ConnectionStrings", {})
                pixis = conn.get("PIXIS", "(未設定 PIXIS)")
                event_log = conn.get("PIXIS_EventLog", "(未設定 PIXIS_EventLog)")
                msg = f"[{label}] ({path})\n  PIXIS          : {pixis}\n  PIXIS_EventLog : {event_log}"
                results[label] = (True, msg)
                if log_cb:
                    log_cb("INFO", msg)
            except Exception as exc:
                err_msg = f"[{label}] 讀取失敗 ({path}): {exc}"
                results[label] = (False, err_msg)
                if log_cb:
                    log_cb("ERROR", err_msg)
        return results

    @classmethod
    def write_db_configs(
        cls,
        web_path: str,
        cs_path: str,
        radius_path: str,
        sql_ip: str,
        sql_account: str,
        sql_password: str,
        log_cb: LogCallback | None = None,
    ) -> Tuple[int, int]:
        """寫入 SQL 連線字串至三個設定檔，明確回報成功與失敗數（不再靜默吞掉例外）。"""
        sql_ip = sql_ip.strip()
        sql_account = sql_account.strip()
        if not sql_ip or not sql_account:
            raise ValueError("SQL IP 與 SQL Account 不可為空白。")

        pixis_str = (
            f"Data Source={sql_ip};Initial Catalog=PIXIS;"
            f"User ID={sql_account};Password={sql_password};MultipleActiveResultSets=True"
        )
        event_str = (
            f"Data Source={sql_ip};Initial Catalog=PixisEventLog;"
            f"User ID={sql_account};Password={sql_password};MultipleActiveResultSets=True"
        )

        targets = [
            ("Web", web_path),
            ("CoreService", cs_path),
            ("Radius", radius_path),
        ]
        ok_count = 0
        fail_count = 0
        for label, path in targets:
            try:
                cfg = cls._load_json5(path)
                if "ConnectionStrings" not in cfg or not isinstance(cfg["ConnectionStrings"], dict):
                    cfg["ConnectionStrings"] = {}
                cfg["ConnectionStrings"]["PIXIS"] = pixis_str
                cfg["ConnectionStrings"]["PIXIS_EventLog"] = event_str
                cls._save_json(path, cfg)
                ok_count += 1
                if log_cb:
                    log_cb("SUCCESS", f"[{label}] 已成功更新 SQL 連線設定 ({path})")
            except Exception as exc:
                fail_count += 1
                if log_cb:
                    log_cb("ERROR", f"[{label}] 寫入失敗 ({path}): {exc}")
        return ok_count, fail_count

    @classmethod
    def get_redis_config(cls, cs_path: str, log_cb: LogCallback | None = None) -> str:
        """從 CoreService 設定檔讀取 HAConfig.RedisServer。"""
        cfg = cls._load_json5(cs_path)
        redis_val = cfg.get("HAConfig", {}).get("RedisServer", "(未設定 RedisServer)")
        if log_cb:
            log_cb("INFO", f"[CoreService] RedisServer : {redis_val}")
        return str(redis_val)

    @classmethod
    def write_redis_config(
        cls, cs_path: str, redis_value: str, log_cb: LogCallback | None = None
    ) -> str:
        """寫入 HAConfig.RedisServer 至 CoreService 設定檔。"""
        redis_value = redis_value.strip()
        if not redis_value:
            raise ValueError("Redis 設定字串不可為空白。")
        cfg = cls._load_json5(cs_path)
        if "HAConfig" not in cfg or not isinstance(cfg["HAConfig"], dict):
            cfg["HAConfig"] = {}
        cfg["HAConfig"]["RedisServer"] = redis_value
        cls._save_json(cs_path, cfg)
        if log_cb:
            log_cb("SUCCESS", f"[CoreService] 已更新 RedisServer 為: {redis_value}")
        return redis_value

    @classmethod
    def get_server_ssl_configs(
        cls, web_path: str, cs_path: str, log_cb: LogCallback | None = None
    ) -> Dict[str, Tuple[bool, str]]:
        """查詢 Web 與 CoreService 的 SecuritySetting.EnableSSL。"""
        targets = [
            ("Web_SSL", web_path),
            ("CS_SSL", cs_path),
        ]
        results: Dict[str, Tuple[bool, str]] = {}
        for label, path in targets:
            try:
                cfg = cls._load_json5(path)
                val = cfg.get("SecuritySetting", {}).get("EnableSSL")
                msg = f"[{label}] ({path}) -> EnableSSL = {val}"
                results[label] = (True, msg)
                if log_cb:
                    log_cb("INFO", msg)
            except Exception as exc:
                err_msg = f"[{label}] 讀取失敗 ({path}): {exc}"
                results[label] = (False, err_msg)
                if log_cb:
                    log_cb("ERROR", err_msg)
        return results

    @classmethod
    def write_server_ssl_configs(
        cls,
        web_path: str,
        cs_path: str,
        enable_ssl: bool,
        log_cb: LogCallback | None = None,
    ) -> Tuple[int, int]:
        """更新 Web 與 CoreService 的 SecuritySetting.EnableSSL。"""
        targets: List[Tuple[str, str]] = [
            ("Web_SSL", web_path),
            ("CS_SSL", cs_path),
        ]
        ok_count = 0
        fail_count = 0
        for label, path in targets:
            try:
                cfg = cls._load_json5(path)
                if "SecuritySetting" not in cfg or not isinstance(cfg["SecuritySetting"], dict):
                    cfg["SecuritySetting"] = {}
                cfg["SecuritySetting"]["EnableSSL"] = bool(enable_ssl)
                cls._save_json(path, cfg)
                ok_count += 1
                if log_cb:
                    log_cb("SUCCESS", f"[{label}] 已更新 EnableSSL = {bool(enable_ssl)} ({path})")
            except Exception as exc:
                fail_count += 1
                if log_cb:
                    log_cb("ERROR", f"[{label}] 寫入失敗 ({path}): {exc}")
        return ok_count, fail_count
