"""
یک state ساده و thread-safe که بین لوپ اسکنر (که توی یک thread جدا اجرا میشه)
و وب‌سرور داشبورد به اشتراک گذاشته میشه.
"""
import threading
import time
from typing import Any, Dict, List

_lock = threading.Lock()

_state: Dict[str, Any] = {
    "started_at": time.time(),
    "last_scan_started_at": None,
    "last_scan_finished_at": None,
    "last_scan_duration_seconds": None,
    "symbols_scanned": 0,
    "last_error": None,
    "matches": [],  # لیست دیکشنری‌های آخرین الگوهای پیدا‌شده در آخرین اسکن
    "scan_count": 0,
}


def scan_started(symbol_count: int) -> None:
    with _lock:
        _state["last_scan_started_at"] = time.time()
        _state["symbols_scanned"] = symbol_count
        _state["last_error"] = None


def scan_finished(matches: List[Dict[str, Any]]) -> None:
    with _lock:
        now = time.time()
        started = _state["last_scan_started_at"] or now
        _state["last_scan_finished_at"] = now
        _state["last_scan_duration_seconds"] = round(now - started, 2)
        _state["matches"] = matches
        _state["scan_count"] += 1


def scan_failed(error_message: str) -> None:
    with _lock:
        _state["last_error"] = error_message


def get_snapshot() -> Dict[str, Any]:
    with _lock:
        return dict(_state)
