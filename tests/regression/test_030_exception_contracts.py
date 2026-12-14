import unittest
from fast_rub.exceptions import DataBaseConnectionError, DataBaseQueryError, FormCancelled, FormTimedOut, TemplateError, TemplateSyntaxError, TemplateUndefinedError

class ExceptionContractsTests(unittest.TestCase):
    def test_database_and_form_exception_bases(self):
        self.assertTrue(issubclass(DataBaseConnectionError, ConnectionError))
        self.assertTrue(issubclass(DataBaseQueryError, Exception))
        self.assertTrue(issubclass(FormTimedOut, TimeoutError))
        self.assertTrue(issubclass(FormCancelled, Exception))

    def test_template_exceptions_preserve_context(self):
        error = TemplateSyntaxError("bad token", template_name="demo.tpl", line=2, column=4)
        self.assertEqual(error.template_name, "demo.tpl")
        self.assertEqual(error.line, 2)
        self.assertTrue(issubclass(TemplateUndefinedError, TemplateError))
