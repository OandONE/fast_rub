import unittest
from fast_rub.types.auto_failover import AutoFailoverConfig
from fast_rub.types.hotreload_config import HotReloadConfig, _default_hotreload_filter

class ConfigValidationTests(unittest.TestCase):
    def test_auto_failover_rejects_non_positive_values(self):
        with self.assertRaises(ValueError):
            AutoFailoverConfig(check_interval=0)
        with self.assertRaises(ValueError):
            AutoFailoverConfig(failure_timeout=-1)
        with self.assertRaises(ValueError):
            AutoFailoverConfig(recovery_successes=0)

    def test_hotreload_paths_and_timing_validation(self):
        with self.assertRaises(TypeError):
            HotReloadConfig(watch_paths="src")
        with self.assertRaises(ValueError):
            HotReloadConfig(debounce=-1)
        self.assertTrue(_default_hotreload_filter(None, "src/app.py"))
        self.assertFalse(_default_hotreload_filter(None, "src/__pycache__/app.pyc"))
