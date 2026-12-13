from __future__ import annotations

import json
import posixpath
import socket
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Tuple

import json5
import paramiko

from models.probe_store import ProbeItem

LogCallback = Callable[[str, str], None]
ProgressCallback = Callable[[int, int, str], None]
RowStatusCallback = Callable[[int, str, bool], None]  # (row_index, status_text, is_success)

DAEMON_CFG_PATH = "/PIXIS/Probe_Daemon/Config/ProbeDaemonSetting.cfg"
PORT_CFG_TEMPLATE = "/PIXIS/Probe_eth{port}/Config/PortWorkerSetting.cfg"


@dataclass
class ProbeTaskResult:
    row_index: int
    probe: ProbeItem
    success: bool
    summary: str
    detail: str


class ProbeSSHService:
    """支援單機與多執行緒平行處理 Probe SSH / SFTP 操作，全程於記憶體處理避免暫存檔衝突。"""

    DEFAULT_TIMEOUT = 8
    DEFAULT_MAX_WORKERS = 5

    @classmethod
    def _connect_ssh(cls, probe: ProbeItem, timeout: int = DEFAULT_TIMEOUT) -> paramiko.SSHClient:
        ip = probe.ip.strip()
        if not ip:
            raise ValueError("Probe IP 為空白")
        if not probe.ssh_account.strip():
            raise ValueError("SSH Account 為空白")

        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(
            hostname=ip,
            username=probe.ssh_account.strip(),
            password=probe.ssh_password,
            timeout=timeout,
            banner_timeout=timeout,
            auth_timeout=timeout,
        )
        return ssh

    @staticmethod
    def _read_remote_cfg(sftp: paramiko.SFTPClient, remote_path: str) -> dict:
        with sftp.open(remote_path, "rb") as remote_file:
            raw_bytes = remote_file.read()
        try:
            text = raw_bytes.decode("big5")
        except UnicodeDecodeError:
            text = raw_bytes.decode("utf-8-sig")
        return json5.loads(text)

    @staticmethod
    def _write_remote_cfg(sftp: paramiko.SFTPClient, remote_path: str, data: dict) -> None:
        encoded = json.dumps(data, indent=4, ensure_ascii=False).encode("big5", errors="replace")
        with sftp.open(remote_path, "wb") as remote_file:
            remote_file.write(encoded)

    @classmethod
    def query_single_probe(
        cls, row_index: int, probe: ProbeItem, timeout: int = DEFAULT_TIMEOUT
    ) -> ProbeTaskResult:
        ssh = None
        sftp = None
        try:
            ssh = cls._connect_ssh(probe, timeout=timeout)
            sftp = ssh.open_sftp()

            lines: List[str] = []
            daemon_cfg = cls._read_remote_cfg(sftp, DAEMON_CFG_PATH)
            d_ssl = daemon_cfg.get("SecuritySetting", {}).get("EnableSSL")
            d_days = daemon_cfg.get("Logging", {}).get("MaxArchiveDays")
            lines.append(f"  Daemon -> EnableSSL: {d_ssl}, LogExpireDay: {d_days}")

            ports = probe.normalized_ports()
            for port in ports:
                p_path = PORT_CFG_TEMPLATE.format(port=port)
                p_cfg = cls._read_remote_cfg(sftp, p_path)
                p_ssl = p_cfg.get("SecuritySetting", {}).get("EnableSSL")
                p_days = p_cfg.get("Logging", {}).get("MaxArchiveDays")
                lines.append(f"  Port {port} -> EnableSSL: {p_ssl}, LogExpireDay: {p_days}")

            summary = f"查詢成功 (SSL={d_ssl}, Days={d_days})"
            detail = f"[{probe.display_label()}] 查詢結果:\n" + "\n".join(lines)
            return ProbeTaskResult(row_index, probe, True, summary, detail)
        except Exception as exc:
            err = str(exc) or exc.__class__.__name__
            return ProbeTaskResult(
                row_index,
                probe,
                False,
                f"失敗: {err}",
                f"[{probe.display_label()}] 查詢失敗: {err}",
            )
        finally:
            if sftp:
                try:
                    sftp.close()
                except Exception:
                    pass
            if ssh:
                try:
                    ssh.close()
                except Exception:
                    pass

    @classmethod
    def change_single_probe(
        cls,
        row_index: int,
        probe: ProbeItem,
        enable_ssl: bool,
        expire_days: int,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> ProbeTaskResult:
        ssh = None
        sftp = None
        try:
            ssh = cls._connect_ssh(probe, timeout=timeout)
            sftp = ssh.open_sftp()

            def update_cfg(remote_path: str) -> None:
                data = cls._read_remote_cfg(sftp, remote_path)
                if "SecuritySetting" not in data or not isinstance(data["SecuritySetting"], dict):
                    data["SecuritySetting"] = {}
                if "Logging" not in data or not isinstance(data["Logging"], dict):
                    data["Logging"] = {}
                data["SecuritySetting"]["EnableSSL"] = bool(enable_ssl)
                data["Logging"]["MaxArchiveDays"] = int(expire_days)
                cls._write_remote_cfg(sftp, remote_path, data)

            updated_targets = ["Daemon"]
            update_cfg(DAEMON_CFG_PATH)
            for port in probe.normalized_ports():
                update_cfg(PORT_CFG_TEMPLATE.format(port=port))
                updated_targets.append(f"Port {port}")

            targets_str = ", ".join(updated_targets)
            summary = f"已更新 (SSL={enable_ssl}, Days={expire_days})"
            detail = (
                f"[{probe.display_label()}] 設定更新完成 "
                f"(EnableSSL={enable_ssl}, MaxArchiveDays={expire_days}) -> 套用項目: {targets_str}"
            )
            return ProbeTaskResult(row_index, probe, True, summary, detail)
        except Exception as exc:
            err = str(exc) or exc.__class__.__name__
            return ProbeTaskResult(
                row_index,
                probe,
                False,
                f"失敗: {err}",
                f"[{probe.display_label()}] 更新失敗: {err}",
            )
        finally:
            if sftp:
                try:
                    sftp.close()
                except Exception:
                    pass
            if ssh:
                try:
                    ssh.close()
                except Exception:
                    pass

    @staticmethod
    def _decode_output(raw: bytes) -> str:
        if not raw:
            return ""
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("big5", errors="replace")

    @staticmethod
    def normalize_remote_dir(remote_dir: str) -> str:
        """將輸入的遠端資料夾路徑統一轉為 POSIX 標準格式（例如 `/tmp/` -> `/tmp`）。"""
        cleaned = remote_dir.strip().replace("\\", "/")
        if not cleaned:
            raise ValueError("遠端目標資料夾不可為空白")
        if not cleaned.startswith("/"):
            cleaned = "/" + cleaned
        norm = posixpath.normpath(cleaned)
        return norm

    @classmethod
    def _ensure_remote_dir(cls, sftp: paramiko.SFTPClient, remote_dir: str) -> None:
        """若遠端目標資料夾不存在則自動遞迴建立（等同 mkdir -p）。"""
        norm_dir = cls.normalize_remote_dir(remote_dir)
        if norm_dir == "/":
            return
        parts = [p for p in norm_dir.split("/") if p]
        current = ""
        for part in parts:
            current = f"{current}/{part}"
            try:
                sftp.stat(current)
            except IOError:
                try:
                    sftp.mkdir(current)
                except IOError:
                    # 避免並行或符號連結造成誤判，再確認一次
                    sftp.stat(current)

    @classmethod
    def run_cmd_single_probe(
        cls,
        row_index: int,
        probe: ProbeItem,
        command: str,
        cmd_timeout: int = 30,
        conn_timeout: int = DEFAULT_TIMEOUT,
    ) -> ProbeTaskResult:
        ssh = None
        try:
            cmd_str = command.strip()
            if not cmd_str:
                raise ValueError("CMD 指令不可為空白")

            ssh = cls._connect_ssh(probe, timeout=conn_timeout)
            _stdin, stdout, stderr = ssh.exec_command(cmd_str, timeout=cmd_timeout)
            channel = stdout.channel
            channel.settimeout(float(cmd_timeout))

            out_chunks: List[bytes] = []
            err_chunks: List[bytes] = []
            deadline = time.monotonic() + float(cmd_timeout)

            while True:
                while channel.recv_ready():
                    out_chunks.append(channel.recv(32768))
                while channel.recv_stderr_ready():
                    err_chunks.append(channel.recv_stderr(32768))

                if channel.exit_status_ready():
                    while channel.recv_ready():
                        out_chunks.append(channel.recv(32768))
                    while channel.recv_stderr_ready():
                        err_chunks.append(channel.recv_stderr(32768))
                    break

                if time.monotonic() >= deadline:
                    channel.close()
                    raise TimeoutError(f"指令執行逾時 (> {cmd_timeout}s)")

                time.sleep(0.05)

            exit_code = channel.recv_exit_status()
            out_text = cls._decode_output(b"".join(out_chunks)).strip()
            err_text = cls._decode_output(b"".join(err_chunks)).strip()

            log_parts = [f"[{probe.display_label()}] CMD: {cmd_str} (ExitCode={exit_code})"]
            if out_text:
                log_parts.append(f"  [STDOUT]\n{out_text}")
            if err_text:
                log_parts.append(f"  [STDERR]\n{err_text}")
            if not out_text and not err_text:
                log_parts.append("  (無標準輸出)")
            detail = "\n".join(log_parts)

            is_ok = exit_code == 0
            if is_ok:
                first_line = out_text.splitlines()[0].strip() if out_text else "無輸出"
                if len(first_line) > 36:
                    first_line = first_line[:33] + "..."
                summary = f"成功 (Exit=0): {first_line}"
            else:
                err_hint = (err_text or out_text).splitlines()[0].strip() if (err_text or out_text) else "指令返回非 0"
                if len(err_hint) > 36:
                    err_hint = err_hint[:33] + "..."
                summary = f"失敗 (Exit={exit_code}): {err_hint}"

            return ProbeTaskResult(row_index, probe, is_ok, summary, detail)
        except socket.timeout:
            msg = f"連線或指令執行逾時 (> {cmd_timeout}s)"
            return ProbeTaskResult(
                row_index,
                probe,
                False,
                f"失敗: {msg}",
                f"[{probe.display_label()}] CMD 執行失敗: {msg}",
            )
        except Exception as exc:
            err = str(exc) or exc.__class__.__name__
            return ProbeTaskResult(
                row_index,
                probe,
                False,
                f"失敗: {err}",
                f"[{probe.display_label()}] CMD 執行失敗: {err}",
            )
        finally:
            if ssh:
                try:
                    ssh.close()
                except Exception:
                    pass

    @classmethod
    def upload_file_single_probe(
        cls,
        row_index: int,
        probe: ProbeItem,
        local_file: str,
        remote_dir: str,
        make_executable: bool = False,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> ProbeTaskResult:
        ssh = None
        sftp = None
        try:
            src_path = Path(local_file)
            if not src_path.is_file():
                raise FileNotFoundError(f"找不到本地檔案: {local_file}")

            norm_dir = cls.normalize_remote_dir(remote_dir)
            remote_full_path = posixpath.join(norm_dir, src_path.name)
            file_size = src_path.stat().st_size

            ssh = cls._connect_ssh(probe, timeout=timeout)
            sftp = ssh.open_sftp()

            cls._ensure_remote_dir(sftp, norm_dir)
            # SFTP put 預設遇到同名檔案會直接覆蓋寫入
            sftp.put(str(src_path), remote_full_path, confirm=True)

            chmod_note = ""
            if make_executable:
                sftp.chmod(remote_full_path, 0o755)
                chmod_note = ", chmod 755"

            summary = f"已上傳 -> {remote_full_path}"
            detail = (
                f"[{probe.display_label()}] 檔案上傳完成 (同名覆蓋): "
                f"{src_path.name} ({file_size:,} bytes) -> {remote_full_path}{chmod_note}"
            )
            return ProbeTaskResult(row_index, probe, True, summary, detail)
        except Exception as exc:
            err = str(exc) or exc.__class__.__name__
            return ProbeTaskResult(
                row_index,
                probe,
                False,
                f"失敗: {err}",
                f"[{probe.display_label()}] 檔案上傳失敗: {err}",
            )
        finally:
            if sftp:
                try:
                    sftp.close()
                except Exception:
                    pass
            if ssh:
                try:
                    ssh.close()
                except Exception:
                    pass

    @classmethod
    def reboot_single_probe(
        cls, row_index: int, probe: ProbeItem, timeout: int = DEFAULT_TIMEOUT
    ) -> ProbeTaskResult:
        ssh = None
        try:
            ssh = cls._connect_ssh(probe, timeout=timeout)
            ssh.exec_command("reboot", timeout=timeout)
            summary = "已送出 Reboot 指令"
            detail = f"[{probe.display_label()}] 已成功送出 reboot 重啟指令"
            return ProbeTaskResult(row_index, probe, True, summary, detail)
        except Exception as exc:
            err = str(exc) or exc.__class__.__name__
            return ProbeTaskResult(
                row_index,
                probe,
                False,
                f"失敗: {err}",
                f"[{probe.display_label()}] 重啟失敗: {err}",
            )
        finally:
            if ssh:
                try:
                    ssh.close()
                except Exception:
                    pass

    @classmethod
    def execute_batch(
        cls,
        tasks: List[Tuple[int, ProbeItem]],
        action: str,
        enable_ssl: bool = False,
        expire_days: int = 14,
        command: str = "",
        cmd_timeout: int = 30,
        local_file: str = "",
        remote_dir: str = "/tmp",
        make_executable: bool = False,
        max_workers: int = DEFAULT_MAX_WORKERS,
        timeout: int = DEFAULT_TIMEOUT,
        log_cb: LogCallback | None = None,
        progress_cb: ProgressCallback | None = None,
        row_status_cb: RowStatusCallback | None = None,
    ) -> Tuple[int, int]:
        """
        平行執行多台 Probe 任務。
        tasks: [(table_row_index, ProbeItem), ...]
        action: 'query' | 'change' | 'reboot' | 'cmd' | 'upload'
        回傳 (ok_count, fail_count)
        """
        total = len(tasks)
        if total == 0:
            return 0, 0

        action_names = {
            "query": "查詢設定",
            "change": "變更設定",
            "reboot": "重新啟動",
            "cmd": "執行 CMD",
            "upload": "上傳檔案",
        }
        action_title = action_names.get(action, action)
        effective_timeout = cmd_timeout if action == "cmd" else timeout

        if log_cb:
            log_cb(
                "INFO",
                f"開始批次執行 Probe [{action_title}]，共 {total} 台"
                f"（最多同時 {min(max_workers, total)} 台平行連線，Timeout {effective_timeout}s）...",
            )

        for row_idx, _ in tasks:
            if row_status_cb:
                row_status_cb(row_idx, "連線執行中...", True)

        if progress_cb:
            progress_cb(0, total, f"正在批次{action_title} Probe (0/{total})...")

        def run_one(row_idx: int, item: ProbeItem) -> ProbeTaskResult:
            if action == "query":
                return cls.query_single_probe(row_idx, item, timeout=timeout)
            if action == "change":
                return cls.change_single_probe(row_idx, item, enable_ssl, expire_days, timeout=timeout)
            if action == "reboot":
                return cls.reboot_single_probe(row_idx, item, timeout=timeout)
            if action == "cmd":
                return cls.run_cmd_single_probe(
                    row_idx, item, command=command, cmd_timeout=cmd_timeout, conn_timeout=timeout
                )
            if action == "upload":
                return cls.upload_file_single_probe(
                    row_idx,
                    item,
                    local_file=local_file,
                    remote_dir=remote_dir,
                    make_executable=make_executable,
                    timeout=timeout,
                )
            raise ValueError(f"未知的 Probe 動作: {action}")

        ok_count = 0
        fail_count = 0
        completed = 0

        workers = max(1, min(max_workers, total))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_map = {
                executor.submit(run_one, row_idx, item): (row_idx, item)
                for row_idx, item in tasks
            }
            for future in as_completed(future_map):
                res = future.result()
                completed += 1
                if res.success:
                    ok_count += 1
                    if log_cb:
                        log_cb("SUCCESS", res.detail)
                else:
                    fail_count += 1
                    if log_cb:
                        log_cb("ERROR", res.detail)

                if row_status_cb:
                    row_status_cb(res.row_index, res.summary, res.success)
                if progress_cb:
                    progress_cb(completed, total, f"Probe {action_title}進度 ({completed}/{total})")

        if log_cb:
            level = "SUCCESS" if fail_count == 0 else ("WARN" if ok_count > 0 else "ERROR")
            log_cb(level, f"批次 [{action_title}] 完成：成功 {ok_count} 台 / 失敗 {fail_count} 台。")

        return ok_count, fail_count
