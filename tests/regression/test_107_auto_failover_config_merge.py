import unittest
from fast_rub import Client
from fast_rub.types.auto_failover import AutoFailoverConfig

class AutoFailoverConfigMergeTests(unittest.TestCase):
    def test_decorator_values_override_client_defaults(self):
        client = Client("failover", dry_run=True, auto_failover=AutoFailoverConfig(check_interval=8, failure_timeout=20, recovery_successes=3))
        result = client._resolve_auto_failover_config(AutoFailoverConfig(check_interval=2))
        self.assertEqual(result, {"check_interval": 2, "failure_timeout": 20, "recovery_successes": 3})

    def test_no_config_uses_builtin_defaults(self):
        client = Client("failover-default", dry_run=True)
        result = client._resolve_auto_failover_config()
        self.assertEqual(result, {"check_interval": 5.0, "failure_timeout": 15.0, "recovery_successes": 5})
