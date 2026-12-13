"""
相容啟動入口：保留舊版 `python AtheNACTools.py` 執行方式，內部轉呼叫 `main.main()`。
"""

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from main import main

if __name__ == "__main__":
    sys.exit(main())
