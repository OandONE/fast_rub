import unittest
from types import SimpleNamespace

from fast_rub.utils.inline_filters import InlineAsyncFilter, button_id
from fast_rub.utils.utils import Utils


class AsyncBooleanFilter(InlineAsyncFilter):
    def __init__(self, result: bool):
        self.result = result
        self.calls = 0

    async def __acall__(self, update) -> bool:
        self.calls += 1
        return self.result


class InlineAsyncFilterCompositionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.update = SimpleNamespace(button_id="confirm")

    async def test_and_awaits_async_operands(self):
        self.assertTrue(
            await Utils.run_filter(button_id("confirm") & AsyncBooleanFilter(True), self.update)
        )
        self.assertTrue(
            await Utils.run_filter(AsyncBooleanFilter(True) & button_id("confirm"), self.update)
        )

    async def test_or_awaits_async_operands(self):
        self.assertTrue(
            await Utils.run_filter(button_id("missing") | AsyncBooleanFilter(True), self.update)
        )
        self.assertTrue(
            await Utils.run_filter(AsyncBooleanFilter(False) | button_id("confirm"), self.update)
        )

    async def test_not_awaits_async_operand(self):
        self.assertTrue(await Utils.run_filter(~AsyncBooleanFilter(False), self.update))
        self.assertFalse(await Utils.run_filter(~AsyncBooleanFilter(True), self.update))

    async def test_nested_async_compositions(self):
        filters = (button_id("confirm") & AsyncBooleanFilter(True)) | ~AsyncBooleanFilter(False)
        self.assertTrue(await Utils.run_filter(filters, self.update))

    async def test_and_keeps_short_circuit_behavior(self):
        async_filter = AsyncBooleanFilter(True)
        filters = button_id("missing") & async_filter

        self.assertFalse(await Utils.run_filter(filters, self.update))
        self.assertEqual(async_filter.calls, 0)

    async def test_or_keeps_short_circuit_behavior(self):
        async_filter = AsyncBooleanFilter(False)
        filters = button_id("confirm") | async_filter

        self.assertTrue(await Utils.run_filter(filters, self.update))
        self.assertEqual(async_filter.calls, 0)


if __name__ == "__main__":
    unittest.main()
