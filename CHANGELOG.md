# تاریخچه تغییرات

## نسخه 6 به 7

### پخش و مدیریت Voice Chat در Userbot
- اضافه‌شدن \`VoiceChatManager\` برای مدیریت Sessionهای مستقل گروه و کانال از طریق \`client.voice_chats\`.
- اضافه‌شدن \`VoiceChatSession\` و \`VoiceChatPlayer\` برای پخش فایل، URL و استریم‌های سازگار با PyAV/FFmpeg.
- اضافه‌شدن کنترل‌های pause، resume، stop، تنظیم حجم صدا، seek و تغییر سرعت در بازهٔ ۰٫۵ تا ۲ برابر.
- اضافه‌شدن ویژگی‌های position، duration و speed و رویدادهای seeked و speed_changed.
- گسترش Timeline برای زمان‌بندی seek و تغییر سرعت در کنار کنترل‌های قبلی.
- جایگزینی ورودی MediaPlayer با ترک صوتی PyAV؛ فقط استریم صوتی decode می‌شود و منابع decode با بستن Player آزاد می‌شوند.
- اضافه‌شدن پشتیبانی پارامترهای format، options و timeout برای تنظیم ورودی‌های FFmpeg/PyAV.
- اضافه‌شدن Extraهای اختیاری RTC همراه NumPy؛ نصب پیشنهادی: \`pip install "fastrub[userbot,userbot-rtc]"\`.
- Seek برای منبع‌های قابل جست‌وجو در دسترس است؛ محدودیت‌های HLS و استریم زنده به demuxer و سرور منبع بستگی دارد.
- Queue و Playlist در سطح برنامه باقی می‌مانند.

### معماری Client (Bot API)
- تفکیک کلاس بزرگ Client به Mixinهای مسئولیت‌محور در ماژول‌های مستقل داخل \`fast_rub.core.client\`.
- حفظ API عمومی و مسیر واردسازی \`fast_rub.core.client.Client\` بدون تغییر.

### کانفیگ‌های Client
- اضافه‌شدن کانفیگ‌های گروهی مستقل برای Session، Network، Logging، Polling، Message، Storage، Stats و Wait.
- حفظ ورودی‌های قبلی سازندهٔ Client برای سازگاری؛ کانفیگ هر گروه در صورت ارائه، مرجع مقدارهای همان گروه است.
- پشتیبانی از دریافت \`SessionConfig\` به‌عنوان ورودی اول Client و تبدیل خودکار رشتهٔ نام سشن به آن.
- پشتیبانی از دیکشنری‌های تو‌در‌تو برای کانفیگ‌های جدید در \`Client.from_config()\`.

### دریافت پیام‌ها با Polling
- در ابتدای هر `run()`، ربات به‌صورت پیش‌فرض تاریخچه را بدون اجرای هندلر رد می‌کند، حتی اگر فایل سشن حذف شده باشد. برای پردازش آپدیت‌های معوق از offset سشن، `drop_pending_updates=False` بگذارید.
- محدودیت ۵ ثانیه‌ای در Polling عادی حذف شد (`max_update_age=None`). قطع و وصل شبکه در همان اجرا باعث رد شدن دوبارهٔ صف نمی‌شود. هر دو گزینه در `Client` و `PollingConfig` در دسترس‌اند.

### تغییرات ناسازگار
- تغییر زمان اجرای `on_shutdown`: این هوک پس از توقف سرویس‌های دریافت آپدیت و تسک‌های در حال اجرا، اما پیش از بستن Stats، Network و Session اجرا می‌شود. برای کدی که باید بعد از آزادسازی منابع اجرا شود از `on_closed` استفاده کنید؛ `on_close` نیز برای حفظ رفتار قبلی، alias همین هوک جدید است.
- انتقال تعریف Exceptionها به بستهٔ مستقل \`fast_rub.exceptions\`؛ مسیرهای قدیمی import برای سازگاری حفظ شدند.
- حذف پارامتر \`raise_errors\` از \`DataBase\`؛ خطاهای واقعی دیتابیس اکنون به‌صورت پیش‌فرض با Exceptionهای نوع‌دار پرتاب می‌شوند.
- تغییر مکان ورودی متود send_text در کلاس Client. ورودی text به عنوان ورودی دوم شد و ورودی chat_id به عنوان ورودی اول(استاندارد تمام متود ها)
- تغییر مسیر فایل cli.py از ریشه منبع پروژه به utils/
- تغییر مسیر فایل version.py از utils/ به ریشه منبع پروژه
- حذف فیلتر is_pictutre که در اثر اشتباه تایپی نوشته شده بود
- حذف ورودی run_start در کلاس کلاینت
- خذف ورودی run_start در کلاس کلاینت یوزربات(پایروبی)
- حذف پراپرتی های منسوخ شده کلاس Update(Message)
- حذف ورودی return_task در کلاس Client, Update(Message)
- حذف ورودی max_retries_upload, max_retries_download, max_retries در کلاس Network
- تغییر ورودی get_befor به get_before در متود get_messages کلاس Client
- حذف ورودی base_urls در کلاس Network
- حذف ورودی token در کلاس Network
- حذف ورودی cache_max_size, cache_ttl در کلاس Client
- تغییر مسیر فایل background.py, admin.py, dashboard.py, scheduler.py از core به utils
- حذف دایرکتوری type/ منسوخ شده
- تغییرات بزرگ در معماری ORM
- تغییر وابستگی websockets در socket.py در نتورک یوزربات به httpx2[ws]

### اصلاحات چرخهٔ عمر Client
- جلوگیری از لغو Task فعلی هنگام فراخوانی `stop()` یا `close()` از داخل Handler؛ سایر Handlerهای در حال اجرا همچنان لغو و منتظر پایان آن‌ها می‌مانیم.
- پایش خطای Taskهای Polling و Webhook؛ حفظ مسیر سالم در Auto Failover و انتشار خطا در صورت نبود مسیر جایگزین.
- ثبت وضعیت Started فقط پس از تکمیل موفق راه‌اندازی؛ در صورت شکست راه‌اندازی، منابعی که تا آن مرحله ایجاد شده‌اند پاک‌سازی می‌شوند و خطای اصلی حفظ می‌شود.
- امکان راه‌اندازی دوبارهٔ همان Bot Client با فراخوانی `start()` پس از `close()` کامل؛ تنظیمات، لاگر و Middlewareهای ثبت‌شده حفظ می‌شوند.

### بهبودهای مدیریت خطا
- استفاده از \`ValueError\` و \`TypeError\` برای خطاهای مربوط به مقدار و نوع ورودی، در مواردی که با معنای خطا سازگارند.
- انتقال Exceptionهای Bot API، Pyrubi، ORM، فرم‌ها و Template به ماژول‌های مستقل در بستهٔ \`fast_rub.exceptions\`.
- مشترک‌سازی منطق بررسی Message ID بدون ادغام سلسله‌مراتب خطاهای Bot API و Pyrubi.
- اضافه‌شدن \`PyrubiUploadError\` و \`PyrubiDownloadError\`؛ خطای اصلی انتقال پس از پایان تلاش‌ها به‌عنوان علت Exception حفظ می‌شود.
- اصلاح مسیر پرتاب خطاهای پاسخ API در Pyrubi و مدیریت پاسخ‌های خطای ناشناخته با Exception نوع‌دار به‌جای \`KeyError\`.

### راهنمای مهاجرت
برای مشاهده تغییرات ناسازگار و نحوه انتقال پروژه از نسخه ۶ به ۷، به [راهنمای مهاجرت](MIGRATION.md) مراجعه کنید.
