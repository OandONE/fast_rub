import asyncio
import logging
from datetime import datetime, timedelta
from ..core.async_sync import wrap_all_async_methods
from . import Utils

from collections.abc import Callable


class Scheduler:
    """زمان‌بندی کارهای تکراری"""

    def __init__(self, logger: logging.Logger | None = None):
        self._tasks: list[asyncio.Task] = []
        self._logger = logger or logging.getLogger("fast_rub.scheduler")

    @staticmethod
    def _parse_daily_time(time_str: str) -> tuple[int, int]:
        """Validate and parse a 24-hour HH:MM time string."""
        if not isinstance(time_str, str):
            raise TypeError("at must be a string in HH:MM format")

        parts = time_str.split(":")
        if len(parts) != 2 or not all(part.isdecimal() for part in parts):
            raise ValueError("at must use HH:MM format")

        hour, minute = map(int, parts)
        if not 0 <= hour <= 23 or not 0 <= minute <= 59:
            raise ValueError("at must be a valid 24-hour time (00:00-23:59)")

        return hour, minute

    def every(
        self,
        seconds: int = 0,
        minutes: int = 0,
        hours: int = 0,
        days: int = 0,
        weeks: int = 0,
        months: int = 0,
        at: str | None = None
    ):
        """تعریف یه کار زمان‌بندی شده"""
        interval_parts = (seconds, minutes, hours, days, weeks, months)
        for value in interval_parts:
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError("Interval components must be integers")
            if value < 0:
                raise ValueError("Interval components must be non-negative")

        if at is not None:
            self._parse_daily_time(at)
            if any(interval_parts):
                raise ValueError("Interval components cannot be combined with at")
            daily_time_text = at
            total_seconds = 0
        else:
            daily_time_text = None
            total_seconds = (
                seconds +
                minutes * 60 +
                hours * 3600 +
                days * 86400 +
                weeks * 604800 +
                months * 2592000
            )
            if total_seconds <= 0:
                raise ValueError("Interval must be greater than zero")

        def decorator(
            func: Callable
        ):
            if daily_time_text is not None:
                task = asyncio.create_task(self._run_daily_at(func, daily_time_text))
            else:
                task = asyncio.create_task(self._run_interval(func, total_seconds))
            self._tasks.append(task)
            return func

        return decorator

    @staticmethod
    def _parse_cron_field(
        field: str,
        min_val: int,
        max_val: int
    ) -> set[int]:
        """پارس یک فیلد cron به مجموعه مقادیر و اعتبارسنجی محدوده آن"""
        if not isinstance(field, str) or not field or min_val > max_val:
            raise ValueError("Invalid cron field")

        values: set[int] = set()
        for part in field.split(","):
            if not part:
                raise ValueError(f"Invalid cron field: {field!r}")

            has_step = "/" in part
            if part.count("/") > 1:
                raise ValueError(f"Invalid cron field: {field!r}")

            if has_step:
                base, step_text = part.split("/", 1)
                if not step_text.isdecimal():
                    raise ValueError(f"Invalid cron step: {step_text!r}")
                step = int(step_text)
                if step <= 0:
                    raise ValueError("Cron step must be greater than zero")
            else:
                base = part
                step = 1

            if base == "*":
                start, end = min_val, max_val
            elif "-" in base:
                bounds = base.split("-")
                if len(bounds) != 2 or not all(value.isdecimal() for value in bounds):
                    raise ValueError(f"Invalid cron range: {base!r}")
                start, end = map(int, bounds)
            else:
                if not base.isdecimal():
                    raise ValueError(f"Invalid cron value: {base!r}")
                start = int(base)
                end = max_val if has_step else start

            if start < min_val or end > max_val or start > end:
                raise ValueError(
                    f"Cron value/range {base!r} is outside {min_val}-{max_val}"
                )

            values.update(range(start, end + 1, step))

        return values

    @staticmethod
    def _next_cron_time(
        minutes,
        hours,
        days,
        months,
        weekdays,
        *,
        day_of_month_wildcard: bool = False,
        weekday_wildcard: bool = False,
        now: datetime | None = None
    ) -> datetime | None:
        """پیدا کردن زمان بعدی cron با پیمایش روزها، نه تک‌تک دقایق"""
        if not minutes or not hours or not days or not months or not weekdays:
            return None

        current_time = datetime.now() if now is None else now
        start = current_time.replace(second=0, microsecond=0) + timedelta(minutes=1)
        # معادل سقف پنج‌سالهٔ پیاده‌سازی قبلی، با تعداد بسیار کمتری تکرار
        deadline = start + timedelta(minutes=(525600 * 5) - 1)
        day_cursor = start.replace(hour=0, minute=0)
        ordered_minutes = sorted(minutes)
        ordered_hours = sorted(hours)

        while day_cursor.date() <= deadline.date():
            cron_weekday = (day_cursor.weekday() + 1) % 7
            day_of_month_matches = day_cursor.day in days
            weekday_matches = cron_weekday in weekdays

            if day_of_month_wildcard and weekday_wildcard:
                day_matches = True
            elif day_of_month_wildcard:
                day_matches = weekday_matches
            elif weekday_wildcard:
                day_matches = day_of_month_matches
            else:
                # رفتار استاندارد cron: در صورت محدود بودن هر دو فیلد، OR
                day_matches = day_of_month_matches or weekday_matches

            if day_cursor.month in months and day_matches:
                for hour in ordered_hours:
                    for minute in ordered_minutes:
                        candidate = day_cursor.replace(hour=hour, minute=minute)
                        if candidate < start:
                            continue
                        if candidate > deadline:
                            return None
                        return candidate

            day_cursor += timedelta(days=1)

        return None

    async def _run_cron(
        self,
        func,
        minutes,
        hours,
        days,
        months,
        weekdays,
        day_of_month_wildcard: bool = False,
        weekday_wildcard: bool = False
    ):
        """حلقه اجرای cron"""
        while True:
            target = self._next_cron_time(
                minutes,
                hours,
                days,
                months,
                weekdays,
                day_of_month_wildcard=day_of_month_wildcard,
                weekday_wildcard=weekday_wildcard
            )
            if target is None:
                self._logger.error("Cron: no matching time in the next 5 years")
                return
            wait = (target - datetime.now()).total_seconds()
            self._logger.info(f"Cron: next run at {target} ({wait:.0f}s)")
            await asyncio.sleep(wait)
            await Utils.run_handler(func)

    def add_cron(
        self,
        cron_expr: str,
        func: Callable
    ):
        """اضافه کردن یه تسک با سینتکس cron لینوکس"""
        parts = cron_expr.split()
        if len(parts) != 5:
            raise ValueError(
                "Cron expression must have 5 fields: minute hour day month weekday"
            )

        minutes = self._parse_cron_field(parts[0], 0, 59)
        hours = self._parse_cron_field(parts[1], 0, 23)
        days = self._parse_cron_field(parts[2], 1, 31)
        months = self._parse_cron_field(parts[3], 1, 12)
        weekdays = self._parse_cron_field(parts[4], 0, 7)
        day_of_month_wildcard = "*" in parts[2]
        weekday_wildcard = "*" in parts[4]

        # Normalize 7 -> 0 (Sunday)
        if 7 in weekdays:
            weekdays.discard(7)
            weekdays.add(0)

        task = asyncio.create_task(
            self._run_cron(
                func,
                minutes,
                hours,
                days,
                months,
                weekdays,
                day_of_month_wildcard,
                weekday_wildcard
            )
        )
        self._tasks.append(task)
        return func

    def cron(
        self,
        cron_expr: str
    ):
        """دکوراتور برای زمان‌بندی با cron"""
        def decorator(
            func: Callable
        ):
            return self.add_cron(cron_expr, func)
        return decorator

    async def _run_interval(
        self,
        func: Callable,
        interval: int
    ):
        """اجرای تکراری با فاصله مشخص"""
        while True:
            await Utils.run_handler(func)
            await asyncio.sleep(interval)

    async def _run_daily_at(
        self,
        func: Callable,
        time_str: str
    ):
        """اجرای هر روز در ساعت مشخص"""
        hour, minute = self._parse_daily_time(time_str)

        while True:
            now = datetime.now()
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

            if target <= now:
                target += timedelta(days=1)

            wait_seconds = (target - now).total_seconds()
            self._logger.info(f"Scheduler: {wait_seconds:.0f} ثانیه تا {time_str}")
            await asyncio.sleep(wait_seconds)

            await Utils.run_handler(func)

    def cancel_all(self):
        """لغو همه کارهای زمان‌بندی شده"""
        for task in self._tasks:
            if not task.done():
                task.cancel()
        self._tasks.clear()

    @property
    def count(self) -> int:
        return len([t for t in self._tasks if not t.done()])


wrap_all_async_methods(Scheduler)
