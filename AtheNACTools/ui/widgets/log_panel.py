from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PyQt5.QtGui import QFont, QTextCursor
from PyQt5.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

try:
    TAIPEI_TZ = ZoneInfo("Asia/Taipei")
except ZoneInfoNotFoundError:
    TAIPEI_TZ = timezone(timedelta(hours=8), name="Asia/Taipei")

LEVEL_COLORS = {
    "INFO": "#D4D4D4",
    "SUCCESS": "#4EC9B0",
    "WARN": "#CE9178",
    "ERROR": "#F44747",
}


class LogPanel(QWidget):
    """底部即時串流日誌面板，自動帶 Asia/Taipei 時間戳記與顏色區分，支援清空與複製。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(4)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(2, 0, 2, 0)

        self.lbl_title = QLabel("執行結果與即時日誌 (Asia/Taipei)", self)
        title_font = QFont()
        title_font.setBold(True)
        self.lbl_title.setFont(title_font)

        self.btn_copy = QPushButton("複製全部", self)
        self.btn_copy.setFixedWidth(84)
        self.btn_copy.clicked.connect(self.copy_all)

        self.btn_clear = QPushButton("清空日誌", self)
        self.btn_clear.setFixedWidth(84)
        self.btn_clear.clicked.connect(self.clear_logs)

        header_layout.addWidget(self.lbl_title)
        header_layout.addStretch(1)
        header_layout.addWidget(self.btn_copy)
        header_layout.addWidget(self.btn_clear)

        self.text_edit = QTextEdit(self)
        self.text_edit.setReadOnly(True)
        self.text_edit.setLineWrapMode(QTextEdit.NoWrap)
        mono_font = QFont("Consolas", 10)
        mono_font.setStyleHint(QFont.Monospace)
        self.text_edit.setFont(mono_font)
        self.text_edit.setStyleSheet(
            "QTextEdit { background-color: #1E1E1E; color: #D4D4D4; "
            "border: 1px solid #3C3C3C; border-radius: 4px; padding: 6px; }"
        )

        layout.addLayout(header_layout)
        layout.addWidget(self.text_edit, 1)

    def append_log(self, level: str, message: str) -> None:
        now_str = datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d %H:%M:%S")
        lvl = level.upper()
        color = LEVEL_COLORS.get(lvl, "#D4D4D4")
        escaped_msg = html.escape(message).replace("\n", "<br>")
        formatted = (
            f'<span style="color:#858585;">[{now_str}]</span> '
            f'<span style="color:{color}; font-weight:bold;">[{lvl}]</span> '
            f'<span style="color:{color};">{escaped_msg}</span>'
        )
        self.text_edit.append(formatted)
        cursor = self.text_edit.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.text_edit.setTextCursor(cursor)

    def clear_logs(self) -> None:
        self.text_edit.clear()

    def copy_all(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.text_edit.toPlainText())
            self.append_log("INFO", "已將目前日誌內容複製到剪貼簿。")
