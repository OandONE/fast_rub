import httpx2
from .helper import Helper
from ..types import Message
from ..exceptions import NotRegistered, TooRequests
import asyncio
from ..filters import Filter, legacy_filter
import inspect
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..client.client import Client


class Socket:

    def __init__(self, client: 'Client'):
        self.client = client
        self.handlers = {}
        self._running = False
        self._ws = None
        self._keep_alive_task: asyncio.Task | None = None

    async def connect(self):
        print('Connecting to the WebSocket...')
        await self.client._process_before_run()

        try:
            from httpx2.websockets import WebSocketDisconnect
        except ImportError as exc:
            raise ImportError(
                "WebSocket support is not installed! "
                "Install it with: pip install 'httpx2[ws]'"
            ) from exc

        self._running = True
        antispam = self.client.antispam

        if antispam is not None:
            await antispam.start_auto_clear()

        try:
            socket_server = await Helper.get_socket_server()
            if not self._running:
                return

            async with httpx2.AsyncClient() as http:
                async with http.websocket(socket_server) as ws:
                    self._ws = ws
                    if not self._running:
                        return
                    await self.on_open(ws)

                    while self._running:
                        try:
                            message = await ws.receive_text()
                        except WebSocketDisconnect:
                            break

                        await self.on_message(message)

        finally:
            self._running = False
            self._ws = None
            await self._stop_keep_alive()

            if antispam is not None:
                shutdown = getattr(antispam, 'shutdown', None)

                if shutdown is not None:
                    try:
                        await shutdown()
                    except Exception:
                        pass
                else:
                    try:
                        await antispam.stop_auto_clear()
                    except Exception:
                        pass

            await self.client._process_after_run()

    async def on_open(self, ws):
        await self.handshake(ws)
        self._keep_alive_task = asyncio.create_task(self.keep_alive(ws))
        await self.client._process_on_live()
        if self._running:
            await self.client._process_on_run()
        print('Connected.')

    async def _stop_keep_alive(self):
        task = self._keep_alive_task
        self._keep_alive_task = None

        if task is None or task is asyncio.current_task():
            return

        if not task.done():
            task.cancel()

        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception as error:
            await self.client._process_on_error(e=error)

    async def handshake(self, ws, data=None):
        payload = data or json.dumps({
            'auth': self.client.session_data['auth'],
            'api_version': self.client.api_version,
            'method': 'handShake'
        })
        await ws.send_text(payload)

    async def keep_alive(self, ws):
        while self._running:
            try:
                await asyncio.sleep(30)
                await self.client.get_chats_updates()
                await self.handshake(ws, '{}')

            except NotRegistered:
                raise
            except TooRequests:
                break
            except Exception:
                continue

    async def on_message(self, raw_message):
        if not raw_message:
            return

        message = json.loads(raw_message)

        if message.get('type') != 'messenger':
            return

        decrypted = self.client.crypto.decrypt(message['data_enc'])
        data = json.loads(decrypted)

        if not data.get('message_updates'):
            return

        msg_obj = Message(data, self.client)
        antispam = self.client.antispam

        if antispam is not None:
            try:
                is_spam = await antispam.inspect(msg_obj)
            except Exception as e:
                is_spam = False
                await self.client._process_on_error(e=e, update=msg_obj)

            if is_spam:
                return

        conversation_manager = getattr(
            self.client, "_conversation_manager", None
        )

        if conversation_manager is not None:
            if await conversation_manager.handle(msg_obj, self.client):
                return

        for handler, filters in self.handlers.items():
            msg_obj = Message(data, self.client)

            try:
                should_process = all(
                    (f(msg_obj) for f in filters)
                )
            except Exception as e:
                await self.client._process_on_error(
                    e=e, update=msg_obj
                )
                continue

            if not should_process:
                continue

            if inspect.iscoroutinefunction(handler):
                asyncio.create_task(
                    self._safe_run_async(handler, msg_obj)
                )
            else:
                await self._safe_run_sync(handler, msg_obj)

    async def _safe_run_async(self, handler, msg_obj):
        try:
            await handler(msg_obj)
        except Exception as e:
            await self.client._process_on_error(e=e, update=msg_obj)

    async def _safe_run_sync(self, handler, msg_obj):
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, handler, msg_obj)
        except Exception as e:
            await self.client._process_on_error(e=e, update=msg_obj)

    def add_handler(self, func, filters=None):
        if filters and isinstance(filters, list) and all(
            isinstance(f, str) for f in filters
        ):
            filters = [legacy_filter(filters)]
        elif isinstance(filters, Filter):
            filters = [filters]
        elif not filters:
            filters = []

        self.handlers[func] = filters
        return func

    async def stop(self):
        self._running = False
        await self._stop_keep_alive()
        antispam = self.client.antispam

        if antispam is not None:
            shutdown = getattr(antispam, 'shutdown', None)

            if shutdown is not None:
                try:
                    await shutdown()
                except Exception:
                    pass
            else:
                try:
                    await antispam.stop_auto_clear()
                except Exception:
                    pass

        if self._ws:
            await self._ws.close()
