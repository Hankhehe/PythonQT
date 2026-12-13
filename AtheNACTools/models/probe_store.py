from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List


def get_runtime_base_dir() -> Path:
    """回傳執行期外部基準目錄：打包為 PyInstaller exe 時取 exe 所在目錄，開發模式取 AtheNACTools 根目錄。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_runtime_base_dir()
DEFAULT_PROBES_CSV_PATH = BASE_DIR / "probes.csv"

CSV_HEADERS = ["alias", "ip", "ssh_account", "ssh_password", "ports"]


@dataclass
class ProbeItem:
    """代表單台 Probe 的連線與網卡設定資料。"""

    alias: str = ""
    ip: str = ""
    ssh_account: str = "root"
    ssh_password: str = "1111"
    ports: str = "0,1"

    def normalized_ports(self) -> List[str]:
        """解析逗號分隔的網卡編號，過濾空白項目。"""
        return [p.strip() for p in self.ports.split(",") if p.strip()]

    def display_label(self) -> str:
        """組合供日誌與訊息顯示的識別名稱。"""
        ip_str = self.ip.strip() or "(未填寫 IP)"
        if self.alias.strip():
            return f"{self.alias.strip()} ({ip_str})"
        return ip_str


class ProbeStore:
    """負責自動讀取與儲存固定路徑的 probes.csv（UTF-8）。"""

    def __init__(self, csv_path: Path | str = DEFAULT_PROBES_CSV_PATH) -> None:
        self.csv_path = Path(csv_path)

    def ensure_exists(self) -> None:
        """若 probes.csv 尚未存在，自動建立含標題列的空檔案。"""
        if not self.csv_path.exists():
            self.csv_path.parent.mkdir(parents=True, exist_ok=True)
            with self.csv_path.open(mode="w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADERS)

    def load(self) -> List[ProbeItem]:
        """從 probes.csv 載入所有 Probe 清單。"""
        self.ensure_exists()
        items: List[ProbeItem] = []
        with self.csv_path.open(mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                return items
            for row in reader:
                if not any((v or "").strip() for v in row.values()):
                    continue
                items.append(
                    ProbeItem(
                        alias=(row.get("alias") or "").strip(),
                        ip=(row.get("ip") or "").strip(),
                        ssh_account=(row.get("ssh_account") or "root").strip(),
                        ssh_password=row.get("ssh_password") if row.get("ssh_password") is not None else "1111",
                        ports=(row.get("ports") or "0,1").strip(),
                    )
                )
        return items

    def save(self, items: List[ProbeItem]) -> None:
        """將目前所有 Probe 清單立即寫回 probes.csv。"""
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.csv_path.with_suffix(".csv.tmp")
        with temp_path.open(mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_HEADERS)
            for item in items:
                writer.writerow(
                    [
                        item.alias.strip(),
                        item.ip.strip(),
                        item.ssh_account.strip(),
                        item.ssh_password,
                        item.ports.strip(),
                    ]
                )
        temp_path.replace(self.csv_path)
