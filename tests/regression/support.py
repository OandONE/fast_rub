from types import SimpleNamespace


def bot_update(text="hello", sender_id="b" + "a" * 31, chat_id="g" + "b" * 31):
    return SimpleNamespace(
        new_message=SimpleNamespace(text=text, sender_id=sender_id),
        sender_type="Group",
        chat_id=chat_id,
    )


def inline_update(text="Open", button_id="settings:open"):
    return SimpleNamespace(
        text=text,
        button_id=button_id,
        chat_id="g" + "b" * 31,
        sender_id="b" + "a" * 31,
    )
