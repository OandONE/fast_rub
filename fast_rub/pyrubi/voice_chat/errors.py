class VoiceChatError(RuntimeError):
    """Base exception for the high-level Userbot voice-chat API."""


class VoiceChatDependencyError(VoiceChatError, ImportError):
    """Raised when the optional real-time audio dependencies are missing."""


class VoiceChatStateError(VoiceChatError):
    """Raised when an operation is invalid for the current player/session state."""


class VoiceChatConnectionError(VoiceChatError):
    """Raised when a voice-chat connection cannot be established."""
