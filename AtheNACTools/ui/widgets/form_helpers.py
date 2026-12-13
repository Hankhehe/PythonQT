from __future__ import annotations

from pathlib import Path

from PyQt5.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QWidget,
)


class FilePathSelector(QWidget):
    """整合 QLineEdit 與「瀏覽...」按鈕的檔案路徑選擇器。"""

    def __init__(
        self,
        default_path: str = "",
        file_filter: str = "All Files (*.*)",
        dialog_title: str = "選擇檔案",
        save_mode: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.file_filter = file_filter
        self.dialog_title = dialog_title
        self.save_mode = save_mode

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.line_edit = QLineEdit(default_path, self)
        self.btn_browse = QPushButton("瀏覽...", self)
        self.btn_browse.setFixedWidth(68)
        self.btn_browse.clicked.connect(self._on_browse)

        layout.addWidget(self.line_edit, 1)
        layout.addWidget(self.btn_browse, 0)

    def _on_browse(self) -> None:
        current = self.line_edit.text().strip()
        start_dir = str(Path(current).parent) if current else ""
        if self.save_mode:
            selected, _ = QFileDialog.getSaveFileName(
                self, self.dialog_title, current or start_dir, self.file_filter
            )
        else:
            selected, _ = QFileDialog.getOpenFileName(
                self, self.dialog_title, current or start_dir, self.file_filter
            )
        if selected:
            self.line_edit.setText(selected)

    def text(self) -> str:
        return self.line_edit.text().strip()

    def setText(self, value: str) -> None:
        self.line_edit.setText(value)


class PasswordLineEdit(QWidget):
    """整合密碼遮罩與「顯示/隱藏」切換按鈕的密碼輸入框。"""

    def __init__(
        self,
        default_password: str = "",
        placeholder: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.line_edit = QLineEdit(default_password, self)
        self.line_edit.setEchoMode(QLineEdit.Password)
        if placeholder:
            self.line_edit.setPlaceholderText(placeholder)

        self.btn_toggle = QPushButton("顯示", self)
        self.btn_toggle.setCheckable(True)
        self.btn_toggle.setFixedWidth(52)
        self.btn_toggle.toggled.connect(self._on_toggled)

        layout.addWidget(self.line_edit, 1)
        layout.addWidget(self.btn_toggle, 0)

    def _on_toggled(self, checked: bool) -> None:
        if checked:
            self.line_edit.setEchoMode(QLineEdit.Normal)
            self.btn_toggle.setText("隱藏")
        else:
            self.line_edit.setEchoMode(QLineEdit.Password)
            self.btn_toggle.setText("顯示")

    def text(self) -> str:
        return self.line_edit.text()

    def setText(self, value: str) -> None:
        self.line_edit.setText(value)
