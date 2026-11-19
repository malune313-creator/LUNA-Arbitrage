# LUNA — برنامه‌ی مهندسی و سیاست ادامه‌ی کار (۱۴ مرحله)

Status: draft برای تأیید
Date: 2026-11-20
Basis: `brief.md` (شاخه‌ی `docs/brief-nobitex-connectivity`)، مستند `PROJECT_MASTER_PLAN.md` و شاخه‌های `rebuild-v2` و `test/nobitex-live-connectivity`.

## سیاست کلی
- ترتیب ثابت: System Mapping → Research → Exploration → Evaluation → Requirements & Specification → Modeling → Architecture Design → Engineering → Validation → Problem Diagnosis & Resolution → Integration & System Testing → Optimization → Completion & Release → Monitoring & Maintenance → **Re-plan**.
- هر مرحله فقط وقتی «بسته» است که شواهد خروج آن در مخزن باشد (فایل، تست یا لاگ اجرا). وضعیت فقط یکی از این سه مقدار است: `COMPLETE AND TESTED`، `IMPLEMENTED BUT NOT VALIDATED`، `NOT IMPLEMENTED`.
- هیچ مرحله‌ای بدون مرحله‌ی قبلش بسته نمی‌شود، ولی یافته‌های مرحله‌ی بعد می‌توانند مرحله‌ی قبل را دوباره باز کنند.
- هیچ ادعای سودآوری یا پایداری بدون تست زنده‌ی طولانی و داده‌ی واقعی پذیرفته نیست.
- ایمنی: هیچ مسیر نوشتن روی صرافی (سفارش، لغو، برداشت)، هیچ کلید خصوصی، و هیچ LLM در تصمیم.

## مدل داده‌ی مشترک (تصمیم پیشنهادی)
- `OrderBookUpdate`: venue، symbol، timestamp_ms (صرافی)، received_ms (محلی)، bids/asks به صورت `(price, qty)` رشته‌ای، source (`rest` | `ws`)، stream_offset (اختیاری)، connection_epoch.
- قیمت و مقدار فقط Decimal یا رشته؛ هیچ float.

## ۱. System Mapping
**هدف:** نقشه‌ی بازیگران، جریان داده و مسیرهای خرابی.
- بازیگران: REST client، WS adapter (Centrifugo)، bridge (snapshot→stream)، supervisor، integrity monitor، graph/cycle finder، admission (cycle، constrained، risk)، paper execution، archive JSONL، API فقط‌خواندنی.
- جریان: REST snapshot → bridge → integrity → OrderBookUpdate → graph → cycle → admission → paper → archive/event.
- مسیرهای خرابی: قطع WS، snapshot قدیمی، skew زمانی، نماد غیرفعال، rate-limit، JSON نامعتبر، cross شدن order-book، تکرار یا خارج از ترتیب بودن offset.
- **شواهد خروج:** فایل `docs/SYSTEM_MAP.md` با نمودار جریان و جدول «خرابی → رفتار مورد انتظار → تست».
- **وضعیت فعلی:** نیمه‌کاره (بخش‌ها در شاخه‌ها پراکنده‌اند).

## ۲. Research
**هدف:** شواهد پروتکل و محدودیت‌ها.
- خواندن مستند رسمی Nobitex (REST orderbook، WS، rate limit، شرایط استفاده).
- **مسدود:** Q1 در brief. تا رسیدن این متن، هر عدد rate-limit فقط «برآورد» است.
- **شواهد خروج:** `docs/research/nobitex_protocol.md` با لینک و تاریخ دسترسی؛ هر ادعا یا sourced یا estimate.

## ۳. Exploration
**هدف:** ثبت گزینه‌ها و trade-off‌ها.
- گزینه‌ها (از brief): A ادغام، B ادامه‌ی شاخه‌ی تست، C بازنویسی از صفر.
- سؤال باز: Centrifugo SDK در مقابل پیاده‌سازی مستقیم پروتکل WS.
- **شواهد خروج:** جدول گزینه‌ها با معیار و دلیل رد هرکدام.

## ۴. Evaluation
**هدف:** امکان‌سنجی کل سیستم و معیارهای پذیرش.
- امتیازدهی S1 (داده‌ی trusted)، S2 (بازیابی)، S3 (API فقط‌خواندنی) با شواهد.
- بررسی ریسک «دو مدل داده‌ی ناسازگار» (K1) و «قطع فقط در adapter تست شده» (K2).
- **شواهد خروج:** بخش ارزیابی در `docs/EVALUATION.md` با تصمیم go / no-go برای هر فاز.

## ۵. Requirements & Specification
**هدف:** نیازمندی‌های قابل تست با ID.
- R1–R11 و AC1–AC8 از brief، بازبینی‌شده.
- اضافه: NFR برای تأخیر (مثلاً پردازش هر snapshot زیر X میلی‌ثانیه؛ عدد باید تعریف شود)، حافظه‌ی محدود برای archive، و سیاست retention.
- **شواهد خروج:** `docs/SPEC.md` با جدول ماتریس ردیابی (requirement → تست).

## ۶. Modeling
**هدف:** مدل ریاضی و داده.
- مدل order-book با تعریف «fresh» (فاصله‌ی زمانی مجاز، skew)، مدل conversion با fee، و مدل ریسک per-asset.
- کالیبراسیون با داده‌ی واقعی: فعلاً فقط نمونه‌ی ۱۰ تایی؛ کافی نیست.
- **شواهد خروج:** `docs/MODEL.md` با فرمول‌ها و مثال‌های عددی تست‌شده.

## ۷. Architecture Design
**هدف:** ساختار ماژول‌ها، lifecycle و جداسازی خطا.
- پیشنهاد: `src/luna/feeds/` (adapter, bridge, supervisor)، `src/luna/core/` (مدل، integrity)، `src/luna/api/` (فقط GET).
- lifecycle: `CREATED → STARTING → RUNNING → STOPPING → STOPPED` و `FAILED` (از ۱.۷).
- جداسازی: خطای WS نباید runtime را بدون snapshot تازه رها کند.
- **شواهد خروج:** `docs/ARCHITECTURE.md` با نمودار ماژول و قرارداد وابستگی (چه کسی به چه کسی می‌تواند وابسته باشد).

## ۸. Engineering
**هدف:** پیاده‌سازی ادغام (گزینه‌ی A).
- گام ۸.۱: یکی‌کردن مدل داده (`OrderBookUpdate`) و نگاشت REST و WS.
- گام ۸.۲: انتقال adapter WS و bridge به `src/luna/feeds/`.
- گام ۸.۳: یکی‌کردن integrity (یک منبع حقیقت).
- گام ۸.۴: `pyproject.toml` و ساختار پکیج؛ sync به `main` (گیت نیاز ۲.۲، و رفع K8).
- **شواهد خروج:** کامیت‌ها و PR با CI سبز.

## ۹. Validation
**هدف:** تست آفلاین کامل + تست زنده.
- تست آفلاین: AC1–AC7.
- تست زنده: probe ۱۰–۱۵ دقیقه‌ای (AC8) و تست قطع تعمدی با بازیابی.
- Soak: حداقل ۶ ساعت روی BTCIRT با گزارش offset و timestamp.
- **شواهد خروج:** لینک run های CI و گزارش soak در `docs/VALIDATION.md`.

## ۱۰. Problem Diagnosis & Resolution
**هدف:** ثبت خطاها و ریشه‌یابی.
- `docs/ISSUE_REGISTER.md` با ستون‌های: ID، علامت، ریشه، رفع، تست رگرسیون.
- هر باگ یافت‌شده در ۹ یا ۱۱ باید تست رگرسیون بگیرد.
- **شواهد خروج:** رجیستر بسته‌شده برای همه‌ی موارد باز بحرانی.

## ۱۱. Integration & System Testing
**هدف:** تست end-to-end: feed → scan → profitability → risk → paper → archive/replay.
- این مرحله الان **NOT IMPLEMENTED** است؛ هیچ تست یکپارچه‌ی کامل وجود ندارد.
- سناریوها: موفق، stale، skew، partial fill، رد شدن leg، عمق ناکافی، حداقل سایز، قطع WS، restart.
- **شواهد خروج:** تست یکپارچه سبز با همه‌ی سناریوها.

## ۱۲. Optimization
**هدف:** بنچمارک و پروفایل با بار واقعی.
- اندازه‌گیری: زمان پردازش هر snapshot، مصرف حافظه، اندازه‌ی archive در روز.
- بهینه‌سازی فقط با عدد؛ بدون حدس.
- **شواهد خروج:** `docs/BENCHMARKS.md` با اعداد قبل و بعد.

## ۱۳. Completion & Release
**هدف:** نسخه‌ی paper-only قابل نصب.
- نصب تمیز در Python 3.12 و 3.13، CI سبز، release notes، روش rollback.
- برچسب نسخه‌ی `v2.x-paper`.
- **وضعیت:** NOT IMPLEMENTED.

## ۱۴. Monitoring & Maintenance
**هدف:** مشاهده‌پذیری و نگهداری.
- metrics (تأخیر، شمارش offset، خطای WS)، alert، retention برای archive، runbook بازیابی.
- **وضعیت:** فقط health snapshot موجود است.

## ۱۵. Re-plan
پس از هر مرحله‌ی بسته‌شده یا در هر تغییری که معیار موفقیت را تغییر دهد، این سند بازبینی می‌شود:
- یافته‌های جدید از کدام مرحله؟
- کدام مرحله‌ی قبلی باید دوباره باز شود؟
- ترتیب مراحل بعدی تغییر می‌کند؟
- تاریخ و دلیل بازبینی ثبت شود.

## ترتیب اجرای پیشنهادی برای این چرخه
۱ → ۲ (Q1 را بگیر) → ۳ → ۴ → ۵ → ۶ → ۷ → ۸ → ۹ → ۱۰ → ۱۱ → ۱۲ → ۱۳ → ۱۴ → ۱۵.

## تصمیم‌های باز (باید پیش از شروع مرحله‌ی ۸ پاسخ داده شوند)
- Q1: مستند رسمی و ToS Nobitex.
- Q2: مبنا `rebuild-v2` (پیشنهاد: بله).
- Q3: API زودتر از موعد؟ (پیشنهاد: فقط contract).
- Q4: probe زنده روی VPS یا GitHub Actions کافی است؟
