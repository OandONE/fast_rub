import unittest
from fast_rub import Client

class AutoFailoverEventKeyTests(unittest.TestCase):
    def test_delete_event_aliases_share_a_deduplication_key(self):
        remove = {"type": "RemoveMessage", "chat_id": "g1", "removed_message_id": "m1"}
        removed = {"type": "RemovedMessage", "chat_id": "g1", "removed_message_id": "m1"}
        self.assertEqual(Client._auto_failover_update_key(remove), Client._auto_failover_update_key(removed))

    def test_event_key_changes_when_payload_changes(self):
        first = {"type": "NewMessage", "chat_id": "g1", "text": "one"}
        second = {"type": "NewMessage", "chat_id": "g1", "text": "two"}
        self.assertNotEqual(Client._auto_failover_update_key(first), Client._auto_failover_update_key(second))
