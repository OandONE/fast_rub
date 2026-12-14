import unittest
from fast_rub.utils.template.parser import TemplateParser, IfNode, ForNode, SetNode, IncludeNode
from fast_rub.exceptions import TemplateSyntaxError

class TemplateParserTests(unittest.TestCase):
    def test_parses_control_flow_and_directives(self):
        nodes = TemplateParser("{% set x = 1 %}{% if x %}yes{% else %}no{% endif %}{% for k, v in pairs %}{{k}}{% endfor %}{% include 'footer' ignore missing %}").parse()
        self.assertIsInstance(nodes[0], SetNode)
        self.assertIsInstance(nodes[1], IfNode)
        self.assertIsInstance(nodes[2], ForNode)
        self.assertEqual(nodes[2].target, "k,v")
        self.assertIsInstance(nodes[3], IncludeNode)
        self.assertTrue(nodes[3].ignore_missing)

    def test_unclosed_and_unknown_blocks_raise(self):
        with self.assertRaises(TemplateSyntaxError):
            TemplateParser("{% if true %}missing end").parse()
        with self.assertRaises(TemplateSyntaxError):
            TemplateParser("{% unknown %}").parse()
