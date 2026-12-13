import unittest
from fast_rub.utils.template.lexer import tokenize
from fast_rub.exceptions import TemplateSyntaxError

class TemplateLexerTests(unittest.TestCase):
    def test_token_types_values_and_source_positions(self):
        tokens = tokenize("Hi {{ user }}\n{% if ok %}yes{% endif %}")
        self.assertEqual([t.kind for t in tokens], ["TEXT", "EXPR", "TEXT", "BLOCK", "TEXT", "BLOCK"])
        self.assertEqual(tokens[1].value, "user")
        self.assertEqual(tokens[1].line, 1)
        self.assertEqual(tokens[3].line, 2)

    def test_unclosed_tag_raises_contextual_error(self):
        with self.assertRaises(TemplateSyntaxError):
            tokenize("line1\n{{ broken", "message.tpl")
