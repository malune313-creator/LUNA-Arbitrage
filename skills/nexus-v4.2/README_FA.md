# NEXUS v4.2 — حکمرانی تطبیقی مهارت‌ها و هوشمندی پروژه

## ماهیت نسخه
v4.2 بر پایه بسته یکپارچه v4.1 ساخته شده است. هسته پروژه و پروتکل‌های مهندسی حفظ شده‌اند؛ لایه جدید NEXUS First-Call Governance، مسیریابی تطبیقی Skillها، قرارداد handoff، کنترل اعتماد/امنیت و ارزیابی رفتاری را اضافه می‌کند.

## اصل بنیادی: NEXUS First
در هر درخواست، NEXUS باید اولین لایه مدیریتی بررسی‌شده باشد. این به معنی اجرای تمام پروتکل‌ها برای هر سؤال نیست: G0 پاسخ مستقیم و کم‌هزینه؛ G1 کار متمرکز؛ G2 کار پروژه‌ای؛ G3 کار پرریسک و نیازمند تضمین. اولویت واقعی بارگذاری باید با دستور سطح میزبان یا middleware تضمین و با Trace اثبات شود؛ متن Skill به‌تنهایی نمی‌تواند ترتیب Runtime را تحمیل کند.

## معماری جدید
- **NEXUS Core:** دروازه اولیه، ارزیابی ریسک، انتخاب سطح اجرا و معیار پذیرش.
- **Adaptive Skill Router:** کشف، shortlist، بازرسی، انتخاب حداقل مجموعه مهارت، ترتیب DAG و کنترل تعارض.
- **Specialist Skills:** مانند Superpowers و مهارت‌های حوزه‌ای؛ مستقل و قابل به‌روزرسانی باقی می‌مانند.
- **Handoff Contract:** محدوده، ورودی، مجوز، خروجی و معیار پذیرش برای هر واگذاری.
- **Trust & Security:** بررسی منبع، مجوز، side effect و prompt injection.
- **Feedback & Evaluation:** Trace، سناریوهای رفتاری، هزینه و کیفیت.

## ادغام Superpowers
Superpowers موتور اجرایی تخصصی است، نه هسته مدیریت. NEXUS تعیین می‌کند چه زمانی brainstorming، writing-plans، TDD، systematic-debugging، code-review یا verification لازم است. جزئیات روش‌ها در Skill اصلی Superpowers باقی می‌مانند؛ NEXUS فقط مسیریابی، handoff و acceptance را مدیریت می‌کند.

## حفظ قابلیت‌های قبلی
روش کامل v4.1 در `references/nexus_v4_1_full_methodology.md` نگهداری شده است. چرخه ۱۲مرحله‌ای عملیاتی NEXUS، چرخه مهندسی ۱۴مرحله‌ای و زیرروال ۱۳مرحله‌ای حل مسئله همچنان مفاهیم جدا هستند. پروتکل‌ها، Project Graph، AIO، روش تحقیق D0–D4، Work Package و Deliverable Architecture حفظ شده‌اند.

## ساختار جدید
- `SKILL.md`: هسته فشرده و سیاست First-Call
- `protocols/`: پروتکل‌های مهندسی و مسیریابی
- `references/`: مبانی و روش کامل v4.1 برای بارگذاری تدریجی
- `templates/`: قرارداد handoff و رجیستری مهارت‌ها
- `adapters/`: دستورالعمل bootstrap برای میزبان‌ها
- `validation/`: آزمون‌های ساختاری و سناریوهای رفتاری

## نصب و bootstrap
ابتدا Skill را در محیط میزبان نصب/ثبت کنید. سپس دستور مناسب `adapters/HOST_BOOTSTRAP.md` را در فایل راهنمای سطح Agent/پروژه قرار دهید. در هر میزبان، با Trace تازه ثابت کنید که NEXUS قبل از Skill تخصصی فعال شده است. اگر میزبان چنین تضمینی نمی‌دهد، وضعیت را NOT VERIFIED اعلام کنید.

## اعتبارسنجی
کنترل ساختاری بسته با `python validation/run_package_checks.py` اجرا می‌شود. این کنترل‌ها سلامت ساختار و الزامات ثابت را می‌سنجند، نه رفتار Agent. سناریوهای `validation/nexus_v42_behavioral_eval_suite.md` باید در میزبان واقعی اجرا شوند. تا آن زمان، نسخه از نظر بسته‌بندی structurally validated است ولی behavioral/operationally validated نیست.
