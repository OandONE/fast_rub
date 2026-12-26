import asyncio
import logging
import time
import os
import sys
import json
import hashlib
from functools import wraps
from inspect import signature, Parameter
from pathlib import Path
from collections import deque
from typing import (
    Any, Literal, Awaitable,
    Concatenate, ParamSpec, TypeVar,
    cast, TYPE_CHECKING
)
from collections.abc import Callable
from traceback import format_exc

import httpx2
import aiofiles

from ..async_sync import wrap_all_async_methods
from ..middleware import MiddlewareManager
from ..plugins import PluginManager
from ..webhook_server import WebhookServer
from ...utils.background import BackgroundManager
from ..hotreload import run_hot_reload_if_enabled
from ..signals import SignalManager
from ..stats import StatsTracker
from ...utils.scheduler import Scheduler
from ..config import BotConfig
from ..client_config import (
    SessionConfig, NetworkConfig, LoggingConfig, PollingConfig,
    MessageConfig, StorageConfig, StatsConfig, WaitConfig,
)
from ...utils.dashboard import Dashboard
from ...utils.admin import AdminPanel
from ..mock import MockNetwork, MockSession
from ...button import KeyPad
from ...utils.filters import Filter
from ...utils.inline_filters import InlineFilter
from ...utils.request_filter import RequestFilter
from ...network.network import Network
from ...types import Update, UpdateButton, msg_update
from ...exceptions.api import PollInvalid
from ...types.props import props
from ...types.models import Bot as BotModel, Chat as ChatModel
from ...types import WebhookConfig, AutoFailoverConfig
from ...types.hotreload_config import HotReloadConfig
from ...utils.colors import Colors
from ...utils.logger import logging, set_log_callback, setup_logging
from ...utils.utils import Utils
from ...utils.text_parser import TextParser
from ...utils import WaitManager
from ...utils import Cache
from ...utils import SnapshotManager
from ...utils import TemplateEngine
from ...utils.template import FileOpen
from ...db.session import Session
from ...db.message_keeper import MessageKeeper
from ...pyrubi import Client as PyrubiClient


# These decorators are intentionally kept small: reflection runs once when the
# class is defined, while each action uses one wrapper and no per-call closures.
def _parameter_layout(func: Callable[..., Any]) -> tuple[dict[str, int], dict[str, Any]]:
    """Cache positional slots and defaults once when a method is decorated."""
    positions: dict[str, int] = {}
    defaults: dict[str, Any] = {}
    positional_index = 0
    for parameter in signature(func).parameters.values():
        if parameter.name == "self":
            continue
        if parameter.kind in (Parameter.POSITIONAL_ONLY, Parameter.POSITIONAL_OR_KEYWORD):
            positions[parameter.name] = positional_index
            positional_index += 1
        if parameter.default is not Parameter.empty:
            defaults[parameter.name] = parameter.default
    return positions, defaults



_ConfigT = TypeVar("_ConfigT")


def _select_config(
    value: _ConfigT | None,
    default: _ConfigT,
    name: str,
) -> _ConfigT:
    """Return a supplied config or the defaults built from legacy arguments."""
    if value is None:
        return default
    if not isinstance(value, type(default)):
        raise TypeError(
            f"{name} باید از نوع {type(default).__name__} یا None باشد"
        )
    return value


_ManagedP = ParamSpec("_ManagedP")
_ManagedR = TypeVar("_ManagedR")

def _managed_action(
    *,
    channel: Literal["sending", "banning", "forwarding", "uploading", "editing", "deleting"],
    tracked: dict[str, str],
    hooks: dict[str, str] | None = None,
) -> Callable[
    [
        Callable[
            Concatenate["Client", _ManagedP],
            Awaitable[_ManagedR],
        ]
    ],
    Callable[
        Concatenate["Client", _ManagedP],
        Awaitable[_ManagedR],
    ],
]:
    """Manage shared send lifecycle without per-call nested functions or helper chains"""
    def decorate(
        func: Callable[
            Concatenate["Client", _ManagedP],
            Awaitable[_ManagedR],
        ]
    ) -> Callable[
        Concatenate["Client", _ManagedP],
        Awaitable[_ManagedR],
    ]:
        positions, defaults = _parameter_layout(func)
        wait_position = positions.get("wait_send")
        wait_default = defaults.get("wait_send")

        # Maps needed for the helper-compatible validation and WaitManager behavior.
        tracked_slots = tuple(
            (alias, name, positions.get(name), defaults.get(name))
            for alias, name in tracked.items()
        )
        hook_slots = tuple(
            (alias, name, positions.get(name), defaults.get(name))
            for alias, name in (hooks or {}).items()
        )
        chat_slot = next((slot for slot in tracked_slots if slot[0] == "chat_id"), None)
        to_chat_slot = next((slot for slot in tracked_slots if slot[0] == "to_chat_id"), None)

        @wraps(func)
        async def wrapper(self: "Client", *args: Any, **kwargs: Any) -> Any:
            # Resolve argument values from cached parameter slots, without binding a
            # Signature or constructing a full argument dictionary on every call.
            hook_values = None
            if hook_slots:
                hook_values = {}
                for alias, name, position, default in hook_slots:
                    value = (
                        kwargs[name]
                        if name in kwargs
                        else args[position]
                        if position is not None and position < len(args)
                        else default
                    )
                    hook_values[alias] = value
                if hook_values.get("text") is not None:
                    if not await self._trigger_before_send(**hook_values):
                        return None

            if self.config.validate_chat_id:
                for _alias, name, position, default in tracked_slots:
                    value = (
                        kwargs[name]
                        if name in kwargs
                        else args[position]
                        if position is not None and position < len(args)
                        else default
                    )
                    if value is not None:
                        Utils.check_id_raise(value)

            chat_id = None
            to_chat_id = None
            if chat_slot is not None:
                _alias, name, position, default = chat_slot
                chat_id = (
                    kwargs[name]
                    if name in kwargs
                    else args[position]
                    if position is not None and position < len(args)
                    else default
                )
            if to_chat_slot is not None:
                _alias, name, position, default = to_chat_slot
                to_chat_id = (
                    kwargs[name]
                    if name in kwargs
                    else args[position]
                    if position is not None and position < len(args)
                    else default
                )

            # For actions with a source and destination, traffic belongs to the
            # destination chat (the chat receiving the operation)
            target_chat_id = to_chat_id if to_chat_id is not None else chat_id
            wait_chat_id = (
                target_chat_id
                if self.wait_manager and self.wait_manager.per_chat
                else None
            )

            if self.wait_manager and self.wait_manager.track_after_send:
                self.wait_manager.add_traffic(
                    channel=channel,
                    chat_id=wait_chat_id,
                )

            wait = (
                kwargs["wait_send"]
                if "wait_send" in kwargs
                else args[wait_position]
                if wait_position is not None and wait_position < len(args)
                else wait_default
            )
            wait = await self._wait(
                wait,
                channel=channel,
                chat_id=wait_chat_id,
            )
            if wait:
                await asyncio.sleep(wait)

            result = await func(self, *args, **kwargs)

            if hook_values is not None and hook_values.get("text") is not None:
                await self._trigger_after_send(result=result, **hook_values)
            return result

        return cast(
            Callable[
                Concatenate["Client", _ManagedP],
                Awaitable[_ManagedR],
            ],
            wrapper,
        )

    return decorate
if TYPE_CHECKING:
    from ..conversation import Conversation

__all__ = [
    "asyncio",
    "logging",
    "time",
    "os",
    "sys",
    "json",
    "hashlib",
    "wraps",
    "signature",
    "Parameter",
    "Path",
    "deque",
    "Any",
    "Literal",
    "Awaitable",
    "Concatenate",
    "ParamSpec",
    "TypeVar",
    "cast",
    "TYPE_CHECKING",
    "Callable",
    "format_exc",
    "httpx2",
    "aiofiles",
    "wrap_all_async_methods",
    "MiddlewareManager",
    "PluginManager",
    "WebhookServer",
    "BackgroundManager",
    "run_hot_reload_if_enabled",
    "SignalManager",
    "StatsTracker",
    "Scheduler",
    "BotConfig",
    "SessionConfig",
    "NetworkConfig",
    "LoggingConfig",
    "PollingConfig",
    "MessageConfig",
    "StorageConfig",
    "StatsConfig",
    "WaitConfig",
    "Dashboard",
    "AdminPanel",
    "MockNetwork",
    "MockSession",
    "KeyPad",
    "Filter",
    "InlineFilter",
    "RequestFilter",
    "Network",
    "Update",
    "UpdateButton",
    "msg_update",
    "PollInvalid",
    "props",
    "BotModel",
    "ChatModel",
    "WebhookConfig",
    "AutoFailoverConfig",
    "HotReloadConfig",
    "Colors",
    "set_log_callback",
    "setup_logging",
    "Utils",
    "TextParser",
    "WaitManager",
    "Cache",
    "SnapshotManager",
    "TemplateEngine",
    "FileOpen",
    "Session",
    "MessageKeeper",
    "PyrubiClient",
    "_parameter_layout",
    "_select_config",
    "_ConfigT",
    "_ManagedP",
    "_ManagedR",
    "_managed_action"
]
