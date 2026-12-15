import importlib

# List of modules that pyrubi needs
_PYRUBI_DEPS = ["Crypto", "wsproto", "mutagen", "filetype"]

_missing = []
for _dep in _PYRUBI_DEPS:
    try:
        importlib.import_module(_dep)
    except ImportError:
        _missing.append(_dep)

if _missing:
    import warnings
    warnings.warn(
        f"pyrubi dependencies are not installed: {', '.join(_missing)}. "
        f"Install them with: pip install fastrub[pyrubi]. "
        f"Userbot features will not work until these are installed.",
        ImportWarning,
        stacklevel=2,
    )


from ..core.config import BotConfig as PyrubiConfig
from ..types.hotreload_config import HotReloadConfig
from .client import Client
from ..core.forms import (
    DataForm,
    DataFormRunTime,
    DataFormRuntime,
    Text,
    Number,
    Choice,
    FormRuntimeError,
    FormCancelled,
    FormTimedOut,
    FormClosed,
)
from .utils.antispam import (
    AntiSpam,
    AntiSpamRule,
    SpamViolation,
    UserBotAntiSpam,
)
from .voice_chat import (
    PlayerState,
    VoiceChatConnectionError,
    VoiceChatDependencyError,
    VoiceChatError,
    VoiceChatManager,
    VoiceChatPlayer,
    VoiceChatSession,
    VoiceChatStateError,
)

__all__ = [
    "Client",
    "Conversation",
    "DataForm",
    "DataFormRunTime",
    "DataFormRuntime",
    "Text",
    "Number",
    "Choice",
    "FormRuntimeError",
    "FormCancelled",
    "FormTimedOut",
    "FormClosed",
    "PyrubiConfig",
    "HotReloadConfig",
    "AntiSpam",
    "AntiSpamRule",
    "SpamViolation",
    "UserBotAntiSpam",
    "PlayerState",
    "VoiceChatConnectionError",
    "VoiceChatDependencyError",
    "VoiceChatError",
    "VoiceChatManager",
    "VoiceChatPlayer",
    "VoiceChatSession",
    "VoiceChatStateError",
]

__version__ = "3.6.0-fork"
__author__ = "seyyed mohamad hosein moosavi raja"
__original_author__ = "Ali Ganji"


def __getattr__(name: str):
    # Keep Conversation lazy: core.client imports PyrubiClient while the
    # fast_rub package is still initializing, so importing Conversation here
    # would create a core.client <-> core.conversation cycle.
    if name == "Conversation":
        from ..core.conversation import Conversation
        return Conversation
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
