# تاریخچه تغییرات

## نسخه ۷.۰.۰ (در حال توسعه)

### تغییرات ناسازگار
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

### راهنمای مهاجرت
برای مشاهده تغییرات ناسازگار و نحوه انتقال پروژه از نسخه ۶ به ۷، به [راهنمای مهاجرت](MIGRATION.md) مراجعه کنید.
