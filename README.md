# PythonQT 專案

本專案包含兩個獨立的 PyQt5 桌面應用程式：
1. **AtheNACTools** - AtheNAC 輔助與設定管理工具（支援高 DPI 響應式版面、Probe 批次平行操作與非同步即時日誌）。
2. **QueryESXI** - 通過 MAC 位址查詢 ESXi 虛擬主機 (VM) 的工具。

---

## 專案目錄結構

```text
PythonQT/
│
├── AtheNACTools/                   # App 1: AtheNACTools 應用程式（MVC / MVP 分層架構）
│   ├── main.py                     # 正式啟動入口（啟用 High-DPI 縮放）
│   ├── AtheNACTools.py             # 相容啟動入口（轉呼叫 main.py）
│   ├── probes.csv                  # Probe 批次清單自動讀寫儲存檔
│   ├── IPRange.csv                 # 產生的 IP 範圍範本 csv
│   ├── models/                     # 資料模型與 CSV 持久化層
│   │   └── probe_store.py          # ProbeItem 與 probes.csv 自動存取
│   ├── services/                   # 業務邏輯層（與 UI 解耦）
│   │   ├── config_service.py       # JSON5 設定檔讀寫（DB、Redis、Server SSL）
│   │   ├── win_service.py          # Windows Service (sc) 啟停控制
│   │   ├── probe_ssh_service.py    # Paramiko SSH/SFTP 平行批次操作
│   │   └── web_api_service.py      # AtheNAC Web API 與 CSV 批次匯入
│   ├── workers/                    # 背景執行緒層
│   │   └── task_worker.py          # QThread 非阻塞任務封裝
│   └── ui/                         # 使用者介面層（純 Python 動態 Layout）
│       ├── main_window.py          # 主視窗（上下 QSplitter、狀態列與進度條）
│       ├── widgets/                # 共用 UI 元件（Asia/Taipei 彩色日誌面板、選檔器、密碼框）
│       └── tabs/                   # 四大功能分頁元件
│
├── QueryESXI/                      # App 2: Query ESXI 應用程式
│   ├── VMSMachineQueryByMAC.py     # 程式主入口 (依 MAC 查詢 VM)
│   └── pxpowershell_engine.py      # PowerShell 背景互動引擎
│
├── scratch/                        # 測試與暫存的 Scratch 腳本
├── env/                            # Python 虛擬環境 (已被 .gitignore 忽略)
├── .gitignore                      # Git 忽略檔案設定
└── requirements.txt                # 專案所需的第三方套件列表
```

---

## 環境配置與啟動說明

本專案使用 Python 虛擬環境 (`env`) 執行。

### 1. 安裝依賴套件

請在專案根目錄下啟動虛擬環境並安裝相應的依賴：

```powershell
# 啟用虛擬環境
.\env\Scripts\activate

# 安裝依賴
pip install -r requirements.txt
```

### 2. 啟動 AtheNACTools 應用程式

可於任意目錄直接執行 `main.py` 或舊版相容入口 `AtheNACTools.py`：

```powershell
.\env\Scripts\python.exe .\AtheNACTools\main.py
# 或相容指令：
cd AtheNACTools
..\env\Scripts\python.exe AtheNACTools.py
```

### 3. 啟動 ESXI / vCenter 查詢應用程式

切換至 `QueryESXI` 目錄下並執行：

```powershell
cd QueryESXI
..\env\Scripts\python.exe VMSMachineQueryByMAC.py
```
