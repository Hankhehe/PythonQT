from __future__ import annotations

from typing import Callable

from PyQt5.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.config_service import ConfigService
from services.win_service import ATHENAC_SERVICES, WinServiceManager
from ui.widgets.form_helpers import FilePathSelector


class ServerSSLTab(QWidget):
    """Tab 2: En/Disable Server SSL 設定與服務啟停。"""

    def __init__(self, run_task_cb: Callable, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.run_task_cb = run_task_cb
        self._build_ui()

    def _build_ui(self) -> None:
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(12)

        grp_paths = QGroupBox("設定檔路徑 (ConfigPath)", self)
        form_paths = QFormLayout(grp_paths)
        form_paths.setContentsMargins(10, 10, 10, 10)
        form_paths.setSpacing(8)

        cfg_filter = "Config Files (*.cfg *.json);;All Files (*.*)"
        self.path_web = FilePathSelector(
            "C:/PIXIS/Web/Config/PixisWebSetting.cfg", cfg_filter, "選擇 Web 設定檔", parent=self
        )
        self.path_cs = FilePathSelector(
            "C:/PIXIS/CoreService/Config/CoreServiceSetting.cfg",
            cfg_filter,
            "選擇 CoreService 設定檔",
            parent=self,
        )
        form_paths.addRow("Web:", self.path_web)
        form_paths.addRow("CoreService:", self.path_cs)

        grp_ops = QGroupBox("Server SSL 設定與服務控制 (Operator)", self)
        ops_layout = QVBoxLayout(grp_ops)
        ops_layout.setContentsMargins(12, 10, 12, 10)
        ops_layout.setSpacing(12)

        self.chk_enable_ssl = QCheckBox("Enable Server SSL (啟用 HTTPS / SSL 加密連線)", self)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_query = QPushButton("Query Value", self)
        self.btn_change = QPushButton("Change", self)
        self.btn_start_svc = QPushButton("Start Service", self)
        self.btn_stop_svc = QPushButton("Stop Service", self)

        btn_row.addWidget(self.btn_query)
        btn_row.addWidget(self.btn_change)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_start_svc)
        btn_row.addWidget(self.btn_stop_svc)

        ops_layout.addWidget(self.chk_enable_ssl)
        ops_layout.addLayout(btn_row)
        ops_layout.addStretch(1)

        root_layout.addWidget(grp_paths, 5)
        root_layout.addWidget(grp_ops, 5)

        self.btn_query.clicked.connect(self._on_query)
        self.btn_change.clicked.connect(self._on_change)
        self.btn_start_svc.clicked.connect(self._on_start_service)
        self.btn_stop_svc.clicked.connect(self._on_stop_service)

    def set_busy(self, busy: bool) -> None:
        for btn in (self.btn_query, self.btn_change, self.btn_start_svc, self.btn_stop_svc):
            btn.setEnabled(not busy)

    def _on_query(self) -> None:
        web_p, cs_p = self.path_web.text(), self.path_cs.text()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            if progress_cb:
                progress_cb(0, 1, "正在讀取 Server SSL 設定...")
            res = ConfigService.get_server_ssl_configs(web_p, cs_p, log_cb=log_cb)
            if progress_cb:
                progress_cb(1, 1, "Server SSL 讀取完成")
            return res

        self.run_task_cb("查詢 Server SSL 設定", task)

    def _on_change(self) -> None:
        web_p, cs_p = self.path_web.text(), self.path_cs.text()
        enable_ssl = self.chk_enable_ssl.isChecked()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            if progress_cb:
                progress_cb(0, 2, "正在寫入 Server SSL 設定...")
            ok, fail = ConfigService.write_server_ssl_configs(web_p, cs_p, enable_ssl, log_cb=log_cb)
            if progress_cb:
                progress_cb(1, 2, "正在重新驗證 Server SSL 設定...")
            ConfigService.get_server_ssl_configs(web_p, cs_p, log_cb=log_cb)
            if progress_cb:
                progress_cb(2, 2, f"Server SSL 更新完成 (成功 {ok}, 失敗 {fail})")
            return ok, fail

        self.run_task_cb("更新 Server SSL 設定", task)

    def _on_start_service(self) -> None:
        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return WinServiceManager.control_services("start", log_cb=log_cb, progress_cb=progress_cb)

        self.run_task_cb("啟動 AtheNAC 服務", task)

    def _on_stop_service(self) -> None:
        svc_list_str = ", ".join(ATHENAC_SERVICES)
        reply = QMessageBox.question(
            self,
            "確認停止服務",
            f"確定要停止本機以下服務嗎？\n\n{svc_list_str}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return WinServiceManager.control_services("stop", log_cb=log_cb, progress_cb=progress_cb)

        self.run_task_cb("停止 AtheNAC 服務", task)
