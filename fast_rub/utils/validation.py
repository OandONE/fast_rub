"""Pure validation helpers shared by Bot API and Pyrubi."""

def is_valid_message_id(value: object) -> bool:
    """Return whether *value* is a 19-digit decimal message ID."""
    return isinstance(value, str) and value.isascii() and value.isdigit() and len(value) == 19
