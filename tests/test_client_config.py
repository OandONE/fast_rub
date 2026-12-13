import asyncio
import logging
import unittest

from fast_rub import (
    Client, SessionConfig, NetworkConfig, LoggingConfig, PollingConfig,
    MessageConfig, StorageConfig, StatsConfig, TransferConfig, WaitConfig,
    WaitManager,
)


class ClientConfigTests(unittest.TestCase):
    def test_string_session_is_wrapped_and_legacy_token_is_kept(self):
        client = Client("legacy-session", token="legacy-token", dry_run=True)
        self.assertIsInstance(client.session_config, SessionConfig)
        self.assertEqual(client.name_session, "legacy-session")
        self.assertEqual(client.token, "legacy-token")

    def test_session_config_can_be_the_first_argument(self):
        session = SessionConfig("configured-session", token="configured-token")
        client = Client(session, dry_run=True)
        self.assertIs(client.session_config, session)
        self.assertEqual(client.name_session, "configured-session")
        self.assertEqual(client.token, "configured-token")

    def test_session_config_rejects_a_second_token_argument(self):
        with self.assertRaises(TypeError):
            Client(SessionConfig("configured-session", token="one"), token="two")

    def test_partial_configs_keep_their_other_defaults(self):
        network = NetworkConfig(proxy="http://127.0.0.1:8080")
        client = Client("configured-session", network_config=network, dry_run=True)
        self.assertIs(client.network_config, network)
        self.assertEqual(client.proxy, "http://127.0.0.1:8080")
        self.assertEqual(client.time_out, 60.0)
        self.assertEqual(client.max_retries, 5)
        self.assertEqual(client.base_urls, ["https://botapi.rubika.ir/"])
        self.assertEqual(client.network_rate_limit, 20)

    def test_config_groups_map_to_existing_client_attributes(self):
        logger = logging.getLogger("test-fastrub-client-config")
        wait_manager = WaitManager(auto_track=True)
        client = Client(
            "configured-session",
            network_config=NetworkConfig(
                user_agent="FastRub-Test", time_out=12.5,
                proxy="http://127.0.0.1:8080", max_retries=7,
                ssl_verify=False, network_rate_limit=9,
                max_retries_upload=3, max_retries_download=4,
            ),
            logging_config=LoggingConfig(
                save_logs=True, view_logs=False, logger=logger,
                error_reporting="quiet",
            ),
            polling_config=PollingConfig(
                poll_interval=0.5, offset_id="offset-1", save_offset_id=False,
            ),
            message_config=MessageConfig(
                main_parse_mode="HTML", default_disable_notification=True,
            ),
            storage_config=StorageConfig(keeper_messages_ram=321, keeper_messages_db=123),
            stats_config=StatsConfig(enable_stats=True, stats_db_path="stats.sqlite3"),
            transfer_config=TransferConfig(show_progress=True),
            wait_config=WaitConfig(wait_manager=wait_manager, defult_wait=0.25),
            dry_run=True,
        )
        self.assertEqual(client.user_agent, "FastRub-Test")
        self.assertEqual(client.time_out, 12.5)
        self.assertEqual(client.proxy, "http://127.0.0.1:8080")
        self.assertEqual(client.max_retries, 7)
        self.assertEqual(client.max_retries_upload, 3)
        self.assertEqual(client.max_retries_download, 4)
        self.assertFalse(client.ssl_verify)
        self.assertEqual(client.network_rate_limit, 9)
        self.assertTrue(client.save_logs)
        self.assertFalse(client.view_logs)
        self.assertIs(client.logger, logger)
        self.assertEqual(client.error_reporting, "quiet")
        self.assertEqual(client.poll_interval, 0.5)
        self.assertEqual(client.offset_id, "offset-1")
        self.assertFalse(client.save_offset_id)
        self.assertEqual(client.main_parse_mode, "HTML")
        self.assertTrue(client.default_disable_notification)
        self.assertEqual(client.keeper_messages_ram, 321)
        self.assertEqual(client.keeper_messages_db, 123)
        self.assertTrue(client.enable_stats)
        self.assertEqual(client.stats_db_path, "stats.sqlite3")
        self.assertTrue(client.show_progress)
        self.assertIs(client.wait_manager, wait_manager)
        self.assertEqual(client.defult_wait, 0.25)

    def test_legacy_constructor_arguments_remain_supported(self):
        logger = logging.getLogger("test-fastrub-legacy")
        client = Client(
            "legacy-session", token="token", user_agent="legacy-agent",
            time_out=15.0, proxy="http://localhost:9000", max_retries=8,
            show_progress=True, keeper_messages_ram=100, keeper_messages_db=50,
            logger=logger, offset_id="legacy-offset", save_offset_id=False,
            poll_interval=1.5, ssl_verify=False, max_retries_upload=2,
            max_retries_download=3, enable_stats=True, stats_db_path="legacy.sqlite3",
            default_disable_notification=True, network_rate_limit=4,
            error_reporting="full", dry_run=True,
        )
        self.assertEqual(client.token, "token")
        self.assertEqual(client.user_agent, "legacy-agent")
        self.assertEqual(client.time_out, 15.0)
        self.assertEqual(client.proxy, "http://localhost:9000")
        self.assertEqual(client.max_retries, 8)
        self.assertTrue(client.show_progress)
        self.assertEqual(client.keeper_messages_ram, 100)
        self.assertEqual(client.keeper_messages_db, 50)
        self.assertIs(client.logger, logger)
        self.assertEqual(client.offset_id, "legacy-offset")
        self.assertFalse(client.save_offset_id)
        self.assertEqual(client.poll_interval, 1.5)
        self.assertFalse(client.ssl_verify)
        self.assertEqual(client.max_retries_upload, 2)
        self.assertEqual(client.max_retries_download, 3)
        self.assertTrue(client.enable_stats)
        self.assertEqual(client.stats_db_path, "legacy.sqlite3")
        self.assertTrue(client.default_disable_notification)
        self.assertEqual(client.network_rate_limit, 4)
        self.assertEqual(client.error_reporting, "full")

    def test_group_config_takes_precedence_over_legacy_values_in_its_group(self):
        client = Client(
            "configured-session", time_out=10.0,
            network_config=NetworkConfig(time_out=25.0), dry_run=True,
        )
        self.assertEqual(client.time_out, 25.0)

    def test_from_config_builds_nested_group_configs(self):
        client = asyncio.run(Client.from_config({
            "name_session": {"name_session": "json-session", "token": "json-token"},
            "network_config": {"proxy": "http://127.0.0.1:8080"},
            "polling_config": {"poll_interval": 2.0},
            "wait_config": {
                "wait_manager": {"auto_track": True},
                "defult_wait": 0.75,
            },
            "dry_run": True,
        }))
        self.assertEqual(client.name_session, "json-session")
        self.assertEqual(client.token, "json-token")
        self.assertEqual(client.proxy, "http://127.0.0.1:8080")
        self.assertEqual(client.time_out, 60.0)
        self.assertEqual(client.poll_interval, 2.0)
        self.assertIsInstance(client.wait_manager, WaitManager)
        self.assertTrue(client.wait_manager.auto_track)
        self.assertEqual(client.defult_wait, 0.75)


if __name__ == "__main__":
    unittest.main()
