# راهنمای مهاجرت از FastRub 6 به 7

این راهنما شامل تغییرات نسخه ۷ و نحوه سازگار کردن پروژه‌های نسخه 6 با API جدید است

## Client

### تغییر زمان اجرای هوک‌های خاموشی

در نسخهٔ ۷، زمان اجرای `on_shutdown` تغییر کرده است: این هوک پس از توقف سرویس‌های دریافت آپدیت و تسک‌های در حال اجرا، اما پیش از آزادسازی منابع `Stats`، `Network` و `Session` اجرا می‌شود. بنابراین داخل آن هنوز می‌توانید از این منابع استفاده کنید.

برای اجرای کد پس از تلاش برای بستن منابع، از `on_closed` استفاده کنید. دکوراتور قدیمی `on_close` نیز برای حفظ رفتار قبلی، معادل `on_closed` است.

**پیش از این تغییر:**
```python
@bot.on_shutdown()
async def shutdown():
    # این هوک پس از آزادسازی منابع اجرا می‌شد.
    await save_data()
```

**روش جدید؛ اجرای کد پیش از آزادسازی منابع:**
```python
@bot.on_shutdown()
async def shutdown():
    # هنوز به Network و Session دسترسی دارید.
    await save_data()
```

**روش جدید؛ اجرای کد پس از آزادسازی منابع:**
```python
@bot.on_closed()
async def closed():
    # Network و Session بسته شده‌اند.
    print("منابع Client آزاد شدند")
```

اگر قبلاً از `on_shutdown` یا alias قدیمی `on_close` برای کارهایی استفاده می‌کردید که به منابع بسته‌شده نیاز داشتند، آن‌ها را به `on_closed` منتقل کنید. `on_close` همچنان همان زمان‌بندی پس از آزادسازی منابع را حفظ می‌کند.

### کانفیگ‌های گروهی سازنده

در نسخهٔ ۷ می‌توانید تنظیمات مرتبط Client را در کلاس‌های جداگانه قرار دهید. این تغییر اجباری نیست؛ ورودی‌های قدیمی سازنده همچنان پشتیبانی می‌شوند.

**روش قدیمی (همچنان معتبر):**
```python
bot = Client(
    "my_bot",
    token="YOUR_TOKEN",
    proxy="http://127.0.0.1:8080",
    time_out=30.0,
    poll_interval=1.0,
)
```

**روش جدید:**
```python
from fast_rub import Client, SessionConfig, NetworkConfig, PollingConfig

bot = Client(
    SessionConfig("my_bot", token="YOUR_TOKEN"),
    network_config=NetworkConfig(
        proxy="http://127.0.0.1:8080",
        time_out=30.0,
    ),
    polling_config=PollingConfig(poll_interval=1.0),
)
```

کانفیگ‌ها مقدارهای پیش‌فرض دارند و فقط گزینه‌های موردنیاز را مشخص می‌کنید. اگر کانفیگ یک گروه به Client داده شود، تمام مقدارهای آن گروه از همان کانفیگ گرفته می‌شوند و ورودی‌های قدیمی متناظر نادیده گرفته می‌شوند؛ بنابراین ورودی‌های قدیمی و کانفیگ یک گروه را هم‌زمان تنظیم نکنید.

گروه‌ها:
- `SessionConfig`: `name_session` و `token`؛ این کانفیگ می‌تواند ورودی اول Client باشد. رشتهٔ معمولی نیز پذیرفته می‌شود و خودکار به SessionConfig تبدیل می‌شود.
- `NetworkConfig`: تنظیمات HTTP، SSL، محدودیت شبکه و تعداد retryهای معمولی/آپلود/دانلود.
- `LoggingConfig`: تنظیمات لاگ و گزارش خطا.
- `PollingConfig`: `poll_interval`، `offset_id`، `save_offset_id`، `drop_pending_updates` و `max_update_age`.
- `MessageConfig`: پارس مود و اعلان پیش‌فرض.
- `StorageConfig`: ظرفیت نگهداری پیام‌ها در RAM و دیتابیس.
- `StatsConfig`: فعال‌سازی آمار و مسیر دیتابیس.
- `WaitConfig`: `wait_manager` و `defult_wait`.

نمونهٔ تغییر یک گزینه با حفظ بقیهٔ پیش‌فرض‌ها:
```python
network = NetworkConfig(proxy="http://127.0.0.1:8080")
```

در `Client.from_config()` نیز می‌توانید مقدار هر گروه را به شکل یک دیکشنری تو‌در‌تو ارسال کنید.

### تغییر ورودی send_text

در نسخه 7 ورودی متود send_text برای ورودی های text, chat_id جا به جا شده است برای استاندارد تمام متود ها

**نسخه 6:**
```python
await bot.send_text("text", "chat_id")
```

**نسخه 7:**
```python
await bot.send_text("chat_id", "text")
```

**نحوه مهاجرت:**

در کل پروژه send_text را جستجو کنید و اگر ورودی ها بدون نام پارامتر ها وارد شده اند فقط آنها را جا به جا کنید

### حذف ورودی run_start

ورودی run_start خذف شد برای مدیریت بهتر ربات و دسترسی بهتر و حذف خطا های event loop
برای استفاده از متود ها همیشه متود start را بعدا از تعریف شی کلاینت صدا بزنید

**نحوه مهاجرت:**

در صورت استفاده از :
```python
bot = Client("test", run_start=True)
```
به :
```python
bot = Client("test")
await bot.start()
# یا اجرا به صورت سینک :
# bot.start()
```
تغییر بدهید

### حذف ورودی return_task

ورودی return_task در نسخه 7 حذف شده و نیاز واقعی را براورده نمیکرد
نتیجه:
- کنترل بهتر روی خروجی
- تایپ هینت دقیق در خروجی ها

**نسخه 6:**
```python
task = await bot.send_text("chat_id", "text", return_task=True)
```

**نسخه 7:**
```python
task = asyncio.create_task(
    bot.send_text("chat_id", "text")
)
```

**نحوه مهاجرت:**
در پروژه جستجو کنید return_task و با توجه به تغییر بالا کد خود را تغییر دهید

### تغییر ورودی متود get_messages

ورودی get_befor در این متود به دلیل اشتباه تایپی به get_before تغییر کرد

**نسخه 6:**
```python
messages = await bot.get_messages("chat_id", "message_id", get_befor=10)
```

**نسخه 7:**
```python
messages = await bot.get_messages("chat_id", "message_id", get_before=10)
```

**راهنما مهاجرت:**

در کد خود متود get_messages را جستجو کنید و در صورتی که ورودی get_befor استفاده کردید آن را با get_before جایگزین کنید

### حذف ورودی cache_max_size, cache_ttl

این ورودی ها در پارامتر init غیر ضروری بودند و ورودی ها را شلوغ میکردند

**راهنما مهاجرت:**

برای مهاجرت در صورتی که از این دو ورودی به جای ورودی cache استفاده کرده اید میتوانید با این مثال تغییر دهید پروژه خود را :

```python
from fast_rub.utils import Cache

cache = Cache(
    ttl=300.0,
    max_size=100,
)
```

---

## مسیر فایل ها

### تغییر مسیر cli.py و version.py

در نسخه 7 مسیر فایل version.py از utils/ به ریشه منبع پروژه منتقل شد
در نسخه 7 مسیر فایل cli.py از ریشه منبع پروژه به utils/ منتقل شد

**نسخه 6:**
`fast_rub/cli.py`
`fast_rub/utils/version.py`

**نسخه 7:**
`fast_rub/utils/cli.py`
`fast_rub/version.py`

**نحوه مهاجرت:**

در پروژه در صورتی که از این دو فایل استفاده کرده اید مسیر فایل ها رو عوض کنید

### scheduler

آدرس scheduler.py از core به utils به دلیل نیاز نبودن به هسته اصلی جدا شد

**نسخه 6:**
```python
from fast_rub import Scheduler

scheduler = Scheduler()
```

**نسخه 7:**
```python
from fast_rub.utils import Scheduler

scheduler = Scheduler()
```

**نحوه مهاجرت:**

آدرس imoport کلاس Scheduler را از utils بگیرید

### حذف دایرکتوری type/

این دایرکتوری منسوخ شده بود و از جایگزین آن یعنی types/ باید استفاده کرد

**نسخه 6:**
```python
from fast_rub.type import Update
from fast_rub.types import Update
```

**نسخه 7:**
```python
from fast_rub.types import Update
```

**نحوه مهاجرت:**

در پروژه خود هر کجا از .type کلاسی وارد پروژه خود کرده اید آن را با types جایگزین کنید

---

## filters

### حذف فیلتر is_pictutre

این فیلتر در اثر اشتباه تایپی ساخته شده بود از نسخه 7 حذف شد

**نحوه مهاجرت:**

در پروژه جستجو کنید is_pictutre و نتایج مربوطه را با is_picture جایگزین کنید

---

## Update(Message)

### حذف پراپرتی های منسوخ شده

در نسخه 7 پراپرتی های منسوخ شده حذف شده اند. این پراپرتی ها قبلاً روی شیء `Update` (یا `Message`) به صورت مستقیم قابل دسترسی بودند، اما حالا باید از طریق `new_message` و ساب‌پراپرتی های آن دریافت شوند.

لیست پراپرتی های حذف شده به همراه نحوه جدید دریافت مقدار :

#### متن و اطلاعات پایه پیام

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `text` | `new_message.text` |
| `message_id` | `new_message.message_id` |
| `time` | `new_message.time` |
| `sender_id` | `new_message.sender_id` |
| `is_edited` | `new_message.is_edited` |

#### فایل

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `file` | `new_message.file.file` |
| `file_id` | `new_message.file.file_id` |
| `file_name` | `new_message.file.file_name` |
| `size_file` | `new_message.file.size_file` |
| `type_file` | `new_message.file.type_file` |

#### دکمه (Button)

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `button` | `new_message.aux_data.button` |
| `button_id` | `new_message.aux_data.button_id` |

#### ریپلای

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `reply_to_message_id` | `new_message.reply_to_message_id` |
| `is_reply` | `new_message.is_reply` |

#### متا دیتا (Meta Data)

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `metadata` | `new_message.metadata.metadata` |
| `meta_data_parts` | `new_message.metadata.meta_data_parts` |

#### فوروارد (Forward)

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `is_forward` | `new_message.is_forward` |
| `forward_from` | `new_message.forward.forward_from` |
| `forward_message_id` | `new_message.forward.forward_message_id` |
| `forward_from_sender_id` | `new_message.forward.forward_from_sender_id` |

#### مخاطب (Contact)

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `is_contact` | `new_message.is_contact` |
| `contact_phone_number` | `new_message.contact.phone_number` |
| `contact_first_name` | `new_message.contact.first_name` |
| `contact_last_name` | `new_message.contact.last_name` |

#### استیکر (Sticker)

| پراپرتی حذف شده | جایگزین در نسخه 7 |
| --- | --- |
| `is_sticker` | `new_message.is_sticker` |
| `sticker_emoji_character` | `new_message.sticker.emoji_character` |
| `sticker_sticker_id` | `new_message.sticker.sticker_id` |
| `sticker_file` | `new_message.sticker.file` |

**نحوه مهاجرت:**

در کل پروژه هر کدام از پراپرتی های جدول بالا را جستجو کنید و با جایگزین معادلشان (ستون سمت راست) عوض کنید.

مثال:

**نسخه 6:**
```python
@bot.on_message()
async def handler(msg):
    print(msg.text)
    print(msg.sender_id)
    if msg.is_reply:
        print(msg.reply_to_message_id)
```

**نسخه 7:**
```python
@bot.on_message()
async def handler(msg):
    print(msg.new_message.text)
    print(msg.new_message.sender_id)
    if msg.new_message.is_reply:
        print(msg.new_message.reply_to_message_id)
```

### حذف ورودی return_task

ورودی return_task در نسخه 7 حذف شده و نیاز واقعی را براورده نمیکرد
نتیجه:
- کنترل بهتر روی خروجی
- تایپ هینت دقیق در خروجی ها

**نسخه 6:**
```python
task = await msg.reply("text", return_task=True)
```

**نسخه 7:**
```python
task = asyncio.create_task(
    msg.reply("text")
)
```

**نحوه مهاجرت:**
در پروژه جستجو کنید return_task و با توجه به تغییر بالا کد خود را تغییر دهید

---

## مدیریت Exceptionها

در نسخهٔ ۷، تعریف Exceptionها در بستهٔ `fast_rub.exceptions` متمرکز شده، اما سلسله‌مراتب هر بخش مستقل مانده است. مسیرهای قدیمی import برای سازگاری حفظ شده‌اند.

```python
from fast_rub.exceptions import (
    InvalidID,
    DataBaseQueryError,
    PyrubiUploadError,
)
from fast_rub.pyrubi.exceptions import InvalidMessageId
from fast_rub.types.errors import ServerRubikaError
```

- خطاهای ورودی نامعتبر از `ValueError` یا `TypeError` مناسب استفاده می‌کنند.
- خطاهای Bot API و Pyrubi مستقل هستند. اعتبارسنجی Message ID مشترک است، اما Bot API خطای `InvalidID` و Pyrubi خطای `InvalidMessageId` خودش را پرتاب می‌کند.
- آپلود و دانلود Pyrubi در صورت شکست نهایی، `PyrubiUploadError` یا `PyrubiDownloadError` می‌دهند و خطای اصلی را در `__cause__` نگه می‌دارند.
- Exceptionهای دیتابیس، فرم‌ها و Template در زیرگروه‌های مخصوص خود تعریف شده‌اند.

مسیرهای قدیمی مانند `fast_rub.types.errors`، `fast_rub.pyrubi.exceptions`، `fast_rub.db.exceptions` و `fast_rub.utils.template.exceptions` همچنان قابل استفاده‌اند.

## ORM

بازطراحی ORM داخلی تا حد ممکن API قبلی را حفظ می‌کند. برای بیشتر استفاده‌های معمول، نیازی به تغییر کد نیست

### مدیریت خطا

از نسخه ۷، خطاهای واقعی عملیات دیتابیس به‌صورت پیش‌فرض با Exceptionهای مشخص پرتاب می‌شوند؛ پارامتر `raise_errors` حذف شده است.

```python
from fast_rub.db import DataBase, DataBaseQueryError

db = DataBase("bot.db")
try:
    result = await db.find("users", "name", {"chat_id": "123"})
except DataBaseQueryError as exc:
    # ثبت خطا یا مدیریت آن
    ...
```

اگر در نسخه ۶ از `raise_errors=True` استفاده می‌کردید، آن آرگومان را حذف کنید. اگر قبلاً مقدارهای بازگشتی زمان خطا مثل `False`، `None`، `[]` یا `0` را بررسی می‌کردید، آن بخش را به `try/except` تبدیل کنید.

Exceptionهای دیتابیس از `fast_rub.exceptions.database` قابل import هستند و مسیر قدیمی `fast_rub.db.exceptions` نیز حفظ شده است: `DataBaseError`، `DataBaseConnectionError`، `DataBaseQueryError`، `DataBaseSchemaError` و `DataBaseBackupError`.

### تغییرات رفتاری مهم

1. `update(table, set_values, {})` و `delete(table, {})` اکنون `ValueError` می‌دهند؛ برای جلوگیری از تغییر یا حذف ناخواستهٔ کل جدول، شرط WHERE الزامی است.
2. مقدار `None` در `where_values` اکنون به `IS NULL` تبدیل می‌شود. در نسخه قبلی بعضی متدها شرط None را حذف می‌کردند یا با `= NULL` مقایسه می‌کردند.
3. `find_all(..., order_by=...)` فقط نام ستون و جهت `ASC` یا `DESC` را قبول می‌کند. عبارت‌های SQL دلخواه در `order_by` مجاز نیستند.
4. projection متدهایی مانند `find` و `find_all` باید نام ستون‌ها، `*` یا aggregate ساده باشد؛ عبارت SQL دلخواه پذیرفته نمی‌شود.
5. `delete(table, {})` اکنون `ValueError` می‌دهد؛ حذف بدون شرط برای جلوگیری از پاک‌سازی تصادفی کل جدول مجاز نیست. برای حذف ردیف‌ها باید شرط WHERE مشخص کنید.
6. `count_where` همچنان شرط SQL خام می‌گیرد. فقط SQL ثابت و مورد اعتماد بدهید و داده‌های متغیر را در `vals` قرار دهید.
7. `connect_db()` اتصال مستقل ایجاد می‌کند و مسئولیت بستن آن با فراخواننده است. عملیات معمول را با متدهای `DataBase` انجام دهید.
8. `backup()` اکنون از SQLite Backup API استفاده می‌کند؛ نیازی به تغییر فراخوانی‌های قبلی نیست.

### Schema و دیتابیس‌های قبلی

فایل‌های SQLite قبلی بدون تبدیل فرمت قابل استفاده‌اند. `start()` جدول‌ها را نگه می‌دارد و ستون‌های جدید ساده را اضافه می‌کند. افزودن Primary Key به جدول موجود به‌صورت خودکار ممکن نیست؛ اگر نسخه جدید Schema چنین تغییری دارد، قبل از اجرا migration دستی بنویسید و از دیتابیس Backup بگیرید.

---

## یوزربات(پایروبی)

### حذف ورودی run_start

ورودی run_start خذف شد برای مدیریت بهتر ربات و دسترسی بهتر و حذف خطا های event loop
برای استفاده از متود ها همیشه متود start را بعدا از تعریف شی کلاینت صدا بزنید

**نحوه مهاجرت:**

در صورت استفاده از :
```python
bot = Client("test", run_start=True)
```
به :
```python
bot = Client("test")
await bot.start()
# یا اجرا به صورت سینک :
# bot.start()
```
تغییر بدهید



> هر تغییری عنوان نشده به معنا این است که نیازمند مهاجرت نیست
