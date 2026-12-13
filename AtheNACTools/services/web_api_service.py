from __future__ import annotations

import base64
import csv
import ipaddress
import json
from pathlib import Path
from typing import Callable, List, Tuple
from urllib import parse

import requests
import urllib3

from models.probe_store import get_runtime_base_dir

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

LogCallback = Callable[[str, str], None]
ProgressCallback = Callable[[int, int, str], None]

SAMPLE_CSV_CONTENT = (
    "ProbeID,NetWorkName,VLANID,ManageIP,GatewayIP,DNS1,DNS2,LeaseMinuteTime,DHCPStartIP,DHCPEndIP\n"
    "10925416137,VLAN 999,999,192.168.99.171/24,192.168.21.254,192.168.10.201,8.8.8.8,11520,192.168.99.1,192.168.99.100\n"
    "10925416137,VLAN 800,800,192.168.28.171/22,192.168.28.254,192.168.10.201,8.8.8.8,11520,192.168.28.1,192.168.28.100\n"
)


class AthenacWebAPIClient:
    """封裝 AtheNAC Web API 認證與 Network / IP Range / DHCP Pool 操作（含 Timeout 與明確錯誤回報）。"""

    DEFAULT_TIMEOUT = 12

    def __init__(
        self,
        server_url: str,
        account: str,
        password_b64: bytes | str,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self.server_url = server_url.strip().rstrip("/")
        self.account = account.strip()
        self.password_b64 = password_b64
        self.timeout = timeout
        self.token = ""
        self.refresh_token = ""
        self.retries_num = 3
        self.get_login_token()

    def get_login_token(self) -> None:
        url = f"{self.server_url}/api/connect/token"
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        form_data = {
            "grant_type": "password",
            "scope": "offline_access",
            "username": self.account,
            "password": self.password_b64,
        }
        encoded_data = parse.urlencode(form_data)
        resp = requests.post(
            url,
            headers=headers,
            data=encoded_data,
            verify=False,
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"登入取得 Token 失敗 (HTTP {resp.status_code}): {resp.text[:200]}")
        payload = resp.json()
        if "access_token" not in payload:
            raise RuntimeError(f"Token 回應格式異常: {resp.text[:200]}")
        self.token = f"Bearer {payload['access_token']}"
        self.refresh_token = f"Bearer {payload.get('refresh_token', '')}"

    def _request_with_retry(
        self, method: str, path: str, json_body: dict | None = None
    ) -> requests.Response:
        url = f"{self.server_url}{path}"
        last_resp: requests.Response | None = None
        for _ in range(self.retries_num):
            headers = {
                "Authorization": self.token,
                "Content-Type": "application/json",
            }
            resp = requests.request(
                method=method,
                url=url,
                headers=headers,
                data=json.dumps(json_body) if json_body is not None else None,
                verify=False,
                timeout=self.timeout,
            )
            last_resp = resp
            if resp.status_code in (200, 201, 204):
                return resp
            if resp.status_code == 401:
                self.get_login_token()
                continue
            break

        status = last_resp.status_code if last_resp is not None else "N/A"
        body = (last_resp.text[:200] if last_resp is not None else "").strip()
        raise RuntimeError(f"API {method} {path} 失敗 (HTTP {status}): {body}")

    def add_network(self, probe_id: str | int, network_name: str, vlan_id: str | int) -> None:
        data = {
            "PixisProbeId": probe_id,
            "NetworkName": network_name,
            "VlanId": vlan_id,
        }
        self._request_with_retry("POST", "/api/Networks/Create", data)

    def add_range(self, manage_ip_cidr: str, gateway_ip: str, network_name: str) -> None:
        manage_ip = str(manage_ip_cidr.split("/")[0]).strip()
        network_cidr = str(ipaddress.ip_interface(manage_ip_cidr.strip()).network)
        ip_net = ipaddress.IPv4Network(network_cidr)
        submask = str(ip_net.netmask)
        first_ip, last_ip = str(ip_net[1]), str(ip_net[-2])
        network_id = self.get_network_id_by_name(network_name)
        if network_id is None:
            raise LookupError(f"找不到 NetworkId (NetworkName={network_name})")

        data = {
            "NetworkId": network_id,
            "Name": network_cidr,
            "ManagementIp": manage_ip,
            "StartIp": first_ip,
            "EndIp": last_ip,
            "GatewayIp": gateway_ip.strip(),
            "SubnetMask": submask,
        }
        self._request_with_retry("POST", "/api/IpRanges/V4", data)

    def add_dns_by_network(
        self, network_name: str, dns1: str, dns2: str, lease_minute_time: int
    ) -> None:
        network_id = self.get_network_id_by_name(network_name)
        if network_id is None:
            raise LookupError(f"找不到 NetworkId (NetworkName={network_name})")

        path = f"/api/Networks/{network_id}/DHCPv4Setting"
        data = {
            "DNS1": dns1.strip(),
            "DNS2": dns2.strip(),
            "LeaseTimeInMinute": int(lease_minute_time),
            "DhcpProxyServer": "",
            "VlanInformation": "",
            "AvayaOption": "",
            "CallServerInformation": "",
        }
        self._request_with_retry("PUT", path, data)

    def add_dhcp_pool(self, range_name: str, start_ip: str, end_ip: str) -> None:
        range_id = self.get_ip_range_id_by_name(range_name)
        if range_id is None:
            raise LookupError(f"找不到 IpRangeId (RangeName={range_name})")

        data = {
            "IpRangeId": range_id,
            "StartIp": start_ip.strip(),
            "EndIp": end_ip.strip(),
            "PoolType": 0,
            "EnableStaticIpBlock": False,
            "EnableOnlyAssignDHCPStaticIPPolicy": False,
        }
        self._request_with_retry("POST", "/api/DhcpPools", data)

    def get_ip_range_id_by_name(self, range_name: str) -> int | None:
        resp = self._request_with_retry("GET", "/api/IpRanges/V4")
        items = resp.json()
        for item in items:
            if item.get("Name") == range_name:
                return item.get("Id")
        return None

    def get_network_id_by_name(self, network_name: str) -> int | None:
        resp = self._request_with_retry("POST", "/api/Networks/Query", {"take": 0})
        items = resp.json().get("Data", [])
        for item in items:
            if item.get("NetworkName") == network_name:
                return item.get("NetworkId")
        return None


class ImportCSVService:
    """負責產生範本 CSV 以及執行批次匯入 IP Range / DHCP。"""

    @staticmethod
    def write_sample_csv(target_path: str, log_cb: LogCallback | None = None) -> Path:
        path = Path(target_path.strip() or "IPRange.csv")
        if not path.is_absolute():
            path = get_runtime_base_dir() / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(SAMPLE_CSV_CONTENT, encoding="utf-8")
        if log_cb:
            log_cb("SUCCESS", f"已產生範本檔案: {path}")
        return path

    @staticmethod
    def _read_csv_rows(csv_path: str) -> List[List[str]]:
        path = Path(csv_path.strip())
        if not path.is_absolute() and not path.exists():
            alt_path = get_runtime_base_dir() / path
            if alt_path.exists():
                path = alt_path
        if not path.is_file():
            raise FileNotFoundError(f"找不到匯入 CSV 檔案: {csv_path}")

        rows: List[List[str]] = []
        with path.open(mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            for row in reader:
                if any(cell.strip() for cell in row):
                    rows.append([cell.strip() for cell in row])
        if len(rows) <= 1:
            raise ValueError("CSV 檔案內沒有可匯入的資料列（僅有標題或為空檔）。")
        return rows[1:]

    @classmethod
    def import_ip_ranges(
        cls,
        server_url: str,
        account: str,
        password: str,
        csv_path: str,
        log_cb: LogCallback | None = None,
        progress_cb: ProgressCallback | None = None,
    ) -> Tuple[int, int]:
        rows = cls._read_csv_rows(csv_path)
        total = len(rows)
        if log_cb:
            log_cb("INFO", f"正在連線至 {server_url} 驗證身分...")
        pwd_b64 = base64.b64encode(password.encode("utf-8"))
        client = AthenacWebAPIClient(server_url, account, pwd_b64)

        ok_count = 0
        fail_count = 0
        for idx, row in enumerate(rows, start=1):
            net_name = row[1] if len(row) > 1 else f"Row#{idx}"
            if progress_cb:
                progress_cb(idx - 1, total, f"正在匯入 IP Range: {net_name} ({idx}/{total})...")
            try:
                if len(row) < 5:
                    raise ValueError(f"欄位數量不足 (至少需要 5 欄，實際 {len(row)} 欄)")
                client.add_network(probe_id=row[0], network_name=row[1], vlan_id=row[2])
                client.add_range(manage_ip_cidr=row[3], gateway_ip=row[4], network_name=row[1])
                ok_count += 1
                if log_cb:
                    log_cb("SUCCESS", f"[{net_name}] 匯入 Network 與 IP Range 成功 ({row[3]})")
            except Exception as exc:
                fail_count += 1
                if log_cb:
                    log_cb("ERROR", f"[{net_name}] 匯入 IP Range 失敗: {exc}")
            if progress_cb:
                progress_cb(idx, total, f"IP Range 匯入進度 ({idx}/{total})")

        if log_cb:
            lvl = "SUCCESS" if fail_count == 0 else ("WARN" if ok_count > 0 else "ERROR")
            log_cb(lvl, f"Import IP Range 完成：成功 {ok_count} 筆 / 失敗 {fail_count} 筆。")
        return ok_count, fail_count

    @classmethod
    def import_dhcp(
        cls,
        server_url: str,
        account: str,
        password: str,
        csv_path: str,
        log_cb: LogCallback | None = None,
        progress_cb: ProgressCallback | None = None,
    ) -> Tuple[int, int]:
        rows = cls._read_csv_rows(csv_path)
        total = len(rows)
        if log_cb:
            log_cb("INFO", f"正在連線至 {server_url} 驗證身分...")
        pwd_b64 = base64.b64encode(password.encode("utf-8"))
        client = AthenacWebAPIClient(server_url, account, pwd_b64)

        ok_count = 0
        fail_count = 0
        for idx, row in enumerate(rows, start=1):
            net_name = row[1] if len(row) > 1 else f"Row#{idx}"
            if progress_cb:
                progress_cb(idx - 1, total, f"正在匯入 DHCP: {net_name} ({idx}/{total})...")
            try:
                if len(row) < 10:
                    raise ValueError(f"欄位數量不足 (至少需要 10 欄，實際 {len(row)} 欄)")
                range_name = str(ipaddress.ip_interface(row[3]).network)
                client.add_dns_by_network(
                    network_name=row[1],
                    dns1=row[5],
                    dns2=row[6],
                    lease_minute_time=int(row[7]),
                )
                client.add_dhcp_pool(range_name=range_name, start_ip=row[8], end_ip=row[9])
                ok_count += 1
                if log_cb:
                    log_cb("SUCCESS", f"[{net_name}] 匯入 DNS 與 DHCP Pool 成功 ({row[8]} ~ {row[9]})")
            except Exception as exc:
                fail_count += 1
                if log_cb:
                    log_cb("ERROR", f"[{net_name}] 匯入 DHCP 失敗: {exc}")
            if progress_cb:
                progress_cb(idx, total, f"DHCP 匯入進度 ({idx}/{total})")

        if log_cb:
            lvl = "SUCCESS" if fail_count == 0 else ("WARN" if ok_count > 0 else "ERROR")
            log_cb(lvl, f"Import DHCP 完成：成功 {ok_count} 筆 / 失敗 {fail_count} 筆。")
        return ok_count, fail_count
