import unittest
from fast_rub import (SessionConfig, NetworkConfig, LoggingConfig, PollingConfig, MessageConfig, StorageConfig, StatsConfig, WaitConfig, Client)

class ClientConfigGroupsTests(unittest.TestCase):
    def test_group_defaults_are_independent(self):
        self.assertEqual(NetworkConfig().time_out, 60.0)
        self.assertEqual(PollingConfig().poll_interval, 0.0)
        self.assertEqual(MessageConfig().main_parse_mode, "Null")
        self.assertEqual(StorageConfig().keeper_messages_ram, 5000)
        self.assertFalse(StatsConfig().enable_stats)
        self.assertIsNone(WaitConfig().wait_manager)
        self.assertEqual(SessionConfig("x").name_session, "x")

    def test_client_respects_each_group_as_a_unit(self):
        client = Client("test", dry_run=True, network_config=NetworkConfig(time_out=9), polling_config=PollingConfig(offset_id="o"), message_config=MessageConfig(main_parse_mode="HTML"))
        self.assertEqual(client.time_out, 9)
        self.assertEqual(client.offset_id, "o")
        self.assertEqual(client.main_parse_mode, "HTML")
