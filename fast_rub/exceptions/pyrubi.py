"""Exceptions specific to the independent Pyrubi userbot client."""


class ClientException(Exception):
    """Base exception for Pyrubi client/API errors."""


class InvalidAuth(ClientException, PermissionError):
    def __init__(self, message: str = "You don't have access to request this method!"):
        super().__init__(message)


class NotRegistered(ClientException):
    def __init__(self, message: str = "The account used is invalid or not registered!"):
        super().__init__(message)


class InvalidInput(ClientException):
    def __init__(self, message: str = "Some input given to the method is invalid!"):
        super().__init__(message)


class TooRequests(ClientException):
    def __init__(self, message: str = "You won't be able to use this method for a while!"):
        super().__init__(message)


class InvalidGuid(ClientException, ValueError):
    """A Pyrubi object GUID has an invalid value."""


class InvalidMessageId(ClientException):
    """A Pyrubi message ID has an invalid value."""


class PyrubiTransferError(ClientException):
    """A Pyrubi file transfer failed after retries were exhausted."""


class PyrubiUploadError(PyrubiTransferError):
    """A Pyrubi file upload failed."""


class PyrubiDownloadError(PyrubiTransferError):
    """A Pyrubi file download failed."""


class VoiceChatError(RuntimeError):
    """Base exception for the high-level Userbot voice-chat API."""


class VoiceChatDependencyError(VoiceChatError, ImportError):
    """Raised when the optional real-time audio dependencies are missing."""


class VoiceChatStateError(VoiceChatError):
    """Raised when an operation is invalid for the current player/session state."""


class VoiceChatConnectionError(VoiceChatError):
    """Raised when a voice-chat connection cannot be established."""
