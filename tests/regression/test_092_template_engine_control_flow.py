import unittest
from fast_rub.utils.template import TemplateEngine

class TemplateEngineControlFlowTests(unittest.TestCase):
    def test_if_for_and_set_rendering(self):
        engine = TemplateEngine()
        template = "{% set total = 2 %}{% if total > 1 %}{% for item in items %}{{ item }}{% endfor %}{% else %}none{% endif %}"
        text, metadata = engine.render(template, items=["a", "b"])
        self.assertEqual(text, "ab")
        self.assertEqual(metadata, [])

    def test_loop_else_and_filter_chain(self):
        text, _ = TemplateEngine().render("{% for item in items %}{{ item | upper }}{% else %}empty{% endfor %}", items=[])
        self.assertEqual(text, "empty")
