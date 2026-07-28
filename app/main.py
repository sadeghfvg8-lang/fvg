"""
اسکنر زنده‌ی صرافی XT (بخش فیوچرز) برای الگوی «همپوشانی دو FVG متوالی روی ۵ کندل»
تایم‌فریم: ۱ ساعته (قابل تغییر با متغیر محیطی TIMEFRAME)

نحوه اجرا:
    python -m app.main

این برنامه دو کار رو همزمان انجام میده:
  1) لوپ اسکنر (توی یک thread پس‌زمینه) هر SCAN_INTERVAL_SECONDS ثانیه کل بازار
     فیوچرز XT رو اسکن می‌کنه، هشدار تلگرام میفرسته و نتیجه رو توی state.py ذخیره می‌کنه
  2) یک وب‌سرور (Flask) که همون نتایج رو به‌صورت یک داشبورد زنده نمایش میده
     (برای دیدن روی مرورگر، بدون نیاز به تلگرام)
"""
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Set

from . import config, state, telegram_notifier, xt_client
from .fvg_detector import PatternResult, detect

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("scanner")

# جلوگیری از اسپم تلگرام: (symbol, direction, candle5_open_time) -> ارسال شده یا نه
_sent_cache: Set[tuple] = set()


def _format_price(p: float) -> str:
    if p >= 100:
        return f"{p:,.2f}"
    if p >= 1:
        return f"{p:.4f}"
    return f"{p:.8f}".rstrip("0").rstrip(".")


def build_message(result: PatternResult, timeframe: str) -> str:
    direction_fa = "صعودی 🟢" if result.direction == "bullish" else "نزولی 🔴"
    symbol_display = result.symbol.upper().replace("_", "/")
    return (
        f"⚡️ <b>الگوی همپوشانی دو FVG (۵ کندلی)</b>\n"
        f"نماد: <b>{symbol_display}</b>\n"
        f"تایم‌فریم: {timeframe}\n"
        f"جهت: {direction_fa}\n"
        f"محدوده FVG اول: {_format_price(result.fvg1.low)} - {_format_price(result.fvg1.high)}\n"
        f"محدوده FVG دوم: {_format_price(result.fvg2.low)} - {_format_price(result.fvg2.high)}\n"
        f"محدوده همپوشانی: <b>{_format_price(result.overlap_low)} - {_format_price(result.overlap_high)}</b>\n"
        f"⏳ کندل پنجم هنوز بسته نشده (سیگنال زنده)"
    )


def _result_to_dashboard_dict(result: PatternResult) -> Dict:
    return {
        "symbol": result.symbol,
        "symbol_display": result.symbol.upper().replace("_", "/"),
        "direction": result.direction,
        "overlap_low": _format_price(result.overlap_low),
        "overlap_high": _format_price(result.overlap_high),
        "fvg1_low": _format_price(result.fvg1.low),
        "fvg1_high": _format_price(result.fvg1.high),
        "fvg2_low": _format_price(result.fvg2.low),
        "fvg2_high": _format_price(result.fvg2.high),
        "candle5_open_time": result.candle5_open_time,
    }


def scan_symbol(symbol: str) -> Optional[PatternResult]:
    try:
        candles = xt_client.get_klines(symbol, interval=config.TIMEFRAME, limit=6)
        if len(candles) < 5:
            return None

        last_candle = candles[-1]
        if not xt_client.is_last_candle_open(last_candle, config.TIMEFRAME):
            # کندل پنجم بسته شده -> طبق خواسته کاربر این حالت نباید گزارش بشه
            return None

        # دقیقاً ۵ کندل آخر رو برمیداریم؛ اگر لیمیت بیشتر از ۵ برگشته باشه
        # آخرین ۵ تا (که آخریشون کندل باز/در حال شکل‌گیریه) رو نگه میداریم.
        last_five = candles[-5:]
        return detect(symbol, last_five)
    except Exception:
        logger.exception("Error scanning symbol %s", symbol)
        return None


def run_single_scan() -> int:
    symbols = xt_client.get_tradeable_perpetual_symbols(config.CONTRACT_TYPE_FILTER)
    logger.info("Scanning %d futures symbols on XT (timeframe=%s)...", len(symbols), config.TIMEFRAME)
    state.scan_started(len(symbols))

    found = 0
    dashboard_matches: List[Dict] = []

    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as executor:
        future_map = {}
        for symbol in symbols:
            future_map[executor.submit(scan_symbol, symbol)] = symbol
            time.sleep(config.REQUEST_DELAY_SECONDS)

        for future in as_completed(future_map):
            symbol = future_map[future]
            result = future.result()
            if result is None:
                continue

            found += 1
            dashboard_matches.append(_result_to_dashboard_dict(result))

            cache_key = (result.symbol, result.direction, result.candle5_open_time)
            if config.DEDUPE_ALERTS and cache_key in _sent_cache:
                logger.info("Pattern for %s already alerted, skipping Telegram.", symbol)
                continue

            message = build_message(result, config.TIMEFRAME)
            logger.info("MATCH: %s", message.replace("\n", " | "))

            if telegram_notifier.is_configured():
                telegram_notifier.send_message(message)
            else:
                logger.warning(
                    "Telegram not configured — set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID env vars to get alerts."
                )

            _sent_cache.add(cache_key)

    state.scan_finished(dashboard_matches)
    logger.info("Scan complete. %d pattern(s) matched.", found)
    return found


def run_scanner_loop():
    logger.info("XT FVG Confluence Scanner starting...")
    logger.info(
        "Config: timeframe=%s, interval=%ss, contract_type=%s",
        config.TIMEFRAME,
        config.SCAN_INTERVAL_SECONDS,
        config.CONTRACT_TYPE_FILTER,
    )
    if not telegram_notifier.is_configured():
        logger.warning(
            "TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID تنظیم نشدن؛ فقط توی لاگ و داشبورد وب نتایج رو میبینی."
        )

    while True:
        try:
            run_single_scan()
        except Exception as exc:
            logger.exception("Scan cycle failed")
            state.scan_failed(str(exc))
        time.sleep(config.SCAN_INTERVAL_SECONDS)


def main():
    # لوپ اسکنر رو توی یک thread پس‌زمینه اجرا می‌کنیم تا وب‌سرور بتونه همزمان
    # روی همون پروسه، پورت اصلی رو برای داشبورد گوش بده (چیزی که Railway/سایت نیاز داره)
    scanner_thread = threading.Thread(target=run_scanner_loop, daemon=True)
    scanner_thread.start()

    from . import web  # ایمپورت دیرهنگام تا اگر flask نصب نبود، حداقل اسکنر خام کار کنه

    port = int(os.environ.get("PORT", "8080"))
    logger.info("Starting web dashboard on 0.0.0.0:%d ...", port)

    try:
        from waitress import serve

        serve(web.app, host="0.0.0.0", port=port)
    except ImportError:
        logger.warning("waitress not installed, falling back to Flask's dev server (not for heavy traffic).")
        web.app.run(host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
