from __future__ import annotations

import time
from typing import Any, Callable

from PyQt5.QtCore import QThread, pyqtSignal


class TaskWorker(QThread):
    """
    通用背景任務執行緒，將耗時的 I/O、SSH、Subprocess、HTTP 操作移出 UI 主執行緒。
    傳入的 task_fn 可接收 keyword arguments:
      - log_cb(level: str, message: str)
      - progress_cb(current: int, total: int, status_text: str)
      - row_status_cb(row_idx: int, status_text: str, is_success: bool)
    """

    log_signal = pyqtSignal(str, str)
    progress_signal = pyqtSignal(int, int, str)
    row_status_signal = pyqtSignal(int, str, bool)
    finished_signal = pyqtSignal(bool, str, object)  # (ok, summary_msg, result)

    def __init__(
        self,
        task_name: str,
        task_fn: Callable[..., Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.task_name = task_name
        self.task_fn = task_fn

    def _emit_log(self, level: str, message: str) -> None:
        self.log_signal.emit(level, message)

    def _emit_progress(self, current: int, total: int, text: str) -> None:
        self.progress_signal.emit(current, total, text)

    def _emit_row_status(self, row_idx: int, text: str, is_success: bool) -> None:
        self.row_status_signal.emit(row_idx, text, is_success)

    def run(self) -> None:
        start_ts = time.perf_counter()
        try:
            result = self.task_fn(
                log_cb=self._emit_log,
                progress_cb=self._emit_progress,
                row_status_cb=self._emit_row_status,
            )
            elapsed = time.perf_counter() - start_ts
            self.finished_signal.emit(
                True,
                f"「{self.task_name}」執行完成（耗時 {elapsed:.2f} 秒）",
                result,
            )
        except Exception as exc:
            elapsed = time.perf_counter() - start_ts
            err_text = str(exc) or exc.__class__.__name__
            self.log_signal.emit("ERROR", f"「{self.task_name}」發生例外錯誤: {err_text}")
            self.finished_signal.emit(
                False,
                f"「{self.task_name}」失敗: {err_text}（耗時 {elapsed:.2f} 秒）",
                None,
            )
