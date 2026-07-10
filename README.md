# PythonQT 專案

本專案包含兩個獨立的 PyQt5 桌面應用程式：
1. **AtheNACTools** - AtheNAC 輔助與設定管理工具。
2. **QueryESXI** - 通過 MAC 位址查詢 ESXi 虛擬主機 (VM) 的工具。

---

## 專案目錄結構

重構後的檔案目錄結構如下：

```
PythonQT/
│
├── AtheNACTools/                   # App 1: AtheNACTools 應用程式
│   ├── AtheNACTools.py             # 程式主入口
│   ├── AtheNACToolsUI.ui           # Qt Designer UI 介面檔
│   ├── AtheNACWebAPI.py            # Web API 連線模組
│   ├── IPRange.csv                 # 產生的 IP 範圍範本 csv
│   └── AtheNACToolActions/         # 動作執行模組
│       └── Actions.py              # 連線與設定的各種操作定義
│
├── QueryESXI/                      # App 2: Query ESXI 應用程式
│   ├── VMSMachineQueryByMAC.py     # 程式主入口 (依 MAC 查詢 VM)
│   └── pxpowershell_engine.py      # PowerShell 背景互動引擎
│
├── scratch/                        # 測試與暫存的 Scratch 腳本
│   ├── TestConsole.py              # 功能主控台測試
│   ├── test.py                     # UI 自動產生的程式碼對照
│   ├── test_ssh.py                 # SSH 連線測試
│   └── test_ssh_5.py               # 簡易 SSH 連線測試
│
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

切換至 `AtheNACTools` 目錄下並執行：

```powershell
cd AtheNACTools
..\env\Scripts\python.exe AtheNACTools.py
```

### 3. 啟動 ESXI / vCenter 查詢應用程式

切換至 `QueryESXI` 目錄下並執行：

```powershell
cd QueryESXI
..\env\Scripts\python.exe VMSMachineQueryByMAC.py
```
