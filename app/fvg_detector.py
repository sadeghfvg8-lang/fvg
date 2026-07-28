"""
تشخیص الگوی «همپوشانی دو FVG متوالی» روی ۵ کندل:

کندل‌ها: C1, C2, C3, C4, C5   (C5 = کندل در حال شکل‌گیری / هنوز بسته نشده)

FVG اول:  بین C1 و C3 (با فاصله از C2) ساخته میشه
FVG دوم:  بین C3 و C5 (با فاصله از C4) ساخته میشه

FVG صعودی (Bullish):  low(right) > high(left)   ->  ناحیه خالی = [high(left), low(right)]
FVG نزولی (Bearish):  high(right) < low(left)   ->  ناحیه خالی = [high(right), low(left)]

نکته‌ی مهم ریاضی: چون high(C3) >= low(C3) همیشه برقراره، اگر FVG اول و FVG دوم
هر دو هم‌جهت باشن (هر دو صعودی یا هر دو نزولی)، دو ناحیه‌شون حداکثر همدیگه رو لمس
می‌کنن ولی هرگز واقعاً با هم overlap واقعی (تداخل) ندارن. یه overlap واقعی فقط وقتی
اتفاق می‌افته که:

  - FVG اول نزولی و FVG دوم صعودی باشه (کندل ۳ به عنوان کف/Low Pivot عمل کرده و
    قیمت از پایینش برگشته بالا)  -> سیگنال صعودی
  - FVG اول صعودی و FVG دوم نزولی باشه (کندل ۳ به عنوان سقف/High Pivot عمل کرده و
    قیمت از بالاش برگشته پایین)  -> سیگنال نزولی

الگو زمانی تایید میشه که:
1) FVG اول و FVG دوم در جهت مخالف هم باشن (دقیقاً همون چیزی که باعث overlap واقعی میشه)
2) دو ناحیه FVG واقعاً با هم همپوشانی (overlap) داشته باشن
3) کندل پنجم هنوز بسته نشده باشه (شرط اصلی کاربر برای سیگنال زنده)
"""
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class FVGZone:
    low: float
    high: float
    direction: str  # "bullish" or "bearish"


@dataclass
class PatternResult:
    symbol: str
    direction: str  # "bullish" or "bearish"
    fvg1: FVGZone
    fvg2: FVGZone
    overlap_low: float
    overlap_high: float
    candle5_open_time: int


def _compute_fvg(left: dict, right: dict) -> Optional[FVGZone]:
    if right["l"] > left["h"]:
        return FVGZone(low=left["h"], high=right["l"], direction="bullish")
    if right["h"] < left["l"]:
        return FVGZone(low=right["h"], high=left["l"], direction="bearish")
    return None


def _overlap(zone1: FVGZone, zone2: FVGZone):
    lo = max(zone1.low, zone2.low)
    hi = min(zone1.high, zone2.high)
    if lo < hi:
        return lo, hi
    return None


def detect(symbol: str, candles: List[dict]) -> Optional[PatternResult]:
    """
    candles باید دقیقاً ۵ کندل باشه، مرتب از قدیم به جدید:
    [C1, C2, C3, C4, C5]
    """
    if len(candles) != 5:
        return None

    c1, c2, c3, c4, c5 = candles

    fvg1 = _compute_fvg(c1, c3)
    if fvg1 is None:
        return None

    fvg2 = _compute_fvg(c3, c5)
    if fvg2 is None:
        return None

    # فقط جهت مخالف باعث تداخل واقعی بین دو ناحیه FVG میشه (توضیح کامل در docstring بالا)
    if fvg1.direction == fvg2.direction:
        return None

    overlap = _overlap(fvg1, fvg2)
    if overlap is None:
        return None

    overlap_low, overlap_high = overlap

    # fvg1 نزولی + fvg2 صعودی  =>  کندل۳ کف بوده و قیمت برگشته بالا  => سیگنال صعودی
    # fvg1 صعودی + fvg2 نزولی  =>  کندل۳ سقف بوده و قیمت برگشته پایین => سیگنال نزولی
    overall_direction = "bullish" if fvg1.direction == "bearish" else "bearish"

    return PatternResult(
        symbol=symbol,
        direction=overall_direction,
        fvg1=fvg1,
        fvg2=fvg2,
        overlap_low=overlap_low,
        overlap_high=overlap_high,
        candle5_open_time=c5["t"],
    )
