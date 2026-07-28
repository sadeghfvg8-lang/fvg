# اسکنر الگوی همپوشانی دو FVG (صرافی XT - فیوچرز)

این برنامه به‌صورت زنده و پیوسته، **همه‌ی نمادهای فیوچرز (Perpetual) صرافی XT.com** رو
در تایم‌فریم **۱ ساعته** اسکن می‌کنه و وقتی الگوی زیر روی ۵ کندل آخر (که کندل پنجم
هنوز بسته نشده) تشکیل بشه، از طریق **ربات تلگرام** بهت خبر میده.

## الگو چیه؟

روی ۵ کندل متوالی (C1 تا C5):

- بین کندل ۱ و کندل ۳ یک FVG (Fair Value Gap) تشکیل میشه
- بین کندل ۳ و کندل ۵ یک FVG دیگه تشکیل میشه
- وقتی این دو ناحیه FVG با هم **همپوشانی (overlap)** داشته باشن (دقیقاً همون کادر
  سفیدی که توی تصویرت رسم کرده بودی)، الگو تایید میشه
- این الگو دقیقاً وقتی معنی داره که کندل ۳ نقش یک Pivot (سقف یا کف موقت) رو بازی
  کرده باشه - یعنی یکی از FVG ها صعودی و اون یکی نزولی باشه (توضیح ریاضی کامل توی
  فایل `app/fvg_detector.py` هست)
- برنامه فقط زمانی هشدار میده که **کندل پنجم هنوز بسته نشده** باشه (یعنی سیگنال زنده و تازه است)

این الگو هم توی روند صعودی و هم توی روند نزولی ممکنه شکل بگیره، دقیقاً همونطور که گفتی.

## منبع داده

همه داده‌ها مستقیم و **واقعی** از API عمومی صرافی XT.com (بخش فیوچرز) خونده میشن:

- لیست نمادهای فیوچرز: `GET https://fapi.xt.com/future/market/v3/public/symbol/list`
- کندل‌ها (Kline): `GET https://fapi.xt.com/future/market/v1/public/q/kline`

هیچ داده شبیه‌سازی‌شده‌ای استفاده نشده. نمادها فقط از بین قراردادهای **دائمی
(Perpetual) بخش فیوچرز XT** انتخاب میشن که در حال حاضر قابل معامله باشن
(`tradeSwitch=true`). چون XT صرفاً یک صرافی کریپتو هست، همه‌ی این نمادها کریپتو هستن.

## ساختار پروژه

```
app/
  config.py            تنظیمات (از env variables خونده میشه)
  xt_client.py          کلاینت واقعی API صرافی XT
  fvg_detector.py        منطق تشخیص الگو
  telegram_notifier.py   ارسال پیام به تلگرام
  main.py                لوپ اصلی برنامه (نقطه ورود)
requirements.txt
Procfile                 برای اجرا روی Railway
railway.json
.env.example
```

## دیدن نتایج توی مرورگر (داشبورد وب)

علاوه بر تلگرام، حالا یک داشبورد وب زنده هم داره. بعد از دیپلوی روی Railway:

1. برو توی سرویس `worker` (یا هر اسمی که بهش دادی) → تب **Settings** → بخش **Networking**
2. روی **Generate Domain** بزن (پورت رو دست نزن، همون پیش‌فرض یا مقداری که Railway پیشنهاد میده رو قبول کن -
   برنامه از env variable خودِ Railway به اسم `PORT` استفاده می‌کنه و خودش هندلش می‌کنه)
3. یک آدرس عمومی بهت میده (چیزی شبیه `xxx.up.railway.app`) - همونو باز کن

توی این صفحه می‌بینی:
- وضعیت لحظه‌ای اسکنر (چند نماد اسکن شده، آخرین اسکن کی بوده، چند دور اسکن انجام شده)
- جدول همه‌ی الگوهایی که همین الان زنده‌ان (کندل ۵ هنوز بسته نشده)، با جهت (صعودی/نزولی)،
  محدوده همپوشانی و محدوده هر دو FVG
- اگه خطایی توی اسکن پیش بیاد، همونجا هم نشون داده میشه

صفحه هر ۱۰ ثانیه خودش رو خودکار به‌روزرسانی می‌کنه، نیازی به رفرش دستی نیست.

## راه‌اندازی محلی (تست قبل از دیپلوی)

```bash
git clone <آدرس ریپوی گیت‌هابت>
cd xt-fvg-scanner
python -m venv venv
source venv/bin/activate   # ویندوز: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# مقادیر TELEGRAM_BOT_TOKEN و TELEGRAM_CHAT_ID رو توی .env پر کن
```

سپس متغیرهای محیطی رو export کن (یا از پکیج `python-dotenv` استفاده کن) و اجرا کن:

```bash
export $(cat .env | xargs)   # لینوکس/مک
python -m app.main
```

## گرفتن توکن و chat_id تلگرام

1. توی تلگرام به [@BotFather](https://t.me/BotFather) پیام بده و با دستور `/newbot`
   یک ربات جدید بساز. توکنی که میده رو کپی کن (`TELEGRAM_BOT_TOKEN`)
2. برای گرفتن `chat_id` خودت، به [@userinfobot](https://t.me/userinfobot) پیام بده
   یا یک پیام به ربات جدیدت بفرست و بعد این آدرس رو با توکن خودت باز کن:
   `https://api.telegram.org/bot<TOKEN>/getUpdates` و مقدار `chat.id` رو بردار

## دیپلوی روی گیت‌هاب + Railway

### ۱) آپلود روی گیت‌هاب

```bash
git init
git add .
git commit -m "XT FVG confluence scanner"
git branch -M main
git remote add origin <آدرس ریپوی گیت‌هابت>
git push -u origin main
```

### ۲) دیپلوی روی Railway

1. وارد [railway.app](https://railway.app) شو و یک پروژه جدید بساز
2. گزینه **Deploy from GitHub repo** رو انتخاب کن و ریپوی بالا رو وصل کن
3. Railway به‌صورت خودکار `railway.json` / `Procfile` رو تشخیص میده و
   دستور `python -m app.main` رو به عنوان worker اجرا می‌کنه
4. برو توی تب **Variables** پروژه‌ات روی Railway و متغیرهای زیر رو اضافه کن
   (حداقل این دوتا لازمن، بقیه اختیاری‌ان و مقدار پیش‌فرض دارن):
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - (اختیاری) `SCAN_INTERVAL_SECONDS`, `TIMEFRAME`, `CONTRACT_TYPE_FILTER`, ...
5. Deploy کن و لاگ‌ها رو توی تب Deployments/Logs ببین - وقتی پیام
   `XT FVG Confluence Scanner starting...` رو دیدی یعنی روشنه

## تنظیمات قابل تغییر (Environment Variables)

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `TIMEFRAME` | `1h` | تایم‌فریم اسکن (طبق درخواستت ۱ ساعته) |
| `SCAN_INTERVAL_SECONDS` | `60` | هر چند ثانیه یک دور کامل بازار اسکن بشه |
| `CONTRACT_TYPE_FILTER` | `PERPETUAL` | فقط قراردادهای دائمی اسکن بشن |
| `REQUEST_DELAY_SECONDS` | `0.15` | فاصله بین درخواست هر نماد (جلوگیری از rate limit) |
| `MAX_WORKERS` | `8` | تعداد thread همزمان برای سرعت بیشتر اسکن |
| `DEDUPE_ALERTS` | `true` | برای هر (نماد، جهت، کندل۵) فقط یک بار پیام بفرسته |
| `TELEGRAM_BOT_TOKEN` | - | توکن ربات تلگرام |
| `TELEGRAM_CHAT_ID` | - | آیدی چت مقصد |

## نکات مهم

- چون XT ممکنه محدودیت تعداد درخواست (Rate Limit) داشته باشه، اگه تعداد نمادهای
  فیوچرزش خیلی زیاد بود و با خطای rate limit مواجه شدی، مقدار
  `REQUEST_DELAY_SECONDS` رو بیشتر یا `MAX_WORKERS` رو کمتر کن.
- این ابزار صرفاً یک **اسکنر تکنیکال** هست و هیچ توصیه مالی یا سیگنال معاملاتی قطعی
  محسوب نمیشه؛ تصمیم نهایی معامله همیشه با خودته.
