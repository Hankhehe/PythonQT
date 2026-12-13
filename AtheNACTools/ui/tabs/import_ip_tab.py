from __future__ import annotations

from typing import Callable

from PyQt5.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.web_api_service import ImportCSVService
from ui.widgets.form_helpers import FilePathSelector, PasswordLineEdit


class ImportIPTab(QWidget):
    """Tab 4: Import IP Range & DHCP 設定匯入分頁。"""

    def __init__(self, run_task_cb: Callable, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.run_task_cb = run_task_cb
        self._build_ui()

    def _build_ui(self) -> None:
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(12)

        # 左側：AtheNAC Server API 連線資訊
        grp_conn = QGroupBox("AtheNAC Server API 連線資訊", self)
        form_conn = QFormLayout(grp_conn)
        form_conn.setContentsMargins(10, 10, 10, 10)
        form_conn.setSpacing(8)

        self.edit_server_url = QLineEdit("https://192.168.22.180:8001", self)
        self.edit_account = QLineEdit("admin", self)
        self.edit_password = PasswordLineEdit("admin", "輸入登入密碼", self)

        form_conn.addRow("Server URL:", self.edit_server_url)
        form_conn.addRow("Account:", self.edit_account)
        form_conn.addRow("Password:", self.edit_password)

        # 右側：CSV 檔案路徑與匯入動作
        grp_csv = QGroupBox("CSV 匯入設定與執行", self)
        csv_layout = QVBoxLayout(grp_csv)
        csv_layout.setContentsMargins(10, 10, 10, 10)
        csv_layout.setSpacing(10)

        path_form = QFormLayout()
        self.path_csv = FilePathSelector(
            "IPRange.csv",
            "CSV Files (*.csv);;All Files (*.*)",
            "選擇匯入的 CSV 檔案",
            parent=self,
        )
        path_form.addRow("CSV FilePath:", self.path_csv)

        lbl_tip = QLabel(
            "欄位順序: ProbeID, NetWorkName, VLANID, ManageIP, GatewayIP, DNS1, DNS2, LeaseMinuteTime, DHCPStartIP, DHCPEndIP",
            self,
        )
        lbl_tip.setWordWrap(True)
        lbl_tip.setStyleSheet("color: #666666; font-size: 11px;")

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_download_sample = QPushButton("Download Sample (產生範本)", self)
        self.btn_import_range = QPushButton("Import Range", self)
        self.btn_import_dhcp = QPushButton("Import DHCP", self)

        btn_row.addWidget(self.btn_download_sample)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_import_range)
        btn_row.addWidget(self.btn_import_dhcp)

        csv_layout.addLayout(path_form)
        csv_layout.addWidget(lbl_tip)
        csv_layout.addLayout(btn_row)
        csv_layout.addStretch(1)

        root_layout.addWidget(grp_conn, 4)
        root_layout.addWidget(grp_csv, 6)

        self.btn_download_sample.clicked.connect(self._on_download_sample)
        self.btn_import_range.clicked.connect(self._on_import_range)
        self.btn_import_dhcp.clicked.connect(self._on_import_dhcp)

    def set_busy(self, busy: bool) -> None:
        for btn in (self.btn_download_sample, self.btn_import_range, self.btn_import_dhcp):
            btn.setEnabled(not busy)

    def _on_download_sample(self) -> None:
        target = self.path_csv.text() or "IPRange.csv"

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            if progress_cb:
                progress_cb(0, 1, "正在寫入 CSV 範本檔...")
            out_path = ImportCSVService.write_sample_csv(target, log_cb=log_cb)
            if progress_cb:
                progress_cb(1, 1, "CSV 範本產生完成")
            return str(out_path)

        self.run_task_cb("產生 IPRange.csv 範本", task)

    def _on_import_range(self) -> None:
        url = self.edit_server_url.text()
        acc = self.edit_account.text()
        pwd = self.edit_password.text()
        csv_p = self.path_csv.text()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return ImportCSVService.import_ip_ranges(
                url, acc, pwd, csv_p, log_cb=log_cb, progress_cb=progress_cb
            )

        self.run_task_cb("匯入 IP Range", task)

    def _on_import_dhcp(self) -> None:
        url = self.edit_server_url.text()
        acc = self.edit_account.text()
        pwd = self.edit_password.text()
        csv_p = self.path_csv.text()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return ImportCSVService.import_dhcp(
                url, acc, pwd, csv_p, log_cb=log_cb, progress_cb=progress_cb
            )

        self.run_task_cb("匯入 DHCP 設定", task)
