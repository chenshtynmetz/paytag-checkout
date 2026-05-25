import requests
from dataclasses import dataclass, field
from typing import Optional

BASE_URL = "http://localhost:8765"
TIMEOUT = 5


@dataclass
class ApiResult:
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class ApiClient:
    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url

    def get_info(self) -> ApiResult:
        try:
            r = requests.get(f"{self.base_url}/info", timeout=TIMEOUT)
            r.raise_for_status()
            return ApiResult(success=True, data=r.json())
        except requests.ConnectionError:
            return ApiResult(success=False, error="Cannot reach machine — connection refused")
        except requests.Timeout:
            return ApiResult(success=False, error="Cannot reach machine — request timed out")
        except Exception as e:
            return ApiResult(success=False, error=str(e))

    def get_items(self, transaction_number: str) -> ApiResult:
        try:
            r = requests.post(
                f"{self.base_url}/partner/GetItems",
                json={"TransactionNumber": transaction_number},
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            data = r.json()
            error_code = data.get("ErrorCode", 0)
            if error_code != 0:
                return ApiResult(success=False, error=f"ErrorCode {error_code}: {data.get('ErrorMessage', '')}", data=data)
            return ApiResult(success=True, data=data)
        except requests.ConnectionError:
            return ApiResult(success=False, error="Cannot reach machine — connection refused")
        except requests.Timeout:
            return ApiResult(success=False, error="Cannot reach machine — request timed out")
        except Exception as e:
            return ApiResult(success=False, error=str(e))

    def neutralize(self, transaction_number: str, items: list) -> ApiResult:
        payload = {
            "TransactionNumber": transaction_number,
            "Items": [{"Barcode": item["Barcode"], "RFID": item["RFID"]} for item in items],
        }
        try:
            r = requests.post(
                f"{self.base_url}/partner/Neutralize",
                json=payload,
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            data = r.json()
            error_code = data.get("ErrorCode", 0)
            # ErrorCode 17 = partial neutralization (not a total failure — inspect FailedRFItems)
            if error_code not in (0, 17):
                return ApiResult(success=False, error=f"ErrorCode {error_code}: {data.get('ErrorMessage', '')}", data=data)
            return ApiResult(success=True, data=data)
        except requests.ConnectionError:
            return ApiResult(success=False, error="Cannot reach machine — connection refused")
        except requests.Timeout:
            return ApiResult(success=False, error="Cannot reach machine — request timed out")
        except Exception as e:
            return ApiResult(success=False, error=str(e))
