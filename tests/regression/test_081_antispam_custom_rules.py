import unittest
from fast_rub.utils.antispam import AntiSpam, AntiSpamRule, SpamViolation

class AntiSpamCustomRuleTests(unittest.TestCase):
    def test_custom_rule_is_registered_and_removed(self):
        guard = AntiSpam(flood_max=999, rate_max=999)
        rule = AntiSpamRule(SpamViolation.BOT_SPAM, 1, 10, 5)
        guard.add_rule(rule)
        self.assertIn(rule, guard.rules)
        guard.remove_rule(SpamViolation.BOT_SPAM)
        self.assertNotIn(rule, guard.rules)

    def test_message_input_is_normalized_to_string(self):
        guard = AntiSpam(flood_max=999, rate_max=999)
        self.assertFalse(guard.check("g", "u", 123)[0])
