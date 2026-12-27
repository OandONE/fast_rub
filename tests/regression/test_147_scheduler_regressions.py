import asyncio
import unittest
from datetime import datetime

from fast_rub.utils.scheduler import Scheduler


class SchedulerIntervalValidationTests(unittest.TestCase):
    def test_every_rejects_zero_interval(self):
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            Scheduler().every()

    def test_every_rejects_negative_components(self):
        with self.assertRaisesRegex(ValueError, "non-negative"):
            Scheduler().every(seconds=-1, minutes=1)

    def test_every_accepts_positive_interval(self):
        decorator = Scheduler().every(seconds=1)
        self.assertTrue(callable(decorator))


class SchedulerCronValidationTests(unittest.TestCase):
    def test_rejects_values_outside_field_range(self):
        invalid_fields = (
            ("60", 0, 59),
            ("-1", 0, 59),
            ("1-60", 0, 59),
            ("0-24", 0, 23),
            ("13", 1, 12),
            ("8", 0, 7),
        )
        for field, minimum, maximum in invalid_fields:
            with self.subTest(field=field, maximum=maximum):
                with self.assertRaises(ValueError):
                    Scheduler._parse_cron_field(field, minimum, maximum)

    def test_rejects_malformed_steps_and_ranges(self):
        for field in ("*/0", "1/0", "*/-1", "5-2", "1,,2", "1/2/3", ""):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    Scheduler._parse_cron_field(field, 0, 59)

    def test_accepts_weekday_seven_for_sunday(self):
        self.assertEqual(Scheduler._parse_cron_field("0,7", 0, 7), {0, 7})

    def test_add_cron_rejects_out_of_range_before_registering_task(self):
        scheduler = Scheduler()
        with self.assertRaises(ValueError):
            scheduler.add_cron("70 * * * *", lambda: None)
        self.assertEqual(scheduler.count, 0)


class SchedulerCronMatchingTests(unittest.TestCase):
    def test_restricted_day_of_month_and_weekday_use_or(self):
        # 2026-01-01 is Thursday; Jan 5 is the first Monday.
        result = Scheduler._next_cron_time(
            minutes={0},
            hours={9},
            days={15},
            months={1},
            weekdays={1},
            now=datetime(2026, 1, 1, 8, 0),
            day_of_month_wildcard=False,
            weekday_wildcard=False,
        )
        self.assertEqual(result, datetime(2026, 1, 5, 9, 0))

    def test_wildcard_day_of_month_uses_weekday_only(self):
        result = Scheduler._next_cron_time(
            minutes={0},
            hours={9},
            days=set(range(1, 32)),
            months={1},
            weekdays={1},
            now=datetime(2026, 1, 1, 8, 0),
            day_of_month_wildcard=True,
            weekday_wildcard=False,
        )
        self.assertEqual(result, datetime(2026, 1, 5, 9, 0))

    def test_wildcard_weekday_uses_day_of_month_only(self):
        result = Scheduler._next_cron_time(
            minutes={0},
            hours={9},
            days={15},
            months={1},
            weekdays=set(range(7)),
            now=datetime(2026, 1, 1, 8, 0),
            day_of_month_wildcard=False,
            weekday_wildcard=True,
        )
        self.assertEqual(result, datetime(2026, 1, 15, 9, 0))

    def test_stepped_star_counts_as_unrestricted_day_field(self):
        # Linux cron treats a day field containing '*' as unrestricted for
        # the day-of-month/day-of-week OR rule. Here */2 matches odd dates,
        # but the restricted Thursday field must determine the next run.
        result = Scheduler._next_cron_time(
            minutes={0},
            hours={9},
            days=set(range(1, 32, 2)),
            months={3},
            weekdays={4},
            now=datetime(2026, 3, 1, 8, 0),
            day_of_month_wildcard=True,
            weekday_wildcard=False,
        )
        self.assertEqual(result, datetime(2026, 3, 5, 9, 0))

    def test_finds_next_leap_day_without_minute_by_minute_scan(self):
        result = Scheduler._next_cron_time(
            minutes={0},
            hours={0},
            days={29},
            months={2},
            weekdays=set(range(7)),
            now=datetime(2025, 3, 1, 0, 0),
            weekday_wildcard=True,
        )
        self.assertEqual(result, datetime(2028, 2, 29, 0, 0))

    def test_returns_none_for_impossible_calendar_date(self):
        result = Scheduler._next_cron_time(
            minutes={0},
            hours={0},
            days={31},
            months={2},
            weekdays=set(range(7)),
            now=datetime(2026, 1, 1, 0, 0),
            weekday_wildcard=True,
        )
        self.assertIsNone(result)


class SchedulerCronTaskTests(unittest.IsolatedAsyncioTestCase):
    async def test_cron_registration_still_creates_managed_task(self):
        scheduler = Scheduler()
        callback = lambda: None
        self.assertIs(scheduler.add_cron("*/10 * * * 7", callback), callback)
        self.assertEqual(scheduler.count, 1)
        task = scheduler._tasks[0]
        scheduler.cancel_all()
        await asyncio.gather(task, return_exceptions=True)
