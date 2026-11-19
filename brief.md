# Project Brief: LUNA — لایه اتصال Nobitex (REST + WebSocket عمومی) و API فقط‌خواندنی

Status: ready for orchestrator (با دو تصمیم باز در بخش ۱۰)
Date: 2026-11-20
Language: فارسی (اصطلاحات فنی، شناسه‌ها و نام فایل‌ها بدون تغییر)

## 1. مسئله و کاربران
- مسئله: سیستم LUNA برای تحقیق و paper-trading آربیتراژ داخل صرافی Nobitex به داده‌ی order-book عمومی، پایدار و دارای trust مشخص نیاز دارد. الان این داده در سه جای مختلف ریپو هست و یکپارچه نیست؛ و API فقط‌خواندنی برای مشاهده‌ی وضعیت وجود ندارد.
- کاربر: خود دارویش (توسعه‌دهنده و اپراتور پژوهشی). بازار: بدون مشتری بیرونی.
- روش فعلی: سه شاخه‌ی جدا:
  - `rebuild-v2`: پکیج `src/luna` (مدل‌ها، cycle، risk، paper)، و REST adapter بدون WebSocket. (`src/luna/nobitex_rest.py`، `docs/v2/NOBITEX_REST_ADAPTER.md`)
  - `test/nobitex-live-connectivity`: WebSocket زنده با Centrifugo، bridge مربوط به snapshot → stream، supervisor، و CI که REST و WS را در GitHub Actions روی `BTCIRT` تست کرده. (`tools/nobitex_adapter.py`، `tools/nobitex_feed_bridge.py`، `docs/NOBITEX_ADAPTER_STATUS.md`)
  - `main`: فقط مستندات و CI خراب (بدون `src` و `pyproject.toml`).

## 2. Frame
- معیارهای موفقیت (پیشنهادی، با منبع: مستندات پروژه):
  - S1: هر snapshot پذیرفته‌شده از REST و stream WebSocket، قبل از ورود به pipeline، از نظر timestamp، سورت و uncrossed بودن بررسی شده باشد (مبنا: `NOBITEX_ADAPTER_STATUS.md`). هدف: ۰ پذیرش داده‌ی ناسازگار در تست.
  - S2: پس از قطع اتصال WS، runtime بدون مداخله‌ی دستی snapshot تازه بگیرد، epoch را افزایش دهد و دوباره به حالت trusted برگردد (مبنا: گزارش `bounded runtime integration` در همان سند). هدف پیشنهادی: بازیابی کامل در کمتر از ۶۰ ثانیه (پیشنهاد، نه منبع).
  - S3: API فقط‌خواندنی وضعیت feed، شمارنده‌ها و آخرین خطا را بدهد و هیچ endpoint نوشتن/سفارش نداشته باشد (مبنا: الزام پروژه).
- محدودیت‌ها:
  - فقط داده‌ی عمومی؛ هیچ کلید، کانال خصوصی یا endpoint حساب.
  - Decimal برای همه‌ی محاسبات پولی؛ قیمت و مقدار به‌صورت string وارد می‌شوند.
  - نسخه‌ی Python: ۳.۱۲ و ۳.۱۳ (طبق CI).
  - هیچ LLM در تصمیم معاملاتی نیست.
- خارج از scope:
  - اجرای سفارش (هر نوع)، برداشت، cross-exchange، صرافی‌های دیگر (Bitpin و غیره) در این فاز.
  - داشبورد کامل (فقط API پایه).
  - ادعای سودآوری.
- فرض‌ها:
  - منظور از «اتصال» داده‌ی عمومی است (با توجه به قوانین پروژه). اگر منظور چیز دیگری است، این بخش باطل می‌شود.
  - BTCIRT به‌عنوان نماد اولیه؛ بقیه‌ی نمادها در allowlist (طبق ۱.۷).
  - API فقط‌خواندنی بعد از پایداری runtime ساخته می‌شود؛ ترتیب گام‌ها در مستندات پروژه حفظ می‌شود (بخش ۱۰).

## 3. Landscape
| Name | Link | Category | Relevant capabilities | Pricing | License/terms | Known limitations | Last update |
|------|------|----------|-----------------------|---------|---------------|-------------------|-------------|
| nobitex/docs-api | https://github.com/nobitex/docs-api | مستند رسمی (ریپو) | لینک به مستند رسمی | رایگان | در ریپو مشخص نشد | صفحه‌ی ریپو به apidocs.nobitex.ir ارجاع می‌دهد؛ آن دامنه در این جلسه قابل دسترسی نبود | نامشخص |
| nobitex-peach | https://pypi.org/project/nobitex-peach/ | کتابخانه‌ی غیررسمی (DIY) | کلاینت Python برای Nobitex | رایگان | در این جلسه بررسی نشد | غیررسمی؛ ارزش اتکا برای تولید ندارد | نامشخص |
| Centrifugo (پروتکل WS) | پروتکل مورد استفاده‌ی `ws.nobitex.ir` | سرویس/پروتکل | اشتراک کانال عمومی `public:orderbook-BTCIRT` | - | - | SDK Centrifuge در reconnect داخلی رفتارهایی دارد که هنوز کاملاً اثبات نشده (`STATUS` بخش reconnect) | - |
| کدهای داخلی Bitpin | در ریپو `tools/bitpin_adapter.py` | DIY داخلی | ساختار مشابه adapter | - | - | خارج از scope این فاز | - |

Scan coverage: ۴ ورودی. این اسکن کامل بازار نیست؛ تصمیم اصلی درباره‌ی یکپارچه‌سازی کد داخلی است، نه انتخاب محصول. جستجو برای ابزارهای جایگزین Nobitex انجام نشد چون ارزشی برای این تصمیم ندارد.
Notes on what was not found: مستند رسمی WebSocket و محدودیت نرخ (rate limit) در این جلسه از مسیر مجاز قابل خواندن نبود؛ مقادیر آن‌ها از کد و CI داخلی گرفته شده و هنوز با مستند رسمی تطبیق داده نشده‌اند.

## 4. Gaps و weaknesses
| ID | Finding | Type | Evidence | Strength |
|----|---------|------|----------|----------|
| G1 | REST adapter در `rebuild-v2` WebSocket، retry، rate-limit و metadata ندارد | gap | `docs/v2/NOBITEX_REST_ADAPTER.md` | strong (در سند خود نوشته شده) |
| G2 | کد WS فقط روی BTCIRT در CI تست شده | gap | `NOBITEX_ADAPTER_STATUS.md` بخش Verified | strong |
| G3 | bridge WS فقط در سطح adapter تست شده و orchestration زنده ندارد | gap | همان سند، بخش Trust bridge | strong |
| G4 | Fossil/delta mode عمداً غیرفعال است | weakness | همان سند | strong |
| G5 | دو شاخه‌ی کد موازی: ساختار `luna` و `core_market_data` ناسازگار | risk | بررسی شاخه‌ها | strong |
| G6 | `main` بدون `src` و `pyproject`؛ CI سبز نیست | risk | `.github/workflows/ci.yml` و ساختار `main` | strong |
| G7 | probe زنده فقط یک بار اجرا شده (۱۰ انتشار پشت سر هم) | risk | `NOBITEX_ADAPTER_STATUS.md` | strong |

## 5. Requirements
### Functional
- R1: گرفتن snapshot order-book عمومی از REST برای نماد پیکربندی‌شده (`GET /v3/orderbook/{SYMBOL}`).
- R2: اشتراک WebSocket عمومی `public:orderbook-{SYMBOL}` و تبدیل به `OrderBookUpdate` یکسان.
- R3: bridge: REST snapshot + اولین انتشار کامل WS، با بررسی monotonicity و content برای timestamp مساوی.
- R4: بازیابی پس از قطع: تخریب وضعیت، snapshot تازه، epoch+1، اشتراک جدید.
- R5: allowlist نماد؛ نماد ناشناخته یا غیرفعال، fail-closed.
- R6: API فقط‌خواندنی: `GET /health` (وضعیت lifecycle، epoch، آخرین خطا، شمارنده‌ها) و `GET /feeds/{symbol}` (آخرین snapshot با timestamp و منبع).

### Non-functional
- R7: هیچ کلید، token یا درخواست خصوصی در کد، لاگ یا fixture.
- R8: قیمت و مقدار فقط Decimal یا string؛ هیچ float.
- R9: API فقط GET؛ هیچ مسیر POST/PUT/DELETE برای سفارش.
- R10: timeout برای REST و WS؛ هیچ حلقه‌ی بی‌پایان بدون backoff.
- R11: قبل از هر تغییر، CI روی `main` باید سبز باشد (گیت انتشار).

### Acceptance criteria
- AC1 (R1): نماد نامعتبر ⇒ خطای ValueError؛ پاسخ HTTP غیر ۲۰۰ ⇒ `NobitexRestError`. تست آفلاین.
- AC2 (R2): اولین publication WS با timestamp کمتر از snapshot REST ⇒ رد. تست آفلاین.
- AC3 (R4): یک قطع تزریق‌شده ⇒ epoch از ۱ به ۲ می‌رسد و snapshot جدید گرفته می‌شود. تست آفلاین.
- AC4 (R5): نماد خارج از allowlist ⇒ رد قبل از اتصال.
- AC5 (R6): `GET /health` بدون کلید ۲۰۰ می‌دهد؛ هیچ مسیر non-GET ثبت نشده (تست route inventory).
- AC6 (R7): اسکن `git grep` روی کلیدهای رایج (`api_key`, `token`, `secret`) بدون نتیجه.
- AC7 (R11): CI روی `main` سبز است و نسخه‌ی تست‌شده همان commit است.
- AC8 (live): probe زنده ۱۰–۱۵ دقیقه‌ای بدون نقض timestamp یا offset، و یک قطع تعمدی با بازیابی موفق (مبنا: گام بعدی در `NOBITEX_ADAPTER_STATUS.md`).

## 6. Data sources
| ID | Provider / dataset | Provides | Freshness and depth | Cost and limits | License for this use | Fallback |
|----|--------------------|----------|---------------------|-----------------|----------------------|----------|
| D1 | Nobitex REST `https://apiv2.nobitex.ir/v3/orderbook/{SYMBOL}` | snapshot عمق order-book | زمان دریافت محلی (`clock_ms`) و timestamp صرافی؛ عمق کامل | عمومی و بدون کلید؛ محدودیت نرخ در مستند رسمی نامشخص (باید کنترل شود) | مستند رسمی را باید خواند؛ استفاده‌ی تحقیقاتی و paper ادعای ممنوعیت ندارد، ولی تأیید نشده | بعدی: snapshot WS در صورت ناموفق بودن REST |
| D2 | Nobitex WS `wss://ws.nobitex.ir/connection/websocket` (Centrifugo) کانال `public:orderbook-{SYMBOL}` | انتشار کامل order-book با `stream_offset` | لحظه‌ای؛ sequence ها در نمونه‌ی ۱۰ تایی بدون regression | بدون کلید؛ محدودیت اتصال نامشخص | مثل D1؛ باید در مستند رسمی تأیید شود | REST polling با budget |
| D3 | `rebuild-v2`'s request budget (`request_budget.py`) | کنترل نرخ REST داخلی | - | محدود به تنظیمات ما | کد داخلی | - |

یادداشت: D1 و D2 از کد و CI داخلی شناخته شده‌اند، نه از مستند رسمی که در این جلسه قابل دسترسی نبود. قبل از تولید، باید مستند رسمی خوانده و محدودیت‌ها ثبت شوند (بخش ۱۰، سؤال Q1).

## 7. Design options

### Option A: ادغام مستقیم شاخه‌ها (`rebuild-v2` + WS از `test/nobitex-live-connectivity`)
- Architecture: پکیج `src/luna` به‌عنوان هسته‌ی مدل؛ adapter WS و bridge از شاخه‌ی تست به `src/luna/feeds/` منتقل شوند و به مدل `OrderBookUpdate` مشترک نگاشت شوند.
- Reuses: `orderbook.py`، `nobitex_rest.py`، `request_budget.py` از `rebuild-v2`؛ `nobitex_adapter.py`، `nobitex_feed_bridge.py` و `integrity` از شاخه‌ی تست.
- Addresses: G1، G2، G3، G5.
- Scores:
  - S1 (داده‌ی trusted): 4؛ دو منطق integrity وجود دارد و باید یکی شود.
  - S2 (بازیابی): 3؛ bridge موجود است ولی orchestration زنده نیست.
  - S3 (API): 4؛ API روی `src/luna` ساخته می‌شود.
  - هزینه‌ی ادغام: 3؛ دو نوع `OrderBookUpdate` وجود دارد.
- Main risk and cost driver: ادغام دو مدل داده و دو سیستم integrity؛ ریسک تعارض.

### Option B: ادامه‌ی شاخه‌ی تست و ساخت API روی آن
- Architecture: همان `core_market_data` و `tools/`، API FastAPI روی آن.
- Reuses: کد WS و CI زنده، supervisor.
- Addresses: G2، G3، G4 (ولی G5 حل نمی‌شود).
- Scores:
  - S1: 4 (تست زنده و integrity موجود است).
  - S2: 4 (supervisor و reconnect ثبت شده).
  - S3: 2 (ساختار `src/luna` را نادیده می‌گیرد و مدل‌های admission/risk را دور می‌زند).
  - هزینه‌ی بعدی: 2 (پیاده‌سازی risk و pipeline دوباره لازم است).
- Main risk: دور زدن هسته‌ی `luna` که ۱.۰–۱.۷ روی آن ساخته شده.

### Option C: بازنویسی یک adapter تازه روی `main`
- Architecture: ساخت `src/luna` از صفر روی `main` با REST و WS.
- Reuses: فقط مستندات.
- Addresses: G6؛ G1–G3 با هزینه‌ی بالا.
- Scores:
  - S1: 2 (تکرار تست‌های موجود).
  - S2: 2.
  - S3: 3.
  - هزینه: 1 (بیشتر از همه).
- Main risk: هدر زدن کار موجود و تأخیر طولانی.

### Chosen option and reason
**Option A.** بیشترین پوشش معیارها را با کمترین بازنویسی دارد: هسته‌ی `luna` حفظ می‌شود، کد WS زنده‌ی تست‌شده وارد می‌شود، و API روی مدل مشترک ساخته می‌شود.

### Rejected options and reasons
- B: API را روی ساختار جایگزِ `luna` می‌سازد و ریسک پیاده‌سازی دوباره‌ی admission و risk را دارد.
- C: کار موجود را دور می‌زند بدون دلیل فنی کافی.

### Creative bet (if any) and the evidence that would confirm or kill it
- Bet: یک `OrderBookUpdate` واحد برای REST و WS با `source` و `stream_offset`، و یک integrity monitor مشترک.
- تأیید: تست‌های آفلاین هر دو منبع روی یک fixture پاس شوند و probe زنده ۱۰ دقیقه‌ای بدون regression.
- رد: اگر sequence در WS با REST قابل مقایسه نباشد یا Centrifugo offset دوباره از ترتیب خارج شود، مدل باید دو نوع جدا بماند.

## 8. Infrastructure and skills

### Infrastructure
| Item | Purpose | Linked requirement | Monthly cost estimate (basis) |
|------|---------|--------------------|-------------------------------|
| GitHub Actions (public probe + CI) | تست و probe زنده | R11, AC7, AC8 | صفر تا چند دلار (برآورد؛ بر اساس استفاده‌ی فعلی ریپوی خصوصی) |
| یک VPS کوچک برای اجرای runtime پیوسته | اجرای collector و API | R4, R6 | ۵ تا ۱۵ دلار (برآورد؛ بازار VPS کوچک) |
| Secrets store (فقط اگر کلید آینده لازم شد) | مدیریت کلید | R7 | صفر (چون فعلاً کلید نداریم) |

### Skills needed
| Discipline | Linked requirement or component | Why it cannot be covered by another discipline |
|------------|---------------------------------|-----------------------------------------------|
| Python async و شبکه (WebSocket، Centrifugo) | R2، R4، D2 | نیاز به مهارت پروتکل و lifecycle اتصال |
| مدل داده‌ی مالی و Decimal | R8، S1 | اشتباه در قیمت یا اعشار مستقیماً به تصمیم paper اثر می‌گذارد |
| تست و CI/CD | R11، AC7، AC8 | probe زنده و CI روی GitHub نیاز به جداگانه‌سازی دارد |
| API و contract (FastAPI) | R6، R9 | فقط بعد از پایداری runtime؛ نیاز به طراحی read-only |

### Timing or capacity constraints
- مسیر بحرانی: ادغام (A) → تست آفلاین → probe زنده ۱۰–۱۵ دقیقه‌ای → تست قطع → API.
- بر اساس مستندات پروژه، API (گام ۲.۰) بعد از پایداری ۱.۸ و ۱.۹ است. این ترتیب در brief حفظ شده.

## 9. Risks, legal and unverified claims
| ID | Type (technical / legal / claim) | Description | Likelihood | Impact | Mitigation or check |
|----|----------------------------------|-------------|------------|--------|---------------------|
| K1 | technical | دو مدل داده‌ی ناسازگار در ادغام | high | high | یک `OrderBookUpdate` واحد و تست نگاشت |
| K2 | technical | بازیابی پس از قطع فقط در سطح adapter تست شده | medium | high | تست قطع تعمدی روی runtime کامل (AC3، AC8) |
| K3 | technical | محدودیت نرخ REST نامشخص | medium | medium | `request_budget` با مقدار محافظه‌کارانه؛ خواندن مستند رسمی |
| K4 | technical | Fossil/delta mode غیرفعال | low | medium | فعال نکردن تا تست decode |
| K5 | legal | شرایط استفاده‌ی Nobitex برای داده‌ی عمومی تأیید نشده | medium | high | خواندن ToS و مستند رسمی قبل از تولید (Q1) |
| K6 | claim | ادعای «اتصال پایدار» فقط از یک probe ۱۰ انتشاری | high | medium | probe طولانی‌تر قبل از هر ادعا |
| K7 | claim | ادعای سودآوری | - | - | ممنوع در این فاز؛ هیچ ادعایی ثبت نشود |
| K8 | technical | `main` بدون src؛ CI قرمز | high | high | sync کد به `main` قبل از هر release (AC7) |

## 10. Open questions
| ID | Question | Blocks which decision | Who answers (user / research / test) |
|----|----------|-----------------------|--------------------------------------|
| Q1 | مستند رسمی Nobitex (apidocs.nobitex.ir) و ToS را بخوانیم؟ دسترسی از این جلسه مسدود بود. آیا می‌توانی متن مستند یا فایل را بفرستی؟ | محدودیت نرخ، ToS، D1/D2 | user |
| Q2 | کدام شاخه مبنا است؟ پیشنهاد: Option A با `rebuild-v2` به‌عنوان پایه. | Option A یا B | user |
| Q3 | ترتیب گام‌های ۱.۸–۲.۰ با API زودتر چطور؟ مستندات پروژه می‌گوید API بعد از پایداری runtime. آیا فقط یک contract (بدون پیاده‌سازی) الان قابل قبول است؟ | گام API | user |
| Q4 | آیا probe زنده روی شبکه‌ای که runtime اجرا می‌شود (VPS) هم لازم است یا فقط GitHub Actions کافی است؟ | AC8 و زیرساخت | user |

## 11. Confidence summary
- Sourced claims:
  - وجود REST adapter و محدودیت‌هایش در `rebuild-v2` (`docs/v2/NOBITEX_REST_ADAPTER.md`).
  - تست زنده‌ی BTCIRT در GitHub Actions (run `42618563778`) و bridge (run `43605005708`) در `NOBITEX_ADAPTER_STATUS.md`.
  - وضعیت `main` و CI (`.github/workflows/ci.yml` و ساختار ریپو).
- Estimates (with basis):
  - هزینه‌ی VPS و GitHub Actions: بر اساس بازار عمومی و استفاده‌ی فعلی.
  - امتیازهای Option A/B/C: قضاوت از روی شواهد داخلی، نه بنچمارک.
- Assumptions:
  - اتصال = داده‌ی عمومی.
  - BTCIRT نماد شروع است.
  - مستند رسمی Nobitex با ساختار فعلی کد هم‌خوان است (تأیید نشده).
