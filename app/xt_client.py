"""
کلاینت واقعی برای API عمومی صرافی XT.com - بخش فیوچرز (fapi.xt.com)
هیچ داده‌ای شبیه‌سازی نمیشه؛ همه چیز مستقیم از اندپوینت‌های رسمی XT خونده میشه.

مستندات استفاده‌شده:
- لیست نمادهای فیوچرز:  GET /future/market/v3/public/symbol/list
- کندل (Kline):          GET /future/market/v1/public/q/kline
"""
import logging
import time
from typing import Any, Dict, List, Optional

import requests

from . import config

logger = logging.getLogger("xt_client")

_SESSION = requests.Session()
_SESSION.headers.update({"Content-Type": "application/x-www-form-urlencoded"})


class XTApiError(Exception):
    pass


def _request(path: str, params: Optional[Dict[str, Any]] = None, timeout: int = 15) -> Any:
    url = f"{config.XT_BASE_URL}{path}"
    resp = _SESSION.get(url, params=params, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    # اندپوینت symbol/list مستقیم یک لیست برمیگردونه ولی برخی اندپوینت‌ها
    # داخل کلید result قرار دارن؛ هر دو حالت رو پوشش میدیم.
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        return_code = data.get("returnCode")
        if return_code not in (0, None):
            err = data.get("error") or {}
            raise XTApiError(f"XT API error on {path}: {err} (raw={data})")
        if "result" in data:
            return data["result"]
        return data

    return data


def _find_symbol_list(node: Any, _depth: int = 0) -> Optional[List[Dict[str, Any]]]:
    """
    بعضی اندپوینت‌های XT به‌جای برگردوندن مستقیم یک لیست، اون رو داخل یک یا چند
    لایه dict (مثل {"list": [...]}  یا  {"symbols": [...]}  یا  {"data": {"list": [...]}})
    میپیچن. این تابع به‌صورت بازگشتی دنبال اولین لیستی می‌گرده که آیتم‌هاش dict هستن
    و کلید "symbol" دارن (یعنی واقعاً لیست نمادها هست، نه یک لیست دیگه).
    """
    if _depth > 4:
        return None
    if isinstance(node, list):
        if node and isinstance(node[0], dict) and "symbol" in node[0]:
            return node
        return None
    if isinstance(node, dict):
        # اول کلیدهای رایج رو با اولویت چک می‌کنیم
        for key in ("list", "symbols", "data", "rows", "items", "result"):
            if key in node:
                found = _find_symbol_list(node[key], _depth + 1)
                if found is not None:
                    return found
        # بعد کل بقیه کلیدها رو هم امتحان می‌کنیم
        for value in node.values():
            found = _find_symbol_list(value, _depth + 1)
            if found is not None:
                return found
    return None


def get_futures_symbols() -> List[Dict[str, Any]]:
    """
    کل نمادهای قابل معامله در بخش فیوچرز XT رو برمیگردونه (خام).
    """
    result = _request("/future/market/v3/public/symbol/list")

    if isinstance(result, list):
        return result

    symbol_list = _find_symbol_list(result)
    if symbol_list is not None:
        return symbol_list

    keys_info = list(result.keys()) if isinstance(result, dict) else type(result)
    raise XTApiError(
        f"Unexpected symbol list response shape: {type(result)}; top-level keys/type={keys_info}"
    )


def get_tradeable_perpetual_symbols(contract_type: str = "PERPETUAL") -> List[str]:
    """
    فقط نمادهایی که:
    - در بخش فیوچرز صرافی XT هستن (همه‌شون کریپتو هستن، چون XT فقط کریپتو داره)
    - قابل معامله‌ان (tradeSwitch = true)
    - نوع قرارداد دائمی (PERPETUAL) هستن، مگه اینکه کاربر چیز دیگه‌ای خواسته باشه
    رو به صورت لیست رشته (مثل btc_usdt) برمیگردونه.
    """
    raw = get_futures_symbols()
    symbols: List[str] = []
    for item in raw:
        try:
            symbol = item.get("symbol")
            if not symbol:
                continue
            trade_switch = item.get("tradeSwitch", False)
            state = item.get("state")
            item_contract_type = (item.get("contractType") or "").upper()

            if not trade_switch:
                continue
            # state == 1 یعنی نماد فعال/در حال معامله است (بر اساس رفتار عمومی API صرافی‌ها)
            if state is not None and state not in (1,):
                continue
            if contract_type and item_contract_type and item_contract_type != contract_type.upper():
                continue

            symbols.append(symbol)
        except Exception:
            logger.exception("Failed parsing symbol item: %s", item)
            continue

    # حذف موارد تکراری با حفظ ترتیب
    seen = set()
    unique_symbols = []
    for s in symbols:
        if s not in seen:
            seen.add(s)
            unique_symbols.append(s)
    return unique_symbols


def _find_kline_list(node: Any, _depth: int = 0) -> Optional[List[Dict[str, Any]]]:
    if _depth > 4:
        return None
    if isinstance(node, list):
        if node and isinstance(node[0], dict) and "t" in node[0] and "o" in node[0]:
            return node
        return None
    if isinstance(node, dict):
        for key in ("list", "klines", "data", "rows", "items", "result"):
            if key in node:
                found = _find_kline_list(node[key], _depth + 1)
                if found is not None:
                    return found
        for value in node.values():
            found = _find_kline_list(value, _depth + 1)
            if found is not None:
                return found
    return None


def get_klines(symbol: str, interval: str = "1h", limit: int = 6) -> List[Dict[str, Any]]:
    """
    کندل‌های واقعی یک نماد رو از XT میگیره. کندل آخر معمولاً همون کندلیه که
    هنوز بسته نشده (در حال شکل‌گیریه).
    خروجی مرتب‌شده از قدیم به جدید هست: [کندل قدیمی‌تر ... کندل جدیدتر]
    هر آیتم: {t, o, h, l, c, v}
    """
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    result = _request("/future/market/v1/public/q/kline", params=params)

    if isinstance(result, list):
        kline_list = result
    else:
        kline_list = _find_kline_list(result)

    if kline_list is None:
        keys_info = list(result.keys()) if isinstance(result, dict) else type(result)
        raise XTApiError(
            f"Unexpected kline response shape for {symbol}: {type(result)}; top-level keys/type={keys_info}"
        )

    candles = []
    for item in kline_list:
        candles.append(
            {
                "t": int(item.get("t", 0)),
                "o": float(item.get("o", 0)),
                "h": float(item.get("h", 0)),
                "l": float(item.get("l", 0)),
                "c": float(item.get("c", 0)),
                "v": float(item.get("v", 0)),
            }
        )
    # مطمئن میشیم که از قدیم به جدید مرتب هست
    candles.sort(key=lambda x: x["t"])
    return candles


INTERVAL_TO_MS = {
    "1m": 60_000,
    "5m": 5 * 60_000,
    "15m": 15 * 60_000,
    "30m": 30 * 60_000,
    "1h": 60 * 60_000,
    "4h": 4 * 60 * 60_000,
    "1d": 24 * 60 * 60_000,
    "1w": 7 * 24 * 60 * 60_000,
}


def is_last_candle_open(last_candle: Dict[str, Any], interval: str) -> bool:
    """
    بررسی می‌کنه که آیا آخرین کندل دریافتی هنوز بسته نشده (کندل در حال شکل‌گیری/کندل پنجم).
    منطق: زمان شروع کندل + طول تایم‌فریم > زمان فعلی  =>  کندل هنوز باز است.
    """
    interval_ms = INTERVAL_TO_MS.get(interval)
    if not interval_ms:
        return False
    now_ms = int(time.time() * 1000)
    candle_close_time = last_candle["t"] + interval_ms
    return now_ms < candle_close_time
