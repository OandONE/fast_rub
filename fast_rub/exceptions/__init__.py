"""Centralized, subsystem-specific FastRub exceptions."""

from .api import TokenInvalid, PollInvalid, ServerRubikaError, CreateSessionError, InvalidID
from .pyrubi import (
    ClientException, InvalidAuth, NotRegistered, InvalidInput, TooRequests,
    InvalidGuid, InvalidMessageId as PyrubiInvalidMessageId,
    PyrubiTransferError, PyrubiUploadError, PyrubiDownloadError,
    VoiceChatError, VoiceChatDependencyError, VoiceChatStateError,
    VoiceChatConnectionError,
)
from .database import (
    DataBaseError, DataBaseConnectionError, DataBaseQueryError,
    DataBaseSchemaError, DataBaseBackupError,
)
from .forms import FormRuntimeError, FormCancelled, FormTimedOut, FormClosed
from .template import (
    TemplateError, TemplateSyntaxError, TemplateNotFound,
    TemplateExpressionError, TemplateUndefinedError,
)

__all__ = [
    "TokenInvalid", "PollInvalid", "ServerRubikaError", "CreateSessionError",
    "InvalidID", "PyrubiInvalidMessageId",
    "ClientException", "InvalidAuth", "NotRegistered", "InvalidInput",
    "TooRequests", "InvalidGuid", "PyrubiTransferError", "PyrubiUploadError",
    "PyrubiDownloadError", "VoiceChatError", "VoiceChatDependencyError",
    "VoiceChatStateError", "VoiceChatConnectionError",
    "DataBaseError", "DataBaseConnectionError", "DataBaseQueryError",
    "DataBaseSchemaError", "DataBaseBackupError",
    "FormRuntimeError", "FormCancelled", "FormTimedOut", "FormClosed",
    "TemplateError", "TemplateSyntaxError", "TemplateNotFound",
    "TemplateExpressionError", "TemplateUndefinedError",
]
