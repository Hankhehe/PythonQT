from __future__ import annotations

from typing import Callable

from PyQt5.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.config_service import ConfigService
from services.win_service import ATHENAC_SERVICES, WinServiceManager
from ui.widgets.form_helpers import FilePathSelector, PasswordLineEdit


class DBConfigTab(QWidget):
    """Tab 1: DB & Redis 設定與服務啟停（純 Layout 緊湊排版）。"""

    def __init__(self, run_task_cb: Callable, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.run_task_cb = run_task_cb
        self._build_ui()

    def _build_ui(self) -> None:
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(12)

        # 左側：ConfigPath 設定檔路徑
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
        self.path_radius = FilePathSelector(
            "C:/PIXIS/RadiusService/Config/RadiusServiceSetting.cfg",
            cfg_filter,
            "選擇 Radius 設定檔",
            parent=self,
        )

        form_paths.addRow("Web:", self.path_web)
        form_paths.addRow("CoreService:", self.path_cs)
        form_paths.addRow("Radius:", self.path_radius)

        # 右側：SQL / Redis / Windows Service 操作區
        right_layout = QVBoxLayout()
        right_layout.setSpacing(8)

        # SQL 與服務區塊
        grp_sql = QGroupBox("SQL 資料庫設定與服務控制 (Operator)", self)
        sql_grid = QGridLayout(grp_sql)
        sql_grid.setContentsMargins(10, 10, 10, 10)
        sql_grid.setHorizontalSpacing(8)
        sql_grid.setVerticalSpacing(6)

        self.edit_sql_ip = QLineEdit(self)
        self.edit_sql_ip.setPlaceholderText("例如 127.0.0.1")
        self.edit_sql_account = QLineEdit(self)
        self.edit_sql_account.setPlaceholderText("例如 sa")
        self.edit_sql_pwd = PasswordLineEdit("", "輸入 SQL 密碼", self)

        sql_grid.addWidget(QLabel("SQL IP:"), 0, 0)
        sql_grid.addWidget(self.edit_sql_ip, 0, 1)
        sql_grid.addWidget(QLabel("Account:"), 0, 2)
        sql_grid.addWidget(self.edit_sql_account, 0, 3)
        sql_grid.addWidget(QLabel("Password:"), 0, 4)
        sql_grid.addWidget(self.edit_sql_pwd, 0, 5)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_query_sql = QPushButton("Query SQL Value", self)
        self.btn_change_sql = QPushButton("Change SQL", self)
        self.btn_start_svc = QPushButton("Start Service", self)
        self.btn_stop_svc = QPushButton("Stop Service", self)

        btn_row.addWidget(self.btn_query_sql)
        btn_row.addWidget(self.btn_change_sql)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_start_svc)
        btn_row.addWidget(self.btn_stop_svc)
        sql_grid.addLayout(btn_row, 1, 0, 1, 6)

        # Redis 設定區塊
        grp_redis = QGroupBox("Redis 設定 (CoreService HAConfig)", self)
        redis_layout = QHBoxLayout(grp_redis)
        redis_layout.setContentsMargins(10, 8, 10, 8)
        redis_layout.setSpacing(8)

        self.edit_redis = QLineEdit("192.168.10.20:6379,password=111aaaBBB", self)
        self.btn_get_redis = QPushButton("Get Redis IP", self)
        self.btn_change_redis = QPushButton("Change Redis IP", self)

        redis_layout.addWidget(QLabel("Redis Config:"))
        redis_layout.addWidget(self.edit_redis, 1)
        redis_layout.addWidget(self.btn_get_redis)
        redis_layout.addWidget(self.btn_change_redis)

        right_layout.addWidget(grp_sql)
        right_layout.addWidget(grp_redis)
        right_layout.addStretch(1)

        root_layout.addWidget(grp_paths, 5)
        root_layout.addLayout(right_layout, 6)

        # 綁定事件
        self.btn_query_sql.clicked.connect(self._on_query_sql)
        self.btn_change_sql.clicked.connect(self._on_change_sql)
        self.btn_get_redis.clicked.connect(self._on_get_redis)
        self.btn_change_redis.clicked.connect(self._on_change_redis)
        self.btn_start_svc.clicked.connect(self._on_start_service)
        self.btn_stop_svc.clicked.connect(self._on_stop_service)

    def set_busy(self, busy: bool) -> None:
        for btn in (
            self.btn_query_sql,
            self.btn_change_sql,
            self.btn_get_redis,
            self.btn_change_redis,
            self.btn_start_svc,
            self.btn_stop_svc,
        ):
            btn.setEnabled(not busy)

    def _on_query_sql(self) -> None:
        web_p, cs_p, rad_p = self.path_web.text(), self.path_cs.text(), self.path_radius.text()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            if progress_cb:
                progress_cb(0, 1, "正在讀取 DB 設定檔...")
            res = ConfigService.get_db_configs(web_p, cs_p, rad_p, log_cb=log_cb)
            if progress_cb:
                progress_cb(1, 1, "DB 設定檔讀取完成")
            return res

        self.run_task_cb("查詢 SQL 設定", task)

    def _on_change_sql(self) -> None:
        web_p, cs_p, rad_p = self.path_web.text(), self.path_cs.text(), self.path_radius.text()
        sql_ip = self.edit_sql_ip.text()
        sql_acc = self.edit_sql_account.text()
        sql_pwd = self.edit_sql_pwd.text()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            if progress_cb:
                progress_cb(0, 2, "正在寫入 SQL 設定檔...")
            ok, fail = ConfigService.write_db_configs(
                web_p, cs_p, rad_p, sql_ip, sql_acc, sql_pwd, log_cb=log_cb
            )
            if progress_cb:
                progress_cb(1, 2, "正在重新驗證設定值...")
            ConfigService.get_db_configs(web_p, cs_p, rad_p, log_cb=log_cb)
            if progress_cb:
                progress_cb(2, 2, f"SQL 設定更新完成 (成功 {ok}, 失敗 {fail})")
            return ok, fail

        self.run_task_cb("更新 SQL 設定", task)

    def _on_get_redis(self) -> None:
        cs_p = self.path_cs.text()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            if progress_cb:
                progress_cb(0, 1, "正在讀取 Redis 設定...")
            val = ConfigService.get_redis_config(cs_p, log_cb=log_cb)
            if progress_cb:
                progress_cb(1, 1, "Redis 設定讀取完成")
            return val

        self.run_task_cb("查詢 Redis 設定", task)

    def _on_change_redis(self) -> None:
        cs_p = self.path_cs.text()
        redis_val = self.edit_redis.text()

        def task(log_cb=None, progress_cb=None, row_status_cb=None):
            if progress_cb:
                progress_cb(0, 2, "正在寫入 Redis 設定...")
            ConfigService.write_redis_config(cs_p, redis_val, log_cb=log_cb)
            if progress_cb:
                progress_cb(1, 2, "正在確認最新 Redis 設定...")
            val = ConfigService.get_redis_config(cs_p, log_cb=log_cb)
            if progress_cb:
                progress_cb(2, 2, "Redis 設定更新完成")
            return val

        self.run_task_cb("更新 Redis 設定", task)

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
