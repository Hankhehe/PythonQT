from __future__ import annotations

import posixpath
from pathlib import Path
from typing import Callable, List, Tuple

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from models.probe_store import ProbeItem, ProbeStore
from services.probe_ssh_service import ProbeSSHService
from ui.widgets.form_helpers import FilePathSelector

COL_SELECT = 0
COL_ALIAS = 1
COL_IP = 2
COL_ACCOUNT = 3
COL_PASSWORD = 4
COL_PORTS = 5
COL_STATUS = 6

RAW_PASSWORD_ROLE = Qt.UserRole + 1


class PasswordColumnDelegate(QStyledItemDelegate):
    """專門處理表格內密碼欄的雙擊編輯與遮罩顯示，確保遮罩符號不會覆蓋真實密碼。"""

    def __init__(self, tab: "ProbeSSLTab", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tab = tab

    def createEditor(self, parent, option, index):
        editor = QLineEdit(parent)
        if not self.tab.show_passwords:
            editor.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        return editor

    def setEditorData(self, editor: QLineEdit, index) -> None:
        raw_pwd = index.data(RAW_PASSWORD_ROLE)
        if raw_pwd is None:
            raw_pwd = ""
        editor.setText(str(raw_pwd))

    def setModelData(self, editor: QLineEdit, model, index) -> None:
        new_pwd = editor.text()
        self.tab.update_password_cell(index.row(), new_pwd)


class ProbeSSLTab(QWidget):
    """Tab 3: Probe 批次清單管理（自動同步 probes.csv）與平行 SSH/SFTP 操作。"""

    def __init__(
        self,
        run_task_cb: Callable,
        log_cb: Callable[[str, str], None],
        store: ProbeStore | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.run_task_cb = run_task_cb
        self.log_cb = log_cb
        self.store = store or ProbeStore()
        self.show_passwords = False
        self._suppress_item_changed = False

        self._build_ui()
        self.load_from_csv()

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(8, 6, 8, 6)
        root_layout.setSpacing(8)

        # 上方工具列：清單管理按鈕
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        self.btn_select_all = QPushButton("全選", self)
        self.btn_unselect_all = QPushButton("取消全選", self)
        self.btn_add_row = QPushButton("+ 新增 Probe", self)
        self.btn_delete_rows = QPushButton("- 刪除選取列", self)
        self.btn_toggle_pwd = QPushButton("顯示密碼", self)
        self.btn_toggle_pwd.setCheckable(True)

        self.lbl_csv_hint = QLabel(f"自動儲存至: {self.store.csv_path.name}（雙擊儲存格可直接編輯）", self)
        self.lbl_csv_hint.setStyleSheet("color: #666666;")

        toolbar.addWidget(self.btn_select_all)
        toolbar.addWidget(self.btn_unselect_all)
        toolbar.addWidget(self.btn_add_row)
        toolbar.addWidget(self.btn_delete_rows)
        toolbar.addWidget(self.btn_toggle_pwd)
        toolbar.addStretch(1)
        toolbar.addWidget(self.lbl_csv_hint)

        # 中間表格：Probe 清單
        self.table = QTableWidget(0, 7, self)
        self.table.setHorizontalHeaderLabels(
            ["選取", "備註名稱 (Alias)", "Probe IP", "SSH Account", "SSH Password", "Ports", "執行狀態"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.setMinimumHeight(140)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_SELECT, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_ALIAS, QHeaderView.Interactive)
        header.setSectionResizeMode(COL_IP, QHeaderView.Interactive)
        header.setSectionResizeMode(COL_ACCOUNT, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_PASSWORD, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_PORTS, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_STATUS, QHeaderView.Stretch)
        self.table.setColumnWidth(COL_ALIAS, 130)
        self.table.setColumnWidth(COL_IP, 150)

        self._pwd_delegate = PasswordColumnDelegate(self, self.table)
        self.table.setItemDelegateForColumn(COL_PASSWORD, self._pwd_delegate)

        # 下方批次操作子分頁（針對勾選的 Probe 平行執行）
        self.action_tabs = QTabWidget(self)

        # 子分頁 1：SSL / Log 設定 & Reboot
        tab_ssl = QWidget(self.action_tabs)
        batch_layout = QHBoxLayout(tab_ssl)
        batch_layout.setContentsMargins(10, 6, 10, 6)
        batch_layout.setSpacing(10)

        self.chk_enable_ssl = QCheckBox("Enable Probe SSL", tab_ssl)
        self.spin_expire_days = QSpinBox(tab_ssl)
        self.spin_expire_days.setRange(1, 3650)
        self.spin_expire_days.setValue(14)
        self.spin_expire_days.setFixedWidth(72)

        self.btn_query = QPushButton("Query Value (批次查詢)", tab_ssl)
        self.btn_change = QPushButton("Change (批次修改)", tab_ssl)
        self.btn_reboot = QPushButton("Reboot (批次重啟)", tab_ssl)

        batch_layout.addWidget(self.chk_enable_ssl)
        batch_layout.addSpacing(6)
        batch_layout.addWidget(QLabel("Log Expire Day:", tab_ssl))
        batch_layout.addWidget(self.spin_expire_days)
        batch_layout.addStretch(1)
        batch_layout.addWidget(self.btn_query)
        batch_layout.addWidget(self.btn_change)
        batch_layout.addWidget(self.btn_reboot)

        # 子分頁 2：批次執行 CMD（單行輸入，支援 ; 或 && 串接）
        tab_cmd = QWidget(self.action_tabs)
        cmd_layout = QHBoxLayout(tab_cmd)
        cmd_layout.setContentsMargins(10, 6, 10, 6)
        cmd_layout.setSpacing(8)

        self.edit_cmd = QLineEdit(tab_cmd)
        self.edit_cmd.setPlaceholderText("輸入要在勾選 Probe 執行的單行指令（可用 ; 或 && 串接，例如: ls -la /tmp && uptime）")

        self.spin_cmd_timeout = QSpinBox(tab_cmd)
        self.spin_cmd_timeout.setRange(3, 3600)
        self.spin_cmd_timeout.setValue(30)
        self.spin_cmd_timeout.setSuffix(" s")
        self.spin_cmd_timeout.setFixedWidth(72)

        self.btn_run_cmd = QPushButton("Execute CMD (批次執行)", tab_cmd)

        cmd_layout.addWidget(QLabel("CMD:", tab_cmd))
        cmd_layout.addWidget(self.edit_cmd, 1)
        cmd_layout.addWidget(QLabel("Timeout:", tab_cmd))
        cmd_layout.addWidget(self.spin_cmd_timeout)
        cmd_layout.addWidget(self.btn_run_cmd)

        # 子分頁 3：批次上傳檔案（同名直接覆蓋、自動建立遠端資料夾、可選 chmod 755）
        tab_upload = QWidget(self.action_tabs)
        upload_layout = QHBoxLayout(tab_upload)
        upload_layout.setContentsMargins(10, 6, 10, 6)
        upload_layout.setSpacing(8)

        self.file_upload_selector = FilePathSelector(
            default_path="",
            file_filter="All Files (*.*)",
            dialog_title="選擇要批次上傳至 Probe 的檔案",
            save_mode=False,
            parent=tab_upload,
        )
        self.file_upload_selector.line_edit.setPlaceholderText("選擇或貼上本地檔案路徑...")

        self.edit_remote_dir = QLineEdit("/tmp", tab_upload)
        self.edit_remote_dir.setPlaceholderText("例如 /tmp")
        self.edit_remote_dir.setMinimumWidth(110)
        self.edit_remote_dir.setMaximumWidth(180)

        self.chk_upload_exec = QCheckBox("賦予執行權限 (+x)", tab_upload)
        self.chk_upload_exec.setToolTip("上傳完成後自動執行 chmod 755（適合 .sh 腳本或執行檔）")

        self.btn_upload_file = QPushButton("Upload (批次上傳覆蓋)", tab_upload)

        upload_layout.addWidget(QLabel("本地檔案:", tab_upload))
        upload_layout.addWidget(self.file_upload_selector, 2)
        upload_layout.addWidget(QLabel("遠端資料夾:", tab_upload))
        upload_layout.addWidget(self.edit_remote_dir, 1)
        upload_layout.addWidget(self.chk_upload_exec)
        upload_layout.addWidget(self.btn_upload_file)

        self.action_tabs.addTab(tab_ssl, "SSL / Log 設定")
        self.action_tabs.addTab(tab_cmd, "批次執行 CMD")
        self.action_tabs.addTab(tab_upload, "批次上傳檔案")

        root_layout.addLayout(toolbar)
        root_layout.addWidget(self.table, 1)
        root_layout.addWidget(self.action_tabs)

        # 事件連接
        self.btn_select_all.clicked.connect(lambda: self._set_all_checked(True))
        self.btn_unselect_all.clicked.connect(lambda: self._set_all_checked(False))
        self.btn_add_row.clicked.connect(self._on_add_row)
        self.btn_delete_rows.clicked.connect(self._on_delete_selected)
        self.btn_toggle_pwd.toggled.connect(self._on_toggle_passwords)
        self.table.itemChanged.connect(self._on_item_changed)

        self.btn_query.clicked.connect(self._on_batch_query)
        self.btn_change.clicked.connect(self._on_batch_change)
        self.btn_reboot.clicked.connect(self._on_batch_reboot)
        self.btn_run_cmd.clicked.connect(self._on_batch_cmd)
        self.edit_cmd.returnPressed.connect(self._on_batch_cmd)
        self.btn_upload_file.clicked.connect(self._on_batch_upload)

    @staticmethod
    def _mask_text(raw: str, show: bool) -> str:
        if show:
            return raw
        return "•" * max(len(raw), 4) if raw else ""

    def load_from_csv(self) -> None:
        self._suppress_item_changed = True
        try:
            items = self.store.load()
            self.table.setRowCount(0)
            for item in items:
                self._append_table_row(item, checked=True)
        finally:
            self._suppress_item_changed = False

    def _append_table_row(self, item: ProbeItem, checked: bool = True) -> int:
        row = self.table.rowCount()
        self.table.insertRow(row)

        chk_item = QTableWidgetItem()
        chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        chk_item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.table.setItem(row, COL_SELECT, chk_item)

        self.table.setItem(row, COL_ALIAS, QTableWidgetItem(item.alias))
        self.table.setItem(row, COL_IP, QTableWidgetItem(item.ip))
        self.table.setItem(row, COL_ACCOUNT, QTableWidgetItem(item.ssh_account))

        pwd_item = QTableWidgetItem(self._mask_text(item.ssh_password, self.show_passwords))
        pwd_item.setData(RAW_PASSWORD_ROLE, item.ssh_password)
        self.table.setItem(row, COL_PASSWORD, pwd_item)

        self.table.setItem(row, COL_PORTS, QTableWidgetItem(item.ports))

        status_item = QTableWidgetItem("待命")
        status_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        status_item.setForeground(QColor("#888888"))
        self.table.setItem(row, COL_STATUS, status_item)
        return row

    def update_password_cell(self, row: int, new_password: str) -> None:
        pwd_item = self.table.item(row, COL_PASSWORD)
        if pwd_item is None:
            return
        self._suppress_item_changed = True
        try:
            pwd_item.setData(RAW_PASSWORD_ROLE, new_password)
            pwd_item.setText(self._mask_text(new_password, self.show_passwords))
        finally:
            self._suppress_item_changed = False
        self.save_to_csv()

    def collect_all_items(self) -> List[ProbeItem]:
        items: List[ProbeItem] = []
        for row in range(self.table.rowCount()):
            alias = (self.table.item(row, COL_ALIAS).text() if self.table.item(row, COL_ALIAS) else "").strip()
            ip = (self.table.item(row, COL_IP).text() if self.table.item(row, COL_IP) else "").strip()
            acc = (self.table.item(row, COL_ACCOUNT).text() if self.table.item(row, COL_ACCOUNT) else "").strip()
            pwd_item = self.table.item(row, COL_PASSWORD)
            raw_pwd = pwd_item.data(RAW_PASSWORD_ROLE) if pwd_item is not None else ""
            ports = (self.table.item(row, COL_PORTS).text() if self.table.item(row, COL_PORTS) else "").strip()
            items.append(
                ProbeItem(
                    alias=alias,
                    ip=ip,
                    ssh_account=acc,
                    ssh_password="" if raw_pwd is None else str(raw_pwd),
                    ports=ports,
                )
            )
        return items

    def collect_checked_tasks(self) -> List[Tuple[int, ProbeItem]]:
        all_items = self.collect_all_items()
        tasks: List[Tuple[int, ProbeItem]] = []
        for row, probe in enumerate(all_items):
            chk_item = self.table.item(row, COL_SELECT)
            if chk_item is not None and chk_item.checkState() == Qt.Checked:
                tasks.append((row, probe))
        return tasks

    def save_to_csv(self) -> None:
        try:
            self.store.save(self.collect_all_items())
        except Exception as exc:
            self.log_cb("ERROR", f"自動儲存 {self.store.csv_path.name} 失敗: {exc}")

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._suppress_item_changed:
            return
        if item.column() in (COL_ALIAS, COL_IP, COL_ACCOUNT, COL_PORTS):
            self.save_to_csv()

    def _on_add_row(self) -> None:
        self._suppress_item_changed = True
        try:
            new_row = self._append_table_row(ProbeItem(), checked=True)
        finally:
            self._suppress_item_changed = False
        self.save_to_csv()
        self.table.setCurrentCell(new_row, COL_IP)
        ip_item = self.table.item(new_row, COL_IP)
        if ip_item is not None:
            self.table.editItem(ip_item)

    def _on_delete_selected(self) -> None:
        rows_to_delete: List[int] = []
        for row in range(self.table.rowCount()):
            chk_item = self.table.item(row, COL_SELECT)
            if chk_item is not None and chk_item.checkState() == Qt.Checked:
                rows_to_delete.append(row)

        if not rows_to_delete:
            QMessageBox.information(self, "提示", "請先勾選要刪除的 Probe 列。")
            return

        reply = QMessageBox.question(
            self,
            "確認刪除",
            f"確定要從清單與 {self.store.csv_path.name} 中刪除已勾選的 {len(rows_to_delete)} 筆 Probe 資料嗎？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self._suppress_item_changed = True
        try:
            for row in reversed(rows_to_delete):
                self.table.removeRow(row)
        finally:
            self._suppress_item_changed = False
        self.save_to_csv()
        self.log_cb("INFO", f"已刪除 {len(rows_to_delete)} 筆 Probe 資料並自動更新 {self.store.csv_path.name}。")

    def _set_all_checked(self, checked: bool) -> None:
        self._suppress_item_changed = True
        try:
            state = Qt.Checked if checked else Qt.Unchecked
            for row in range(self.table.rowCount()):
                chk_item = self.table.item(row, COL_SELECT)
                if chk_item is not None:
                    chk_item.setCheckState(state)
        finally:
            self._suppress_item_changed = False

    def _on_toggle_passwords(self, checked: bool) -> None:
        self.show_passwords = checked
        self.btn_toggle_pwd.setText("隱藏密碼" if checked else "顯示密碼")
        self._suppress_item_changed = True
        try:
            for row in range(self.table.rowCount()):
                pwd_item = self.table.item(row, COL_PASSWORD)
                if pwd_item is not None:
                    raw = pwd_item.data(RAW_PASSWORD_ROLE) or ""
                    pwd_item.setText(self._mask_text(str(raw), self.show_passwords))
        finally:
            self._suppress_item_changed = False

    def update_row_status(self, row: int, status_text: str, is_success: bool) -> None:
        if row < 0 or row >= self.table.rowCount():
            return
        self._suppress_item_changed = True
        try:
            status_item = self.table.item(row, COL_STATUS)
            if status_item is None:
                status_item = QTableWidgetItem()
                status_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.table.setItem(row, COL_STATUS, status_item)
            status_item.setText(status_text)
            if status_text == "連線執行中...":
                status_item.setForeground(QColor("#007ACC"))
            elif is_success:
                status_item.setForeground(QColor("#2E8B57"))
            else:
                status_item.setForeground(QColor("#D9534F"))
        finally:
            self._suppress_item_changed = False

    def set_busy(self, busy: bool) -> None:
        for widget in (
            self.btn_select_all,
            self.btn_unselect_all,
            self.btn_add_row,
            self.btn_delete_rows,
            self.btn_query,
            self.btn_change,
            self.btn_reboot,
            self.edit_cmd,
            self.spin_cmd_timeout,
            self.btn_run_cmd,
            self.file_upload_selector,
            self.edit_remote_dir,
            self.chk_upload_exec,
            self.btn_upload_file,
            self.table,
        ):
            widget.setEnabled(not busy)

    def _validate_selected_tasks(self) -> List[Tuple[int, ProbeItem]] | None:
        tasks = self.collect_checked_tasks()
        if not tasks:
            QMessageBox.warning(self, "未勾選 Probe", "請先在清單中勾選至少一台要操作的 Probe（若清單為空請點擊「+ 新增 Probe」）。")
            return None
        missing_ip = [idx + 1 for idx, p in tasks if not p.ip.strip()]
        if missing_ip:
            QMessageBox.warning(self, "欄位未填寫", f"第 {', '.join(map(str, missing_ip))} 列的 Probe IP 尚未填寫。")
            return None
        return tasks

    def _on_batch_query(self) -> None:
        tasks = self._validate_selected_tasks()
        if not tasks:
            return

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return ProbeSSHService.execute_batch(
                tasks=tasks,
                action="query",
                log_cb=log_cb,
                progress_cb=progress_cb,
                row_status_cb=row_status_cb,
            )

        self.run_task_cb(f"批次查詢 Probe ({len(tasks)} 台)", task, row_status_handler=self.update_row_status)

    def _on_batch_change(self) -> None:
        tasks = self._validate_selected_tasks()
        if not tasks:
            return
        enable_ssl = self.chk_enable_ssl.isChecked()
        expire_days = self.spin_expire_days.value()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return ProbeSSHService.execute_batch(
                tasks=tasks,
                action="change",
                enable_ssl=enable_ssl,
                expire_days=expire_days,
                log_cb=log_cb,
                progress_cb=progress_cb,
                row_status_cb=row_status_cb,
            )

        self.run_task_cb(f"批次變更 Probe 設定 ({len(tasks)} 台)", task, row_status_handler=self.update_row_status)

    def _on_batch_reboot(self) -> None:
        tasks = self._validate_selected_tasks()
        if not tasks:
            return

        target_names = "\n".join(f"• {p.display_label()}" for _, p in tasks[:10])
        if len(tasks) > 10:
            target_names += f"\n... 等共 {len(tasks)} 台"

        reply = QMessageBox.question(
            self,
            "確認重啟 Probe",
            f"確定要對以下 {len(tasks)} 台已勾選的 Probe 發送 reboot 重新啟動指令嗎？\n\n{target_names}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return ProbeSSHService.execute_batch(
                tasks=tasks,
                action="reboot",
                log_cb=log_cb,
                progress_cb=progress_cb,
                row_status_cb=row_status_cb,
            )

        self.run_task_cb(f"批次重啟 Probe ({len(tasks)} 台)", task, row_status_handler=self.update_row_status)

    @staticmethod
    def _format_target_preview(tasks: List[Tuple[int, ProbeItem]], limit: int = 10) -> str:
        lines = "\n".join(f"• {p.display_label()}" for _, p in tasks[:limit])
        if len(tasks) > limit:
            lines += f"\n... 等共 {len(tasks)} 台"
        return lines

    def _on_batch_cmd(self, confirm: bool = True) -> None:
        tasks = self._validate_selected_tasks()
        if not tasks:
            return

        cmd_str = self.edit_cmd.text().strip()
        if not cmd_str:
            QMessageBox.warning(self, "未輸入指令", "請先輸入要在 Probe 執行的 CMD 指令。")
            self.edit_cmd.setFocus()
            return

        cmd_timeout = self.spin_cmd_timeout.value()

        if confirm:
            target_names = self._format_target_preview(tasks)
            reply = QMessageBox.question(
                self,
                "確認批次執行 CMD",
                (
                    f"確定要對以下 {len(tasks)} 台已勾選的 Probe 平行執行指令嗎？\n\n"
                    f"指令：{cmd_str}\n"
                    f"逾時：{cmd_timeout} 秒\n\n"
                    f"目標清單：\n{target_names}"
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return ProbeSSHService.execute_batch(
                tasks=tasks,
                action="cmd",
                command=cmd_str,
                cmd_timeout=cmd_timeout,
                log_cb=log_cb,
                progress_cb=progress_cb,
                row_status_cb=row_status_cb,
            )

        self.run_task_cb(f"批次執行 Probe CMD ({len(tasks)} 台)", task, row_status_handler=self.update_row_status)

    def _on_batch_upload(self, confirm: bool = True) -> None:
        tasks = self._validate_selected_tasks()
        if not tasks:
            return

        local_file = self.file_upload_selector.text()
        if not local_file:
            QMessageBox.warning(self, "未選擇檔案", "請先選擇或輸入要上傳的本地檔案路徑。")
            return

        src_path = Path(local_file)
        if not src_path.is_file():
            QMessageBox.warning(self, "檔案不存在", f"找不到指定的本地檔案：\n{local_file}")
            return

        raw_remote_dir = self.edit_remote_dir.text().strip()
        if not raw_remote_dir:
            QMessageBox.warning(self, "未填寫遠端資料夾", "請填寫遠端目標資料夾（例如 /tmp）。")
            self.edit_remote_dir.setFocus()
            return

        norm_remote_dir = ProbeSSHService.normalize_remote_dir(raw_remote_dir)
        remote_full_path = posixpath.join(norm_remote_dir, src_path.name)
        make_exec = self.chk_upload_exec.isChecked()
        perm_desc = "是 (chmod 755)" if make_exec else "否 (維持預設權限)"

        if confirm:
            target_names = self._format_target_preview(tasks)
            reply = QMessageBox.question(
                self,
                "確認批次上傳檔案",
                (
                    f"確定要將檔案上傳至以下 {len(tasks)} 台已勾選的 Probe 嗎？\n"
                    f"（若遠端資料夾不存在將自動建立，遇到同名檔案將直接覆蓋）\n\n"
                    f"本地檔案：{src_path} ({src_path.stat().st_size:,} bytes)\n"
                    f"遠端路徑：{remote_full_path}\n"
                    f"執行權限：{perm_desc}\n\n"
                    f"目標清單：\n{target_names}"
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            return ProbeSSHService.execute_batch(
                tasks=tasks,
                action="upload",
                local_file=str(src_path),
                remote_dir=norm_remote_dir,
                make_executable=make_exec,
                log_cb=log_cb,
                progress_cb=progress_cb,
                row_status_cb=row_status_cb,
            )

        self.run_task_cb(
            f"批次上傳檔案至 Probe ({src_path.name} -> {len(tasks)} 台)",
            task,
            row_status_handler=self.update_row_status,
        )
