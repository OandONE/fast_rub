# پخش و مدیریت Voice Chat در Userbot

فست‌روب علاوه بر متد سطح پایین `play_voice`، یک API مدیریتی برای پخش صدا در Voice Chat دارد. این API برای ساخت موزیک‌بات‌ها و برنامه‌هایی که باید چند تماس صوتی را مستقل مدیریت کنند طراحی شده است.

## نصب وابستگی

```bash
pip install "fastrub[userbot,userbot-rtc]"
```

این قابلیت از `aiortc` و PyAV استفاده می‌کند. برای فرمت‌ها و آدرس‌های شبکه‌ای مختلف، پشتیبانی پروتکل و کدک در PyAV/FFmpeg سیستم نیز اهمیت دارد.

## شروع سریع

```python
import asyncio
from fast_rub.pyrubi import Client

bot = Client("my_userbot")

async def main():
    await bot.start()

    session = bot.voice_chats.for_chat("g0YOUR_GROUP_GUID")
    player = await session.play(
        "https://example.com/audio.mp3",
        volume=0.8,
    )

    # بعد از یک دقیقه، صدا روی ۷۰ درصد قرار می‌گیرد.
    player.timeline.at(60).set_volume(0.7)

    await asyncio.sleep(30)
    await player.pause()
    await asyncio.sleep(5)
    await player.resume()

    # توقف فایل، بدون ترک Voice Chat
    await player.stop()

    # ترک Voice Chat و آزادسازی منابع
    await session.close()

    await bot.voice_chats.close_all()

asyncio.run(main())
```

## مدیریت چند چت

هر GUID یک Session مستقل دارد. بنابراین پخش در یک گروه، Player گروه دیگر را متوقف نمی‌کند.

```python
first = bot.voice_chats.for_chat("g0GROUP_GUID")
second = bot.voice_chats.for_chat("c0CHANNEL_GUID")

first_player = await first.play("first.mp3")
second_player = await second.play("second.mp3")
```

برای بستن همهٔ Sessionهای ساخته‌شده:

```python
await bot.voice_chats.close_all()
```

## کنترل Player

متدهای async در دسترس:

- `await player.pause()` — مکث پخش
- `await player.resume()` — ادامهٔ پخش
- `await player.stop()` — توقف منبع صوتی؛ اتصال Voice Chat باقی می‌ماند
- `await player.set_volume(0.7)` — تنظیم بلندی صدا از `0.0` تا `1.0`

برای جایگزین‌کردن فایل، دوباره `session.play(...)` را فراخوانی کنید. اگر Session هنوز به Voice Chat متصل باشد، منبع قبلی با منبع جدید جایگزین می‌شود.

## زمان‌بندی عملیات

`player.timeline.at(seconds)` زمان را نسبت به لحظهٔ ثبت همان عملیات حساب می‌کند:

```python
player.timeline.at(60).set_volume(0.7)
player.timeline.at(90).pause()
player.timeline.at(105).resume()
player.timeline.at(180).stop()
```

با توقف Player، عملیات زمان‌بندی‌شدهٔ باقی‌مانده لغو می‌شوند.

## رویدادها

```python
async def when_finished(current_player):
    print("پخش تمام شد")

player.on("ended", when_finished)
```

رویدادهای فعلی: `ended`، `paused`، `resumed`، `stopped` و `volume_changed`.

## منابع صوتی و محدودیت‌ها

- مسیر فایل محلی و URL مستقیم صوتی قابل استفاده است.
- پشتیبانی از HLS، M3U8 و فرمت‌های دیگر به قابلیت‌های FFmpeg/PyAV نصب‌شده بستگی دارد.
- هر Session در هر لحظه یک منبع خروجی دارد؛ اجرای هم‌زمان چند Player در یک Voice Chat در این نسخه هدف‌گذاری نشده است.
- مدیریت Queue و Playlist عمداً در سطح برنامه باقی می‌ماند تا منطق اختصاصی هر موزیک‌بات به هستهٔ ارتباط صوتی تحمیل نشود.
- کنترل Seek و تغییر سرعت پخش در این نسخه ارائه نشده‌اند؛ به‌جای API ظاهری، ابتدا باید مسیر پردازش و زمان‌بندی فریم‌ها برای این کنترل‌ها به‌صورت مستقل و قابل‌آزمایش پیاده‌سازی شود.

در پایان برنامه، `await bot.voice_chats.close_all()` را فراخوانی کنید تا Taskهای heartbeat، ترک‌ها و اتصال‌های باقی‌مانده آزاد شوند.
