"""Dynamic, coroutine-based forms built on the existing DataForm fields"""

from __future__ import annotations

import asyncio
import inspect
import uuid
from dataclasses import dataclass
from typing import Any, Callable, TYPE_CHECKING

from .data_form import DataForm
from .fields import Choice, Number, Text
from ...exceptions.forms import FormRuntimeError, FormCancelled, FormTimedOut, FormClosed
from ...utils.utils import Utils

if TYPE_CHECKING:
    from ...types import Update
    from ...pyrubi.types import Message
    from ...utils.filters import Filter
    from ...pyrubi.filters import Filter as FilterUserBot
    from ..client import Client
    from ...pyrubi import Client as ClientUserBot


class _FormData(dict):
    """A normal nested dict that also accepts dotted paths"""

    @staticmethod
    def _parts(key: Any) -> list[str]:
        if isinstance(key, str):
            return [part for part in key.split(".") if part]
        return [key]

    def __getitem__(self, key: Any) -> Any:
        parts = self._parts(key)
        current: Any = self
        for part in parts:
            if not isinstance(current, dict):
                raise KeyError(key)
            current = dict.__getitem__(current, part)
        return current

    def __setitem__(self, key: Any, value: Any) -> None:
        parts = self._parts(key)
        if not parts:
            raise KeyError(key)
        current: dict = self
        for part in parts[:-1]:
            child = dict.get(current, part)
            if not isinstance(child, dict):
                child = {}
                dict.__setitem__(current, part, child)
            current = child
        dict.__setitem__(current, parts[-1], value)

    def __contains__(self, key: object) -> bool:
        try:
            self[key]
            return True
        except (KeyError, TypeError):
            return False

    def get(self, key: Any, default: Any = None) -> Any:
        try:
            return self[key]
        except (KeyError, TypeError):
            return default

    def setdefault(self, key: Any, default: Any = None) -> Any:
        try:
            return self[key]
        except (KeyError, TypeError):
            self[key] = default
            return default

    def update(self, other=(), /, **kwargs) -> None:
        items = other.items() if hasattr(other, "items") else other
        for key, value in items:
            self[key] = value
        for key, value in kwargs.items():
            self[key] = value

    def pop(self, key: Any, *default: Any) -> Any:
        parts = self._parts(key)
        if not parts:
            raise KeyError(key)
        current: dict = self
        for part in parts[:-1]:
            try:
                current = dict.__getitem__(current, part)
            except KeyError:
                if default:
                    return default[0]
                raise
            if not isinstance(current, dict):
                if default:
                    return default[0]
                raise KeyError(key)
        try:
            return dict.pop(current, parts[-1])
        except KeyError:
            if default:
                return default[0]
            raise


@dataclass
class _FieldCall:
    name: str
    field: Text | Number | Choice
    into: str
    value: Any = None


class _RuntimeConversation:
    """Small adapter so active runtime forms use the client's normal routing"""

    def __init__(self, runtime: "DataFormRunTime"):
        self.runtime = runtime
        self.name = f"__data_form_runtime_{uuid.uuid4().hex}"
        self._user_states: dict[str, str] = {}

    async def _is_entry(self, update: Any) -> bool:
        return False

    async def handle(self, update: "Update | Message", client: Any) -> bool:
        if Utils.get_conversation_key(update) != self.runtime.conversation_key:
            return False
        await self.runtime._receive_update(update)
        # The update belongs to this active form even when it closes the form
        return True


class DataFormRunTime(DataForm):
    """Build and execute a form incrementally inside an async coroutine

    A form can be used as an async context manager::

        async with DataFormRunTime(update, allow_back=True) as form:
            name = await form.ask("name", Text("Your name?"))
            age = await form.ask("age", Number("Your age?"), into="user.age")

    Or with explicit lifecycle management::

        form = DataFormRunTime(update)
        await form.start()
        name = await form.ask("name", Text("Your name?"))
        await form.finish()

    Calling ask() before start() starts the runtime automatically
    """

    def __init__(
        self,
        update: "Update | Message",
        *,
        allow_back: bool | None = None,
        allow_skip: bool | None = None,
        timeout: float | None = None,
        on_start: Callable | None = None,
        on_finish: Callable | None = None,
        on_cancel: Callable | None = None,
        on_error: Callable | None = None,
        on_timeout: Callable | None = None,
        initial_data: dict[str, Any] | None = None,
    ):
        self.update = update
        self.conversation_key = Utils.get_conversation_key(update)
        self.allow_back = type(self).allow_back if allow_back is None else allow_back
        self.allow_skip = type(self).allow_skip if allow_skip is None else allow_skip
        self.timeout = timeout

        self.on_start = on_start if on_start is not None else type(self).on_start
        self.on_finish = on_finish if on_finish is not None else type(self).on_finish
        self.on_cancel = on_cancel if on_cancel is not None else type(self).on_cancel
        self.on_error = on_error if on_error is not None else type(self).on_error
        self.on_timeout = on_timeout if on_timeout is not None else type(self).on_timeout
        self._callbacks = {
            "on_start": self.on_start,
            "on_finish": self.on_finish,
            "on_cancel": self.on_cancel,
            "on_error": self.on_error,
            "on_timeout": self.on_timeout,
        }

        self.data = _FormData()
        if initial_data:
            self.data.update(initial_data)

        self._started = False
        self._closed = False
        self._finished = False
        self._cancelled = False
        self._timed_out = False
        self._runtime_conversation: _RuntimeConversation | None = None
        self._pending_update: asyncio.Future | None = None
        self._history: list[_FieldCall] = []
        self._retry_counts: dict[str, int] = {}
        self._form_skipped = False
        self._start_lock = asyncio.Lock()
        self._close_lock = asyncio.Lock()
        self._ask_lock = asyncio.Lock()
        self._last_error: BaseException | None = None
        self._client = getattr(update, "_client", None) or getattr(update, "client", None)
        self._supports_keypad = getattr(self._client, "supports_keypad", True)

    async def __aenter__(self) -> "DataFormRunTime":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        if exc is None:
            if not self._closed:
                await self.finish()
            return False

        if isinstance(exc, (FormCancelled, FormTimedOut, FormClosed)):
            await self.close()
            return False

        if exc is not self._last_error:
            await self._call_safely(self._callbacks["on_error"], exc)
        await self.close()
        return False

    async def start(self) -> "DataFormRunTime":
        """Register this form with the client's conversation router"""
        async with self._start_lock:
            if self._closed:
                raise FormClosed("این فرم قبلاً بسته شده است")
            if self._started:
                return self

            self._started = True
            await self._call_safely(self._callbacks["on_start"])
            if self._closed:
                raise FormClosed("این فرم هنگام شروع بسته شده است")

            # DataForm.skip_if is a form-level guard. If it matches, keep the
            # coroutine usable (ask() returns None) without reserving the chat
            form_skip = getattr(type(self), "skip_if", None)
            if form_skip:
                try:
                    self._form_skipped = bool(await self._invoke(form_skip, self.data))
                except Exception as error:
                    await self._call_safely(self._callbacks["on_error"], error)
                    self._form_skipped = False
            if self._form_skipped:
                return self

            client = self._client
            manager = getattr(client, "_conversation_manager", None)
            if manager is None:
                self._started = False
                raise RuntimeError("کلاینت به ConversationManager دسترسی ندارد")

            # A runtime owns one active flow for its chat. Do not silently steal
            # updates from a different active conversation
            for conversation in manager._conversations.values():
                active = getattr(conversation, "_user_states", {})
                if self.conversation_key in active:
                    self._started = False
                    raise RuntimeError(
                        "در این چت یک Conversation فعال وجود دارد؛ ابتدا آن را تمام یا لغو کنید"
                    )

            self._runtime_conversation = _RuntimeConversation(self)
            self._runtime_conversation._user_states[self.conversation_key] = "__runtime__"
            manager.add(self._runtime_conversation)
            return self

    async def close(self) -> None:
        """Detach the form from message routing and release pending waits"""
        async with self._close_lock:
            if self._closed:
                return
            self._closed = True

            if self._pending_update is not None and not self._pending_update.done():
                self._pending_update.set_exception(FormClosed("فرم بسته شد"))
            self._pending_update = None

            client = self._client
            manager = getattr(client, "_conversation_manager", None)
            if manager is not None and self._runtime_conversation is not None:
                manager.remove(self._runtime_conversation.name)
                self._runtime_conversation._user_states.pop(self.conversation_key, None)

    async def finish(self) -> dict[str, Any]:
        """Finish successfully, call on_finish(data), and close the session"""
        if self._finished:
            return self.data
        if self._closed:
            return self.data
        self._finished = True
        await self._call_safely(self._callbacks["on_finish"], self.data)
        await self.close()
        return self.data

    async def cancel(self) -> None:
        """Cancel the form explicitly and call on_cancel()"""
        if self._closed:
            return
        self._cancelled = True
        await self._call_safely(self._callbacks["on_cancel"])
        await self.close()

    async def skip(self) -> None:
        """Skip the currently awaited field (when allow_skip=True)"""
        if not self.allow_skip:
            raise RuntimeError("رد کردن فیلد فعال نیست (allow_skip=False)")
        if self._pending_update is None or self._pending_update.done():
            raise RuntimeError("در حال حاضر فیلدی منتظر پاسخ نیست")
        self._pending_update.set_result("/skip")

    async def ask(
        self,
        name: str,
        field_config: Text | Number | Choice,
        *,
        into: str | None = None,
    ) -> Any:
        """Ask a field, wait for the user's answer, and return its value"""
        async with self._ask_lock:
            return await self._ask_locked(name, field_config, into=into)

    async def _ask_locked(
        self,
        name: str,
        field_config: Text | Number | Choice,
        *,
        into: str | None = None,
    ) -> Any:
        if not isinstance(field_config, (Text, Number, Choice)):
            raise TypeError("field_config باید Text، Number یا Choice باشد")
        if self._closed:
            raise FormClosed("فرم بسته شده است")
        if not self._started:
            await self.start()

        target = into or name
        record = _FieldCall(name=name, field=field_config, into=target)
        self._history.append(record)

        if self._form_skipped:
            self._history.pop()
            return None

        try:
            value, should_store = await self._resolve_field(record)
            if not should_store:
                if record in self._history:
                    self._history.remove(record)
                return value
            record.value = value
            self.data[target] = value
            return value
        except (FormCancelled, FormTimedOut, FormClosed):
            raise
        except Exception as error:
            self._last_error = error
            await self._call_safely(self._callbacks["on_error"], error)
            raise

    def set(self, path: str, value: Any) -> None:
        """Set a value in form.data; dotted paths create nested dictionaries"""
        self.data[path] = value

    def get(self, path: str, default: Any = None) -> Any:
        """Get a value from form.data, supporting dotted paths"""
        return self.data.get(path, default)

    async def _receive_update(self, update: "Update | Message") -> None:
        pending = self._pending_update
        if pending is None or pending.done():
            return
        # Bot API Update exposes message text through new_message.text;
        # userbot Message objects expose it directly as text.
        text = getattr(update, "text", None)
        if text is None:
            text = getattr(getattr(update, "new_message", None), "text", None)
        if text is None or text == "None":
            return
        message_type = getattr(update, "message_type", None)
        if (
            hasattr(update, "object_guid")
            and message_type
            and str(message_type).lower() != "text"
        ):
            return
        pending.set_result(update)

    async def _resolve_field(self, record: _FieldCall) -> tuple[Any, bool]:
        field_config = record.field
        name = record.name

        # Conditions are evaluated when the ask() call is reached, so previous
        # dynamic branches can populate data used by later fields
        if await self._condition(getattr(field_config, "hide_if", None), self.data):
            value = field_config.default if field_config.default is not None else ""
            self.data[record.into] = value
            return value, True
        if await self._condition(getattr(field_config, "default_if", None), self.data):
            value = field_config.default if field_config.default is not None else ""
            self.data[record.into] = value
            return value, True
        if await self._condition(getattr(field_config, "skip_if", None), self.data):
            return None, False
        if not await self._dependencies_match(name, field_config):
            return None, False

        await self._call_safely(getattr(field_config, "pre_func", None))
        options = await self._get_options(field_config)
        keypad = self._build_keypad(field_config, options)
        retry_count = self._retry_counts.get(name, 0)

        while True:
            update_or_command = await self._prompt_and_wait(
                field_config,
                keypad=keypad,
                options=options,
            )

            if update_or_command == "/skip":
                self._retry_counts[name] = 0
                return None, False

            incoming_update = update_or_command
            raw_text = getattr(incoming_update, "text", None)
            if raw_text is None:
                raw_text = getattr(
                    getattr(incoming_update, "new_message", None),
                    "text",
                    None,
                )
            if raw_text is None:
                raw_text = str(update_or_command)
                incoming_update = None
            else:
                raw_text = raw_text or ""

            if raw_text == "/cancel":
                await self.cancel()
                raise FormCancelled("کاربر فرم را لغو کرد")

            if raw_text == "/skip" and self.allow_skip:
                self._retry_counts[name] = 0
                return None, False

            if getattr(field_config, "cancel_if", None):
                if await self._condition(field_config.cancel_if, raw_text):
                    await self.cancel()
                    raise FormCancelled("شرط cancel_if فعال شد")

            should_back = False
            if raw_text == "/back" and self.allow_back:
                should_back = True
            elif getattr(field_config, "back_if", None):
                should_back = await self._condition(field_config.back_if, raw_text)

            if should_back:
                await self._go_back(record)
                continue

            valid, value = await self._validate(field_config, raw_text, options)
            if not valid:
                await self._send_error(field_config)
                retry_count += 1
                self._retry_counts[name] = retry_count
                if retry_count <= max(0, int(getattr(field_config, "retry", 0) or 0)):
                    continue
                await self.cancel()
                raise FormCancelled(f"تعداد تلاش‌های نامعتبر برای فیلد {name!r} تمام شد")

            self._retry_counts[name] = 0

            transform_if = getattr(field_config, "transform_if", None)
            transform = getattr(field_config, "transform", None)
            should_transform = True
            if transform_if:
                try:
                    should_transform = bool(await self._invoke(transform_if, value))
                except Exception:
                    should_transform = False
            if transform and should_transform:
                try:
                    value = await self._invoke(transform, value)
                except Exception:
                    # Match DataForm's forgiving transform behavior: preserve
                    # the validated value if a transform callback fails
                    pass

            if getattr(field_config, "repeat_if", None):
                try:
                    repeat = bool(await self._invoke(field_config.repeat_if, value))
                except Exception:
                    repeat = False
                if repeat:
                    await self._send_error(field_config)
                    continue

            self.data[record.into] = value
            await self._call_field_func(field_config)

            if getattr(field_config, "hide_input", False) and incoming_update is not None:
                try:
                    await incoming_update.delete()
                except Exception:
                    pass

            return value, True

    async def _prompt_and_wait(
        self,
        field_config: Text | Number | Choice,
        *,
        keypad: list | None,
        options: list[str] | None,
    ) -> Any:
        if self._closed:
            raise FormClosed("فرم بسته شده است")

        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self._pending_update = future

        kwargs: dict[str, Any] = {}
        if self._supports_keypad:
            # Keep the Bot API call shape unchanged, including keypad=None
            kwargs["keypad"] = keypad
            if keypad:
                kwargs["on_time_keyboard"] = True
        try:
            prompt = field_config.prompt
            if not self._supports_keypad and isinstance(field_config, Choice):
                if options:
                    prompt = f"{prompt}\n\nگزینه‌ها: " + " | ".join(options)
                    if field_config.max_select > 1:
                        prompt += "\nبرای انتخاب چند مورد، گزینه‌ها را با کاما جدا کنید."
            await self.update.reply(prompt, **kwargs)
            field_timeout = getattr(field_config, "timeout", None)
            wait_timeout = field_timeout
            if self.timeout is not None:
                wait_timeout = self.timeout if wait_timeout is None else min(wait_timeout, self.timeout)

            if wait_timeout is None or wait_timeout <= 0:
                return await future
            return await asyncio.wait_for(future, timeout=wait_timeout)
        except asyncio.TimeoutError as error:
            self._timed_out = True
            await self._call_safely(self._callbacks["on_timeout"], self.data)
            await self.close()
            raise FormTimedOut("زمان انتظار برای پاسخ به پایان رسید") from error
        finally:
            if self._pending_update is future:
                self._pending_update = None

    async def _validate(
        self,
        field_config: Text | Number | Choice,
        raw_value: str,
        options: list[str] | None,
    ) -> tuple[bool, Any]:
        if getattr(field_config, "validator", None):
            result = await self._invoke(field_config.validator, raw_value)
            if not result:
                return False, None

        if isinstance(field_config, Text):
            if field_config.min_len and len(raw_value) < field_config.min_len:
                return False, None
            if field_config.max_len and len(raw_value) > field_config.max_len:
                return False, None
            if field_config.email and "@" not in raw_value:
                return False, None
            if field_config.valid_inputs and raw_value not in field_config.valid_inputs:
                return False, None
            return True, raw_value

        if isinstance(field_config, Number):
            try:
                value = int(raw_value)
            except (TypeError, ValueError):
                return False, None
            if field_config.min is not None and value < field_config.min:
                return False, None
            if field_config.max is not None and value > field_config.max:
                return False, None
            return True, value

        if isinstance(field_config, Choice):
            choices = [item.strip() for item in raw_value.split(",") if item.strip()]
            if not choices or not options:
                return False, None
            if field_config.max_select <= 1:
                if len(choices) != 1 or choices[0] not in options:
                    return False, None
                return True, choices[0]
            choices = choices[:field_config.max_select]
            if any(item not in options for item in choices):
                return False, None
            if len(set(choices)) != len(choices):
                return False, None
            return True, choices

        return True, raw_value

    async def _get_options(self, field_config: Text | Number | Choice) -> list[str] | None:
        if not isinstance(field_config, Choice):
            return None
        options = field_config.options
        if callable(options):
            options = await self._invoke(options, self.data)
        if options is None:
            return []
        if not isinstance(options, (list, tuple)):
            raise TypeError("خروجی options در Choice باید list یا tuple باشد")
        return [str(option) for option in options]

    def _build_keypad(
        self,
        field_config: Text | Number | Choice,
        options: list[str] | None,
    ) -> list | None:
        if not self._supports_keypad:
            return None

        if isinstance(field_config, Number) and field_config.keypad:
            if field_config.min is None or field_config.max is None:
                return None
            from ...button import KeyPad
            numbers = list(range(field_config.min, field_config.max + 1))
            if field_config.sort_by == "desc":
                numbers.reverse()
            keypad = KeyPad()
            row = []
            for number in numbers:
                row.append(keypad.simple(str(number), str(number)))
                if len(row) >= max(1, field_config.max_btn_row):
                    keypad.append(*row)
                    row = []
            if row:
                keypad.append(*row)
            return keypad.build()

        if isinstance(field_config, Choice):
            from ...button import KeyPad
            keypad = KeyPad()
            row = []
            for option in options or []:
                row.append(keypad.simple(option, option))
                if len(row) >= max(1, field_config.max_btn_row):
                    keypad.append(*row)
                    row = []
            if row:
                keypad.append(*row)
            return keypad.build()

        return None

    async def _send_error(self, field_config: Text | Number | Choice) -> None:
        # Text defines its own message; Number and Choice use the same generic
        # validation message as the regular Conversation DataForm flow
        message = getattr(field_config, "invalid_answer", "❌ ورودی نامعتبر است")
        if message:
            await self.update.reply(message)

    async def _call_field_func(self, field_config: Text | Number | Choice) -> None:
        callback = getattr(field_config, "func", None)
        if not callback:
            return
        args: list[Any] = []
        kwargs: dict[str, Any] = {}
        for path in getattr(field_config, "list_args_func", None) or []:
            args.append(self.data.get(path, path))
        for key, value in (getattr(field_config, "dict_args_func", None) or {}).items():
            kwargs[key] = value
        await self._call_safely(callback, *args, **kwargs)

    async def _dependencies_match(self, name: str, field_config: Any) -> bool:
        dependencies = getattr(field_config, "depends_on", None)
        class_dependencies = getattr(type(self), "depends_on", None)
        if isinstance(class_dependencies, dict) and name in class_dependencies:
            if dependencies is None:
                dependencies = class_dependencies[name]
        if not dependencies:
            return True
        if not isinstance(dependencies, dict):
            return bool(await self._invoke(dependencies, self.data))

        for path, expected in dependencies.items():
            if path not in self.data:
                return False
            actual = self.data.get(path)
            if callable(expected):
                if not await self._invoke(expected, actual):
                    return False
            elif actual != expected:
                return False
        return True

    async def _go_back(self, current: _FieldCall) -> None:
        current_index = next(
            (index for index, item in enumerate(self._history) if item is current),
            -1,
        )
        if current_index < 0:
            return
        if current_index <= 0:
            return
        previous = self._history[current_index - 1]
        value, should_store = await self._resolve_field(previous)
        if should_store:
            previous.value = value
            self.data[previous.into] = value

    async def _condition(self, callback: Callable | None, *args: Any) -> bool:
        if callback is None:
            return False
        try:
            return bool(await self._invoke(callback, *args))
        except Exception:
            return False

    async def _invoke(self, callback: Callable, *args: Any, **kwargs: Any) -> Any:
        """Invoke sync/async callbacks, trimming excess positional args.

        Existing DataForm callbacks have slightly different calling conventions
        (some accept data/value, others accept no arguments). Trimming to the
        callback's declared positional arity keeps both styles compatible
        """
        try:
            signature = inspect.signature(callback)
            parameters = list(signature.parameters.values())
            if not any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in parameters):
                positional = [
                    p for p in parameters
                    if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
                ]
                args = args[:len(positional)]
        except (TypeError, ValueError):
            pass
        result = callback(*args, **kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    async def _call_safely(self, callback: Callable | None, *args: Any, **kwargs: Any) -> Any:
        if callback is None:
            return None
        try:
            return await self._invoke(callback, *args, **kwargs)
        except Exception:
            return None


# Alternative spelling for discoverability while retaining the requested API name
DataFormRuntime = DataFormRunTime

__all__ = [
    "DataFormRunTime",
    "DataFormRuntime",
    "FormRuntimeError",
    "FormCancelled",
    "FormTimedOut",
    "FormClosed",
]
