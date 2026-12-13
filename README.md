<p align="center">
  <img src="https://fast-rub.ParsSource.ir/icon.jpg" width="200" alt="Fast Rub">
</p>

<h1 align="center">Fast Rub ⚡</h1>

<p align="center"><strong>سریع‌ترین، هوشمندترین و کامل‌ترین فریم‌ورک ربات روبیکا برای پایتون</strong></p>

<p align="center">
  <a href="https://pypi.org/project/fastrub/"><img src="https://img.shields.io/pypi/v/fastrub?color=blue" alt="PyPI"></a>
  <a href="https://pypi.org/project/fastrub/"><img src="https://img.shields.io/pypi/pyversions/fastrub" alt="Python 3.10+"></a>
  <a href="https://github.com/OandONE/fast_rub/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow" alt="License: MIT"></a>
  <a href="https://fast-rub.ParsSource.ir"><img src="https://img.shields.io/badge/docs-document-6c5ce7" alt="مستندات"></a>
</p>

---

## 📑 فهرست مطالب

- [✨ ویژگی‌های کلیدی](#-ویژگی‌های-کلیدی)
- [📥 نصب](#-نصب)
- [🚀 شروع سریع](#-شروع-سریع)
  - [دریافت پیام‌ها (Polling)](#دریافت-پیام‌ها-polling)
  - [کلیک روی دکمه‌های Inline](#کلیک-روی-دکمه‌های-inline)
- [🧠 WaitManager](#-waitmanager)
- [📋 DataForm](#-dataform)
- [💬 Conversation](#-conversation)
- [🔍 فیلترها](#-فیلترها)
- [🛡️ AntiSpam یوزربات](#️-antispam-یوزربات)
- [🛡️ محافظت از متن (Injection Protection)](#️-محافظت-از-متن-injection-protection)
- [⌨️ ساختن کیبورد](#️-ساختن-کیبورد)
- [🔄 Hot Reload](#-hot-reload)
- [⏰ Scheduler](#-scheduler)
- [📡 Signals](#-signals)
- [🔌 Plugins](#-plugins)
- [🗄️ ORM داخلی](#️-orm-داخلی)
- [📊 داشبورد آمار HTML](#-داشبورد-آمار-html)
- [🧪 شبیه‌سازی ربات (Dry Run)](#-شبیهسازی-ربات-dry-run)
- [🛡️ پنل ادمین](#️-پنل-ادمین)
- [💻 CLI](#-cli)
- [📁 ساختار پروژه](#-ساختار-پروژه)
- [⚠️ نکته درباره pyrubi](#️-نکته-درباره-pyrubi)
- [⚡ کارایی](#-کارایی)
- [📚 مستندات](#-مستندات)
- [🗺️ رودمپ](#️-رودمپ-تکمیل-نشده)
- [❤️ مشارکت](#️-مشارکت)
- [📄 لایسنس](#-لایسنس)

---

## ✨ ویژگی‌های کلیدی

- ⚡ **Async-First** - سریع‌ترین فریم‌ورک روبیکا با `httpx`
- 🧠 **WaitManager** - مدیریت هوشمند Rate Limit (فقط به Client بدهید - بقیه خودکار)
- 📋 **DataForm** - فرم‌های هوشمند با اعتبارسنجی، کیبورد و callbackهای شرطی همراه با فرم های پویا در DataFormRunTime
- 💬 **Conversation** - مکالمات چندمرحله‌ای با State Machine داخلی (کلاسیک + مدرن)
- 🔍 **۲۰۰+ فیلتر** - فیلترهای آماده و ترکیبی (AND/OR/NOT) + Inline Filters
- 🔄 **Hot Reload** - توسعهٔ سریع بدون توقف ربات
- ⏰ **Scheduler** - زمان‌بندی کارها (interval + daily at)
- 📡 **Signals** - سیستم Event-driven برای ارتباط ماژول‌ها
- 🔌 **Plugins** - سیستم پلاگین با لود خودکار از پوشه و انعطاف پذیری بالا
- 🗄️ **ORM داخلی** - دیتابیس SQLite با API ساده و SQL پارامتری
- 📸 **Snapshots** - Version Control برای تنظیمات ربات
- 🌐 **Webhook Server** - سرور داخلی (FastAPI/Flask)
- 💻 **CLI** - ابزار خط فرمان (`fastrub new`, `fastrub run --reload`)
- 🛡️ **AntiSpam** - سیستم ضد اسپم پیشرفته برای بات و یوزربات (حذف/اخطار/سکوت موقت/بن خودکار)
- 🧪 **Dry Run** - شبیه‌سازی و تست ربات بدون توکن و بدون اینترنت (`dry_run=True`)
- 🛡️ **پنل ادمین** - پنل وب با احراز هویت داخلی: لاگ لحظه‌ای، تنظیمات زنده، آمار و ابزارها
- 🚀 **Middleware, Cache, BackGround-Task** هم ابزاری که فکر بکنید
- 📊 **Dashboard HTML** - پنل وب آماده برای آمار پیام‌ها با رتبه‌بندی، جستجو، خروجی JSON و پشتیبانی FastAPI/Flask
- 📈 **قدرت انتخاب** انتخاب با شماست هوشمند یا دستی. تنظیم poll_interval, ssl_verify, keeper_messages, ...
- 📌 **تایپ‌هینت کامل** - تایپ‌هینت قوی و سراسری روی تمام متودها؛ بدون حذف یا مخدوش‌کردن امضای (signature) متودهای کلاس‌هایی مثل `Message` و غیره، همراه با پشتیبانی کامل از Autocomplete در IDE
- 🪶 **فوق‌العاده سبک** - تست شده روی ۲۵۶MB RAM DDR1 با Alpine Linux
- 🔒 **امنیت** - SQL پارامتری، sanitize خودکار، middleware امنیتی و همچنین Markdown/HTML Injection Protection
- ⚙️ **سادگی** - بدون نیاز به یادگیری یا درگیری با قسمت هایی از فریمورک که نیاز به استفاده از آن ندارید
- 👥 **یوزربات** - پشتیبانی از یوزربات با فورکی از کتابخانه معروف پایروبی
- 🔄 **Auto Failover** - جابه‌جایی خودکار بین Webhook و Polling هنگام اختلال، با تلاش برای بازیابی و جلوگیری از پردازش تکراری آپدیت‌ها
- 🔄 **داکیومنت کامل** - داکیومنت کامل و آپدیت شده مناسب انسان و AI
- 🤸 **انعطاف پذیری** از کنترل دیتا قبل از ارسال درخواست تا مدیریت بخش های داخلی ربات

---

## 📥 نصب

```bash
pip install fastrub
```

در صورت قطع شدن میرور اصلی PyPI:

```bash
pip install -i https://mirror-pypi.runflare.com/simple fastrub
```
```bash
pip install -i https://mirror.abrha.net/repository/pypi/simple fastrub
```
```bash
pip install -i https://package-mirror.liara.ir/repository/pypi/simple fastrub
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🚀 شروع سریع

### دریافت پیام‌ها (Polling)

```python
import asyncio
from fast_rub import Client, filters
from fast_rub.types import Update

async def main():
    bot = Client("my_bot")

    @bot.on_message(filters.text("سلام"))
    async def say_hello(msg: Update):
        await msg.reply("**سلام** از طرف فست روب ⚡")

    await bot.run()

asyncio.run(main())
```

### کلیک روی دکمه‌های Inline

```python
import asyncio
from fast_rub import Client
from fast_rub.types import UpdateButton

async def main():
    bot = Client("my_bot")

    @bot.on_button()
    async def button_click(msg: UpdateButton):
        await msg.send_text(f"دکمهٔ {msg.new_message.aux_data.button_id} فشرده شد")

    await bot.run()

asyncio.run(main())
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🧠 WaitManager

مدیریت هوشمند ترافیک - قوی‌ترین سیستم مدیریت Rate Limit در بین تمام فریم‌ورک‌های روبیکا. کافی است به Client بدهید - بقیه خودکار انجام می‌شود.

```python
from fast_rub import Client, WaitManager

bot = Client(
    "my_bot",
    wait_manager=WaitManager(
        low_traffic=60,
        medium_traffic=100,
        low_wait=0.0,
        medium_wait=1.0,
        high_wait=3.0,
        time_window=60.0,
        auto_track=True,  # همه چیز خودکار
    )
)

@bot.on_message()
async def handler(msg: Message):
    await msg.reply("سلام!")  # WaitManager خودکار تأخیر را مدیریت می‌کند

await bot.run()
```

**کانال‌های قابل ردیابی:**

| کانال | کاربرد |
|-------|--------|
| sending | ارسال پیام |
| banning | اخراج (بن) |
| forwarding | بازنشر (فوروارد) |
| uploading | آپلود فایل |
| editing | ویرایش پیام |
| deleting | حذف پیام |

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 📋 DataForm

فرم‌های هوشمند - فقط بگویید «چی می‌خواهید» - اعتبارسنجی، کیبورد، و حرکت بین فیلدها خودکار است.

```python
from fast_rub import Client, Conversation
from fast_rub.core.forms import Text, Number, DataForm

class UserInfo(DataForm):
    name: Text = Text("👤 نام خود را وارد کنید", min_len=3, max_len=30)
    age: Number = Number("🎂 چند سالته؟", min=18, max=60, keypad=True)

register = Conversation(name="register")

@register.entry_form(UserInfo, commands=["/register"])
async def done(msg, data):
    await msg.reply(f"ثبت شد:\n👤 {data['name']}\n🎂 {data['age']}")

bot.add_conversation(register)
```

**callbackهای شرطی (پیشرفته):**

```python
class AdvancedForm(DataForm):
    name: Text = Text("نام؟", min_len=3, repeat_if=lambda v: "admin" in v.lower())  # دوباره بپرس
    age: Number = Number("سن؟", min=18, max=60)
    job: Text = Text("شغل؟", skip_if=lambda data: data.get("age", 0) < 18)  # زیر ۱۸ سال نپرس
    city: Text = Text("شهر؟", cancel_if=lambda v: v == "هیچی")  # فرم را کنسل کن
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

### فرم‌های پویا (DataFormRunTime)

وقتی ساختار فرم از قبل مشخص نیست و باید براساس پاسخ‌های قبلی، فیلدهای بعدی را در لحظه بسازید، از `DataFormRunTime` استفاده کنید. کلاس‌های `Text`، `Number` و `Choice` و تنظیمات اعتبارسنجی، تبدیل، callback و شرطی آن‌ها همان کلاس‌های `DataForm` هستند.

```python
from fast_rub.core.forms import DataFormRunTime, Text, Number, Choice

async def register(update):
    async with DataFormRunTime(update, allow_back=True, allow_skip=True) as form:
        account_type = await form.ask(
            "account_type",
            Choice("نوع حساب؟", ["شخصی", "شرکتی"]),
        )

        if account_type == "شخصی":
            name = await form.ask("name", Text("نام؟"), into="user.name")
        else:
            name = await form.ask("company", Text("نام شرکت؟"), into="user.company")

        age = await form.ask("age", Number("سن؟", min=1, max=120))
        form.set("user.age", age)
        await update.reply(f"ثبت شد: {form.data}")
```

همچنین می‌توانید چرخهٔ عمر را دستی کنترل کنید:

```python
form = DataFormRunTime(update, allow_back=True)
await form.start()  # در صورت نیاز ask() هم به‌صورت خودکار start را اجرا می‌کند
name = await form.ask("name", Text("نام؟"))
await form.finish()  # پایان موفق و اجرای on_finish
# یا برای صرفاً آزاد کردن session: await form.close()
```

`ask()` پاسخ را برمی‌گرداند؛ `Number` مقدار `int` تحویل می‌دهد و `Choice` با `max_select > 1` می‌تواند چند مقدار جداشده با کاما را به‌صورت `list` برگرداند. با `into="user.profile.name"` مقدار در مسیر تو در تو ذخیره می‌شود؛ `form.data` هم دسترسی مستقیم به مسیرهای نقطه‌دار را پشتیبانی می‌کند. خروجی نهایی همچنان یک دیکشنری معمولی تو در تو است.

دستورهای `/cancel`، `/back` و `/skip` مطابق `allow_back` و `allow_skip` مدیریت می‌شوند. در فرم پویا، `/back` پاسخ مرحلهٔ قبلی را دوباره می‌گیرد و `form.data` را به‌روز می‌کند؛ اما چون coroutine پایتون به عقب برنمی‌گردد، متغیر محلی‌ای که از `ask()` قبلی گرفته‌اید دوباره مقداردهی نمی‌شود. برای خواندن مقادیری که ممکن است با Back تغییر کنند، از `form.data` استفاده کنید.

### استفاده در UserBot (Pyrubi)

همین `Conversation`، `DataForm` و `DataFormRunTime` در یوزربات هم قابل استفاده‌اند؛ پیاده‌سازی جداگانه‌ای برای فرم‌ها لازم نیست. در Pyrubi شناسهٔ مسیر مکالمه از `Message.object_guid` گرفته می‌شود، نه از شناسهٔ نویسنده. چون UserBot کیپد Bot API را ندارد، گزینهٔ `keypad` نادیده گرفته می‌شود و گزینه‌های `Choice` به‌صورت متن نمایش داده می‌شوند؛ کاربر پاسخ را تایپ می‌کند و اعتبارسنجی معمول فیلد همچنان اجرا می‌شود.

```python
import asyncio
from fast_rub.pyrubi import (
    Client, Conversation, DataForm, DataFormRunTime,
    Text, Number, Choice,
)

user = Client("my_userbot")

class ProfileForm(DataForm):
    name: Text = Text("نامت را وارد کن:", min_len=2)
    age: Number = Number("سنت را وارد کن:", min=1, max=120, keypad=True)
    color: Choice = Choice("رنگ مورد علاقه؟", ["آبی", "سبز", "قرمز"])

profile = Conversation("profile-form")

@profile.entry_form(ProfileForm, commands=["/profile"])
async def profile_done(message, data):
    await message.reply(f"ثبت شد: {data}")

user.add_conversation(profile)

# روش کلاسیک Entry + State هم در UserBot در دسترس است.
classic = Conversation("classic-example")

@classic.entry(commands=["/classic"])
async def classic_start(message, data):
    await message.reply("اسمت چیه؟")
    return "name"

@classic.state("name")
async def classic_name(message, data):
    data["name"] = message.new_message.text
    await message.reply(f"سلام {data['name']}!")
    return Conversation.END

user.add_conversation(classic)

# فرم پویا را می‌توان از داخل یک message handler آغاز کرد.
@user.on_message()
async def dynamic_form(message):
    if message.new_message.text != "/dynamic":
        return
    async with DataFormRunTime(message, allow_back=True) as form:
        name = await form.ask("name", Text("نام؟"))
        color = await form.ask("color", Choice("رنگ؟", ["آبی", "سبز"]))
    await message.reply(f"{name}، رنگ انتخابی: {color}")

asyncio.run(user.run())
```

نکته: در UserBot فقط `object_guid` برای مسیریابی مکالمه استفاده می‌شود؛ `author_guid` شناسهٔ نویسنده است و جایگزین شناسهٔ چت نیست. رفتار معمول Bot API و کیپدهای آن تغییری نمی‌کند.

---

## 💬 Conversation

مکالمات چندمرحله‌ای - روش کلاسیک (Entry + State)

```python
register = Conversation(name="register")

@register.entry(commands=["/register"])
async def ask_name(msg, data):
    await msg.reply("اسمت چیه؟")
    return "waiting_name"

@register.state("waiting_name")
async def get_name(msg, data):
    data["name"] = msg.new_message.text
    await msg.reply(f"سلام {msg.new_message.text}!")
    return Conversation.END

bot.add_conversation(register)
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🔍 فیلترها

۲۰۰+ فیلتر آماده

```python
from fast_rub import filters

# فیلتر ساده
@bot.on_message(filters.text("/start"))

# ترکیب (AND)
@bot.on_message(filters.text("/admin") & filters.is_user)

# ترکیب (OR)
@bot.on_message(filters.text("/help") | filters.text("راهنما"))

# NOT
@bot.on_message(~filters.is_group)  # فقط PV

# Async - چک دیتابیس
@bot.on_message(filters.db_exists("users", lambda u: {"chat_id": u.chat_id}, db=my_db))

# Inline Filters (دکمه‌های شیشه‌ای)
@bot.on_button(filters.button_id("home") & filters.sender_ids(["admin_id"]))
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🛡️ AntiSpam یوزربات

همان موتور ضد اسپم FastRub، این بار برای اکانت کاربری (Pyrubi). یک بار به `Client` بدهید؛ پیام‌ها **قبل از رسیدن به هندلرها** بررسی می‌شوند و در صورت اسپم، اکشن انتخاب‌شده اجرا می‌شود.

```python
from fast_rub.pyrubi import Client, AntiSpam, SpamViolation

bot = Client(
    session="my_account",
    antispam=AntiSpam(
        flood_max=5,
        flood_window=3.0,
        action="delete",                                  # پیش‌فرض
        actions={SpamViolation.LINK_SPAM: "mute"},        # اکشن اختصاصی هر تخلف
        mute_seconds=120,
        ignore_admins=True,
        warn_text="🚫 {reason}",
    ),
)

@bot.on_message()
async def handler(msg):
    await msg.reply("پیام سالم ✅")

bot.run()
```

**اکشن‌ها:**

| اکشن | رفتار |
|------|-------|
| `ignore` | فقط جلوگیری از رسیدن پیام به هندلرها؛ بدون درخواست شبکه‌ای |
| `delete` | حذف پیام اسپم (پیش‌فرض) |
| `warn` | ارسال اخطار (`warn_text`) و سپس حذف پیام |
| `mute` | حذف + اخراج موقت و آن‌بن خودکار بعد از `mute_seconds` |
| `ban` | حذف + اخراج دائمی |

> `mute` در یوزربات یعنی اخراج موقت، چون روبیکا متود «میوت عضو» در اختیار اکانت کاربری نمی‌گذارد. نام `kick` هم معادل `mute` است.

**تنظیمات مهم:**

| پارامتر | پیش‌فرض | توضیح |
|---------|--------|-------|
| `enabled` | `True` | فعال/غیرفعال کردن کل سیستم (در زمان اجرا: `enable()` / `disable()`) |
| `action` | `"delete"` | اکشن پیش‌فرض |
| `actions` | `None` | اکشن اختصاصی هر نوع تخلف، مثل `{SpamViolation.LINK_SPAM: "mute"}` |
| `mute_seconds` | `None` | مدت اخراج موقت؛ `None` = `mute_duration` همان قانون |
| `warn_text` | `"🚫 {reason}"` | متن اخطار؛ `{reason}`، `{user}` و `{chat}` |
| `delete_on_action` | `True` | حذف پیام اسپم قبل از `warn`/`mute`/`ban` |
| `delete_during_mute` | `True` | حذف پیام‌های بعدی کاربر در حالت سکوت |
| `ignore_admins` | `True` | معاف کردن ادمین‌ها (لیست ادمین کش می‌شود) |
| `ignore_bots` | `True` | نادیده گرفتن پیام ربات‌ها |
| `check_private` | `False` | بررسی پیوی |
| `check_channels` | `False` | بررسی پست‌های کانال |
| `check_edited` | `False` | بررسی پیام‌های ویرایش‌شده |
| `chats` / `ignore_chats` | `None` | لیست سفید/سیاه چت‌ها |
| `admin_cache_ttl` | `300.0` | مدت کش لیست ادمین هر گروه (ثانیه) |

پارامترهای تشخیص (`flood_max`، `flood_window`، `rate_max`، `rate_window`، `duplicate_window`، `max_message_length`، `link_max`، `link_window`، `mention_max`، `mention_window`، `mute_duration`، `auto_clear_interval`) همان پارامترهای `AntiSpam` پایه هستند.

**نکات:**

- پیش‌فرض فقط گروه‌ها بررسی می‌شوند؛ پیوی و کانال را با `check_private` / `check_channels` فعال کنید.
- پیام خود اکانت، رویدادها (ورود/خروج/پین)، پیام‌های ویرایش‌شده و ربات‌ها نادیده گرفته می‌شوند.
- اکشن‌ها در تسک جدا اجرا می‌شوند تا حلقهٔ سوکت بلاک نشود و از `WaitManager` هم استفاده می‌کنند.
- هنگام قطع سوکت یا خاموشی، سکوت‌های موقت best-effort آن‌بن می‌شوند تا کسی بن‌شده نماند.
- تست واقعی: [`BOTs/tests/userbot_antispam_live.py`](BOTs/tests/userbot_antispam_live.py:1) — با `--mode manual` پیام‌ها را از گوشی بفرستید.

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🛡️ محافظت از متن (Injection Protection)

با `context` می‌تونی متغیر توی متن بذاری. مارکدوانِ خودت **فعال می‌مونه**، ولی هرچی از `context` میاد **خنثی می‌شه**. یعنی کاربر نمی‌تونه با فرستادن `**bold**` یا لینک، فرمت پیامت رو عوض کنه.

```python
await msg.reply("سلام **{{ name }}**", context={"name": msg.new_message.text})
```

| کاربر می‌فرسته | خروجی |
|----------------|-------|
| `ممد` | سلام **ممد** (پررنگ، چون `**` مال خودته) |
| `**ممد**` | سلام **\*\*ممد\*\*** (پررنگ `**` مال تو، ستاره‌های کاربر متن میان) |
| `<b>ممد</b>` | سلام **\<b>ممد\</b>** |

بدون این، یه کاربر می‌تونه با `**bold**` یا `[لینک](url)` ظاهر پیامت رو خراب کنه.

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🧩 Template Engine

قالب‌سازی پویا برای پیام‌های ربات با پشتیبانی از متغیرها، شرط‌ها، حلقه‌ها و فیلترها.

```python
template = """
سلام {{ user.first_name | upper }}!

{% if user.is_active %}
وضعیت: فعال
{% else %}
وضعیت: غیرفعال
{% endif %}

مهارت‌ها:
{% for skill in skills %}
{{ loop.index }}. {{ skill }}
{% endfor %}

تعداد مهارت‌ها: {{ skills | length }}
"""

text, entities = bot.render(
    template,
    parse_mode="HTML",
    user=user,
    skills=["Python", "C#", "SQL"],
)
```

**قابلیت‌ها:**
- متغیرها و دسترسی به مقادیر تو‌در‌تو
- شرط‌های `if`، `elif` و `else`
- حلقه‌های `for` و اطلاعات حلقه مانند `loop.index`
- فیلترهایی مانند `upper` و `length`
- پشتیبانی از مقایسه‌ها و عملگر `not`
- تعیین `parse_mode` و پردازش خروجی متناسب با آن

---

## ⌨️ ساختن کیبورد

```python
from fast_rub.button import KeyPad

keypad = KeyPad()
keypad.append(keypad.simple("btn_1", "دکمه یک"))
keypad.append(keypad.simple("btn_2", "دکمه دو"), keypad.simple("btn_3", "دکمه سه"))

# کیبورد معمولی
await msg.reply("انتخاب کنید:", keypad=keypad.build())

# کیبورد شیشه‌ای
await msg.reply("انتخاب کنید:", inline_keypad=keypad.build())
```

> **توجه:**
>
> روبیکا تنها از دو نوع کیپد **ساده(کیبورد)** و **شیشه ای** پشتیبانی می‌کند
>
> قابلیت کیپد های پیشرفته در نسخه‌های اولیه BotAPI معرفی شد، اما مدت کوتاهی بعد، به دلیل مشکلات مدیریتی در اپلیکیشن روبیکا و وجود آسیب‌پذیری‌های امنیتی جدی، از دسترس خارج شد
>
> به همین دلیل، در حال حاضر کلاس‌های مربوط به کیپد در Fast Rub پیاده‌سازی نمی‌شوند

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🔄 Hot Reload

هر بار فایل پایتون پروژه تغییر کند، برنامه به‌صورت خودکار راه‌اندازی مجدد می‌شود. این قابلیت برای Bot API و یوزربات Pyrubi از یک مدیر مشترک استفاده می‌کند؛ بنابراین در برنامه‌ای که هر دو کلاینت را اجرا می‌کند، فقط یک Watcher و یک پردازهٔ فرزند ساخته می‌شود.

```python
# Bot API
await bot.run(reload=True)

# UserBot (Pyrubi)
await userbot.run(reload=True)

# اجرای هم‌زمان هر دو؛ فعال‌کردن reload روی یکی از آن‌ها کافی است.
await asyncio.gather(
    bot.run(reload=True),
    userbot.run(),
)

# یا از CLI برای فعال‌کردن آن در همهٔ کلاینت‌ها:
# $ fastrub run --reload
```

برای تنظیم مسیرها و رفتار Watcher می‌توانید از `HotReloadConfig` استفاده کنید:

```python
from fast_rub.types import HotReloadConfig

reload_config = HotReloadConfig(
    watch_paths=["."],
    debounce=500,
)
await userbot.run(reload=reload_config)
```

همچنین می‌توان Hot Reload را برای تمام کلاینت‌های برنامه با متغیر محیطی `FASTRUB_RELOAD=1` فعال کرد.

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## ⏰ Scheduler

```python
from fast_rub import Scheduler

scheduler = Scheduler()

@scheduler.every(minutes=30)
async def cleanup():
    print("🧹 پاک‌سازی خودکار")

@scheduler.every(at="08:00")
async def report():
    print("📊 گزارش صبحگاهی")
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 📡 Signals

```python
from fast_rub import SignalManager

signals = SignalManager()

@signals.on("user_registered")
async def welcome(user_id, chat_id):
    print(f"👋 کاربر {user_id} ثبت‌نام کرد!")

await signals.emit("user_registered", user_id="123", chat_id="456")
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🔌 Plugins

فایل `plugins/admin.py`:

```python
async def setup(client):
    @client.on_message(filters.commands(["admin"]))
    async def panel(msg):
        await msg.reply("🔧 پنل ادمین")
```

لود خودکار:

```python
await bot.load_plugins("plugins")
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🗄️ ORM داخلی

لایه دیتابیس بر پایه SQLite و `aiosqlite` است. برای قرارداد متدها، مدیریت خطا و محدودیت‌های SQL، [راهنمای ORM](docs/orm.md) را ببینید. تغییرات نسخه ۷ و نکات انتقال نیز در [راهنمای مهاجرت](MIGRATION.md) ثبت شده‌اند.

```python
from fast_rub.db import DataBase

db = DataBase("my_bot.db")
await db.start({"users": {"chat_id": "TEXT", "name": "TEXT"}})

await db.write("users", {"chat_id": "123", "name": "علی"})
user = await db.find("users", "*", {"chat_id": "123"})
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 📊 داشبورد آمار HTML

پنل وب آماده با نمایش لحظه‌ای آمار پیام‌ها - تعداد پیام‌های هر گروه/کانال/کاربر، رتبه‌بندی، جستجو و ریست. خروجی HTML زیبا + API JSON.

```python
import asyncio
from fast_rub import Client
from fast_rub.types import Update

async def main():
    bot = Client(
        "my_bot",
        enable_stats=True,                                  # ✅ فعال‌سازی آمار
        stats_db_path="messages_state-fastrub-my_bot.db",   # اختیاری
    )

    @bot.on_message()
    async def handler(msg: Update):
        await msg.reply("دریافت شد ✅")

    @bot.on_run()
    async def on_run():
        url = await bot.start_dashboard(
            host="127.0.0.1",
            port=8080,
            backend="fastapi",   # یا "flask"
        )
        bot.logger.info(f"داشبورد: {url}")

    await bot.run()

asyncio.run(main())
```

سپس در مرورگر: **`http://127.0.0.1:8080/dashboard`**

**ویژگی‌های داشبورد:**

| ویژگی | توضیح |
|-------|-------|
| 📈 آمار لحظه‌ای | کل پیام‌ها، پیام‌های امروز، چت‌های فعال، زمان فعالیت |
| 🏆 رتبه‌بندی | مرتب‌سازی بر اساس تعداد کل / امروز / نام |
| 🔍 جستجو | جستجوی زنده در نام و آیدی چت‌ها |
| 🗑️ ریست | پاک‌سازی کامل آمار |
| 🌐 خروجی JSON | `/dashboard/api/stats` و `/dashboard/api/reset` |
| 🎨 Dark/Light | طراحی مدرن و واکنش‌گرا (responsive) |

**بک‌اندها:**

- `backend="fastapi"` - سریع‌تر، پیشنهادی (`pip install fastrub[fastapi]`)
- `backend="flask"` - سبک‌تر (`pip install fastrub[flask]`)

**نکات امنیتی:**

- پیش‌فرض روی `127.0.0.1` گوش می‌ده (فقط لوکال)
- برای باز کردن روی شبکه، `host="0.0.0.0"` بده و **حتماً** از Basic Auth یا ریورس‌پروکسی (Nginx + auth) استفاده کن
- پورت‌های زیر ۱۰۲۴ نیاز به `sudo` دارن

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🧪 شبیه‌سازی ربات (Dry Run)

ربات را **بدون توکن واقعی و بدون اینترنت** اجرا و تست کنید. یک `MockNetwork` جای شبکهٔ واقعی می‌نشیند؛ آپدیت‌ها را شما شبیه‌سازی می‌کنید، همه‌چیز (فیلترها، کانورسیشن، middleware، آمار) از خط لولهٔ واقعی رد می‌شود و ارسال‌های ربات ثبت می‌گردد - عالی برای تست و CI.

```python
import asyncio
from fast_rub import Client, filters
from fast_rub.utils import FakeGenerator

async def main():
    bot = Client("my_bot", dry_run=True)  # ✅ بدون توکن و بدون اینترنت

    @bot.on_message(filters.text("سلام"))
    async def hello(msg):
        await msg.reply("سلام! ⚡")

    await bot.start()

    fake_chat_id = FakeGenerator.chat_id("b")

    # شبیه‌سازی پیام کاربر
    await bot.mock.receive_text(chat_id=fake_chat_id, text="سلام")

    # بررسی ارسال‌های ربات
    assert bot.mock.last_sent["data"]["text"] == "سلام! ⚡"
    print(len(bot.mock.requests), "درخواست شبیه‌سازی شد")

    await bot.close()

asyncio.run(main())
```

**ابزارهای `bot.mock` (MockNetwork):**

| ابزار | کاربرد |
|-------|--------|
| `receive_text(chat_id, text, ...)` | شبیه‌سازی پیام متنی (اجرا فوری در خط لوله) |
| `receive_button(chat_id, button_id, ...)` | شبیه‌سازی کلیک دکمهٔ شیشه‌ای |
| `receive_edit(chat_id, message_id, new_text)` | شبیه‌سازی ویرایش پیام |
| `receive_deleted(chat_id, message_id)` | شبیه‌سازی حذف پیام |
| `receive_raw(update_dict)` | تزریق آپدیت خام Bot API |
| `enqueue_text / enqueue_button / ...` | افزودن به صف - با `bot.run()` و `get_updates` دریافت می‌شود |
| `bot.mock.sent` | لیست پیام‌های ارسال‌شدهٔ ربات (`method` + `data`) |
| `bot.mock.requests` | لیست همهٔ درخواست‌های Bot API |
| `bot.mock.last_sent` | آخرین ارسال |
| `bot.mock.responses` | پاسخ دستی برای هر متود - `bot.mock.responses["getMe"] = {...}` |
| `bot.mock.fail_methods` | متودهایی که باید عمداً خطا بدهند - تست مدیریت خطا |
| `bot.mock.chats` / `add_chat(...)` | چت‌های شبیه‌سازی‌شده برای `get_chat` |
| `bot.mock.clear()` | پاک‌سازی ثبت‌ها بین تست‌ها |

> 💡 هندلرها در `receive_*` به‌صورت همزمان (await) اجرا می‌شوند؛ پس بلافاصله بعد از فراخوانی می‌توانید روی `bot.mock.sent` assert بگیرید.
>
> ⚠️ استفادهٔ سینک از `bot.mock.receive_*` فقط خارج از event loop کار می‌کند (مثل بقیهٔ متودهای کتابخانه).

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🛡️ پنل ادمین

پنل وب مدیریت ربات با **احراز هویت داخلی** (بدون کتابخانهٔ جداگانه) - لاگ لحظه‌ای، تغییر زندهٔ تنظیمات، آمار و ابزارهای مدیریتی. مثل داشبورد، با هر دو بک‌اند FastAPI/Flask.

```python
import asyncio
from fast_rub import Client

async def main():
    bot = Client("my_bot")

    @bot.on_run()
    async def on_run():
        # اگر password ندهید، یک رمز قوی تصادفی ساخته و در کنسول چاپ می‌شود
        url = await bot.start_admin(
            host="127.0.0.1",
            port=8081,
            password="my_secret",
            backend="fastapi",   # یا "flask"
        )
        bot.logger.info(f"پنل ادمین: {url}")

    await bot.run()

asyncio.run(main())
```

سپس در مرورگر: **`http://127.0.0.1:8081/admin`**

**بخش‌های پنل:**

| بخش | امکانات |
|-----|---------|
| 📊 نمای کلی | وضعیت ربات، uptime، هندلرها، مکالمات فعال، پلاگین‌ها |
| 📜 لاگ‌ها | لاگ لحظه‌ای با فیلتر سطح و اسکرول خودکار (۱۳۰۰ لاگ آخر در حافظه) |
| ⚙️ تنظیمات | تغییر زندهٔ parse mode، poll_interval، time_out، BotConfig، WaitManager و Cache |
| 📈 آمار | آمار پیام‌ها با جستجو و مرتب‌سازی (نیازمند `enable_stats=True`) |
| 💻 سیستم | پایتون، uptime، threadها و تسک‌های asyncio - رم/CPU با `pip install psutil` |
| 🧰 ابزارها | ارسال پیام، جستجوی اطلاعات چت، پاک‌سازی کش |

**امنیت داخلی:**

- مقایسهٔ رمز با `hmac.compare_digest` (مقاوم به timing attack)
- نشست با کوکی امضاشدهٔ HMAC-SHA256 (پیش‌فرض ۱۲ ساعت - با `session_hours` قابل تغییر)
- قفل خودکار IP بعد از ۵ تلاش ناموفق (۶۰ ثانیه)
- توکن CSRF روی همهٔ درخواست‌های POST
- توکن ربات هرگز در پنل نمایش داده نمی‌شود
- پیش‌فرض روی `127.0.0.1` گوش می‌دهد - برای باز کردن روی شبکه حتماً از HTTPS/ریورس‌پروکسی استفاده کنید

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 💻 CLI

```bash
fastrub new my_bot      # پروژه جدید
fastrub run             # اجرا
fastrub run --reload    # اجرا با Hot Reload
fastrub version         # نسخه
fastrub docs            # مستندات
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 📁 ساختار پروژه

```
fast_rub
├── button # KeyPad
│   ├── __init__.py
│   └── key_pad.py # KeyPad | InlineKeyPad
├── cli.py # CLI - fastrub cmd
├── core # core fastrub
│   ├── async_sync.py # Converter async to sync funcs
│   ├── background.py # BackGround tasks
│   ├── client.py # Client core fastrub
│   ├── config.py # Config client
│   ├── conversation.py # Conversation classic and DataForm
│   ├── forms # Forms for DataForm conversation
│   │   ├── config.py # Config the DataForm
│   │   ├── data_form.py # Config the DataForm
│   │   ├── data_form_runtime.py # Dynamic coroutine-based forms
│   │   ├── fields.py # Fields - Number, Text, Choice
│   │   ├── __init__.py
│   │   └── manager.py # Manager DataForm in conversation.py
│   ├── helpers.py # Helpers for client
│   ├── hotreload.py # Hot reload client
│   ├── __init__.py
│   ├── middleware.py # Middleware client
│   ├── mock.py # Mock Network - Dry Run (شبیه‌سازی ربات بدون اتصال واقعی)
│   ├── plugins.py # Plugins client
│   ├── scheduler.py # Scheduler for scheduling tasks
│   ├── signals.py # Signals (like Django Framework)
│   ├── stats.py # Stats Messages
│   ├── dashboard.py # Dashboard for stats Messages
│   └── webhook_server.py # Web Server client for webhook local
├── db # DataBases
│   ├── database.py # DataBase ORM fastrub
│   ├── __init__.py
│   ├── message_keeper.py # DB Message Keeper for find message by message id
│   └── session.py # DB Sessions fastrub({name}.faru)
├── __init__.py
├── network # Network fastrub
│   ├── __init__.py
│   └── network.py # Network fastrub - Httpx
├── pyrightconfig.json # Config for Pyright Extension to ignore errors for code that runs synchronously but is async
├── pyrubi # UserBot - Pyrubi(Forked)
│   ├── client # core client
│   │   ├── client.py # core client - API to fast_rub/methods
│   │   ├── plugins.py # plugin client
│   │   └── __init__.py
│   ├── crypto # Cryper
│   │   ├── crypto.py # De/En cryper Conect UserBot rubika
│   │   └── __init__.py
│   ├── enums.py # Enums client
│   ├── exceptions.py # Exceptions
│   ├── filters.py # Filters Messages
│   ├── __init__.py
│   ├── methods # API Methods
│   │   ├── __init__.py
│   │   └── methods.py # Concter to rubika API
│   ├── network # Network UserBot
│   │   ├── helper.py # Helper network
│   │   ├── __init__.py
│   │   ├── network.py # Network API
│   │   └── socket.py # Web Socket rubika
│   ├── sessions # Session
│   │   ├── __init__.py
│   │   └── sessions.py # Session manager
│   ├── types # Types
│   │   ├── __init__.py
│   │   └── socket # Types Web Socket
│   │       ├── __init__.py
│   │       └── message.py # Message Class
│   └── utils # Utils UserBot
│       ├── antispam.py # AntiSpam یوزربات - حذف/اخطار/سکوت/بن
│       ├── configs.py # Config client
│       ├── __init__.py
│       ├── reacrions.py # ReActions utils
│       └── utils.py # Utils UserBot
├── type # Conect to types folder
│   └── __init__.py
├── types # Types fastrub
│   ├── errors.py # Exception fastrub
│   ├── exceptions.py # Alias errors.py
│   ├── forms.py # Alias fast_rub/core/forms
│   ├── get_type.py # Utils for Update Class
│   ├── auto_failover.py # Auto Failover handlers
│   ├── __init__.py
│   ├── metadata.py # Utils for Update Class - MetaData Message
│   ├── models # Models client
│   │   ├── base_model # Base Models for Bot & Chat Classs
│   │   ├── bot.py # Bot Model
│   │   ├── chat.py # Chat Model
│   │   └── __init__.py
│   ├── props.py
│   ├── prop_update.py
│   ├── update_button.py # Inline Message/Update Type fastrub
│   ├── update.py # Message/Update Type fastrub
│   └── webhook.py # WebHook config
└── utils # Utils fastrub
    ├── antispam.py # Anti Spam client
    ├── cache.py # Cache client
    ├── colors.py # Utils for color print client(display_welcome)
    ├── encryption.py # Crypter token bot
    ├── filters.py # Filters for Messages
    ├── __init__.py
    ├── inline_filters.py # InlineFilters for Inline Messages
    ├── logger.py # Logger client
    ├── metadata.py # Creator text for format Markdown/HTML
    ├── snapshot.py # SnapShot JSON client
    └── template # Template Engine
        ├── __init__.py # Package initialization and public exports
        ├── context.py # Template context and variable management
        ├── engine.py # Core template rendering engine
        ├── exceptions.py # Template-specific exceptions
        ├── expressions.py # Expression evaluation and value resolution
        ├── filters.py # Template filters and value transformations
        ├── lexer.py # Tokenization of template source
        ├── parser.py # Parsing tokens and template syntax
        └── loader.py # Loading templates from different sources
    ├── text_parser.py # Text Parser MetaData for text message - Markdown | HTML
    ├── utils.py # More utils
    ├── request_filter.py
    ├── version.py # Version fastrub
    └── wait_manager.py # Manager Waiting for sending request(send_message, ban, ...)
```

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## ⚡ کارایی

بنچمارک: 10 پیام متوالی، در شرایط شبکه ضعیف.

| کتابخانه | میانگین زمان | کندترین | سریعترین | انحراف |
|----------|-----------|-----------|-----------|-----------|
| fast_rub | ~۰.۱۵s ثانیه | ۰.۲۵s | ۰.۰۸s | ۰.۱۳s |
| کتابخانه A | ~۰.۵۱s ثانیه | ۰.۵۹s | ۰.۴۲s | ۰.۱۷s |
| کتابخانه B | ~۰.۱۸s ثانیه | ۰.۳۶s | ۰.۱۲s | ۰.۲۴s |
| کتابخانه C | ~۰.۷۰s ثانیه | ۳.۰۷s | ۰.۲۳s | ۲.۸۴s

> توجه: نام نمونه‌ها به احترام جامعه ناشناس شده.

**چرا سریع؟**
- httpx با مالتی‌پلکسینگ
- استخر اتصال پایدار
- async-native (بدون سربار sync/async wrapper)

---

## ⚠️ نکته درباره pyrubi

فست روب از یوزر بات پشتیبانی میکند
بخش/پوشه pyrubi فورکی از [AliGanji1/pyrubi](https://github.com/AliGanji1/pyrubi) است که برای قسمت یوزر بات استفاده شده است که دارای لایسنس MIT بوده.

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## ویژگی های یوزربات فورک شده فست روب نسبت به پایروبی
- async شدن کتابخانه
- اضافه شدن قابلیت های بزرگ و جدی
- تایپ هینت ها منظم و ساختارمندتر
- مستندات کامل
- افزایش سرعت با اضافه شدن httpx
- بهینه تر شدن برخی بخش ها
- کاهش سربار های اضافی و ادغام کلاینت و متود ها
- آپدیت های منظم(در مقابل پایروبی که چندین سال آپدیت نشده)
- حل مشکل لاگین شدن به حساب روبیکا بدون لاگ اوت شدن نشست

---

## 📚 مستندات

- [مستندات رسمی](https://fast-rub.ParsSource.ir) | [مستندات رسمی(گیتهاب)](https://oandone.github.io/fast_rub)
- [گیت‌هاب](https://github.com/OandONE/fast_rub)
- [PyPI](https://pypi.org/project/fastrub/)

### مستندات خام جیسون مناسب AI
- [متود ها](/docs/methods.json)
- [متود ها مینیفای](/docs/methods.min.json)
- [مدل ها](/docs/models.json)
- [مدل ها مینیفای](/docs/models.min.json)
- [قابلیت ها](/docs/features.json)
- [قابلیت ها مینیفای](/docs/features.min.json)
- [یوزربات(پایروبی)](/docs/pyrubi.json)
- [یوزربات(پایروبی) مینیفای](/docs/pyrubi.min.json)
- [نکات قبل از شروع نوشتن ربات](/docs/prerequisites.json)
- [نکات قبل از شروع نوشتن ربات مینیفای](/docs/prerequisites.min.json)
- [کل داکیومنت یکپارچه](/docs/all.json)
- [کل داکیومنت یکپارچه مینیفای](/docs/all.min.json)

### اجرای محلی مستندات

صفحات HTML برای تزریق هش JSON به سرور یا build استاتیک نیاز دارند:

```bash
pip install fastapi uvicorn
uvicorn docs_server.app:app --host 127.0.0.1 --port 8000
```

سپس `http://127.0.0.1:8000/features/index.html` را باز کنید.

برای ساخت خروجی استاتیک (مثلاً GitHub Pages):

```bash
python -m docs_server.build --out _site
```

workflow آماده: [`.github/workflows/docs.yml`](.github/workflows/docs.yml:1).
جزئیات معماری، کش، مینیفای و استقرار:
[docs_server/README.md](docs_server/README.md:1)

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 🗺️ رودمپ تکمیل نشده

| قابلیت / باگ |
|---------|
| Plug Hub |
| پل با تلگرام - FastTel |
| افزودن دستورات CLI |
| pytest & pytest-asyncio |
| ربات های آماده |
| تغییرات بزرگ برای نسخه 7 پایدار|

> هر قابلیتی اضافه شود/مشکلی دیباگ شود از این رودمپ حذف خواهد شد.

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

## نسخه 7

| تغییر | وضعیت |
| ----- | ----- |
| پاکسازی پراپرتی های منسوخ شده کلاس Update(Message) | ✅ |
| حذف ورودی run_start در بات و یوزربات | ✅ |
| ادغام methods.py و client.py در یوزربات | ✅ |
| بهبود معماری ORM | ✅ |
| حذف ورودی return_task از متود ها | ✅ |
| اصلاح اشتباه تایپی ورودی متود get_messages در کلاس کلاینت | ✅ |
| حذف ورودی cache_max_size و cache_ttl در کلاینت | ✅ |
| حذف ورودی های token, max_retries, max_retries_download, max_retries_upload در نتورک بات | ✅ |
| اصلاح فیلتر is_pictutre اشتباه تایپی | ✅ |
| تغییر مسیر cli.py , version.py | ✅ |
| استاندارد معماری ورودی متود send_text | ✅ |
| مهاجرت به httpx2 | ✅ |
| جداسازی بخش های غیر حیاتی از core به utils | ✅ |
| حذف وابستگی websockets به httpx2[ws] | ✅ |
| تعریف و پرتاب بهتر خطا ها | ❌ |
| تفکیک ورودی های کلاس کلاینت به کانفیگ های جدا | ❌ |
| تایین نسخه دقیق وابستگی ها برای ثبات بیشتر | ❌ |
| تغییر ورودی input به data در نتورک یوزربات برای خوانایی بیشتر | ❌ |
| اضافه شدن قابلیت های جانبی کلاینت یوزربات برای ربات هایی مانند موزیکال | ❌ |
| بازنویسی داکیومنت برای تبدیل داکیومنت به داک استرینگ و خواندن اطلاعات از تایپ هینت ها و داک استرینگ ها | ❌ |
| نوشتن تست های خودکار | ❌ |
| ریویو تمام کد ها | ❌ |
| نسخه پایدار | ❌ |

---

## ❤️ مشارکت

برای مشارکت فایل [CONTRIBUTING.md](CONTRIBUTING.md) را مطالعه کنید.

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

## 📄 لایسنس

این پروژه تحت لایسنس **MIT** منتشر شده است.

[⬆ بازگشت به فهرست](#-فهرست-مطالب)

---

<p align="center">ساخته‌شده با ❤️ توسط <strong>سید محمد حسین موسوی رجا | OandONE</strong></p>
