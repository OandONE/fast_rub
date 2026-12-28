from typing import Any, Literal, TYPE_CHECKING
from ...utils.template import TemplateEngine
from ...utils.cache import Cache
from ...utils.wait_manager import WaitManager
import aiofiles
import json
import os
import asyncio
from ...core.async_sync import wrap_all_async_methods
from ...core.config import BotConfig as PyrubiConfig
from ..filters import Filter
from .plugins import PluginManager
from .middleware import MiddlewareManager
from collections.abc import Callable
from random import randint
from ..network import Network, Socket
from ..crypto import Cryption
from ..utils import Utils
from random import choice
from traceback import format_exc
from time import sleep, perf_counter
import contextvars
import logging
from ..exceptions import InvalidAuth, InvalidInput
from inspect import signature, Parameter
from typing import Literal
from ...utils.background import BackgroundManager
from ...utils.text_parser import TextParser
from ...utils.utils import Utils as UtilsFastRub
from ...types.hotreload_config import HotReloadConfig
from ...utils.request_filter import RequestFilter
from ..types import Message
from typing import Any, Awaitable, Callable, Optional, ParamSpec, TypeVar, Concatenate, overload, TYPE_CHECKING
import functools
import httpx2
from random import randint, choice
from typing import Any, Awaitable, Optional, ParamSpec, TypeVar, Concatenate, overload
from ..utils.generate_device_name import generate_device_name
if TYPE_CHECKING:
    from ..utils.antispam import AntiSpam
P = ParamSpec('P')
R = TypeVar('R')


@overload
def cached(func: Callable[Concatenate[Any, P], Awaitable[R]]) -> Callable[Concatenate[Any, P], Awaitable[R]]:
    ...

@overload
def cached(*, cache_key_func: Optional[Callable[Concatenate[Any, P], str]]=None) -> Callable[[Callable[Concatenate[Any, P], Awaitable[R]]], Callable[Concatenate[Any, P], Awaitable[R]]]:
    ...

def cached(func: Optional[Callable[Concatenate[Any, P], Awaitable[R]]]=None, *, cache_key_func: Optional[Callable[Concatenate[Any, P], str]]=None):
    """
    دکوراتور کش با پشتیبانی از دو حالت:
    - @cached
    - @cached(cache_key_func=...)
    """

    def decorator(func: Callable[Concatenate[Any, P], Awaitable[R]]) -> Callable[Concatenate[Any, P], Awaitable[R]]:

        @functools.wraps(func)
        async def wrapper(self: Any, *args: P.args, **kwargs: P.kwargs) -> R:
            if self.cache is None:
                return await func(self, *args, **kwargs)
            if cache_key_func is not None:
                key = cache_key_func(self, *args, **kwargs)
            else:
                key = f'{func.__qualname__}:{args}:{kwargs}'
            cached_value = await self.cache.get(key)
            if cached_value is not None:
                return cached_value
            result = await func(self, *args, **kwargs)
            await self.cache.set(key, result)
            return result
        return wrapper
    if func is not None:
        return decorator(func)
    else:
        return decorator

def _parameter_layout(func: Callable[..., Any]) -> tuple[dict[str, int], dict[str, Any]]:
    """Cache positional parameter slots and defaults when a method is decorated"""
    positions: dict[str, int] = {}
    defaults: dict[str, Any] = {}
    positional_index = 0
    for parameter in signature(func).parameters.values():
        if parameter.name == 'self':
            continue
        if parameter.kind in (Parameter.POSITIONAL_ONLY, Parameter.POSITIONAL_OR_KEYWORD):
            positions[parameter.name] = positional_index
            positional_index += 1
        if parameter.default is not Parameter.empty:
            defaults[parameter.name] = parameter.default
    return (positions, defaults)

def _managed_action(*, channel: Literal['sending', 'banning', 'forwarding', 'uploading', 'editing', 'deleting'], tracked: dict[str, str], hooks: dict[str, str] | None=None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Manage wait, traffic tracking and before/after hooks for Client actions"""

    def decorate(func: Callable[..., Any]) -> Callable[..., Any]:
        positions, defaults = _parameter_layout(func)
        return_position = positions.get('return_task')
        wait_position = positions.get('wait_send')
        wait_default = defaults.get('wait_send')
        tracked_slots = tuple(((alias, name, positions.get(name), defaults.get(name)) for alias, name in tracked.items()))
        hook_slots = tuple(((alias, name, positions.get(name), defaults.get(name)) for alias, name in (hooks or {}).items()))
        chat_slot = next((slot for slot in tracked_slots if slot[0] == 'chat_id'), None)
        to_chat_slot = next((slot for slot in tracked_slots if slot[0] == 'to_chat_id'), None)

        @functools.wraps(func)
        async def wrapper(self: 'Client', *args: Any, **kwargs: Any) -> Any:
            return_task = kwargs['return_task'] if 'return_task' in kwargs else args[return_position] if return_position is not None and return_position < len(args) else defaults.get('return_task', False)
            if return_task:
                if 'return_task' in kwargs:
                    task_kwargs = dict(kwargs)
                    task_kwargs['return_task'] = False
                    return asyncio.create_task(wrapper(self, *args, **task_kwargs))
                if return_position is not None and return_position < len(args):
                    task_args = args[:return_position] + (False,) + args[return_position + 1:]
                    return asyncio.create_task(wrapper(self, *task_args, **kwargs))
                task_kwargs = dict(kwargs)
                task_kwargs['return_task'] = False
                return asyncio.create_task(wrapper(self, *args, **task_kwargs))
            hook_values = None
            if hook_slots:
                hook_values = {}
                for alias, name, position, default in hook_slots:
                    value = kwargs[name] if name in kwargs else args[position] if position is not None and position < len(args) else default
                    hook_values[alias] = value
                if hook_values.get('text') is not None:
                    if not await self._trigger_before_send(**hook_values):
                        return None
            if self.config.validate_chat_id:
                for _alias, name, position, default in tracked_slots:
                    value = kwargs[name] if name in kwargs else args[position] if position is not None and position < len(args) else default
                    if value is not None:
                        Utils.check_guid_raise(value)
            chat_id = None
            to_chat_id = None
            if chat_slot is not None:
                _alias, name, position, default = chat_slot
                chat_id = kwargs[name] if name in kwargs else args[position] if position is not None and position < len(args) else default
            if to_chat_slot is not None:
                _alias, name, position, default = to_chat_slot
                to_chat_id = kwargs[name] if name in kwargs else args[position] if position is not None and position < len(args) else default
            target_chat_id = chat_id if chat_id is not None else to_chat_id
            wait = kwargs['wait_send'] if 'wait_send' in kwargs else args[wait_position] if wait_position is not None and wait_position < len(args) else wait_default
            await self._wait_send(channel=channel, chat_id=target_chat_id, wait_send=wait)
            result = await func(self, *args, **kwargs)
            if hook_values is not None and hook_values.get('text') is not None:
                await self._trigger_after_send(result=result, **hook_values)
            return result
        return wrapper
    return decorate

def with_wait(channel: Literal['sending', 'banning', 'forwarding', 'uploading', 'editing', 'deleting']='sending') -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Backward-compatible shorthand for Client methods using ``object_guid``"""
    return _managed_action(channel=channel, tracked={'chat_id': 'object_guid'})

class _ClientLogHandler(logging.Handler):
    """Forward log records to the owning Pyrubi client's on_log handlers"""

    def __init__(self, client: "Client") -> None:
        super().__init__(level=logging.NOTSET)
        self.client = client

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.client._dispatch_log(record)
        except Exception:
            # Logging must never interrupt an API request or client lifecycle
            self.handleError(record)


class Client:
    def __init__(
        self,
        session: str | None = None,
        auth: str | None = None,
        private: str | None = None,
        platform: Literal['web', 'rubx', 'android', 'PWA'] = 'web',
        api_version: int = 6,
        proxy: str | None = None,
        time_out: int = 10,
        show_progress_bar: bool | None = None,
        max_retries: int = 5,
        main_parse_mode: Literal['Markdown', 'HTML', 'Null', None] = 'Null',
        cache: Cache | None = None,
        max_retries_upload: int | None = None,
        max_retries_download: int | None = None,
        wait_manager: WaitManager | None = None,
        defult_wait: float | None = None,
        antispam: 'AntiSpam | None' = None,
        save_logs: bool = False,
        view_logs: bool = False,
        log_file: str | None = None,
        log_level: int = logging.INFO,
        logger: logging.Logger | None = None,
        config: PyrubiConfig | None = None,
    ):
        self.session = session
        self.platform: Literal['web', 'rubx', 'android', 'PWA'] = platform
        self.api_version = api_version
        self.proxy = proxy
        self.time_out = time_out
        self.auth = auth
        self.private = private
        self.show_progress_bar = show_progress_bar
        self._is_started = False
        self._is_starting = False
        self.max_retries = max_retries
        self.main_parse_mode: Literal['Markdown', 'HTML', 'Null', None] = main_parse_mode
        self.cache = cache
        self.max_retries_upload = max_retries_upload
        self.max_retries_download = max_retries_download
        self.wait_manager = wait_manager
        self.defult_wait = defult_wait
        self.antispam = antispam
        self.save_logs = save_logs
        self.view_logs = view_logs
        self.log_file = log_file or "pyrubi.log"
        self.log_level = log_level
        self.config = config or PyrubiConfig()
        self.session_data: dict = {}
        self._middleware_manager = MiddlewareManager(self)
        self._message_handlers: list[tuple[Callable[..., Any], Any]] = []
        # Pyrubi conversations are scoped by Message.object_guid. This client
        # does not support chat keypads, but text-based forms remain available.
        from ...core.conversation import ConversationManager
        self._conversation_manager = ConversationManager()
        self.supports_keypad = False

        # Event and request hooks are initialized before start() so decorators
        self._on_ready_handlers = []
        self._on_start_handlers = []
        self._on_run_handlers = []
        self._on_error_handlers = []
        self._on_live_handlers = []
        self._before_run_handlers = []
        self._after_run_handlers = []
        self._before_send_handlers = []
        self._after_send_handlers = []
        self._before_send_request_handlers = []
        self._after_send_request_handlers = []
        self._log_handlers: list[Callable[..., Any]] = []
        self._request_log_sequence = 0
        self._request_log_context: contextvars.ContextVar[tuple[str, float] | None] = (
            contextvars.ContextVar(
                f"pyrubi_request_log_{id(self)}",
                default=None,
            )
        )
        self._logger_owned = logger is None
        self.logger = logger or logging.Logger(
            name=f"pyrubi.client.{id(self):x}",
            level=log_level,
        )
        if self._logger_owned:
            self.logger.propagate = False
        self._configure_logging()
        if antispam is not None and (not hasattr(antispam, 'inspect')):
            raise TypeError("antispam باید نمونهای از fast_rub.pyrubi.AntiSpam باشد (نسخهٔ مخصوص یوزربات). برای یوزربات از 'from fast_rub.pyrubi import AntiSpam' استفاده کنید")
        self._loaded_plugins = []

    def _configure_logging(self) -> None:
        """Configure logging for this Pyrubi instance without touching root handlers"""
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
        )

        if self._logger_owned:
            self.logger.setLevel(self.log_level)

        if self.save_logs:
            file_handler = logging.FileHandler(self.log_file, encoding="utf-8")
            file_handler.setLevel(self.log_level)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)

        if self.view_logs:
            console_handler = logging.StreamHandler()
            console_handler.setLevel(self.log_level)
            console_handler.setFormatter(formatter)
            self.logger.addHandler(console_handler)

        self._log_callback_handler = _ClientLogHandler(self)
        self._log_callback_handler.setFormatter(formatter)
        self.logger.addHandler(self._log_callback_handler)

    def _dispatch_log(self, record: logging.LogRecord) -> None:
        """Dispatch one structured log entry to registered callbacks"""
        if not self._log_handlers:
            return

        exception = None
        if record.exc_info:
            exception = logging.Formatter().formatException(record.exc_info)

        log_entry = {
            "level": record.levelname,
            "levelno": record.levelno,
            "message": self._log_callback_handler.format(record),
            "time": record.created,
            "name": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "exception": exception,
        }
        request_context = self._request_log_context.get()
        if request_context is not None:
            log_entry["request_id"] = request_context[0]
        for handler in tuple(self._log_handlers):
            try:
                result = handler(log_entry)
                if asyncio.iscoroutine(result):
                    try:
                        asyncio.get_running_loop().create_task(result)
                    except RuntimeError:
                        asyncio.run(result)
            except Exception:
                # A user callback must not break logging or client operations
                continue

    @classmethod
    async def from_config(
        cls: type["Client"],
        config: str | dict[str, Any],
    ) -> "Client":
        """Create and initialize a Client from a JSON file or dictionary."""

        if isinstance(config, str):
            async with aiofiles.open(config, "r", encoding="utf-8") as file:
                loaded: Any = json.loads(await file.read())

            if not isinstance(loaded, dict):
                raise TypeError("Configuration JSON must contain an object.")

            config_data: dict[str, Any] = loaded
        else:
            config_data = dict(config)

        client = cls(**config_data)

        return client

    @property
    def AUTH(self):
        return self.auth

    @property
    def private_key(self):
        return self.private

    async def start(self):
        if self._is_started:
            return
        if self._is_starting:
            raise RuntimeError("Pyrubi client startup is already in progress")

        self._is_starting = True
        created_session = False
        try:
            self.logger.info(
                "Starting Pyrubi client (platform=%s, api_version=%s)",
                self.platform,
                self.api_version,
            )
            if self.session:
                from ..sessions import Sessions
                self.sessions = Sessions(self)
                if self.sessions.check_session_exists():
                    self.session_data = self.sessions.load_session_data()
                    self.logger.info("Session loaded from %s.pyrubi", self.session)
                else:
                    self.logger.info("No saved session found; starting authentication")
                    self.session_data = {}
                    self._initialize_api(self.session_data)
                    self.session_data = await self.sessions.create_session()
                    created_session = True
                    self.logger.info("Authentication completed and session was created")
            else:
                from ..utils import Utils
                self.session_data = {
                    'auth': self.auth,
                    'private_key': Utils.privateParse(private=self.private) if self.private else None,
                }

            self.auth = self.session_data['auth']
            self.private = self.session_data['private_key']
            if created_session and hasattr(self, 'network'):
                await self.network.close()
            self._initialize_api(self.session_data)
            if created_session:
                await self.register_device(device_model=generate_device_name(platform=self.platform))
                print(f'\nSign in as "{self.session}" was successful.')
            await self._process_on_start()
            await self._process_on_ready()
        except BaseException:
            self._is_started = False
            try:
                await self._cleanup_failed_start()
            except BaseException:
                self.logger.exception("Failed to clean up after Pyrubi startup failure")
            raise
        else:
            self._is_started = True
        finally:
            self._is_starting = False

        self.logger.info("Pyrubi client is ready")

    async def stop(self) -> None:
        """Stop receiving WebSocket updates without closing the HTTP network

        The client remains started and can reconnect by calling ``run()``
        again. Use ``close()`` to release its network resources as well
        """
        socket = getattr(self, "socket", None)
        if socket is not None:
            await socket.stop()

    async def close(self) -> None:
        """Stop the UserBot and release its Network resources

        The session credentials are kept, so ``start()`` can initialize a
        fresh Network instance later
        """
        if self._is_starting:
            raise RuntimeError("Cannot close Pyrubi client while startup is in progress")

        cleanup_error: Exception | None = None

        try:
            await self.stop()
        except Exception as exc:
            cleanup_error = exc
            self.logger.exception("Failed to stop Pyrubi WebSocket")

        background = getattr(self, "_background", None)
        if background is not None:
            tasks = tuple(getattr(background, "_tasks", ()))
            try:
                background.cancel_all()
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
            except Exception as exc:
                if cleanup_error is None:
                    cleanup_error = exc
                self.logger.exception("Failed to stop Pyrubi background tasks")

        network = getattr(self, "network", None)
        if network is not None:
            try:
                await network.close()
            except Exception as exc:
                if cleanup_error is None:
                    cleanup_error = exc
                self.logger.exception("Failed to close Pyrubi Network")

        self._is_started = False

        if cleanup_error is not None:
            raise cleanup_error

    async def __aenter__(self) -> "Client":
        await self.start()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.close()

    async def _cleanup_failed_start(self) -> None:
        """Release runtime resources created by an unsuccessful startup"""
        background = getattr(self, "_background", None)
        if background is not None:
            try:
                background.cancel_all()
            except Exception:
                self.logger.exception("Failed to cancel Pyrubi startup background tasks")

        network = getattr(self, "network", None)
        if network is not None:
            try:
                await network.close()
            except Exception:
                self.logger.exception("Failed to close Pyrubi network after startup failure")

        for attribute in ("_background", "crypto", "template", "network", "socket"):
            self.__dict__.pop(attribute, None)

        self.session_data = {}

    def _extract_message_id(self, result: dict) -> str | None:
        if not isinstance(result, dict):
            return None
        message_id = result.get('message_id')
        if message_id:
            return message_id
        message_update = result.get('message_update')
        if isinstance(message_update, dict):
            message_id = message_update.get('message_id')
            if message_id:
                return message_id
            message_data = message_update.get('message')
            if isinstance(message_data, dict):
                message_id = message_data.get('message_id')
                if message_id:
                    return message_id
        message_data = result.get('message')
        if isinstance(message_data, dict):
            message_id = message_data.get('message_id')
            if message_id:
                return message_id
        return None

    def _schedule_auto_delete(self, result: dict | None, object_guid: str, auto_delete: int | None):
        if not auto_delete or not result:
            return
        message_id = self._extract_message_id(result)
        if message_id:
            asyncio.create_task(self.auto_delete(object_guid, message_id, auto_delete))

    async def send_code(self, phone_number: str, pass_key: str | None=None) -> dict:
        return await self._api_send_code(phone_number=phone_number, pass_key=pass_key)

    async def sign_in(self, phone_number: str, phone_code_hash: str, phone_code: str) -> dict:
        return await self._api_sign_in(phone_number=phone_number, phone_code_hash=phone_code_hash, phone_code=phone_code)

    async def register_device(self, device_model: str) -> dict:
        return await self._api_register_device(device_model=device_model)

    async def logout(self) -> dict:
        return await self._api_logout()

    async def get_chats(self, start_id: str | None=None) -> dict:
        return await self._api_get_chats(start_id=start_id)

    async def get_object_by_username(self, user_name: str) -> dict:
        return await self._api_get_object_by_username(user_name)

    async def get_top_users(self) -> dict:
        return await self.get_top_chat_users()

    async def remove_from_top_users(self, object_guid: str) -> dict:
        return await self.remove_from_top_chat_users(object_guid=object_guid)

    async def get_chat_ads(self) -> dict:
        return await self._api_get_chat_ads()

    async def get_chats_updates(self) -> dict:
        return await self._api_get_chats_updates()

    async def join_chat(self, guid_or_link: str) -> dict:
        return await self._api_join_chat(guid_or_link=guid_or_link)

    async def action_on_join_request(self, object_guid: str, user_guid: str, action: Literal['Accept', 'Reject']):
        return await self._api_action_on_join_request(object_guid=object_guid, user_guid=user_guid, action=action)

    async def get_join_requests(self, object_guid: str):
        return await self._api_get_join_requests(object_guid=object_guid)

    async def leave_chat(self, object_guid: str) -> dict:
        return await self._api_leave_chat(object_guid=object_guid)

    async def remove_chat(self, object_guid: str) -> dict:
        return await self._api_remove_chat(object_guid=object_guid)

    async def get_chat_info(self, object_guid: str) -> dict:
        return await self._api_get_chat_info(object_guid=object_guid)

    async def get_chat_info_by_username(self, username: str) -> dict:
        return await self._api_get_chat_info_by_username(username=username)

    async def get_link(self, object_guid: str) -> dict:
        return await self.get_chat_link(object_guid=object_guid)

    async def set_link(self, object_guid: str) -> dict:
        return await self.set_chat_link(object_guid=object_guid)

    async def set_admin(self, object_guid: str, member_guid: str, access_list: list | None, custom_title: str | None=None) -> dict:
        return await self.set_chat_admin(object_guid=object_guid, member_guid=member_guid, access_list=access_list, custom_title=custom_title, action='SetAdmin')

    async def unset_admin(self, object_guid: str, member_guid: str) -> dict:
        return await self.set_chat_admin(object_guid=object_guid, member_guid=member_guid, access_list=None, custom_title=None, action='UnsetAdmin')

    async def add_member(self, object_guid: str, member_guids: list | str) -> dict:
        if isinstance(member_guids, str):
            member_guids = [member_guids]
        return await self.add_chat_member(object_guid=object_guid, member_guids=member_guids)

    async def ban_member(self, object_guid: str, member_guid: str) -> dict:
        return await self.ban_chat_member(object_guid=object_guid, member_guid=member_guid, action='Set')

    async def unban_member(self, object_guid: str, member_guid: str) -> dict:
        return await self.ban_chat_member(object_guid=object_guid, member_guid=member_guid, action='Unset')

    async def get_banned_members(self, object_guid: str, start_id: str | None=None) -> dict:
        return await self.get_banned_chat_members(object_guid=object_guid, start_id=start_id)

    async def get_all_members(self, object_guid: str, search_text: str | None=None, start_id: str | None=None, just_get_guids: bool=False) -> dict | list:
        return await self.get_chat_all_members(object_guid=object_guid, search_text=search_text, start_id=start_id, just_get_guids=just_get_guids)

    async def get_admin_members(self, object_guid: str, start_id: str | None=None, just_get_guids: bool=False) -> dict | list:
        return await self.get_chat_admin_members(object_guid=object_guid, start_id=start_id, just_get_guids=just_get_guids)

    async def user_is_admin(self, object_guid: str, user_guid: str):
        return await self._api_user_is_admin(object_guid=object_guid, user_guid=user_guid)

    async def get_admin_access_list(self, object_guid: str, member_guid: str) -> dict:
        return await self.get_chat_admin_access_list(object_guid=object_guid, member_guid=member_guid)

    async def get_chat_preview(self, link: str) -> dict:
        return await self.chat_preview_by_join_link(link=link)

    async def create_voice_chat(self, object_guid: str) -> dict:
        return await self.create_chat_voice_chat(object_guid=object_guid)

    async def join_voice_chat(self, object_guid: str, my_guid: str, voice_chat_id: str, sdp_offer_data: str) -> dict:
        return await self._api_join_voice_chat(object_guid=object_guid, my_guid=my_guid, voice_chat_id=voice_chat_id, sdp_offer_data=sdp_offer_data)

    async def set_voice_chat_setting(self, object_guid: str, voice_chat_id: str, title: str | None=None, join_mute: bool | None=None) -> dict:
        return await self.set_chat_voice_chat_setting(object_guid=object_guid, voide_chat_id=voice_chat_id, title=title, join_muted=join_mute)

    async def get_voice_chat_updates(self, object_guid: str, voice_chat_id: str) -> dict:
        return await self.get_chat_voice_chat_updates(object_guid=object_guid, voide_chat_id=voice_chat_id)

    async def get_voice_chat_participants(self, object_guid: str, voice_chat_id: str) -> dict:
        return await self.get_chat_voice_chat_participants(object_guid=object_guid, voide_chat_id=voice_chat_id)

    async def set_voice_chat_state(self, object_guid: str, voice_chat_id: str, activity: str, participant_object_guid: str) -> dict:
        return await self.set_chat_voice_chat_state(object_guid=object_guid, voide_chat_id=voice_chat_id, activity=activity, participant_object_guid=participant_object_guid)

    async def send_voice_chat_activity(self, object_guid: str, voice_chat_id: str, activity: str, participant_object_guid: str) -> dict:
        return await self.send_chat_voice_chat_activity(object_guid=object_guid, voide_chat_id=voice_chat_id, activity=activity, participant_object_guid=participant_object_guid)

    async def leave_voice_chat(self, object_guid: str, voice_chat_id: str) -> dict:
        return await self.leave_chat_voice_chat(object_guid=object_guid, voide_chat_id=voice_chat_id)

    async def discard_voice_chat(self, object_guid: str, voice_chat_id: str) -> dict:
        return await self.discard_chat_voice_chat(object_guid=object_guid, voide_chat_id=voice_chat_id)

    async def pin_chat(self, object_guid: str) -> dict:
        return await self.set_action_chat(object_guid=object_guid, action='Pin')

    async def unpin_chat(self, object_guid: str) -> dict:
        return await self.set_action_chat(object_guid=object_guid, action='Unpin')

    async def mute_chat(self, object_guid: str) -> dict:
        return await self.set_action_chat(object_guid=object_guid, action='Mute')

    async def unmute_chat(self, object_guid: str) -> dict:
        return await self.set_action_chat(object_guid=object_guid, action='Unmute')

    async def seen_chats(self, seen_list: dict) -> dict:
        """
        ```python

        seen_list : dict = {"object_guid": "message_id", "object_guid": "message_id", ...}

        ```
        """
        return await self._api_seen_chats(seen_list=seen_list)

    async def send_chat_activity(self, object_guid: str, activity: str) -> dict:
        return await self._api_send_chat_activity(object_guid=object_guid, activity=activity)

    async def search_chat_messages(self, object_guid: str, search_text: str) -> dict:
        return await self._api_search_chat_messages(object_guid=object_guid, search_text=search_text)

    async def upload_avatar(self, object_guid: str, main_file: str, thumbnail_file: str | None=None) -> dict | None:
        return await self._api_upload_avatar(object_guid=object_guid, main_file=main_file, thumbnail_file=thumbnail_file)

    async def get_avatars(self, object_guid: str) -> dict:
        return await self._api_get_avatars(object_guid=object_guid)

    async def delete_avatar(self, object_guid: str, avatar_id: str) -> dict:
        return await self._api_delete_avatar(object_guid=object_guid, avatar_id=avatar_id)

    async def delete_history(self, object_guid: str, last_message_id: str) -> dict:
        return await self.delete_chat_history(object_guid=object_guid, last_message_id=last_message_id)

    async def delete_user_chat(self, user_guid: str, last_deleted_message_id: str) -> dict:
        return await self._api_delete_user_chat(user_guid=user_guid, last_deleted_message_id=last_deleted_message_id)

    async def get_pending_owner(self, object_guid: str) -> dict:
        return await self.get_pending_object_owner(object_guid=object_guid)

    async def request_change_owner(self, object_guid: str, member_guid: str) -> dict:
        return await self.request_change_object_owner(object_guid=object_guid, member_guid=member_guid)

    async def accept_request_owner(self, object_guid: str) -> dict:
        return await self.reply_request_object_owner(object_guid=object_guid, action='Accept')

    async def reject_request_owner(self, object_guid: str) -> dict:
        return await self.reply_request_object_owner(object_guid=object_guid, action='Reject')

    async def cancel_change_owner(self, object_guid: str) -> dict:
        return await self.cancel_change_object_owner(object_guid=object_guid)

    async def get_chat_reaction(self, object_guid: str, min_id: str, max_id: str) -> dict:
        return await self._api_get_chat_reaction(object_guid=object_guid, min_id=min_id, max_id=max_id)

    async def report_chat(self, object_guid: str, description: str) -> dict:
        return await self.report_object(object_guid=object_guid, description=description)

    async def set_chat_use_time(self, object_guid: str, time: int) -> dict:
        return await self._api_set_chat_use_time(object_guid=object_guid, time=time)

    async def block_user(self, object_guid: str) -> dict:
        return await self.set_block_user(object_guid=object_guid, action='Block')

    async def unblock_user(self, object_guid: str) -> dict:
        return await self.set_block_user(object_guid=object_guid, action='Unblock')

    async def check_user_username(self, username: str) -> dict:
        return await self._api_check_user_username(username=username)

    async def add_group(self, title: str, member_guids: list) -> dict:
        return await self._api_add_group(title=title, member_guids=member_guids)

    async def get_group_default_access(self, object_guid: str) -> dict:
        return await self._api_get_group_default_access(object_guid=object_guid)

    async def set_group_default_access(self, object_guid: str, access_list: list=[]) -> dict:
        return await self.set_chat_default_access(object_guid=object_guid, access_list=access_list)

    async def get_group_mention_list(self, object_guid: str, search_mention: str) -> dict:
        return await self._api_get_group_mention_list(object_guid=object_guid, search_mention=search_mention)

    async def edit_group_info(self, object_guid: str, title: str | None=None, description: str | None=None, slow_mode: int | None=None, event_messages: bool | None=None, chat_history_for_new_members: bool | None=None, reaction_type: str | None=None, selected_reactions: list | None=None) -> dict:
        return await self._api_edit_group_info(object_guid=object_guid, title=title, description=description, slow_mode=slow_mode, event_messages=event_messages, chat_history_for_new_members=chat_history_for_new_members, reaction_type=reaction_type, selected_reactions=selected_reactions)

    async def add_channel(self, title: str, description: str | None=None, member_guids: list | None=None, private: bool=False) -> dict:
        return await self._api_add_channel(title=title, description=description, member_guids=member_guids, private=private)

    async def edit_channel_info(self, object_guid: str, title: str | None=None, description: str | None=None, username: str | None=None, private: bool | None=None, sign_message: bool | None=None, reaction_type: str | None=None, selected_reactions: list | None=None) -> dict:
        return await self._api_edit_channel_info(object_guid=object_guid, title=title, description=description, username=username, private=private, sign_messages=sign_message, reaction_type=reaction_type, selected_reactions=selected_reactions)

    async def check_channel_username(self, username: str) -> dict:
        return await self._api_check_channel_username(username=username)

    async def get_channel_seen_count(self, object_guid: str, min_id: str, max_id: str) -> dict:
        return await self._api_get_channel_seen_count(object_guid=object_guid, min_id=min_id, max_id=max_id)

    async def send_text(self, object_guid: str, text: str, message_id: str | None=None, auto_delete: int | None=None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict:
        result = await self._api_send_text(object_guid=object_guid, text=text, message_id=message_id, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_message(self, object_guid: str, text: str | None=None, message_id: str | None=None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', file: str | None=None, file_name: str | None=None, type_file: Literal['Image', 'Video', 'Gif', 'VideoMessage', 'Music', 'Voice', 'File']='File', is_spoil: bool=False, custom_thumb_inline: str | None=None, time: int | None=None, performer: str | None=None, question: str | None=None, options: list | None=None, type_poll: Literal['Regular', 'Quiz']='Regular', is_anonymous: bool=True, correct_option_index: int | None=None, allows_multiple_answers: bool=False, hint: str | None=None, latitude: int | None=None, longitude: int | None=None, first_name: str | None=None, last_name: str | None=None, phone_number: str | None=None, user_guid: str | None=None, auto_delete: int | None=None, context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_message(object_guid=object_guid, text=text, mesage_id=message_id, file=file, file_name=file_name, type_file=type_file, is_spoil=is_spoil, custom_thumb_inline=custom_thumb_inline, time=time, performer=performer, question=question, options=options, type_poll=type_poll, is_anonymous=is_anonymous, correct_option_index=correct_option_index, allows_multiple_answers=allows_multiple_answers, hint=hint, latitude=latitude, longitude=longitude, first_name=first_name, last_name=last_name, phone_number=phone_number, user_guid=user_guid, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_file(self, object_guid: str, file: str, message_id: str | None=None, text: str | None=None, file_name: str | None=None, auto_delete: int | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_file(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result
    send_document = send_file

    async def send_image(self, object_guid: str, file: str, message_id: str | None=None, text: str | None=None, is_spoil: bool=False, thumbnail: str | None=None, file_name: str | None=None, auto_delete: int | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_image(object_guid=object_guid, file=file, text=text, message_id=message_id, is_spoil=is_spoil, thumb_inline=thumbnail, file_name=file_name, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_video(self, object_guid: str, file: str, message_id: str | None=None, text: str | None=None, is_spoil: bool=False, thumbnail: str | None=None, file_name: str | None=None, auto_delete: int | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_video(object_guid=object_guid, file=file, text=text, message_id=message_id, is_spoil=is_spoil, thumb_inline=thumbnail, file_name=file_name, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_video_message(self, object_guid: str, file: str, message_id: str | None=None, text: str | None=None, thumbnail: str | None=None, file_name: str | None=None, auto_delete: int | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_video_message(object_guid=object_guid, file=file, text=text, message_id=message_id, thumb_inline=thumbnail, file_name=file_name, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_gif(self, object_guid: str, file: str, message_id: str | None=None, text: str | None=None, thumbnail: str | None=None, file_name: str | None=None, auto_delete: int | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_gif(object_guid=object_guid, file=file, text=text, message_id=message_id, thumb_inline=thumbnail, file_name=file_name, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_music(self, object_guid: str, file: str, message_id: str | None=None, text: str | None=None, file_name: str | None=None, performer: str | None=None, auto_delete: int | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_music(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, performer=performer, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_voice(self, object_guid: str, file: str, message_id: str | None=None, text: str | None=None, file_name: str | None=None, time: int=0, auto_delete: int | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        result = await self._api_send_voice(object_guid=object_guid, file=file, text=text, time=time, message_id=message_id, file_name=file_name, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_location(self, object_guid: str, latitude: int, longitude: int, message_id: str | None=None, auto_delete: int | None=None) -> dict:
        result = await self._api_send_location(object_guid=object_guid, latitude=latitude, longitude=longitude, message_id=message_id)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def send_message_api_call(self, object_guid: str, text: str, message_id: str, button_id: str) -> dict:
        return await self._api_send_message_api_call(object_guid=object_guid, text=text, message_id=message_id, button_id=button_id)

    async def reaction_message(self, object_guid: str, message_id: str, reaction: int | str) -> dict:
        return await self.action_on_message_reaction(object_guid=object_guid, message_id=message_id, reaction_id=reaction, action='Add')

    async def unreaction_message(self, object_guid: str, message_id: str, reaction: int | str) -> dict:
        return await self.action_on_message_reaction(object_guid=object_guid, message_id=message_id, reaction_id=reaction, action='Remove')

    async def pin_message(self, object_guid: str, message_id: str) -> dict:
        return await self.set_pin_message(object_guid=object_guid, message_id=message_id, action='Pin')

    async def unpin_message(self, object_guid: str, message_id: str) -> dict:
        return await self.set_pin_message(object_guid=object_guid, message_id=message_id, action='Unpin')

    async def resend_message(self, object_guid: str | None=None, message_id: str | None=None, to_object_guid: str | None=None, reply_to_message_id: str | None=None, text: str | None=None, file_inline: dict | None=None, auto_delete: int | None=None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict:
        result = await self._api_resend_message(object_guid=object_guid, message_id=message_id, to_object_guid=to_object_guid, reply_to_message_id=reply_to_message_id, text=text, file_inline=file_inline, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        target_guid: str = to_object_guid or object_guid # pyright: ignore[reportAssignmentType]
        self._schedule_auto_delete(result, target_guid, auto_delete)
        return result

    async def forward_messages(self, object_guid: str, message_ids: list, to_object_guid: str) -> dict:
        return await self._api_forward_messages(object_guid=object_guid, message_ids=message_ids, to_object_guid=to_object_guid)

    async def edit_message(self, object_guid: str, text: str, message_id: str | None=None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict:
        return await self._api_edit_message(object_guid, text=text, message_id=message_id, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    async def delete_messages(self, object_guid: str, message_ids: list, delete_for_all: bool=True) -> dict:
        return await self._api_delete_messages(object_guid=object_guid, message_ids=message_ids, delete_for_all=delete_for_all)

    async def auto_delete(self, object_guid: str, message_id: str, time: int, delete_for_all: bool=True):
        return await self._api_auto_delete(object_guid=object_guid, message_id=message_id, time=time, delete_for_all=delete_for_all)

    async def seen_messages(self, object_guid: str, min_id: str, max_id: str) -> dict:
        return await self.seen_chat_messages(object_guid=object_guid, min_id=min_id, max_id=max_id)

    async def get_messages_interval(self, object_guid: str, middle_message_id: str) -> dict:
        return await self._api_get_messages_interval(object_guid=object_guid, middle_message_id=middle_message_id)

    async def get_messages(self, object_guid: str, max_message_id: str | None=None, filter_type: str | None=None, limit: int=50) -> dict:
        return await self._api_get_messages(object_guid=object_guid, max_id=max_message_id, filter_type=filter_type, limit=limit)

    async def get_last_message(self, object_guid: str) -> dict:
        return (await self._api_get_chat_info(object_guid=object_guid))['chat']['last_message']

    async def get_last_message_id(self, object_guid: str) -> str:
        return (await self._api_get_chat_info(object_guid=object_guid))['chat']['last_message_id']

    async def get_messages_updates(self, object_guid: str) -> dict:
        return await self._api_get_messages_updates(object_guid=object_guid)

    async def get_messages_by_id(self, object_guid: str, message_ids: list) -> dict:
        return await self._api_get_messages_by_id(object_guid=object_guid, message_ids=message_ids)

    async def get_message_share_url(self, object_guid: str, message_id: str) -> dict:
        return await self._api_get_message_share_url(object_guid=object_guid, message_id=message_id)

    async def click_message_url(self, object_guid: str, message_id: str, link_url: str) -> dict:
        return await self._api_click_message_url(object_guid=object_guid, message_id=message_id, link_url=link_url)

    async def request_send_file(self, file_name: str, mime: str, size: int) -> dict:
        return await self._api_request_send_file(file_name=file_name, mime=mime, size=size)

    async def send_contact(self, object_guid: str, first_name: str, last_name: str, phone_number: str, user_guid: str, message_id: str | None=None, auto_delete: int | None=None) -> dict:
        result = await self._api_send_contact(object_guid=object_guid, first_name=first_name, last_name=last_name, phone_number=phone_number, user_guid=user_guid, message_id=message_id)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def get_contacts(self, start_id: str | None=None) -> dict:
        return await self._api_get_contacts(start_id=start_id)

    async def get_contacts_last_online(self, user_guids: list) -> dict:
        return await self._api_get_contacts_last_online(user_guids=user_guids)

    async def add_address_book(self, phone: str, first_name: str, last_name: str) -> dict:
        return await self._api_add_address_book(phone=phone, first_name=first_name, last_name=last_name)

    async def delete_contact(self, object_guid: str) -> dict:
        return await self._api_delete_contact(object_guid=object_guid)

    async def get_contacts_updates(self) -> dict:
        return await self._api_get_contacts_updates()

    async def send_sticker(self, object_guid: str, emoji: str | None=None, message_id: str | None=None, sticker_data: str | None=None, auto_delete: int | None=None) -> dict:
        result = await self._api_send_sticker(object_guid=object_guid, emoji=emoji, message_id=message_id, sticker_data=sticker_data)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def get_my_sticker_sets(self) -> dict:
        return await self._api_get_my_sticker_sets()

    async def get_trend_sticker_sets(self, start_id: str | None=None) -> dict:
        return await self._api_get_trend_sticker_sets(start_id=start_id)

    async def search_stickers(self, search_text: str, start_id: str | None=None) -> dict:
        return await self._api_search_stickers(search_text=search_text, start_id=start_id)

    async def add_sticker(self, sticker_set_id: str) -> dict:
        return await self.action_on_sticker_set(sticker_set_id=sticker_set_id, action='Add')

    async def remove_sticker(self, sticker_set_id: str) -> dict:
        return await self.action_on_sticker_set(sticker_set_id=sticker_set_id, action='Remove')

    async def get_stickers_by_emoji(self, emoji: str) -> dict:
        return await self._api_get_stickers_by_emoji(emoji=emoji)

    async def get_stickers_by_set_ids(self, sticker_set_ids: list) -> dict:
        return await self._api_get_stickers_by_set_ids(sticker_set_ids=sticker_set_ids)

    async def get_my_gif_set(self) -> dict:
        return await self._api_get_my_gif_set()

    async def add_gif(self, object_guid: str, message_id: str) -> dict:
        return await self.add_to_my_gif_set(object_guid=object_guid, message_id=message_id)

    async def remove_gif(self, file_id: str) -> dict:
        return await self.remove_from_my_gif_set(file_id=file_id)

    async def send_poll(self, object_guid: str, question: str, options: list, allows_multiple_responses: bool=True, is_anonymous: bool=False, type: Literal['Quiz', 'Regular']='Regular', message_id: str | None=None, correct_option_index: int | None=None, hint: str | None=None, auto_delete: int | None=None) -> dict:
        result = await self._api_send_poll(object_guid=object_guid, question=question, options=options, allows_multiple_responses=allows_multiple_responses, is_anonymous=is_anonymous, type=type, message_id=message_id, hint=hint, correct_option_index=correct_option_index)
        self._schedule_auto_delete(result, object_guid, auto_delete)
        return result

    async def vote_poll(self, poll_id: str, selection_index: int) -> dict:
        return await self._api_vote_poll(poll_id=poll_id, selection_index=selection_index)

    async def get_poll_status(self, poll_id: str) -> dict:
        return await self._api_get_poll_status(poll_id=poll_id)

    async def get_poll_option_voters(self, poll_id: str, selection_index: int, start_id: str | None=None) -> dict:
        return await self._api_get_poll_option_voters(poll_id=poll_id, selection_index=selection_index, start_id=start_id)

    async def send_live(self, object_guid: str, thumb_inline: str) -> dict:
        return await self._api_send_live(object_guid=object_guid, thumb_inline=thumb_inline)

    async def add_live_comment(self, access_token: str, live_id: str, text: str) -> dict:
        return await self._api_add_live_comment(access_token=access_token, live_id=live_id, text=text)

    async def get_live_status(self, access_token: str, live_id: str) -> dict:
        return await self._api_get_live_status(access_token=access_token, live_id=live_id)

    async def get_live_comments(self, access_token: str, live_id: str) -> dict:
        return await self._api_get_live_comments(access_token=access_token, live_id=live_id)

    async def get_live_play_url(self, access_token: str, live_id: str) -> dict:
        return await self._api_get_live_play_url(access_token=access_token, live_id=live_id)

    async def request_call(self, object_guid: str, call_type: str) -> dict:
        return await self._api_request_call(object_guid=object_guid, call_type=call_type)

    async def discard_call(self, call_id: str, duration: int, reason: str) -> dict:
        return await self._api_discard_call(call_id=call_id, duration=duration, reason=reason)

    async def set_setting(self, show_my_last_online: bool | None=None, show_my_phone_number: bool | None=None, show_my_profile_photo: bool | None=None, link_forward_message: bool | None=None, can_join_chat_by: bool | None=None) -> dict:
        return await self._api_set_setting(show_my_last_online=show_my_last_online, show_my_phone_number=show_my_phone_number, show_my_profile_photo=show_my_profile_photo, link_forward_message=link_forward_message, can_join_chat_by=can_join_chat_by)

    async def add_folder(self, folder_name: str, folder_id: str, exclude_chat_ids: list, exclude_chat_types: list, include_chat_ids: list, include_chat_types: list) -> dict:
        return await self._api_add_folder(folder_name=folder_name, folder_id=folder_id, exclude_chat_ids=exclude_chat_ids, exclude_chat_types=exclude_chat_types, include_chat_ids=include_chat_ids, include_chat_types=include_chat_types)

    async def get_folders(self, last_state: str | None=None) -> dict:
        return await self._api_get_folders(last_state=last_state)

    async def get_suggested_folders(self) -> dict:
        return await self._api_get_suggested_folders()

    async def delete_folder(self, folder_id: str) -> dict:
        return await self._api_delete_folder(folder_id=folder_id)

    async def update_profile(self, first_name: str | None=None, last_name: str | None=None, bio: str | None=None, username: str | None=None) -> dict:
        return await self._api_update_profile(first_name=first_name, lastname=last_name, bio=bio, username=username)

    async def get_my_sessions(self) -> dict:
        return await self._api_get_my_sessions()

    async def terminate_session(self, session_key: str) -> dict:
        return await self._api_terminate_session(session_key=session_key)

    async def terminate_other_sessions(self) -> dict:
        return await self._api_terminate_other_sessions()

    async def check_two_step_passcode(self, password: str) -> dict:
        return await self._api_check_two_step_passcode(password=password)

    async def setup_two_step_verification(self, password: str, hint: str, recovery_email: str) -> dict:
        return await self._api_setup_two_step_verification(password=password, hint=hint, recovery_email=recovery_email)

    async def request_recovery_email(self, password: str, recovery_email: str) -> dict:
        return await self._api_request_recovery_email(password=password, recovery_email=recovery_email)

    async def verify_recovery_email(self, password: str, code: str) -> dict:
        return await self._api_verify_recovery_email(password=password, code=code)

    async def turn_off_two_step(self, password: str) -> dict:
        return await self._api_turn_off_two_step(password=password)

    async def change_password(self, password: str, new_password: str, new_hint: str) -> dict:
        return await self._api_change_password(password=password, new_password=new_password, new_hint=new_hint)

    async def get_two_passcode_status(self) -> dict:
        return await self._api_get_two_passcode_status()

    async def get_privacy_setting(self) -> dict:
        return await self._api_get_privacy_setting()

    async def get_blocked_users(self, start_id: str | None=None) -> dict:
        return await self._api_get_blocked_users(start_id=start_id)

    async def get_me(self) -> dict:
        return await self._api_get_me()

    async def transcribe_voice(self, object_guid: str, message_id: str) -> dict:
        return await self._api_transcribe_voice(object_guid=object_guid, message_id=message_id)

    async def reset_contacts(self) -> dict:
        return await self._api_reset_contacts()

    async def get_time(self) -> dict:
        return await self._api_get_time()

    async def get_abs_objects(self, object_guids: list) -> dict:
        return await self._api_get_abs_objects(object_guids=object_guids)

    async def get_link_from_app_url(self, url: str) -> dict:
        return await self._api_get_link_from_app_url(url=url)

    async def search_global_objects(self, search_text: str, filters: list | None=None) -> dict:
        return await self._api_search_global_objects(search_text=search_text, filters=filters)

    async def search_global_messages(self, search_text: str) -> dict:
        return await self._api_search_global_messages(search_text=search_text)

    async def check_join(self, object_guid: str, user_guid: str) -> bool | None:
        return await self._api_check_join(object_guid=object_guid, user_guid=user_guid)

    async def get_profile_link_items(self, object_guid: str) -> dict:
        return await self._api_get_profile_link_items(object_guid=object_guid)

    async def get_download_link(self, object_guid: str, message_id: str | None=None, file_inline: dict | None=None) -> str | None:
        return await self._api_get_download_link(object_guid=object_guid, message_id=message_id, file_inline=file_inline)

    async def download(self, object_guid: str, message_id: str | None=None, save: bool=False, save_as: str | None=None, file_inline: dict | None=None) -> dict | None:
        return await self._api_download(object_guid=object_guid, message_id=message_id, save=save, save_as=save_as, file_inline=file_inline)

    async def request(self, method: str, input: dict={}, tmp_session: bool=False, attempt: int=0, max_attempt: int=2) -> dict:
        return await self._api_request(method=method, input=input, tmp_session=tmp_session, attempt=attempt, max_attempt=max_attempt)

    async def play_voice(self, object_guid: str, file: str) -> None:
        await self._api_play_voice(object_guid=object_guid, file=file)

    def load_plugins(self, folder: str='plugins') -> int:
        """لود کردن همه پلاگینها از پوشه."""
        if os.path.exists(folder):
            for f in os.listdir(folder):
                if f.endswith('.py') and (not f.startswith('_')):
                    name = f[:-3]
                    if name not in self._loaded_plugins:
                        self._loaded_plugins.append(name)
        return PluginManager.load(self, folder)

    def load_plugin(self, filepath: str) -> bool:
        """لود یه پلاگین خاص."""
        if os.path.exists(filepath):
            self._loaded_plugins.append(filepath)
        return PluginManager.load_single(self, filepath)

    def on_message(self, filters: list[Filter] | list[str] | Filter | None = None):
        """Register a message handler, optionally limited by message filters."""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, filters=filters)
        return decorator

    def add_conversation(self, conversation: Any):
        """Attach a shared Fast Rub Conversation to this UserBot client"""
        self._conversation_manager.add(conversation)
        return conversation

    def middleware(self, filters: list[Filter] | list[str] | Filter | None = None):
        """Register middleware that can process a message before its handlers."""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(
                func=func,
                type_handler="middleware",
                filters=filters,
            )
        return decorator

    async def run(self, reload: bool | HotReloadConfig = False) -> None:
        """Run the UserBot, optionally using FastRub's shared Hot Reload manager

        When a Bot API client and a Pyrubi client run in the same application,
        either client's ``run(reload=True)`` enables one process-wide watcher
        """
        # Import lazily to avoid coupling Pyrubi's import-time initialization to
        # the core package (which also exposes PyrubiClient)
        from ...core.hotreload import run_hot_reload_if_enabled

        if await run_hot_reload_if_enabled(reload, logger=self.logger):
            return

        if not self._is_started:
            await self.start()
        await self._api_run()

    def _initialize_api(self, session_data: dict) -> None:
        self.session_data = session_data
        if self.platform.lower() not in ['android', 'web', 'rubx', 'rubikax', 'rubino', 'pwa']:
            raise ValueError(f'The "{self.platform}" is not a valid platform. Choose these one -> (web, android, rubx, PWA)')
        self._background = BackgroundManager()
        self.crypto = Cryption(auth=session_data['auth'], private_key=session_data['private_key']) if session_data else Cryption(auth=Utils.randomTmpSession())
        self.template = TemplateEngine(client=self)
        self.network = Network(
            client=self,
            max_retries=self.max_retries,
            max_retries_upload=self.max_retries_upload,
            max_retries_download=self.max_retries_download,
            logger=self.logger,
        )
        self.logger.debug("Pyrubi network layer initialized")
        self.socket = Socket(client=self)
        for handler, handler_filters in self._message_handlers:
            self.socket.add_handler(func=handler, filters=handler_filters)

    async def _wait_send(self, channel: Literal['sending', 'banning', 'forwarding', 'uploading', 'editing', 'deleting']='sending', chat_id: str | None=None, wait_send: float | None=None) -> None:
        """
        اعمال wait_manager و defult_wait قبل از ارسال درخواست.

        اولویت انتخاب مقدار انتظار:
          1. `wait_send` اگر صریح داده شده باشد
          2. `wait_manager.get_time(channel, chat_id)`
          3. `defult_wait`

        منطق `track_after_send`: اگر در WaitManager فعال باشد، قبل از wait
        یک واحد ترافیک در کانال مربوطه ثبت میشود (مشابه کلاینت ربات).

        `auto_track` را در یوزربات نمیتوان خودکار کرد چون هیچ حلقهٔ پولینگی
        وجود ندارد؛ کاربر باید دستی `wait_manager.track()` صدا بزند.
        """
        if wait_send is None:
            if self.wait_manager:
                if self.wait_manager.track_after_send:
                    _chat_id = chat_id if self.wait_manager.per_chat else None
                    self.wait_manager.add_traffic(channel=channel, chat_id=_chat_id)
                wait_send = await self.wait_manager.get_time(channel=channel, chat_id=chat_id)
            if not wait_send:
                wait_send = self.defult_wait
        if wait_send and wait_send > 0:
            await asyncio.sleep(wait_send)

    async def _parse_mode_text(
        self,
        text: str,
        parse_mode: Literal["Markdown", "HTML", "Null"] | None = "Markdown",
    ) -> tuple[list[dict[str, Any]], str]:
        """Parse text and return (metadata, clean_text)."""

        if self.main_parse_mode != "Null":
            parse_mode = self.main_parse_mode

        if parse_mode == "Markdown":
            return TextParser.markdown(text)

        if parse_mode == "HTML":
            return TextParser.html(text)

        return [], text

    async def _prepare_text(
        self,
        text: str,
        parse_mode: Literal["Markdown", "HTML", "Null"] | None = "Markdown",
        context: dict[str, Any] | None = None,
        auto_escape: bool = True,
    ) -> tuple[list[dict[str, Any]], str]:
        """
        Prepare message text using template rendering and parse mode.

        Returns:
            tuple: (metadata, clean_text)
        """

        if self.main_parse_mode != "Null":
            parse_mode = self.main_parse_mode

        if context is not None:
            clean_text, metadata = self.template.render(
                text,
                parse_mode=parse_mode,
                auto_escape=auto_escape,
                **context,
            )
            # TemplateEngine already applies the shared Client config while rendering
            return metadata, clean_text

        metadata, clean_text = await self._parse_mode_text(text, parse_mode)
        # Keep BotConfig text options active for ordinary text as well as templates
        clean_text, metadata = self.template._normalize_output(
            clean_text, metadata, self.config
        )
        return metadata, clean_text

    def render(self, template: str, auto_escape: bool=True, **kwargs: Any) -> tuple[str, list[dict[str, Any]]]:
        """رندر قالب {{ placeholder }} - خروجی (text, metadata)"""
        return self.template.render(template, auto_escape=auto_escape, **kwargs)

    async def set_main_parse_mode(self, parse_mode: Literal['Markdown', 'HTML', 'Null', None]) -> None:
        """setting parse mode main / تنظیم کردن مقدار اصلی پارس مود"""
        self.main_parse_mode = parse_mode

    def add_background_task(self, coro: Callable, *args, delay: float=0.0, **kwargs) -> asyncio.Task:
        """add background task / اضافه کردن تسک بکگراند"""
        return self._background.add(coro, *args, delay=delay, **kwargs)

    async def _api_send_code(self, phone_number: str, pass_key: str | None=None, send_internal: bool=False) -> dict:
        input: dict = {'phone_number': f'{Utils.phone_number_parse(phone_number)}', 'send_type': 'Internal' if send_internal else 'SMS'}
        if pass_key:
            input['pass_key'] = pass_key
        return await self.network.request(method='sendCode', input=input, tmp_session=True)

    async def _api_sign_in(self, phone_number, phone_code_hash, phone_code) -> dict:
        public_key, private_key = self.crypto.rsaKeyGenrate()
        data = await self.network.request(method='signIn', input={'phone_number': Utils.phone_number_parse(phone_number), 'phone_code_hash': phone_code_hash, 'phone_code': phone_code, 'public_key': public_key}, tmp_session=True)
        data['private_key'] = private_key
        return data

    async def _api_register_device(self, device_model) -> dict:
        return await self.network.request(method='registerDevice', input={'app_version': 'WB_4.3.3' if self.platform == 'web' else 'MA_3.4.3', 'device_hash': Utils.randomDeviceHash(), 'device_model': device_model, 'is_multi_account': False, 'lang_code': 'fa', 'system_version': 'Windows 11' if self.platform == 'web' else 'SDK 28', 'token': '', 'token_type': 'Web' if self.platform == 'web' else 'Firebase'})

    async def _api_logout(self) -> dict:
        return await self.network.request(method='logout')

    @cached(cache_key_func=lambda self, start_id: f'getChats:{start_id}')
    async def _api_get_chats(self, start_id: str | None) -> dict:
        return await self.network.request(method='getChats', input={'start_id': start_id})

    @cached(cache_key_func=lambda self, username: f"username:{username.replace('@', '')}")
    async def _api_get_object_by_username(self, username: str) -> dict:
        username = username.replace('@', '')
        return await self.network.request(method='getObjectByUsername', input={'username': username})

    @cached
    async def get_top_chat_users(self) -> dict:
        return await self.network.request(method='getTopChatUsers')

    async def remove_from_top_chat_users(self, object_guid: str) -> dict:
        return await self.network.request(method='removeFromTopChatUsers', input={'user_guid': object_guid})

    @cached
    async def _api_get_chat_ads(self) -> dict:
        return await self.network.request(method='getChatAds', input={'state': Utils.getState()})

    async def _api_get_chats_updates(self) -> dict:
        return await self.network.request(method='getChatsUpdates', input={'state': Utils.getState()})

    async def _api_join_chat(self, guid_or_link: str) -> dict:
        if Utils.checkLink(guid_or_link):
            method: str = 'joinGroup' if Utils.getChatTypeByLink(link=guid_or_link) == 'Group' else 'joinChannelByLink'
        else:
            method: str = 'joinChannelAction'
        return await self.network.request(method=method, input={'hash_link': guid_or_link.split('/')[-1]} if Utils.checkLink(guid_or_link) else {'channel_guid': guid_or_link, 'action': 'Join'})

    async def _api_action_on_join_request(self, object_guid: str, user_guid: str, action: Literal['Accept', 'Reject']):
        object_type = Utils.getChatTypeByGuid(object_guid)
        return await self.network.request(method='actionOnJoinRequest', input={'object_guid': object_guid, 'object_type': object_type, 'user_guid': user_guid, 'action': action})

    @cached(cache_key_func=lambda self, object_guid: f'getJoinRequests:{object_guid}')
    async def _api_get_join_requests(self, object_guid: str):
        return await self.network.request(method='getJoinRequests', input={'object_guid': object_guid})

    async def _api_leave_chat(self, object_guid: str) -> dict:
        input: dict = {f'{Utils.getChatTypeByGuid(object_guid=object_guid).lower()}_guid': object_guid}
        if Utils.getChatTypeByGuid(object_guid=object_guid) == 'Group':
            method: str = 'leaveGroup'
        else:
            method: str = 'joinChannelAction'
            input['action'] = 'Leave'
        return await self.network.request(method=method, input=input)

    async def _api_remove_chat(self, object_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'remove{chat_type}', input={f'{chat_type.lower()}_guid': object_guid})

    @cached(cache_key_func=lambda self, object_guid: f'getChatInfo:{object_guid}')
    async def _api_get_chat_info(self, object_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'get{chat_type}Info', input={f'{chat_type.lower()}_guid': object_guid})

    @cached(cache_key_func=lambda self, username: f"getChatInfoByUsername:{username.replace('@', '')}")
    async def _api_get_chat_info_by_username(self, username: str) -> dict:
        username = username.replace('@', '')
        return await self.network.request(method='getObjectInfoByUsername', input={'username': username})

    @cached(cache_key_func=lambda self, object_guid: f'getChatLink:{object_guid}')
    async def get_chat_link(self, object_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'get{chat_type}Link', input={f'{chat_type.lower()}_guid': object_guid})

    async def set_chat_link(self, object_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'set{chat_type}Link', input={f'{chat_type.lower()}_guid': object_guid})

    async def set_chat_admin(self, object_guid: str, member_guid: str, access_list: list | None, custom_title: str | None, action: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        input: dict = {f'{chat_type.lower()}_guid': object_guid, 'member_guid': member_guid, 'action': action, 'access_list': access_list or []}
        if custom_title:
            input['custom_title'] = custom_title
        return await self.network.request(method=f'set{chat_type}Admin', input=input)

    async def add_chat_member(self, object_guid: str, member_guids: list) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'add{chat_type}Members', input={f'{chat_type.lower()}_guid': object_guid, 'member_guids': member_guids})

    @_managed_action(channel='banning', tracked={'chat_id': 'object_guid'})
    async def ban_chat_member(self, object_guid: str, member_guid: str, action: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'ban{chat_type}Member', input={f'{chat_type.lower()}_guid': object_guid, 'member_guid': member_guid, 'action': action})

    @cached(cache_key_func=lambda self, object_guid, start_id: f'getBannedChatMembers:{object_guid}:{start_id}')
    async def get_banned_chat_members(self, object_guid: str, start_id: str | None) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'getBanned{chat_type}Members', input={f'{chat_type.lower()}_guid': object_guid, 'start_id': start_id})

    @cached(cache_key_func=lambda self, object_guid, search_text, start_id: f'getChatAllMembers:{object_guid}:{search_text}:{start_id}')
    async def _get_chat_all_members_data(self, object_guid: str, search_text: str | None, start_id: str | None) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'get{chat_type}AllMembers', input={f'{chat_type.lower()}_guid': object_guid, 'search_text': search_text.replace('@', '') if search_text else search_text, 'start_id': start_id})

    async def get_chat_all_members(self, object_guid: str, search_text: str | None, start_id: str | None, just_get_guids: bool=False) -> dict | list:
        data = await self._get_chat_all_members_data(object_guid, search_text, start_id)
        if just_get_guids:
            return [i['member_guid'] for i in data['in_chat_members']]
        return data

    @cached(cache_key_func=lambda self, object_guid, start_id: f'getChatAdminMembers:{object_guid}:{start_id}')
    async def _get_chat_admin_members_data(self, object_guid: str, start_id: str | None) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'get{chat_type}AdminMembers', input={f'{chat_type.lower()}_guid': object_guid, 'start_id': start_id})

    async def get_chat_admin_members(self, object_guid: str, start_id: str | None, just_get_guids: bool=False) -> dict | list:
        data = await self._get_chat_admin_members_data(object_guid, start_id)
        if just_get_guids:
            return [i['member_guid'] for i in data['in_chat_members']]
        return data

    @cached(cache_key_func=lambda self, object_guid, user_guid: f'userIsAdmin:{object_guid}:{user_guid}')
    async def _api_user_is_admin(self, object_guid: str, user_guid: str):
        next_start_id = None
        has_continue = True
        while has_continue:
            result = await self.get_chat_admin_members(object_guid, next_start_id)
            if type(result) is dict:
                has_continue = result['has_continue']
                next_start_id = result['next_start_id']
                for user in result['in_chat_members']:
                    if user_guid == user.member_guid:
                        return True
        return False

    @cached(cache_key_func=lambda self, object_guid, member_guid: f'getChatAdminAccessList:{object_guid}:{member_guid}')
    async def get_chat_admin_access_list(self, object_guid: str, member_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'get{chat_type}AdminAccessList', input={f'{chat_type.lower()}_guid': object_guid, 'member_guid': member_guid})

    @cached(cache_key_func=lambda self, link: f'chatPreviewByJoinLink:{link}')
    async def chat_preview_by_join_link(self, link: str) -> dict:
        return await self.network.request(method='groupPreviewByJoinLink' if 'joing' in link else 'channelPreviewByJoinLink', input={'hash_link': link.split('/')[-1]})

    async def create_chat_voice_chat(self, object_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'create{chat_type}VoiceChat', input={f'{chat_type.lower()}_guid': object_guid})

    async def _api_join_voice_chat(self, object_guid: str, my_guid: str, voice_chat_id: str, sdp_offer_data: str) -> dict:
        return await self.network.request(method=f'join{Utils.getChatTypeByGuid(object_guid=object_guid)}VoiceChat', input={'chat_guid': object_guid, 'voice_chat_id': voice_chat_id, 'sdp_offer_data': sdp_offer_data, 'self_object_guid': my_guid})

    async def set_chat_voice_chat_setting(self, object_guid: str, voide_chat_id: str, title: str | None, join_muted: bool | None) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        input = {f'{chat_type.lower()}_guid': object_guid, 'voice_chat_id': voide_chat_id, 'updated_parameters': []}
        if title:
            input['title'] = title
            input['updated_parameters'].append('title')
        if join_muted:
            input['join_muted'] = join_muted
            input['updated_parameters'].append('join_muted')
        return await self.network.request(method=f'set{chat_type}VoiceChatSetting', input=input)

    async def get_chat_voice_chat_updates(self, object_guid: str, voide_chat_id: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'get{chat_type}VoiceChatUpdates', input={f'{chat_type.lower()}_guid': object_guid, 'voice_chat_id': voide_chat_id, 'state': Utils.getState()})

    async def get_chat_voice_chat_participants(self, object_guid: str, voide_chat_id: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'get{chat_type}VoiceChatParticipants', input={f'{chat_type.lower()}_guid': object_guid, 'voice_chat_id': voide_chat_id})

    async def set_chat_voice_chat_state(self, object_guid: str, voide_chat_id: str, activity: str, participant_object_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'set{chat_type}VoiceChatState', input={'chat_guid': object_guid, 'voice_chat_id': voide_chat_id, 'action': activity, 'participant_object_guid': participant_object_guid})

    async def send_chat_voice_chat_activity(self, object_guid: str, voide_chat_id: str, activity: str, participant_object_guid: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'send{chat_type}VoiceChatActivity', input={'chat_guid': object_guid, 'voice_chat_id': voide_chat_id, 'activity': activity, 'participant_object_guid': participant_object_guid})

    async def leave_chat_voice_chat(self, object_guid: str, voide_chat_id: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'leave{chat_type}VoiceChat', input={f'{chat_type.lower()}_guid': object_guid, 'voice_chat_id': voide_chat_id})

    async def discard_chat_voice_chat(self, object_guid: str, voide_chat_id: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'discard{chat_type}VoiceChat', input={f'{chat_type.lower()}_guid': object_guid, 'voice_chat_id': voide_chat_id})

    async def set_action_chat(self, object_guid: str, action: str) -> dict:
        return await self.network.request(method='setActionChat', input={'object_guid': object_guid, 'action': action})

    async def _api_seen_chats(self, seen_list: dict) -> dict:
        return await self.network.request(method='seenChats', input={'seen_list': seen_list})

    async def seen_chat_messages(self, object_guid: str, min_id: str, max_id: str) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'seen{chat_type}Messages', input={f'{chat_type.lower()}_guid': object_guid, 'min_id': min_id, 'max_id': max_id})

    async def _api_send_chat_activity(self, object_guid: str, activity: str) -> dict:
        return await self.network.request(method='sendChatActivity', input={'object_guid': object_guid, 'activity': activity})

    @cached(cache_key_func=lambda self, object_guid, search_text: f'searchChatMessages:{object_guid}:{search_text}')
    async def _api_search_chat_messages(self, object_guid: str, search_text: str) -> dict:
        return await self.network.request(method='searchChatMessages', input={'object_guid': object_guid, 'search_text': search_text, 'type': 'Hashtag' if search_text.startswith('#') else 'Text'})

    async def _api_upload_avatar(self, object_guid: str, main_file: str, thumbnail_file: str | None) -> dict | None:
        upload_main_file_data = await self.network.upload(file=main_file)
        if upload_main_file_data is not None and thumbnail_file is not None:
            uplo_ = await self.network.upload(file=thumbnail_file)
            if isinstance(uplo_, dict):
                return await self.network.request(method='uploadAvatar', input={'object_guid': object_guid, 'thumbnail_file_id': uplo_['id'] if thumbnail_file else upload_main_file_data['id'], 'main_file_id': upload_main_file_data['id']})
        raise ValueError('Error ! Value invalid')

    @cached(cache_key_func=lambda self, object_guid: f'getAvatars:{object_guid}')
    async def _api_get_avatars(self, object_guid: str) -> dict:
        return await self.network.request(method='getAvatars', input={'object_guid': object_guid})

    async def _api_delete_avatar(self, object_guid: str, avatar_id: str) -> dict:
        return await self.network.request(method='deleteAvatar', input={'object_guid': object_guid, 'avatar_id': avatar_id})

    async def delete_chat_history(self, object_guid: str, last_message_id: str) -> dict:
        return await self.network.request(method='deleteChatHistory', input={'object_guid': object_guid, 'last_message_id': last_message_id})

    async def _api_delete_user_chat(self, user_guid: str, last_deleted_message_id) -> dict:
        return await self.network.request(method='deleteUserChat', input={'user_guid': user_guid, 'last_deleted_message_id': last_deleted_message_id})

    @cached(cache_key_func=lambda self, object_guid: f'getPendingObjectOwner:{object_guid}')
    async def get_pending_object_owner(self, object_guid: str) -> dict:
        return await self.network.request(method='getPendingObjectOwner', input={'object_guid': object_guid})

    async def request_change_object_owner(self, object_guid: str, member_guid: str) -> dict:
        return await self.network.request(method='requestChangeObjectOwner', input={'new_owner_user_guid': member_guid, 'object_guid': object_guid})

    async def reply_request_object_owner(self, object_guid: str, action: str) -> dict:
        return await self.network.request(method='replyRequestObjectOwner', input={'action': action, 'object_guid': object_guid})

    async def cancel_change_object_owner(self, object_guid: str) -> dict:
        return await self.network.request(method='cancelChangeObjectOwner', input={'object_guid': object_guid})

    @cached(cache_key_func=lambda self, object_guid, min_id, max_id: f'getChatReaction:{object_guid}:{min_id}:{max_id}')
    async def _api_get_chat_reaction(self, object_guid: str, min_id: str, max_id: str) -> dict:
        return await self.network.request(method='getChatReaction', input={f'object_guid': object_guid, 'min_id': min_id, 'max_id': max_id})

    async def report_object(self, object_guid: str, description: str) -> dict:
        return await self.network.request(method='reportObject', input={'object_guid': object_guid, 'report_description': description, 'report_type': 100, 'report_type_object': 'Object'})

    async def _api_set_chat_use_time(self, object_guid: str, time: int) -> dict:
        return await self.network.request(method='setChatUseTime', input={'object_guid': object_guid, 'time': time})

    async def set_block_user(self, object_guid: str, action: str) -> dict:
        return await self.network.request(method='setBlockUser', input={'user_guid': object_guid, 'action': action})

    async def _api_check_user_username(self, username: str) -> dict:
        return await self.network.request(method='checkUserUsername', input={'username': username})

    async def _api_add_group(self, title: str, member_guids: list) -> dict:
        return await self.network.request(method='addGroup', input={'title': title, 'member_guids': member_guids})

    @cached(cache_key_func=lambda self, object_guid: f'getGroupDefaultAccess:{object_guid}')
    async def _api_get_group_default_access(self, object_guid: str) -> dict:
        return await self.network.request(method=f'getGroupDefaultAccess', input={'group_guid': object_guid})

    async def set_chat_default_access(self, object_guid: str, access_list: list) -> dict:
        chat_type = Utils.getChatTypeByGuid(object_guid=object_guid)
        return await self.network.request(method=f'set{chat_type}DefaultAccess', input={f'group_guid': object_guid, 'access_list': access_list})

    @cached(cache_key_func=lambda self, object_guid, search_mention: f'getGroupMentionList:{object_guid}:{search_mention}')
    async def _api_get_group_mention_list(self, object_guid: str, search_mention: str) -> dict:
        return await self.network.request(method='getGroupMentionList', input={'group_guid': object_guid, 'search_mention': search_mention})

    async def _api_edit_group_info(self, object_guid: str, title: str | None, description: str | None, slow_mode: int | None, event_messages: bool | None, chat_history_for_new_members: bool | None, reaction_type: str | None, selected_reactions: list[str] | None) -> dict:
        input = {'group_guid': object_guid, 'updated_parameters': []}
        if title:
            input['title'] = title
            input['updated_parameters'].append('title')
        if description:
            input['description'] = description
            input['updated_parameters'].append('description')
        if slow_mode:
            input['slow_mode'] = slow_mode
            input['updated_parameters'].append('slow_mode')
        if not event_messages is None:
            input['event_messages'] = event_messages
            input['updated_parameters'].append('event_messages')
        if not chat_history_for_new_members is None:
            input['chat_history_for_new_members'] = 'Visible' if chat_history_for_new_members else 'Hidden'
            input['updated_parameters'].append('chat_history_for_new_members')
        if reaction_type:
            if selected_reactions:
                input['chat_reaction_setting'] = {'reaction_type': reaction_type, 'selected_reactions': selected_reactions}
            else:
                input['chat_reaction_setting'] = {'reaction_type': reaction_type}
            input['updated_parameters'].append('chat_reaction_setting')
        return await self.network.request(method='editGroupInfo', input=input)

    async def _api_add_channel(self, title: str, description: str | None, member_guids: list | None, private: bool) -> dict:
        input = {'title': title, 'description': description, 'member_guids': member_guids or [], 'channel_type': 'Private' if private else 'Public'}
        return await self.network.request(method='addChannel', input=input)

    async def _api_edit_channel_info(self, object_guid: str, title: str | None, description: str | None, username: str | None, private: bool | None, sign_messages: bool | None, reaction_type: str | None, selected_reactions: list | None) -> dict:
        input: dict = {'channel_guid': object_guid, 'updated_parameters': []}
        if selected_reactions:
            input['chat_reaction_setting']['selected_reactions'] = selected_reactions
        if title:
            input['title'] = title
            input['updated_parameters'].append('title')
        if description:
            input['description'] = description
            input['updated_parameters'].append('description')
        if not private is None:
            input['channel_type'] = 'Private' if private else 'Public'
            input['updated_parameters'].append('channel_type')
        if not sign_messages is None:
            input['sign_messages'] = sign_messages
            input['updated_parameters'].append('sign_messages')
        if reaction_type:
            if selected_reactions:
                input['chat_reaction_setting'] = {'reaction_type': reaction_type, 'selected_reactions': selected_reactions}
            else:
                input['chat_reaction_setting'] = {'reaction_type': reaction_type}
            input['updated_parameters'].append('chat_reaction_setting')
        if username:
            await self.update_channel_username(object_guid=object_guid, username=username)
        return await self.network.request(method='editChannelInfo', input=input)

    async def _api_check_channel_username(self, username: str) -> dict:
        return await self.network.request(method='checkChannelUsername', input={'username': username})

    async def update_channel_username(self, object_guid: str, username: str) -> dict:
        return await self.network.request(method='updateChannelUsername', input={'channel_guid': object_guid, 'username': username})

    @cached(cache_key_func=lambda self, object_guid, min_id, max_id: f'getChannelSeenCount:{object_guid}:{min_id}:{max_id}')
    async def _api_get_channel_seen_count(self, object_guid: str, min_id: str, max_id: str) -> dict:
        return await self.network.request(method='getChannelSeenCount', input={'channel_guid': object_guid, 'min_id': min_id, 'max_id': max_id})

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'}, hooks={'chat_id': 'object_guid', 'text': 'text'})
    async def _api_send_text(self, object_guid: str, text: str, message_id: str | None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict:
        metadata, text = await self._prepare_text(text, parse_mode, context, auto_escape)
        input = {'object_guid': object_guid, 'rnd': str(randint(10000000, 999999999)), 'text': text, 'reply_to_message_id': message_id}
        if metadata != []:
            input['metadata'] = {'meta_data_parts': metadata}
        return await self.network.request(method='sendMessage', input=input)

    async def _api_send_message(self, object_guid: str, text: str | None=None, mesage_id: str | None=None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', file: str | None=None, file_name: str | None=None, type_file: Literal['Image', 'Video', 'Gif', 'VideoMessage', 'Music', 'Voice', 'File']='File', is_spoil: bool=False, custom_thumb_inline: str | None=None, time: int | None=None, performer: str | None=None, question: str | None=None, options: list | None=None, type_poll: Literal['Regular', 'Quiz']='Regular', is_anonymous: bool=True, correct_option_index: int | None=None, allows_multiple_answers: bool=False, hint: str | None=None, latitude: int | None=None, longitude: int | None=None, first_name: str | None=None, last_name: str | None=None, phone_number: str | None=None, user_guid: str | None=None, context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file:
            return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=mesage_id, file_name=file_name, type=type_file, is_spoil=is_spoil, custom_thumb_inline=custom_thumb_inline, time=time, performer=performer, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        elif not question is None and (not options is None):
            return await self._api_send_poll(object_guid=object_guid, question=question, options=options, allows_multiple_responses=allows_multiple_answers, is_anonymous=is_anonymous, type=type_poll, message_id=mesage_id, correct_option_index=correct_option_index, hint=hint)
        elif not latitude is None and (not longitude is None):
            return await self._api_send_location(object_guid=object_guid, latitude=latitude, longitude=longitude, message_id=mesage_id)
        elif first_name and last_name and phone_number and user_guid:
            return await self._api_send_contact(object_guid=object_guid, first_name=first_name, last_name=last_name, phone_number=phone_number, message_id=mesage_id, user_guid=user_guid)
        elif not text is None:
            return await self._api_send_text(object_guid=object_guid, text=text, message_id=mesage_id, parse_mode=parse_mode, context=context, auto_escape=auto_escape)
        raise ValueError('Please Write The Args !')

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'})
    async def base_send_file_inline(self, object_guid: str, file: str, text: str | None=None, message_id: str | None=None, file_name: str | None=None, type: Literal['Image', 'Video', 'Gif', 'VideoMessage', 'Music', 'Voice', 'File']='File', is_spoil: bool=False, custom_thumb_inline: str | None=None, time: int | None=None, performer: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        upload_data = await self.network.upload(file=file, file_name=file_name, show_progress_bar=show_progress_bar) # pyright: ignore[reportAssignmentType]
        if isinstance(upload_data, dict):
            upload_data: dict = dict(upload_data)
            if not upload_data:
                return
            input: dict = {'file_inline': {'dc_id': upload_data['dc_id'], 'file_id': upload_data['id'], 'file_name': upload_data['file_name'], 'size': upload_data['size'], 'mime': upload_data['mime'], 'access_hash_rec': upload_data['access_hash_rec'], 'type': type, 'is_spoil': is_spoil}, 'object_guid': object_guid, 'rnd': Utils.randomRnd(), 'reply_to_message_id': message_id}
            if type in ['Image', 'Video', 'Gif', 'VideoMessage']:
                if custom_thumb_inline:
                    if isinstance(custom_thumb_inline, bytes):
                        thumb_data = custom_thumb_inline
                    elif Utils.checkLink(custom_thumb_inline):
                        thumb_data = await self.network.get_url_content(custom_thumb_inline)
                    else:
                        with open(custom_thumb_inline, 'rb') as thumb_file:
                            thumb_data = thumb_file.read()
                    custom_thumb_inline = Utils.getImageThumbnail(thumb_data)
                video_data = []
                if not type == 'Image':
                    video_data: list = list(Utils.getVideoData(upload_data['file']))
                    input['file_inline']['time'] = video_data[2] * 1000
                file_size: list = list(Utils.getImageSize(upload_data['file'])) if type == 'Image' else video_data[1]
                input['file_inline']['width'] = file_size[0]
                input['file_inline']['height'] = file_size[1]
                if type == 'VideoMessage':
                    input['file_inline']['type'] = 'Video'
                    input['file_inline']['is_round'] = True
                input['file_inline']['thumb_inline'] = custom_thumb_inline or (Utils.getImageThumbnail(upload_data['file']) if type == 'Image' else video_data[0])
            if type in ['Music', 'Voice']:
                input['file_inline']['time'] = (time or Utils.getVoiceDuration(upload_data['file'])) * (1000 if type == 'Voice' else 1)
                if type == 'Music':
                    input['file_inline']['music_performer'] = performer or Utils.getMusicArtist(upload_data['file'])
            if text:
                metadata, _text = await self._prepare_text(text, parse_mode, context, auto_escape)
                input['text'] = _text
                if metadata:
                    input['metadata'] = {'meta_data_parts': metadata}
            return await self.network.request(method='sendMessage', input=input)

    async def _api_send_file(self, object_guid: str, file: str, message_id: str | None, text: str | None, file_name: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file_name is None:
            file_name = Utils.format_file('File')
        return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, type='File', show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    async def _api_send_image(self, object_guid: str, file: str, message_id: str | None, text: str | None, is_spoil: bool, thumb_inline: str | None, file_name: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file_name is None:
            file_name = Utils.format_file('Image')
        return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, type='Image', is_spoil=is_spoil, custom_thumb_inline=thumb_inline, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    async def _api_send_video(self, object_guid: str, file: str, message_id: str | None, text: str | None, is_spoil: bool, thumb_inline: str | None, file_name: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file_name is None:
            file_name = Utils.format_file('Video')
        return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, type='Video', is_spoil=is_spoil, custom_thumb_inline=thumb_inline, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    async def _api_send_video_message(self, object_guid: str, file: str, message_id: str | None, text: str | None, thumb_inline: str | None, file_name: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file_name is None:
            file_name = Utils.format_file('Video')
        return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, type='VideoMessage', custom_thumb_inline=thumb_inline, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    async def _api_send_gif(self, object_guid: str, file: str, message_id: str | None, text: str | None, thumb_inline: str | None, file_name: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file_name is None:
            file_name = Utils.format_file('Gif')
        return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, type='Gif', custom_thumb_inline=thumb_inline, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    async def _api_send_music(self, object_guid: str, file: str, message_id: str | None, text: str | None, performer: str | None, file_name: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file_name is None:
            file_name = Utils.format_file('Music')
        return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, type='Music', performer=performer, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    async def _api_send_voice(self, object_guid: str, file: str, time: int, message_id: str | None=None, text: str | None=None, file_name: str | None=None, show_progress_bar: bool=False, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict | None:
        if file_name is None:
            file_name = Utils.format_file('Voice')
        return await self.base_send_file_inline(object_guid=object_guid, file=file, text=text, message_id=message_id, file_name=file_name, type='Voice', time=time, show_progress_bar=show_progress_bar, parse_mode=parse_mode, context=context, auto_escape=auto_escape)

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'})
    async def _api_send_location(self, object_guid: str, latitude: int, longitude: int, message_id: str | None) -> dict:
        return await self.network.request(method='sendMessage', input={'location': {'latitude': latitude, 'longitude': longitude}, 'object_guid': object_guid, 'rnd': Utils.randomRnd(), 'reply_to_message_id': message_id})

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'})
    async def _api_send_message_api_call(self, object_guid: str, text: str, message_id: str, button_id: str) -> dict:
        return await self.network.request(method='sendMessageAPICall', input={'text': text, 'object_guid': object_guid, 'message_id': message_id, 'aux_data': {'button_id': button_id}})

    @_managed_action(channel='editing', tracked={'chat_id': 'object_guid'})
    async def _api_edit_message(self, object_guid: str, text: str, message_id: str | None=None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict:
        metadata, _text = await self._prepare_text(text, parse_mode, context, auto_escape)
        data = {'object_guid': object_guid, 'text': _text, 'message_id': message_id}
        if metadata != []:
            data['metadata'] = {'meta_data_parts': metadata}
        return await self.network.request('editMessage', data)

    async def action_on_message_reaction(self, object_guid: str, message_id: str, reaction_id: int | str, action: str) -> dict:
        if type(reaction_id) is str:
            reaction_id = Utils.reaction_to_id(reaction_id)
        return await self.network.request(method='actionOnMessageReaction', input={'action': action, 'object_guid': object_guid, 'message_id': message_id, 'reaction_id': reaction_id})

    async def set_pin_message(self, object_guid: str, message_id: str, action: str) -> dict:
        return await self.network.request(method='setPinMessage', input={'object_guid': object_guid, 'message_id': message_id, 'action': action})

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid', 'to_chat_id': 'to_object_guid'})
    async def _api_resend_message(self, object_guid: str | None=None, message_id: str | None=None, to_object_guid: str | None=None, reply_to_message_id: str | None=None, text: str | None=None, file_inline: dict | None=None, parse_mode: Literal['Markdown', 'HTML', None]='Markdown', context: dict[str, Any] | None=None, auto_escape: bool=True) -> dict:
        message_data = {}
        if not file_inline:
            if object_guid:
                message_data: dict = await self._api_get_messages_by_id(object_guid=object_guid, message_ids=[message_id])
            else:
                raise ValueError("You Shoud Write The 'file_inline' or (object_guid, message_id) Args")
        if not text and (not message_data):
            raise ValueError("You Shoud Write The 'text' or (object_guid, message_id) Args")
        text_: str = text or message_data['messages'][0]['text']
        metadata, _text = await self._prepare_text(text_, parse_mode, context, auto_escape)
        input = {'is_mute': False, 'object_guid': to_object_guid, 'rnd': Utils.randomRnd(), 'reply_to_message_id': reply_to_message_id, 'text': _text}
        file_inline_: dict = file_inline or message_data['messages'][0]['file_inline']
        if file_inline_:
            input['file_inline'] = file_inline_
        if not file_inline_:
            location: dict = message_data['messages'][0].get('location')
            if location:
                input['location'] = location
                del input['location']['map_view']
                del input['text']
            contact: dict = message_data['messages'][0].get('message_contact')
            if contact:
                input['message_contact'] = contact
                del input['text']
            sticker: dict = message_data['messages'][0].get('sticker')
            if sticker:
                input['sticker'] = sticker
                del input['text']
            if message_data['messages'][0].get('metadata'):
                input['metadata'] = {'meta_data_parts': message_data['messages'][0]['metadata']}
        elif metadata != []:
            input['metadata'] = {'meta_data_parts': metadata}
        return await self.network.request(method='sendMessage', input=input)

    @_managed_action(channel='forwarding', tracked={'chat_id': 'object_guid', 'to_chat_id': 'to_object_guid'})
    async def _api_forward_messages(self, object_guid: str, message_ids: list, to_object_guid: str) -> dict:
        return await self.network.request(method='forwardMessages', input={'from_object_guid': object_guid, 'message_ids': message_ids, 'to_object_guid': to_object_guid, 'rnd': Utils.randomRnd()})

    @_managed_action(channel='deleting', tracked={'chat_id': 'object_guid'})
    async def _api_delete_messages(self, object_guid: str, message_ids: list, delete_for_all: bool=True) -> dict:
        return await self.network.request(method='deleteMessages', input={'object_guid': object_guid, 'message_ids': message_ids, 'type': 'Global' if delete_for_all else 'Local'})

    async def _api_auto_delete(self, object_guid: str, message_id: str, time: int, delete_for_all: bool=True):
        await asyncio.sleep(time)
        return await self._api_delete_messages(object_guid=object_guid, message_ids=[message_id], delete_for_all=delete_for_all)

    @cached(cache_key_func=lambda self, object_guid, middle_message_id: f'getMessagesInterval:{object_guid}:{middle_message_id}')
    async def _api_get_messages_interval(self, object_guid: str, middle_message_id: str) -> dict:
        return await self.network.request(method='getMessagesInterval', input={'object_guid': object_guid, 'middle_message_id': middle_message_id})

    @cached(cache_key_func=lambda self, object_guid, max_id, filter_type, limit: f'getMessages:{object_guid}:{max_id}:{filter_type}:{limit}')
    async def _api_get_messages(self, object_guid: str, max_id: str | None, filter_type: str | None, limit: int) -> dict:
        input = {'object_guid': object_guid, 'sort': 'FromMax', 'max_id': max_id, 'limit': limit}
        if filter_type:
            input['filter_type'] = filter_type
        return await self.network.request(method='getMessages', input=input)

    @cached(cache_key_func=lambda self, object_guid: f'getMessagesUpdates:{object_guid}')
    async def _api_get_messages_updates(self, object_guid: str) -> dict:
        return await self.network.request(method='getMessagesUpdates', input={'object_guid': object_guid, 'state': Utils.getState()})

    @cached(cache_key_func=lambda self, object_guid, message_ids: f'getMessagesById:{object_guid}:{message_ids}')
    async def _api_get_messages_by_id(self, object_guid: str, message_ids: list | str) -> dict:
        if type(message_ids) is str:
            message_ids = [message_ids]
        return await self.network.request(method='getMessagesByID', input={'object_guid': object_guid, 'message_ids': message_ids})

    @cached(cache_key_func=lambda self, object_guid, message_id: f'getMessageShareUrl:{object_guid}:{message_id}')
    async def _api_get_message_share_url(self, object_guid: str, message_id: str) -> dict:
        return await self.network.request(method='getMessageShareUrl', input={'object_guid': object_guid, 'message_id': message_id})

    async def _api_click_message_url(self, object_guid: str, message_id: str, link_url: str) -> dict:
        return await self.network.request(method='clickMessageUrl', input={'object_guid': object_guid, 'message_id': message_id, 'link_url': link_url})

    @cached(cache_key_func=lambda self, search_text: f'searchGlobalMessages:{search_text}')
    async def _api_search_global_messages(self, search_text: str) -> dict:
        return await self.network.request(method='search_text', input={'search_text': search_text, 'type': 'Text'})

    async def _api_request_send_file(self, file_name: str, mime: str, size: int) -> dict:
        return await self.network.request(method='requestSendFile', input={'file_name': file_name, 'mime': mime, 'size': str(size)})

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'})
    async def _api_send_contact(self, object_guid: str, first_name: str, last_name: str, phone_number: str, user_guid: str, message_id: str | None) -> dict:
        return await self.network.request(method='sendMessage', input={'message_contact': {'first_name': first_name, 'last_name': last_name or '', 'phone_number': phone_number, 'user_guid': user_guid}, 'object_guid': object_guid, 'rnd': Utils.randomRnd(), 'reply_to_message_id': message_id})

    @cached(cache_key_func=lambda self, start_id: f'getContacts:{start_id}')
    async def _api_get_contacts(self, start_id: str | None) -> dict:
        return await self.network.request(method='getContacts', input={'start_id': start_id})

    @cached(cache_key_func=lambda self, user_guids: f'getContactsLastOnline:{user_guids}')
    async def _api_get_contacts_last_online(self, user_guids: list) -> dict:
        return await self.network.request(method='getContactsLastOnline', input={'user_guids': user_guids})

    async def _api_add_address_book(self, phone: str, first_name: str, last_name: str) -> dict:
        return await self.network.request(method='addAddressBook', input={'phone': f'98{Utils.phone_number_parse(phone)}', 'first_name': first_name, 'last_name': last_name})

    async def _api_delete_contact(self, object_guid: str) -> dict:
        return await self.network.request(method='deleteContact', input={'user_guid': object_guid})

    @cached
    async def _api_get_contacts_updates(self) -> dict:
        return await self.network.request(method='getContactsUpdates', input={'state': Utils.getState()})

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'})
    async def _api_send_sticker(self, object_guid: str, emoji: str | None, message_id: str | None, sticker_data: str | None) -> dict:
        data = {'sticker': sticker_data or choice((await self._api_get_stickers_by_emoji(emoji))['stickers']) if emoji else None, 'object_guid': object_guid, 'rnd': Utils.randomRnd(), 'reply_to_message_id': message_id}
        return await self.network.request('sendMessage', data)

    @cached
    async def _api_get_my_sticker_sets(self) -> dict:
        return await self.network.request(method='getMyStickerSets')

    @cached(cache_key_func=lambda self, start_id: f'getTrendStickerSets:{start_id}')
    async def _api_get_trend_sticker_sets(self, start_id: str | None) -> dict:
        return await self.network.request(method='getTrendStickerSets', input={'start_id': start_id})

    @cached(cache_key_func=lambda self, search_text, start_id: f'searchStickers:{search_text}:{start_id}')
    async def _api_search_stickers(self, search_text: str, start_id: str | None) -> dict:
        return await self.network.request(method='searchStickers', input={'search_text': search_text, 'start_id': start_id})

    async def action_on_sticker_set(self, sticker_set_id: str, action: str) -> dict:
        return await self.network.request(method='actionOnStickerSet', input={'sticker_set_id': sticker_set_id, 'action': action})

    @cached(cache_key_func=lambda self, emoji: f'getStickersByEmoji:{emoji}')
    async def _api_get_stickers_by_emoji(self, emoji: str) -> dict:
        return await self.network.request(method='getStickersByEmoji', input={'emoji_character': emoji, 'suggest_by': 'All'})

    @cached(cache_key_func=lambda self, sticker_set_ids: f'getStickersBySetIDs:{sticker_set_ids}')
    async def _api_get_stickers_by_set_ids(self, sticker_set_ids: list) -> dict:
        return await self.network.request(method='getStickersBySetIDs', input={'sticker_set_ids': sticker_set_ids})

    @cached
    async def _api_get_my_gif_set(self) -> dict:
        return await self.network.request(method='getMyGifSet')

    async def add_to_my_gif_set(self, object_guid: str, message_id: str) -> dict:
        return await self.network.request(method='addToMyGifSet', input={'message_id': message_id, 'object_guid': object_guid})

    async def remove_from_my_gif_set(self, file_id: str) -> dict:
        return await self.network.request(method='removeFromMyGifSet', input={'file_id': file_id})

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'})
    async def _api_send_poll(self, object_guid: str, question: str, options: list, allows_multiple_responses: bool=True, is_anonymous: bool=False, type: Literal['Quiz', 'Regular']='Regular', message_id: str | None=None, correct_option_index: int | None=None, hint: str | None=None) -> dict:
        if not type in ['Quiz', 'Regular']:
            raise ValueError('type poll invalid ! type shoud is "Quiz" or "Regular".')
        if len(options) < 2:
            raise IndexError('Len for options is low ! Minimum for options is 2.')
        data = {'object_guid': object_guid, 'question': question, 'options': options, 'allows_multiple_answers': allows_multiple_responses, 'is_anonymous': is_anonymous, 'reply_to_message_id': message_id, 'type': type, 'rnd': Utils.randomRnd()}
        if type == 'Quiz':
            data['correct_option_index'] = correct_option_index
            data['explanation'] = hint
        return await self.network.request(method='createPoll', input=data)

    async def _api_vote_poll(self, poll_id: str, selection_index: int) -> dict:
        return await self.network.request(method='votePoll', input={'poll_id': poll_id, 'selection_index': selection_index})

    @cached(cache_key_func=lambda self, poll_id: f'getPollStatus:{poll_id}')
    async def _api_get_poll_status(self, poll_id: str) -> dict:
        return await self.network.request(method='getPollStatus', input={'poll_id': poll_id})

    @cached(cache_key_func=lambda self, poll_id, selection_index, start_id: f'getPollOptionVoters:{poll_id}:{selection_index}:{start_id}')
    async def _api_get_poll_option_voters(self, poll_id: str, selection_index: int, start_id: str | None=None) -> dict:
        return await self.network.request(method='getPollOptionVoters', input={'poll_id': poll_id, 'selection_index': selection_index, 'start_id': start_id})

    @_managed_action(channel='sending', tracked={'chat_id': 'object_guid'})
    async def _api_send_live(self, object_guid: str, thumb_inline: bytes | str) -> dict:
        if isinstance(thumb_inline, bytes):
            by = thumb_inline
        elif isinstance(thumb_inline, str):
            if Utils.checkLink(thumb_inline):
                by = await self.network.get_url_content(thumb_inline)
            else:
                with open(thumb_inline, 'rb') as file:
                    by = file.read()
        else:
            raise ValueError('thumbInline is byte or str !')
        return await self.network.request(method='sendLive', input={'thumb_inline': Utils.getImageThumbnail(by), 'device_type': 'Software', 'object_guid': object_guid, 'rnd': Utils.randomRnd()})

    async def _api_add_live_comment(self, access_token: str, live_id: str, text: str) -> dict:
        return await self.network.request(method='addLiveComment', input={'access_token': access_token, 'live_id': live_id, 'text': text})

    async def _api_get_live_status(self, access_token: str, live_id: str) -> dict:
        return await self.network.request(method='getLiveStatus', input={'access_token': access_token, 'live_id': live_id, 'type': 'LiveViewer'})

    @cached(cache_key_func=lambda self, access_token, live_id: f'getLiveComments:{access_token}:{live_id}')
    async def _api_get_live_comments(self, access_token: str, live_id: str) -> dict:
        return await self.network.request(method='getLiveComments', input={'access_token': access_token, 'live_id': live_id})

    @cached(cache_key_func=lambda self, access_token, live_id: f'getLivePlayUrl:{access_token}:{live_id}')
    async def _api_get_live_play_url(self, access_token: str, live_id: str) -> dict:
        return await self.network.request(method='getLivePlayUrl', input={'access_token': access_token, 'live_id': live_id})

    async def _api_request_call(self, object_guid: str, call_type: str) -> dict:
        return await self.network.request(method='requestCall', input={'call_type': call_type, 'library_versions': ['2.7.7', '2.4.4'], 'max_layer': 92, 'min_layer': 65, 'sip_version': 1, 'support_call_out': True, 'user_guid': object_guid})

    async def _api_discard_call(self, call_id: str, duration: int, reason: str) -> dict:
        return await self.network.request(method='discardCall', input={'call_id': call_id, 'duration': duration, 'reason': reason})

    async def _api_set_setting(self, show_my_last_online: bool | None, show_my_phone_number: bool | None, show_my_profile_photo: bool | None, link_forward_message: bool | None, can_join_chat_by: bool | None) -> dict:
        input: dict = {'settings': {}, 'update_parameters': []}
        if not show_my_last_online is None:
            input['settings']['show_my_last_online'] = 'Everybody' if show_my_last_online else 'Nobody'
            input['update_parameters'].append('show_my_last_online')
        if not show_my_phone_number is None:
            input['settings']['show_my_phone_number'] = 'Everybody' if show_my_phone_number else 'Nobody'
            input['update_parameters'].append('show_my_phone_number')
        if not show_my_profile_photo is None:
            input['settings']['show_my_profile_photo'] = 'Everybody' if show_my_profile_photo else 'MyContacts'
            input['update_parameters'].append('show_my_profile_photo')
        if not link_forward_message is None:
            input['settings']['link_forward_message'] = 'Everybody' if link_forward_message else 'Nobody'
            input['update_parameters'].append('link_forward_message')
        if not can_join_chat_by is None:
            input['settings']['can_join_chat_by'] = 'Everybody' if can_join_chat_by else 'MyContacts'
            input['update_parameters'].append('can_join_chat_by')
        return await self.network.request(method='setSetting', input=input)

    async def _api_add_folder(self, folder_name: str, folder_id: str, exclude_chat_ids: list, exclude_chat_types: list, include_chat_ids: list, include_chat_types: list) -> dict:
        return await self.network.request(method='addFolder', input={'exclude_object_guids': exclude_chat_ids, 'include_object_guids': exclude_chat_types, 'exclude_chat_types': include_chat_ids, 'include_chat_types': include_chat_types, 'folder_id': folder_id, 'is_add_to_top': True, 'name': folder_name})

    @cached(cache_key_func=lambda self, last_state: f'getFolders:{last_state}')
    async def _api_get_folders(self, last_state: str | None) -> dict:
        return await self.network.request(method='getFolders', input={'last_state': last_state})

    @cached
    async def _api_get_suggested_folders(self) -> dict:
        return await self.network.request(method='getSuggestedFolders')

    async def _api_delete_folder(self, folder_id: str) -> dict:
        return await self.network.request(method='deleteFolder', input={'folder_id': folder_id})

    async def _api_update_profile(self, first_name: str | None, lastname: str | None, bio: str | None, username: str | None) -> dict:
        input: dict = {'first_name': first_name, 'last_name': lastname, 'bio': bio, 'updated_parameters': []}
        if first_name:
            input['updated_parameters'].append('first_name')
        if lastname:
            input['updated_parameters'].append('last_name')
        if bio:
            input['updated_parameters'].append('bio')
        if username:
            response: dict = await self.network.request(method='updateUsername', input={'username': username})
            if not input['updated_parameters']:
                return response
        return await self.network.request(method='updateProfile', input=input)

    @cached
    async def _api_get_my_sessions(self) -> dict:
        return await self.network.request(method='getMySessions')

    async def _api_terminate_session(self, session_key: str) -> dict:
        return await self.network.request(method='terminateSession', input={'session_key': session_key})

    async def _api_terminate_other_sessions(self):
        return await self.network.request('terminateOtherSessions')

    async def _api_check_two_step_passcode(self, password: str) -> dict:
        return await self.network.request(method='checkTwoStepPasscode', input={'password': password})

    async def _api_setup_two_step_verification(self, password: str, hint: str, recovery_email: str) -> dict:
        return await self.network.request(method='setupTwoStepVerification', input={'password': password, 'hint': hint, 'recovery_email': recovery_email})

    async def _api_request_recovery_email(self, password: str, recovery_email: str) -> dict:
        return await self.network.request(method='requestRecoveryEmail', input={'password': password, 'recovery_email': recovery_email})

    async def _api_verify_recovery_email(self, password: str, code: str) -> dict:
        return await self.network.request(method='verifyRecoveryEmail', input={'password': password, 'code': code})

    async def _api_turn_off_two_step(self, password: str) -> dict:
        return await self.network.request(method='turnOffTwoStep', input={'password': password})

    async def _api_change_password(self, password: str, new_password: str, new_hint: str) -> dict:
        return await self.network.request(method='changePassword', input={'password': password, 'new_password': new_password, 'new_hint': new_hint})

    @cached
    async def _api_get_two_passcode_status(self) -> dict:
        return await self.network.request(method='getTwoPasscodeStatus')

    @cached
    async def _api_get_privacy_setting(self) -> dict:
        return await self.network.request(method='getPrivacySetting')

    @cached(cache_key_func=lambda self, start_id: f'getBlockedUsers:{start_id}')
    async def _api_get_blocked_users(self, start_id: str | None) -> dict:
        return await self.network.request(method='getBlockedUsers', input={'start_id': start_id})

    @cached
    async def _api_get_me(self) -> dict:
        data = await self.network.request(method='getUserInfo')
        data.update(self.session_data)
        return data

    async def _api_transcribe_voice(self, object_guid: str, message_id: str) -> dict:
        response = await self.network.request(method='transcribeVoice', input={'object_guid': object_guid, 'message_id': message_id})
        if response['status'] != 'OK':
            return response
        while True:
            sleep(0.5)
            result = await self.network.request(method='getTranscription', input={'message_id': message_id, 'transcription_id': response['transcription_id']})
            if result['status'] != 'OK':
                continue
            return result

    async def _api_reset_contacts(self) -> dict:
        return await self.network.request('resetContacts')

    @cached
    async def _api_get_time(self) -> dict:
        return await self.network.request('getTime')

    @cached(cache_key_func=lambda self, object_guids: f'getAbsObjects:{object_guids}')
    async def _api_get_abs_objects(self, object_guids: list) -> dict:
        return await self.network.request(method='getAbsObjects', input={'object_guids': object_guids})

    @cached(cache_key_func=lambda self, url: f'getLinkFromAppUrl:{url}')
    async def _api_get_link_from_app_url(self, url: str) -> dict:
        return await self.network.request(method='getLinkFromAppUrl', input={'app_url': url})

    @cached(cache_key_func=lambda self, search_text, filters: f'searchGlobalObjects:{search_text}:{filters}')
    async def _api_search_global_objects(self, search_text: str, filters: list | None) -> dict:
        input: dict = {'search_text': search_text}
        if filters:
            input['filter_types'] = filters
        return await self.network.request(method='searchGlobalObjects', input=input)

    @cached(cache_key_func=lambda self, object_guid, user_guid: f'checkJoin:{object_guid}:{user_guid}')
    async def _api_check_join(self, object_guid: str, user_guid: str) -> bool | None:
        user_username: str = (await self._api_get_chat_info(user_guid))['user'].get('username')
        if user_guid in await self.get_chat_all_members(object_guid=object_guid, search_text=user_username, start_id=None, just_get_guids=True):
            return True
        if user_username:
            return False
        return None

    @cached(cache_key_func=lambda self, object_guid: f'getProfileLinkItems:{object_guid}')
    async def _api_get_profile_link_items(self, object_guid: str) -> dict:
        return await self.network.request(method='getProfileLinkItems', input={'object_guid': object_guid})

    @cached(cache_key_func=lambda self, object_guid, message_id, file_inline: f'getDownloadLink:{object_guid}:{message_id}:{file_inline}')
    async def _api_get_download_link(self, object_guid: str, message_id: str | None, file_inline: dict | None) -> str | None:
        if not file_inline:
            msg = await self._api_get_messages_by_id(object_guid=object_guid, message_ids=[message_id])
            file_inline = msg['messages'][0]['file_inline']
        if file_inline:
            return f"https://messenger{file_inline['dc_id']}.iranlms.ir/InternFile.ashx?id={file_inline['file_id']}&ach={file_inline['access_hash_rec']}"

    async def _api_download(self, save: bool, object_guid: str, message_id: str | None=None, save_as: str | None=None, file_inline: dict | None=None) -> dict | None:
        if file_inline is None:
            msg = await self._api_get_messages_by_id(object_guid=object_guid, message_ids=[message_id])
            file_inline = msg['messages'][0]['file_inline']
        if not file_inline is None:
            downloading = await self.network.download(access_hash_rec=file_inline['access_hash_rec'], file_id=file_inline['file_id'], dc_id=file_inline['dc_id'], size=file_inline['size'], file_name=file_inline['file_name'])
            if downloading:
                downloaded_data: bytes = downloading
                if save or save_as:
                    with open(save_as or file_inline['file_name'], 'wb') as file:
                        file.write(downloaded_data)
                file_inline['file'] = downloaded_data
                return file_inline

    async def _api_request(self, method: str, input: dict={}, tmp_session: bool=False, attempt: int=0, max_attempt: int=2) -> dict:
        return await self.network.request(method=method, input=input, tmp_session=tmp_session, attempt=attempt, max_attempt=max_attempt)

    async def _api_play_voice(self, object_guid: str, file: str) -> None:
        try:
            from aiortc import RTCPeerConnection, RTCSessionDescription
            from aiortc.contrib.media import MediaPlayer
            voice_chat_id: str = (await self._api_get_chat_info(object_guid))['chat']['group_voice_chat_id']
            if not voice_chat_id:
                voice_chat_id: str = (await self.create_chat_voice_chat(object_guid=object_guid))['group_voice_chat_update']['voice_chat_id']
            rtc_connection = RTCPeerConnection()
            player: MediaPlayer = MediaPlayer(file)
            if player.audio is None:
                print(f'Error: Cannot load audio from file: {file}')
                await rtc_connection.close()
                return
            rtc_connection.addTrack(player.audio)
            spd_offer = await rtc_connection.createOffer()
            await rtc_connection.setLocalDescription(spd_offer)
            answer_sdp = (await self._api_join_voice_chat(object_guid=object_guid, my_guid=self.session_data['user']['user_guid'], voice_chat_id=voice_chat_id, sdp_offer_data=spd_offer.sdp))['sdp_answer_data']
            await self.set_chat_voice_chat_state(object_guid=object_guid, voide_chat_id=voice_chat_id, activity='Unmute', participant_object_guid=self.session_data['user']['user_guid'])
            remote_description = RTCSessionDescription(answer_sdp, 'answer')
            await rtc_connection.setRemoteDescription(remote_description)

            def on_ended():
                asyncio.create_task(rtc_connection.close())
            player.audio.on('ended', on_ended)

            async def keep_alive():
                while rtc_connection.connectionState != 'closed':
                    try:
                        sending_code = await self.send_chat_voice_chat_activity(object_guid=object_guid, voide_chat_id=voice_chat_id, activity='Speaking', participant_object_guid=self.session_data['user']['user_guid'])
                        if sending_code['status'] != 'OK':
                            print({'status': sending_code['status'], 'method': 'sendChatVoiceChatActivity'})
                            break
                        if (await self.get_chat_voice_chat_updates(object_guid=object_guid, voide_chat_id=voice_chat_id))['status'] != 'OK':
                            print({'status': sending_code['status'], 'method': 'getChatVoiceChatUpdates'})
                            break
                        await asyncio.sleep(8)
                    except (InvalidAuth, InvalidInput) as e:
                        print(e)
                        break
                    except Exception as e:
                        print(e)
                        continue
            keepalive_task = asyncio.create_task(keep_alive())
            try:
                while rtc_connection.connectionState != 'closed':
                    await asyncio.sleep(1)
            finally:
                keepalive_task.cancel()
                await rtc_connection.close()
            asyncio.create_task(rtc_connection.close())
        except ImportError:
            raise ImportError(
                'The aiortc library is not installed! Install it with: '
                'pip install aiortc or pip install "fastrub[pyrubi,pyrubi-rtc]"'
            )

    def on_ready(self):
        """Run a callback when the client is ready to make requests"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="ready")
        return decorator

    def on_start(self):
        """Run a callback when client startup has completed"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="start")
        return decorator

    def on_run(self):
        """Run a callback when message receiving starts"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="run")
        return decorator

    def on_error(self, error_detail: Literal['full', 'message', 'type']='message'):
        """Register an error callback"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(
                func=func,
                type_handler="error",
                error_detail=error_detail,
            )
        return decorator

    def on_log(self):
        """Register a callback that receives structured log entries"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="log")
        return decorator

    def on_live(self):
        """Run a callback when the WebSocket connection is established"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="live")
        return decorator

    def before_run(self):
        """Register a callback that runs before the WebSocket starts"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="before_run")
        return decorator

    def after_run(self):
        """Register a callback that runs after the WebSocket loop ends"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="after_run")
        return decorator

    def before_send(self):
        """Register a callback that runs before sending a message"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="before_send")
        return decorator

    def after_send(self):
        """Register a callback that runs after sending a message"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(func=func, type_handler="after_send")
        return decorator

    def before_send_request(self, filters: RequestFilter | None=None):
        """Register a filtered hook before an API request is sent"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(
                func=func,
                type_handler="before_send_request",
                filters=filters,
            )
        return decorator

    def after_send_request(self, filters: RequestFilter | None=None):
        """Register a filtered hook after an API request completes"""
        def decorator(func: Callable[..., Any]):
            return self.add_handler(
                func=func,
                type_handler="after_send_request",
                filters=filters,
            )
        return decorator

    async def _process_on_ready(self):
        if self._on_ready_handlers:
            try:
                await self._api_get_me()
                is_ok = True
                self.logger.info("Pyrubi API authentication check succeeded")
            except Exception:
                self.logger.exception("Pyrubi API authentication check failed")
                is_ok = False
            if is_ok:
                for handler in self._on_ready_handlers:
                    try:
                        await UtilsFastRub.run_handler(handler)
                    except Exception as e:
                        raise e
            else:
                raise httpx2.NetworkError("Can't Cannecting To Server BotAPI for GetMe !")

    async def _process_on_start(self):
        for handler in self._on_start_handlers:
            try:
                await UtilsFastRub.run_handler(handler)
            except Exception as e:
                raise e

    async def _process_on_error(self, e: Exception, update: Message | None=None):
        self.logger.error(
            "Pyrubi handler error: %s",
            e,
            exc_info=(type(e), e, e.__traceback__),
        )
        if self._on_error_handlers:
            for handler_info in self._on_error_handlers:
                try:
                    error_handler = handler_info['handler']
                    type_error = handler_info['error_detail']
                    if type_error == 'full':
                        error = format_exc()
                    elif type_error == 'message':
                        error = str(e)
                    elif type_error == 'type':
                        error = type(e).__name__
                    else:
                        error = 'error invalid input'
                        print(error)
                    await UtilsFastRub.run_handler(error_handler, error, update)
                except Exception as exc:
                    print(f'Error in on_error handler : {exc}')
        else:
            print(f'Handler error : {e}')

    async def _process_on_live(self):
        self.logger.info("Pyrubi websocket connection established")
        for handler in self._on_live_handlers:
            try:
                await UtilsFastRub.run_handler(handler)
            except Exception as e:
                raise e

    async def _process_on_run(self):
        for handler in self._on_run_handlers:
            try:
                await UtilsFastRub.run_handler(handler)
            except Exception:
                self.logger.exception("Pyrubi on_run callback failed")

    async def _process_after_run(self):
        for handler in self._after_run_handlers:
            try:
                await UtilsFastRub.run_handler(handler)
            except Exception as e:
                raise e

    async def _process_before_run(self):
        for handler in self._before_run_handlers:
            try:
                await UtilsFastRub.run_handler(handler)
            except Exception as e:
                raise e

    async def _trigger_before_send(self, **kwargs) -> bool:
        for handler in self._before_send_handlers:
            result = await UtilsFastRub.run_handler(handler, **kwargs)
            if result is False:
                return False
        return True

    async def _trigger_after_send(self, result: Any, **kwargs):
        kwargs['result'] = result
        for handler in self._after_send_handlers:
            await UtilsFastRub.run_handler(handler, **kwargs)

    async def _trigger_before_send_request(self, *, method: str, data: dict[str, Any], url: str, api_method: str | None=None) -> dict[str, Any]:
        """Run request-payload hooks in order and return the final payload"""
        self._request_log_sequence += 1
        request_id = f"{id(self):x}-{self._request_log_sequence}"
        started_at = perf_counter()
        self._request_log_context.set((request_id, started_at))
        # Never log encrypted payloads, auth values, private keys, or request data
        self.logger.debug(
            "API request started | id=%s | http_method=%s | api_method=%s",
            request_id,
            method,
            api_method or "unknown",
        )
        payload = data
        context = {'method': method, 'http_method': method, 'api_method': api_method, 'data': payload, 'url': url, 'client': self}
        for handler_info in self._before_send_request_handlers:
            if isinstance(handler_info, dict):
                handler = handler_info['handler']
                request_filter = handler_info.get('filters')
            else:
                handler = handler_info
                request_filter = None
            context['data'] = payload
            if request_filter is not None and (not request_filter.matches(**context)):
                continue
            try:
                parameters = signature(handler).parameters
            except (TypeError, ValueError):
                handler_kwargs = context
            else:
                accepts_kwargs = any((parameter.kind is Parameter.VAR_KEYWORD for parameter in parameters.values()))
                handler_kwargs = context if accepts_kwargs else {name: value for name, value in context.items() if name in parameters and parameters[name].kind in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)}
            result = await UtilsFastRub.run_handler(handler, **handler_kwargs)
            if result is not None:
                if not isinstance(result, dict):
                    raise TypeError(f'before_send_request handlers must return None, dict; got {type(result).__name__}')
                payload = result
        return payload

    async def _trigger_after_send_request(self, *, method: str, data: dict, url: str, result: Any, api_method: str | None=None) -> None:
        """Run matching post-request hooks after a successful API response"""
        request_context = self._request_log_context.get()
        if request_context is not None:
            request_id, started_at = request_context
            duration_ms = (perf_counter() - started_at) * 1000
            self.logger.info(
                "API request completed | id=%s | api_method=%s | duration_ms=%.2f",
                request_id,
                api_method or "unknown",
                duration_ms,
            )
            self._request_log_context.set(None)
        context = {'method': method, 'http_method': method, 'api_method': api_method, 'data': data, 'url': url, 'result': result, 'client': self}
        for handler_info in self._after_send_request_handlers:
            if isinstance(handler_info, dict):
                handler = handler_info['handler']
                request_filter = handler_info.get('filters')
            else:
                handler = handler_info
                request_filter = None
            if request_filter is not None and (not request_filter.matches(**context)):
                continue
            try:
                parameters = signature(handler).parameters
            except (TypeError, ValueError):
                handler_kwargs = context
            else:
                accepts_kwargs = any((parameter.kind is Parameter.VAR_KEYWORD for parameter in parameters.values()))
                handler_kwargs = context if accepts_kwargs else {name: value for name, value in context.items() if name in parameters and parameters[name].kind in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)}
            await UtilsFastRub.run_handler(handler, **handler_kwargs)

    def add_handler(
        self,
        func: Callable[..., Any] | None = None,
        type_handler: Literal[
            "message",
            "middleware",
            "ready",
            "start",
            "run",
            "live",
            "error",
            "before_run",
            "after_run",
            "before_send",
            "after_send",
            "before_send_request",
            "after_send_request",
            "log",
        ] | Filter | list[Filter] | list[str] | None = "message",
        filters: Filter | list[Filter] | list[str] | RequestFilter | None = None,
        **values: Any,
    ) -> Callable[..., Any]:
        """Register a Pyrubi message handler, middleware, or lifecycle hook.

        Both ``add_handler(func, ...)`` and ``add_handler(handler=func, ...)``
        are accepted. For backward compatibility, ``add_handler(func, filters)``
        continues to register a message handler with those filters.
        """
        # Accept the same ``handler=`` keyword used by the main Client API.
        alias_handler = values.pop("handler", None)
        if func is None:
            func = alias_handler
        elif alias_handler is not None:
            raise TypeError("Pass the callback as either 'func' or 'handler', not both")

        if not callable(func):
            raise TypeError("handler must be callable")

        # Backward-compatible: the second positional argument may be a filter
        if type_handler is None or not isinstance(type_handler, str):
            if filters is not None:
                raise TypeError("filters must be passed only once")
            if isinstance(type_handler, (Filter, list)) or type_handler is None:
                filters = type_handler
                type_handler = "message"
            else:
                raise TypeError("type_handler must be a supported handler type or a filter")

        if type_handler == "message":
            if isinstance(filters, RequestFilter):
                raise TypeError("filters for message handlers must be message filters, not RequestFilter")
            if filters is not None and not isinstance(filters, (Filter, list)):
                raise TypeError("filters for message handlers must be a Filter, list, or None")
            if isinstance(filters, list) and any(not isinstance(item, (Filter, str)) for item in filters):
                raise TypeError("message filter lists may contain only Filter instances or legacy strings")

            async def wrapped(message: Message) -> Any:
                async def run_handler(update: Message) -> Any:
                    try:
                        return await UtilsFastRub.run_handler(func, update)
                    except Exception as error:
                        await self._process_on_error(e=error, update=update)
                        return None

                if self._middleware_manager.count:
                    return await self._middleware_manager.execute(message, run_handler)
                return await run_handler(message)

            self._message_handlers.append((wrapped, filters))
            socket = getattr(self, "socket", None)
            if socket is not None:
                socket.add_handler(func=wrapped, filters=filters)
            return func

        if type_handler == "middleware":
            if isinstance(filters, RequestFilter):
                raise TypeError("filters for middleware must be message filters, not RequestFilter")
            return self._middleware_manager.add(func, filters)

        if type_handler == "ready":
            self._on_ready_handlers.append(func)
        elif type_handler == "start":
            self._on_start_handlers.append(func)
        elif type_handler == "run":
            self._on_run_handlers.append(func)
        elif type_handler == "live":
            self._on_live_handlers.append(func)
        elif type_handler == "error":
            error_detail = values.pop("error_detail", "message")
            if error_detail not in ("full", "message", "type"):
                raise ValueError("error_detail must be 'full', 'message', or 'type'")
            self._on_error_handlers.append({
                "handler": func,
                "error_detail": error_detail,
            })
        elif type_handler == "before_run":
            self._before_run_handlers.append(func)
        elif type_handler == "after_run":
            self._after_run_handlers.append(func)
        elif type_handler == "before_send":
            self._before_send_handlers.append(func)
        elif type_handler == "after_send":
            self._after_send_handlers.append(func)
        elif type_handler == "log":
            self._log_handlers.append(func)
        elif type_handler in ("before_send_request", "after_send_request"):
            if filters is not None and not isinstance(filters, RequestFilter):
                raise TypeError(f"filters for {type_handler} must be a RequestFilter or None")
            target = (
                self._before_send_request_handlers
                if type_handler == "before_send_request"
                else self._after_send_request_handlers
            )
            target.append({"handler": func, "filters": filters})
        else:
            supported = (
                "message", "middleware", "ready", "start", "run", "live", "error",
                "before_run", "after_run", "before_send", "after_send",
                "before_send_request", "after_send_request", "log",
            )
            raise ValueError(
                f"Unsupported handler type: {type_handler!r}. Supported types: {', '.join(supported)}"
            )

        return func

    async def _api_run(self) -> None:
        self.logger.info("Connecting Pyrubi websocket")
        try:
            await self.socket.connect()
        except Exception:
            self.logger.exception("Pyrubi websocket connection failed")
            raise
    

    sendCode = _api_send_code
    signIn = _api_sign_in
    registerDevice = _api_register_device
    getChats = _api_get_chats
    getObjectByUsername = _api_get_object_by_username
    getTopChatUsers = get_top_chat_users
    removeFromTopChatUsers = remove_from_top_chat_users
    getChatAds = _api_get_chat_ads
    getChatsUpdates = _api_get_chats_updates
    joinChat = _api_join_chat
    actionOnJoinRequest = _api_action_on_join_request
    getJoinRequests = _api_get_join_requests
    leaveChat = _api_leave_chat
    removeChat = _api_remove_chat
    getChatInfo = _api_get_chat_info
    getChatInfoByUsername = _api_get_chat_info_by_username
    getChatLink = get_chat_link
    setChatLink = set_chat_link
    setChatAdmin = set_chat_admin
    addChatMember = add_chat_member
    banChatMember = ban_chat_member
    getBannedChatMembers = get_banned_chat_members
    getChatAllMembers = get_chat_all_members
    getChatAdminMembers = get_chat_admin_members
    userIsAdmin = _api_user_is_admin
    getChatAdminAccessList = get_chat_admin_access_list
    chatPreviewByJoinLink = chat_preview_by_join_link
    createChatVoiceChat = create_chat_voice_chat
    joinVoiceChat = _api_join_voice_chat
    setChatVoiceChatSetting = set_chat_voice_chat_setting
    getChatVoiceChatUpdates = get_chat_voice_chat_updates
    getChatVoiceChatParticipants = get_chat_voice_chat_participants
    setChatVoiceChatState = set_chat_voice_chat_state
    sendChatVoiceChatActivity = send_chat_voice_chat_activity
    leaveChatVoiceChat = leave_chat_voice_chat
    discardChatVoiceChat = discard_chat_voice_chat
    setActionChat = set_action_chat
    seenChats = _api_seen_chats
    seenChatMessages = seen_chat_messages
    sendChatActivity = _api_send_chat_activity
    searchChatMessages = _api_search_chat_messages
    uploadAvatar = _api_upload_avatar
    getAvatars = _api_get_avatars
    deleteAvatar = _api_delete_avatar
    deleteChatHistory = delete_chat_history
    deleteUserChat = _api_delete_user_chat
    getPendingObjectOwner = get_pending_object_owner
    requestChangeObjectOwner = request_change_object_owner
    replyRequestObjectOwner = reply_request_object_owner
    cancelChangeObjectOwner = cancel_change_object_owner
    getChatReaction = _api_get_chat_reaction
    reportObject = report_object
    setChatUseTime = _api_set_chat_use_time
    setBlockUser = set_block_user
    checkUserUsername = _api_check_user_username
    addGroup = _api_add_group
    getGroupDefaultAccess = _api_get_group_default_access
    setChatDefaultAccess = set_chat_default_access
    getGroupMentionList = _api_get_group_mention_list
    editGroupInfo = _api_edit_group_info
    addChannel = _api_add_channel
    editChannelInfo = _api_edit_channel_info
    checkChannelUsername = _api_check_channel_username
    updateChannelUsername = update_channel_username
    getChannelSeenCount = _api_get_channel_seen_count
    sendText = _api_send_text
    sendMessage = _api_send_message
    baseSendFileInline = base_send_file_inline
    sendFile = _api_send_file
    sendImage = _api_send_image
    sendVideo = _api_send_video
    sendVideoMessage = _api_send_video_message
    sendGif = _api_send_gif
    sendMusic = _api_send_music
    sendVoice = _api_send_voice
    sendLocation = _api_send_location
    sendMessageAPICall = _api_send_message_api_call
    editMessage = _api_edit_message
    actionOnMessageReaction = action_on_message_reaction
    setPinMessage = set_pin_message
    resendMessage = _api_resend_message
    forwardMessages = _api_forward_messages
    deleteMessages = _api_delete_messages
    autoDelete = _api_auto_delete
    getMessagesInterval = _api_get_messages_interval
    getMessages = _api_get_messages
    getMessagesUpdates = _api_get_messages_updates
    getMessagesById = _api_get_messages_by_id
    getMessageShareUrl = _api_get_message_share_url
    clickMessageUrl = _api_click_message_url
    searchGlobalMessages = _api_search_global_messages
    requestSendFile = _api_request_send_file
    sendContact = _api_send_contact
    getContacts = _api_get_contacts
    getContactsLastOnline = _api_get_contacts_last_online
    addAddressBook = _api_add_address_book
    deleteContact = _api_delete_contact
    getContactsUpdates = _api_get_contacts_updates
    sendSticker = _api_send_sticker
    getMyStickerSets = _api_get_my_sticker_sets
    getTrendStickerSets = _api_get_trend_sticker_sets
    searchStickers = _api_search_stickers
    actionOnStickerSet = action_on_sticker_set
    getStickersByEmoji = _api_get_stickers_by_emoji
    getStickersBySetIDs = _api_get_stickers_by_set_ids
    getMyGifSet = _api_get_my_gif_set
    addToMyGifSet = add_to_my_gif_set
    removeFromMyGifSet = remove_from_my_gif_set
    sendPoll = _api_send_poll
    votePoll = _api_vote_poll
    getPollStatus = _api_get_poll_status
    getPollOptionVoters = _api_get_poll_option_voters
    sendLive = _api_send_live
    addLiveComment = _api_add_live_comment
    getLiveStatus = _api_get_live_status
    getLiveComments = _api_get_live_comments
    getLivePlayUrl = _api_get_live_play_url
    requestCall = _api_request_call
    discardCall = _api_discard_call
    setSetting = _api_set_setting
    addFolder = _api_add_folder
    getFolders = _api_get_folders
    getSuggestedFolders = _api_get_suggested_folders
    deleteFolder = _api_delete_folder
    updateProfile = _api_update_profile
    getMySessions = _api_get_my_sessions
    terminateSession = _api_terminate_session
    terminateOtherSessions = _api_terminate_other_sessions
    checkTwoStepPasscode = _api_check_two_step_passcode
    setupTwoStepVerification = _api_setup_two_step_verification
    requestRecoveryEmail = _api_request_recovery_email
    verifyRecoveryEmail = _api_verify_recovery_email
    turnOffTwoStep = _api_turn_off_two_step
    changePassword = _api_change_password
    getTwoPasscodeStatus = _api_get_two_passcode_status
    getPrivacySetting = _api_get_privacy_setting
    getBlockedUsers = _api_get_blocked_users
    getMe = _api_get_me
    transcribeVoice = _api_transcribe_voice
    resetContacts = _api_reset_contacts
    getTime = _api_get_time
    getAbsObjects = _api_get_abs_objects
    getLinkFromAppUrl = _api_get_link_from_app_url
    searchGlobalObjects = _api_search_global_objects
    checkJoin = _api_check_join
    getProfileLinkItems = _api_get_profile_link_items
    getDownloadLink = _api_get_download_link
    playVoice = _api_play_voice
    _getChatAllMembersData = _get_chat_all_members_data
    _getChatAdminMembersData = _get_chat_admin_members_data

wrap_all_async_methods(Client)
