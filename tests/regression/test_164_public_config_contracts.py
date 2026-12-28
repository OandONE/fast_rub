"""Public configuration object contracts documented for Client construction."""

import unittest

from fast_rub import Client, LoggingConfig
from fast_rub.types import AutoFailoverConfig, WebhookConfig


class PublicConfigContractsTests(unittest.TestCase):
    def test_webhook_config_exposes_documented_defaults(self):
        config = WebhookConfig()

        self.assertEqual(config.url, "")
        self.assertEqual(config.host, "0.0.0.0")
        self.assertEqual(config.port, 443)
        self.assertEqual(config.path_prefix, "/webhook")
        self.assertEqual(config.backend, "fastapi")
        self.assertFalse(config.use_token_in_url)

    def test_webhook_config_keeps_explicit_public_values(self):
        config = WebhookConfig(
            url="https://example.test",
            host="127.0.0.1",
            port=8080,
            path_prefix="/hooks",
            backend="flask",
            use_token_in_url=True,
        )

        self.assertEqual(config.url, "https://example.test")
        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.port, 8080)
        self.assertEqual(config.path_prefix, "/hooks")
        self.assertEqual(config.backend, "flask")
        self.assertTrue(config.use_token_in_url)

    def test_auto_failover_config_preserves_public_thresholds(self):
        config = AutoFailoverConfig(
            check_interval=2.5,
            failure_timeout=7.5,
            recovery_successes=3,
        )

        self.assertEqual(config.check_interval, 2.5)
        self.assertEqual(config.failure_timeout, 7.5)
        self.assertEqual(config.recovery_successes, 3)

    def test_client_accepts_documented_webhook_and_failover_configs(self):
        webhook = WebhookConfig(
            url="https://example.test",
            path_prefix="/rubika",
            port=8088,
        )
        failover = AutoFailoverConfig(
            check_interval=3,
            failure_timeout=9,
            recovery_successes=2,
        )

        client = Client(
            "public-config-client",
            dry_run=True,
            webhook=webhook,
            auto_failover=failover,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )

        # Construction through the documented keyword arguments must succeed.
        self.assertIsInstance(client, Client)
        self.assertEqual(webhook.path_prefix, "/rubika")
        self.assertEqual(failover.recovery_successes, 2)


if __name__ == "__main__":
    unittest.main()
