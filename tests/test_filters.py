import unittest
from types import SimpleNamespace

from fast_rub.utils import filters
from fast_rub.utils import inline_filters


class MessageFilterTests(unittest.TestCase):
    def setUp(self):
        self.update = SimpleNamespace(
            new_message=SimpleNamespace(
                text="hello world",
                sender_id="user-1",
            ),
            sender_type="User",
        )

    def test_text_sender_and_text_helpers(self):
        self.assertTrue(filters.text("hello world")(self.update))
        self.assertFalse(filters.text("other")(self.update))
        self.assertTrue(filters.sender_id("user-1")(self.update))
        self.assertTrue(filters.starts_with("hello")(self.update))
        self.assertTrue(filters.ends_with("world")(self.update))
        self.assertTrue(filters.in_text("lo wo")(self.update))
        self.assertTrue(filters.text_length(5, 20)(self.update))
        self.assertFalse(filters.text_length(30, 40)(self.update))

    def test_filter_composition_and_negation(self):
        combined = filters.text("hello world") & filters.sender_id("user-1")
        self.assertTrue(combined(self.update))
        self.assertTrue(
            (filters.text("different") | filters.sender_id("user-1"))(
                self.update
            )
        )
        self.assertFalse((~filters.text("hello world"))(self.update))

    def test_validation_filters(self):
        self.assertTrue(filters.validate(is_digit=True)(
            SimpleNamespace(new_message=SimpleNamespace(text="12345"))
        ))
        self.assertFalse(filters.validate(is_digit=True)(
            SimpleNamespace(new_message=SimpleNamespace(text="12a45"))
        ))
        self.assertTrue(filters.validate(email=True)(
            SimpleNamespace(
                new_message=SimpleNamespace(text="dev@example.com")
            )
        ))
        self.assertTrue(filters.validate(
            is_digit=True, min_length=3, max_length=5
        )(
            SimpleNamespace(new_message=SimpleNamespace(text="12345"))
        ))
        self.assertFalse(filters.validate(
            is_digit=True, min_length=3, max_length=4
        )(
            SimpleNamespace(new_message=SimpleNamespace(text="12345"))
        ))

    def test_custom_sync_and_async_checks(self):
        sync_check = filters.check(lambda update: update.sender_type == "User")
        self.assertEqual(sync_check.type_filter, "sync")
        self.assertTrue(sync_check(self.update))

        async def is_user(update):
            return update.sender_type == "User"

        async_check = filters.check(is_user)
        self.assertEqual(async_check.type_filter, "async")
        with self.assertRaises(RuntimeError):
            async_check(self.update)

        import asyncio
        self.assertTrue(asyncio.run(async_check.__acall__(self.update)))


class InlineFilterTests(unittest.TestCase):
    def setUp(self):
        self.button = SimpleNamespace(
            button_id="settings:open",
            chat_id="chat-1",
            sender_id="user-1",
            text="Open settings",
        )

    def test_button_metadata_filters(self):
        self.assertTrue(inline_filters.button_id("settings:open")(self.button))
        self.assertTrue(
            inline_filters.startswith_button_id("settings")(self.button)
        )
        self.assertTrue(inline_filters.endswith_button_id("open")(self.button))
        self.assertTrue(inline_filters.chat_ids("chat-1")(self.button))
        self.assertTrue(inline_filters.sender_ids(["user-1"])(self.button))

    def test_text_and_composed_inline_filters(self):
        combined = (
            inline_filters.button_id("settings:open")
            & inline_filters.text("Open settings")
            & inline_filters.chat_ids("chat-1")
        )
        self.assertTrue(combined(self.button))
        self.assertTrue(
            (inline_filters.in_text("settings") | inline_filters.text("other"))(
                self.button
            )
        )
        self.assertFalse((~inline_filters.button_id("settings:open"))(
            self.button
        ))

    def test_custom_async_inline_check(self):
        async def check_button(button):
            return button.sender_id == "user-1"

        check = inline_filters.check(check_button)
        self.assertEqual(check.type_filter, "async")
        with self.assertRaises(RuntimeError):
            check(self.button)

        import asyncio
        self.assertTrue(asyncio.run(check.__acall__(self.button)))


if __name__ == "__main__":
    unittest.main()
