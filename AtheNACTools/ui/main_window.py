from __future__ import annotations

from typing import Any, Callable

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ui.tabs import DBConfigTab, ImportIPTab, ProbeSSLTab, ServerSSLTab
from ui.widgets.log_panel import LogPanel
from workers.task_worker import TaskWorker


class MainWindow(QMainWindow):
    """AtheNAC Tools 主視窗：上下彈性 QSplitter + 緊湊分頁 + 即時串流日誌 + 背景進度列。"""

    def __init__(self) -> None:
        super().__init__()
        self._active_worker: TaskWorker | None = None
        self._build_ui()
        self.log_panel.append_log("INFO", "AtheNAC Tools 已就緒。")

    def _build_ui(self) -> None:
        self.setWindowTitle("AtheNAC Tools")
        self.resize(980, 680)
        self.setMinimumSize(760, 480)

        central = QWidget(self)
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 8, 10, 6)
        main_layout.setSpacing(6)

        self.splitter = QSplitter(Qt.Vertical, central)
        self.splitter.setChildrenCollapsible(False)

        # 上方緊湊 TabWidget
        self.tab_widget = QTabWidget(self.splitter)
        self.tab_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.log_panel = LogPanel(self.splitter)

        self.tab_db = DBConfigTab(run_task_cb=self.start_background_task, parent=self.tab_widget)
        self.tab_server_ssl = ServerSSLTab(run_task_cb=self.start_background_task, parent=self.tab_widget)
        self.tab_probe_ssl = ProbeSSLTab(
            run_task_cb=self.start_background_task,
            log_cb=self.log_panel.append_log,
            parent=self.tab_widget,
        )
        self.tab_import_ip = ImportIPTab(run_task_cb=self.start_background_task, parent=self.tab_widget)

        self.tab_widget.addTab(self.tab_db, "DBConfig")
        self.tab_widget.addTab(self.tab_server_ssl, "En/Disable Server SSL")
        self.tab_widget.addTab(self.tab_probe_ssl, "Probe Batch Tools")
        self.tab_widget.addTab(self.tab_import_ip, "ImportIPRange")

        self.splitter.addWidget(self.tab_widget)
        self.splitter.addWidget(self.log_panel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([270, 360])

        main_layout.addWidget(self.splitter, 1)

        # 底部狀態列與進度條
        self.status_bar = QStatusBar(self)
        self.setStatusBar(self.status_bar)

        self.lbl_status = QLabel("就緒", self)
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setFixedWidth(220)
        self.progress_bar.setFixedHeight(16)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)

        self.status_bar.addWidget(self.lbl_status, 1)
        self.status_bar.addPermanentWidget(self.progress_bar)

    def _set_all_tabs_busy(self, busy: bool) -> None:
        self.tab_db.set_busy(busy)
        self.tab_server_ssl.set_busy(busy)
        self.tab_probe_ssl.set_busy(busy)
        self.tab_import_ip.set_busy(busy)

    def start_background_task(
        self,
        task_name: str,
        task_fn: Callable[..., Any],
        row_status_handler: Callable[[int, str, bool], None] | None = None,
    ) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            QMessageBox.information(self, "任務執行中", "目前已有任務正在背景執行，請稍候完成。")
            return

        self._set_all_tabs_busy(True)
        self.lbl_status.setText(f"執行中：{task_name} ...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # 預設忙碌動畫，直到收到明確進度
        self.log_panel.append_log("INFO", f"▶ 開始執行：{task_name}")

        worker = TaskWorker(task_name=task_name, task_fn=task_fn, parent=self)
        worker.log_signal.connect(self.log_panel.append_log)
        worker.progress_signal.connect(self._on_worker_progress)
        if row_status_handler is not None:
            worker.row_status_signal.connect(row_status_handler)
        worker.finished_signal.connect(self._on_worker_finished)

        self._active_worker = worker
        worker.start()

    def _on_worker_progress(self, current: int, total: int, text: str) -> None:
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(current)
        else:
            self.progress_bar.setRange(0, 0)
        if text:
            self.lbl_status.setText(text)

    def _on_worker_finished(self, ok: bool, summary: str, _result: object) -> None:
        self._set_all_tabs_busy(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100 if ok else 0)
        self.progress_bar.setVisible(False)
        self.lbl_status.setText(summary)
        self.log_panel.append_log("INFO" if ok else "WARN", f"■ {summary}")
        if self._active_worker is not None:
            self._active_worker.deleteLater()
            self._active_worker = None

    def closeEvent(self, event) -> None:
        if self._active_worker is not None and self._active_worker.isRunning():
            reply = QMessageBox.question(
                self,
                "任務仍在執行中",
                "目前仍有背景任務正在執行中，確定要強制關閉視窗嗎？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return
        super().closeEvent(event)
