# پخش و مدیریت Voice Chat در Userbot

Fast Rub برای ساخت موزیک‌بات‌ها یک API مدیریتی روی Userbot ارائه می‌کند. مدیریت اتصال، منبع صدا و کنترل‌های پخش از منطق خود موزیک‌بات جدا هستند.

## نصب

```bash
pip install "fastrub[userbot,userbot-rtc]"
```

این Extra، وابستگی‌های Userbot و RTC از جمله aiortc، PyAV و NumPy را نصب می‌کند. پشتیبانی از فرمت‌ها و پروتکل‌های شبکه به قابلیت‌های FFmpeg استفاده‌شده در بستهٔ PyAV بستگی دارد.

## شروع سریع

```python
import asyncio
from fast_rub.pyrubi import Client

bot = Client("music_userbot")

async def main():
    await bot.start()

    session = bot.voice_chats.for_chat("g0YOUR_GROUP_GUID")
    player = await session.play("https://example.com/audio.mp3", volume=0.8)

    player.timeline.at(60).set_volume(0.7)
    player.timeline.at(90).set_speed(2.0)
    player.timeline.at(120).seek(45)

    await asyncio.sleep(30)
    await player.pause()
    await asyncio.sleep(5)
    await player.resume()

    await player.stop()
    await session.close()
    await bot.voice_chats.close_all()
    await bot.close()

asyncio.run(main())
```

## مدیریت Sessionها

هر GUID گروه یا کانال یک Session مستقل دارد. پخش در یک گروه، Player گروه دیگر را متوقف نمی‌کند.

```python
first = bot.voice_chats.for_chat("g0GROUP_GUID")
second = bot.voice_chats.for_chat("c0CHANNEL_GUID")

first_player = await first.play("first.mp3")
second_player = await second.play("second.mp3")
```

برای بستن یک Session:

```python
await session.close()
```

برای بستن همهٔ Sessionهای مدیریت‌شده:

```python
await bot.voice_chats.close_all()
```

## کنترل Player

عملیات کنترلی به‌صورت async هستند:

| متد | کاربرد |
|---|---|
| `await player.pause()` | مکث پخش |
| `await player.resume()` | ادامهٔ پخش |
| `await player.stop()` | توقف منبع؛ اتصال Voice Chat باقی می‌ماند |
| `await player.set_volume(0.7)` | تنظیم حجم صدا از ۰ تا ۱ |
| `await player.seek(120)` | رفتن به ثانیهٔ ۱۲۰ منبع |
| `await player.set_speed(2.0)` | پخش با سرعت دو برابر |

سرعت قابل انتخاب در بازهٔ ۰٫۵ تا ۲ برابر است. فیلتر tempo در FFmpeg سرعت را بدون تغییر عمدی زیر و بمی صدا تغییر می‌دهد.

ویژگی‌های فقط‌خواندنی:

- `player.position`: موقعیت فعلی پخش برحسب ثانیه
- `player.duration`: مدت منبع برحسب ثانیه؛ برای منبع زنده ممکن است `None` باشد
- `player.speed`: سرعت فعلی پخش

برای جایگزین‌کردن منبع، دوباره `session.play(...)` را فراخوانی کنید. در هر Session فقط یک منبع خروجی فعال است.

## زمان‌بندی عملیات

`player.timeline.at(seconds)` زمان را از لحظهٔ ثبت عملیات و بر اساس ساعت واقعی حساب می‌کند:

```python
player.timeline.at(60).set_volume(0.7)
player.timeline.at(90).set_speed(1.5)
player.timeline.at(120).seek(45)
player.timeline.at(150).pause()
player.timeline.at(165).resume()
player.timeline.at(180).stop()
```

عملیات زمان‌بندی‌شده با توقف یا پایان Player لغو می‌شوند. مکث Player، ساعت Timeline را متوقف نمی‌کند.

## رویدادها

```python
async def when_finished(current_player):
    print("پخش تمام شد")

player.on("ended", when_finished)
```

رویدادهای موجود: `ended`، `paused`، `resumed`، `stopped`، `volume_changed`، `seeked` و `speed_changed`.

## منبع‌ها، فرمت‌ها و استریم‌ها

ورودی `source` می‌تواند مسیر فایل محلی یا URL باشد. PyAV/FFmpeg فرمت و پروتکل ورودی را تشخیص می‌دهد؛ بسته به build نصب‌شده می‌توان از فایل‌های صوتی متداول، URLهای مستقیم، HLS/M3U8 و استریم‌های زنده استفاده کرد.

در صورت نیاز می‌توان گزینه‌های demuxer/FFmpeg را نیز ارسال کرد:

```python
player = await session.play(
    "https://example.com/live",
    format="hls",
    options={"user_agent": "FastRub"},
    timeout=(10.0, 30.0),
)
```

- `format`: فرمت ورودی؛ در حالت پیش‌فرض تشخیص خودکار انجام می‌شود.
- `options`: دیکشنری گزینه‌های متنی FFmpeg.
- `timeout`: زمان انتظار اتصال/خواندن؛ می‌تواند عدد یا یک زوج `(open_timeout, read_timeout)` باشد.

Seek فقط برای منبع‌هایی کار می‌کند که demuxer آن‌ها قابلیت جست‌وجو داشته باشد. استریم زنده یا منبعی که seek را پشتیبانی نکند، هنگام فراخوانی `player.seek()` خطای `VoiceChatStateError` می‌دهد. پخش و تغییر سرعت برای منبع زنده به پشتیبانی فیلتر `atempo` در FFmpeg نصب‌شده وابسته است.

## محدودهٔ این API

- هر Session یک Player خروجی دارد.
- Queue و Playlist عمداً در سطح برنامه باقی می‌مانند؛ ترتیب آهنگ‌ها و سیاست‌های صف برای هر موزیک‌بات متفاوت است.
- این API مختص Userbot است و رفتار Bot API را تغییر نمی‌دهد.

در پایان برنامه `await bot.voice_chats.close_all()` را اجرا کنید تا Playerها، PeerConnectionها، heartbeatها و منابع PyAV آزاد شوند؛ اگر Client را با `await bot.start()` راه‌اندازی کرده‌اید، در انتها `await bot.close()` را هم برای بستن منابع شبکهٔ Client اجرا کنید.
