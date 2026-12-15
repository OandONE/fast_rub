"""Compatibility re-exports for Pyrubi exceptions."""
from ..exceptions.pyrubi import (
    ClientException,
    InvalidAuth,
    NotRegistered,
    InvalidInput,
    TooRequests,
    InvalidGuid,
    InvalidMessageId,
    PyrubiTransferError,
    PyrubiUploadError,
    PyrubiDownloadError,
    VoiceChatError,
    VoiceChatDependencyError,
    VoiceChatStateError,
    VoiceChatConnectionError,
)

__all__ = [
    "ClientException",
    "InvalidAuth",
    "NotRegistered",
    "InvalidInput",
    "TooRequests",
    "InvalidGuid",
    "InvalidMessageId",
    "PyrubiTransferError",
    "PyrubiUploadError",
    "PyrubiDownloadError",
    "VoiceChatError",
    "VoiceChatDependencyError",
    "VoiceChatStateError",
    "VoiceChatConnectionError",
]
