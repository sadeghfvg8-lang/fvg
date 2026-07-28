"""
تنظیمات برنامه - همه از طریق متغیرهای محیطی (Environment Variables) خونده میشن
تا در Railway بشه راحت مقداردهی کرد بدون تغییر کد.
"""
import os


def _get_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


# ---- XT.com Futures API ----
XT_BASE_URL = os.getenv("XT_BASE_URL", "https://fapi.xt.com")

# تایم‌فریم اسکن - طبق درخواست کاربر: ۱ ساعته
TIMEFRAME = os.getenv("TIMEFRAME", "1h")

# فقط قراردادهای دائمی (PERPETUAL) در بخش فیوچرز اسکن بشن
CONTRACT_TYPE_FILTER = os.getenv("CONTRACT_TYPE_FILTER", "PERPETUAL")

# هر چند ثانیه یک‌بار کل بازار اسکن بشه
SCAN_INTERVAL_SECONDS = int(os.getenv("SCAN_INTERVAL_SECONDS", "60"))

# چند ثانیه بین درخواست هر نماد به نماد بعدی صبر کنیم تا به Rate Limit نخوریم
REQUEST_DELAY_SECONDS = float(os.getenv("REQUEST_DELAY_SECONDS", "0.15"))

# چند نماد به‌صورت همزمان (thread) پردازش بشن
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "8"))

# ---- Telegram ----
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# اگه True باشه، به ازای هر نماد+الگو فقط یک بار در طول عمر همون کندل ۵ام پیام میفرسته
# (تا اسپم نشه توی تلگرام با هر بار اسکن)
DEDUPE_ALERTS = _get_bool("DEDUPE_ALERTS", True)

# سطح لاگ
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
