from __future__ import annotations

import subprocess
import sys
from typing import Callable, Dict, Tuple

LogCallback = Callable[[str, str], None]
ProgressCallback = Callable[[int, int, str], None]

ATHENAC_SERVICES = ["PIXISWebUI", "PIXISCoreService", "PIXISRadiusService"]

SC_RETURN_MESSAGES = {
    0: "操作成功發送 (ReturnCode 0)",
    5: "存取被拒，請以系統管理員身分執行 (ReturnCode 5)",
    1056: "服務執行個體已在執行中 (ReturnCode 1056)",
    1060: "找不到指定的服務 (ReturnCode 1060)",
    1062: "服務尚未啟動 (ReturnCode 1062)",
}


class WinServiceManager:
    """封裝 Windows `sc` 服務查詢、啟動與停止邏輯，隱藏黑色 Console 閃爍。"""

    @staticmethod
    def _run_sc(args: list[str]) -> subprocess.CompletedProcess:
        creationflags = 0
        if sys.platform == "win32":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        return subprocess.run(
            ["sc", *args],
            capture_output=True,
            text=True,
            encoding="oem",
            errors="replace",
            creationflags=creationflags,
        )

    @classmethod
    def control_services(
        cls,
        action: str,
        log_cb: LogCallback | None = None,
        progress_cb: ProgressCallback | None = None,
    ) -> Dict[str, Tuple[int, str]]:
        """
        action: 'start' 或 'stop'
        回傳 {service_name: (returncode, description)}
        """
        if action not in ("start", "stop"):
            raise ValueError(f"不支援的服務操作: {action}")

        action_label = "啟動" if action == "start" else "停止"
        total = len(ATHENAC_SERVICES)
        results: Dict[str, Tuple[int, str]] = {}

        for idx, svc in enumerate(ATHENAC_SERVICES, start=1):
            if progress_cb:
                progress_cb(idx - 1, total, f"正在{action_label}服務 {svc} ({idx}/{total})...")

            query_proc = cls._run_sc(["query", svc])
            if query_proc.returncode == 1060:
                desc = "Service Not Found (系統未安裝此服務)"
                results[svc] = (1060, desc)
                if log_cb:
                    log_cb("WARN", f"[{svc}] {desc}")
                if progress_cb:
                    progress_cb(idx, total, f"已完成 {svc} ({idx}/{total})")
                continue

            proc = cls._run_sc([action, svc])
            rc = proc.returncode
            desc = SC_RETURN_MESSAGES.get(rc, f"ReturnCode {rc}")
            results[svc] = (rc, desc)

            if log_cb:
                if rc == 0:
                    log_cb("SUCCESS", f"[{svc}] {action_label}指令已送出 -> {desc}")
                elif rc in (1056, 1062):
                    log_cb("WARN", f"[{svc}] {desc}")
                else:
                    detail = (proc.stdout or proc.stderr or "").strip().splitlines()
                    extra = f" ({detail[0]})" if detail else ""
                    log_cb("ERROR", f"[{svc}] {action_label}失敗 -> {desc}{extra}")

            if progress_cb:
                progress_cb(idx, total, f"已完成 {svc} ({idx}/{total})")

        return results
