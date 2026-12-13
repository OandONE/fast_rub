import unittest
from fast_rub.utils.scheduler import Scheduler

class SchedulerCronFieldTests(unittest.TestCase):
    def test_wildcards_ranges_steps_and_lists(self):
        self.assertEqual(Scheduler._parse_cron_field("*", 1, 3), {1, 2, 3})
        self.assertEqual(Scheduler._parse_cron_field("2-4", 1, 9), {2, 3, 4})
        self.assertEqual(Scheduler._parse_cron_field("*/2", 0, 5), {0, 2, 4})
        self.assertEqual(Scheduler._parse_cron_field("1,3,5", 0, 5), {1, 3, 5})

    def test_cron_expression_requires_five_fields(self):
        scheduler = Scheduler()
        with self.assertRaises(ValueError):
            scheduler.add_cron("* * *", lambda: None)
