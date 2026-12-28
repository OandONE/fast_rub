from __future__ import annotations

from ..exceptions.api import ServerRubikaError
from ..utils.utils import Utils
from pathlib import Path
from typing import Any, Literal, TYPE_CHECKING, cast
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

try:
    from tqdm.asyncio import tqdm
except ImportError:
    tqdm = None

import os
import aiofiles
import asyncio
import httpx2
import tempfile
import logging
import uuid
import random

if TYPE_CHECKING:
    from ..core import Client


class Network:
    def __init__(
        self,
        client: "Client",
        logger: logging.Logger | None = None,
        user_agent: str | None = None,
        proxy: str | None = None,
        rate_limit: int = 20,
        ssl_verify: bool = True,
    ):
        if isinstance(rate_limit, bool) or not isinstance(rate_limit, int) or rate_limit < 1:
            raise ValueError("rate_limit must be a positive integer")

        self.logger = logger or logging.getLogger("fast_rub.network")
        self.user_agent = user_agent
        self.proxy = proxy
        self.ssl_verify = ssl_verify
        self._core_client = client

        self._client: httpx2.AsyncClient | None = None
        self._client_lock = asyncio.Lock()
        self._rate_sem = asyncio.Semaphore(rate_limit)
        self._rate_limit = rate_limit
        self._limits: httpx2.Limits | None = None
        self._closed = False

    # -------------------
    # Lifecycle
    # -------------------
    async def start(
        self,
        *,
        start_worker: bool = True,
        limits: httpx2.Limits | None = None,
    ) -> None:
        """Initialize the shared HTTP client

        ``start_worker`` is retained for compatibility with older callers
        Requests are dispatched directly, so no idle worker task is created
        """
        asyncio.get_running_loop()
        self._closed = False
        self._limits = limits
        await self._ensure_client()

    async def _create_client(self) -> None:
        self._client = httpx2.AsyncClient(**self._build_client_kwargs())
        self.logger.debug("HTTP client created")

    async def close(self) -> None:
        self._closed = True

        async with self._client_lock:
            client = self._client
            self._client = None

            if client is not None and not client.is_closed:
                try:
                    await client.aclose()
                except RuntimeError as exc:
                    if "Event loop is closed" not in str(exc):
                        raise

    @staticmethod
    def _is_retryable_status(status_code: int) -> bool:
        return status_code in (429, 500, 502, 503, 504)

    @staticmethod
    def _retry_after(response: httpx2.Response | None) -> float | None:
        if response is None:
            return None

        value = response.headers.get("Retry-After")
        if not value:
            return None

        try:
            return max(0.0, min(float(value), 60.0))
        except (TypeError, ValueError):
            pass

        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(
                0.0,
                min((retry_at - datetime.now(timezone.utc)).total_seconds(), 60.0),
            )
        except (TypeError, ValueError, OverflowError):
            return None

    def _retry_delay(
        self,
        attempt: int,
        response: httpx2.Response | None = None,
    ) -> float:
        retry_after = self._retry_after(response)
        if retry_after is not None:
            return retry_after

        base_delay = min(2 ** (attempt - 1), 30)
        # Small jitter prevents many clients retrying at exactly the same time
        return base_delay + random.uniform(0.0, min(base_delay * 0.2, 1.0))

    @staticmethod
    def _is_retryable_exception(exc: Exception) -> bool:
        retryable_types = tuple(
            error_type
            for error_type in (
                getattr(httpx2, "ConnectError", None),
                getattr(httpx2, "ReadError", None),
                getattr(httpx2, "WriteError", None),
                getattr(httpx2, "TimeoutException", None),
                getattr(httpx2, "RemoteProtocolError", None),
            )
            if isinstance(error_type, type)
        )
        return bool(retryable_types) and isinstance(exc, retryable_types)

    def _resolve_retries(
        self,
        requested: int | None,
        configured: int | None = None,
    ) -> int:
        retries = requested if requested is not None else configured
        if retries is None:
            retries = self._core_client.max_retries

        if isinstance(retries, bool) or not isinstance(retries, int) or retries < 1:
            raise ValueError("max_retries must be a positive integer")
        return retries

    # -------------------
    # HTTP client setup
    # -------------------
    def _build_client_kwargs(self) -> dict[str, Any]:
        limits = self._limits or httpx2.Limits(
            max_connections=self._rate_limit,
            max_keepalive_connections=self._rate_limit,
            keepalive_expiry=60.0,
        )

        headers = {"Content-Type": "application/json"}
        if self.user_agent:
            headers["User-Agent"] = self.user_agent

        kwargs: dict[str, Any] = {
            "timeout": httpx2.Timeout(
                connect=10.0,
                read=30.0,
                write=10.0,
                pool=10.0,
            ),
            "limits": limits,
            "http1": True,
            "verify": self.ssl_verify,
            "headers": headers,
        }

        if self.proxy:
            # httpx2 accepts ``proxy``. Do not create a throwaway Client here
            kwargs["proxy"] = self.proxy

        return kwargs

    async def _ensure_client(self) -> None:
        if self._closed:
            raise RuntimeError("Network is closed")

        if self._client is not None and not self._client.is_closed:
            return

        async with self._client_lock:
            if self._closed:
                raise RuntimeError("Network is closed")

            if self._client is None or self._client.is_closed:
                await self._create_client()

    # -------------------
    # Public request
    # -------------------
    async def request(
        self,
        url: str,
        data_: dict[str, Any] | None = None,
        type_send: Literal["POST", "GET", "HEAD"] = "POST",
        *,
        max_retries: int | None = None,
        timeout: float | None = None,
        _apply_before_send_request: bool = True,
        _apply_after_send_request: bool = True,
    ) -> httpx2.Response:
        if self._closed:
            raise RuntimeError("Network is closed")

        if (
            _apply_before_send_request
            and type_send == "POST"
            and isinstance(data_, (dict, list))
        ):
            data_ = await self._core_client._trigger_before_send_request(
                method=type_send,
                data=data_,
                url=url,
            )

        retries = self._resolve_retries(max_retries, self._core_client.max_retries)
        response = await self._do_request(
            url,
            type_send,
            data_,
            None,
            max_retries=retries,
            timeout=30.0 if timeout is None else timeout,
        )

        if (
            _apply_after_send_request
            and type_send == "POST"
            and isinstance(data_, dict)
        ):
            await self._core_client._trigger_after_send_request(
                method=type_send,
                data=data_,
                url=url,
                result=response,
            )

        return response

    # -------------------
    # Internal request with retry
    # -------------------
    async def _do_request(
        self,
        url: str,
        method: str,
        data_: dict | list | None,
        headers: dict[str, str] | None,
        *,
        max_retries: int,
        timeout: float,
    ) -> httpx2.Response:
        if method not in ("POST", "GET", "HEAD"):
            raise ValueError(f"Invalid method: {method}")

        headers = headers.copy() if headers else {"Content-Type": "application/json"}
        if self.user_agent:
            headers["User-Agent"] = self.user_agent

        await self._ensure_client()
        last_exception: Exception | None = None

        for attempt in range(1, max_retries + 1):
            try:
                async with self._rate_sem:
                    # The shared Client and its connection pool remain alive
                    # when one request fails. httpcore discards broken sockets
                    client = self._client
                    if client is None or client.is_closed:
                        raise RuntimeError("HTTP client is not available")

                    if method == "POST":
                        response = await client.post(
                            url,
                            json=data_,
                            headers=headers,
                            timeout=timeout,
                        )
                    elif method == "GET":
                        response = await client.get(
                            url,
                            headers=headers,
                            timeout=timeout,
                        )
                    else:
                        response = await client.head(
                            url,
                            headers=headers,
                            timeout=timeout,
                        )

                if self._is_retryable_status(response.status_code) and attempt < max_retries:
                    wait_time = self._retry_delay(attempt, response)
                    self.logger.warning(
                        "Retry %s/%s for HTTP status %s in %.2fs",
                        attempt,
                        max_retries,
                        response.status_code,
                        wait_time,
                    )
                    await asyncio.sleep(wait_time)
                    continue

                response.raise_for_status()
                return response

            except Exception as exc:
                if not self._is_retryable_exception(exc):
                    raise

                if (
                    isinstance(exc, httpx2.TimeoutException)
                    and not self._core_client.config.retry_on_timeout
                ):
                    raise

                last_exception = exc
                if attempt >= max_retries:
                    break

                wait_time = self._retry_delay(attempt)
                self.logger.warning(
                    "Request failed (%s/%s): %s. Retrying in %.2fs",
                    attempt,
                    max_retries,
                    exc,
                    wait_time,
                )
                # Do not close/recreate the shared AsyncClient here
                await asyncio.sleep(wait_time)

        self.logger.error("All %s attempts failed for %s", max_retries, url)
        raise last_exception or RuntimeError("Unknown error in request")

    # -------------------
    # Rubika high-level
    # -------------------
    async def send_request(
        self,
        method: str,
        data: dict[str, Any] | None = None,
    ) -> dict:
        self.logger.debug("method %s", method)

        if data:
            if (
                self._core_client.default_disable_notification is not None
                and "disable_notification" in data
                and data["disable_notification"] is None
            ):
                data["disable_notification"] = self._core_client.default_disable_notification
            data = Utils.clean_dict(data)

        request_hooks_enabled = isinstance(data, dict) and bool(self._core_client.base_urls)
        if request_hooks_enabled:
            hook_url = (
                f"{self._core_client.base_urls[0]}v3/"
                f"{self._core_client.token}/{method}"
            )
            data = await self._core_client._trigger_before_send_request(
                method="POST",
                data=cast(dict[str, Any], data),
                url=hook_url,
                api_method=method,
            )

        last_exception: Exception | None = None
        for base_url in self._core_client.base_urls:
            self.logger.debug("Base Url » %s", base_url)
            url = f"{base_url}v3/{self._core_client.token}/{method}"

            try:
                response = await self.request(
                    url,
                    data,
                    "POST",
                    _apply_before_send_request=False,
                    _apply_after_send_request=False,
                )
            except Exception as exc:
                last_exception = exc
                continue

            try:
                result = response.json()
            except (ValueError, TypeError) as exc:
                self.logger.error("Error converting response to JSON: %s", exc)
                raise ServerRubikaError("Error Converting Response To JSON") from exc

            if not Utils.check_data(result):
                self.logger.error("Server Response Error: %s", result)
                raise ServerRubikaError(result)

            response_data = result["data"]
            if request_hooks_enabled:
                await self._core_client._trigger_after_send_request(
                    method="POST",
                    data=cast(dict[str, Any], data),
                    url=url,
                    api_method=method,
                    result=response_data,
                )

            return response_data

        if last_exception is not None:
            raise last_exception
        raise httpx2.ConnectError(
            "All Base Urls Sending Requests and Can't Get Response ."
        )

    # -------------------
    # Download
    # -------------------
    async def download(
        self,
        url: str,
        path: str = "file",
        show_progress: bool = False,
        max_retries: int | None = None,
    ) -> bool:
        retries = self._resolve_retries(
            max_retries,
            self._core_client.max_retries_download,
        )
        await self._ensure_client()

        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)

        temporary_path = f"{path}.{uuid.uuid4().hex}.part"
        last_exception: Exception | None = None

        try:
            for attempt in range(1, retries + 1):
                progress = None
                try:
                    async with self._rate_sem:
                        client = self._client
                        if client is None or client.is_closed:
                            raise RuntimeError("HTTP client is not available")

                        async with client.stream("GET", url) as response:
                            response.raise_for_status()
                            try:
                                total = int(response.headers.get("content-length", 0))
                            except (TypeError, ValueError):
                                total = 0

                            if show_progress and total > 0:
                                if tqdm is None:
                                    self.logger.warning(
                                        "Progress display requires tqdm: pip install fastrub[tqdm]"
                                    )
                                else:
                                    progress = tqdm(
                                        total=total,
                                        unit="B",
                                        unit_scale=True,
                                        desc="Downloading",
                                    )

                            async with aiofiles.open(temporary_path, "wb") as file:
                                async for chunk in response.aiter_bytes():
                                    await file.write(chunk)
                                    if progress is not None:
                                        progress.update(len(chunk))

                    os.replace(temporary_path, path)
                    return True

                except httpx2.HTTPStatusError as exc:
                    last_exception = exc
                    retryable = self._is_retryable_status(exc.response.status_code)
                    if not retryable or attempt >= retries:
                        self.logger.error("Download failed: %s", exc)
                        return False

                    wait_time = self._retry_delay(attempt, exc.response)
                    self.logger.warning(
                        "Download HTTP error (%s/%s): %s. Retrying in %.2fs",
                        attempt,
                        retries,
                        exc,
                        wait_time,
                    )
                    await asyncio.sleep(wait_time)

                except Exception as exc:
                    last_exception = exc
                    if not self._is_retryable_exception(exc) or attempt >= retries:
                        self.logger.error("Download failed: %s", exc)
                        return False

                    wait_time = self._retry_delay(attempt)
                    self.logger.warning(
                        "Download failed (%s/%s): %s. Retrying in %.2fs",
                        attempt,
                        retries,
                        exc,
                        wait_time,
                    )
                    await asyncio.sleep(wait_time)

                finally:
                    if progress is not None:
                        progress.close()

            if last_exception is not None:
                self.logger.error("Download failed after %s attempts: %s", retries, last_exception)
            return False

        finally:
            try:
                if os.path.exists(temporary_path):
                    os.remove(temporary_path)
            except OSError:
                self.logger.warning("Could not remove partial download: %s", temporary_path)

    # -------------------
    # Upload
    # -------------------
    async def upload(
        self,
        url: str,
        file_path: str | Path | bytes,
        file_name: str,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        max_retries: int | None = None,
    ) -> dict[str, Any]:
        self.logger.info("در حال آپلود فایل (httpx2 async stream)...")

        if not isinstance(chunk_size, int) or isinstance(chunk_size, bool) or chunk_size <= 0:
            raise ValueError("chunk_size must be a positive integer")

        await self._ensure_client()

        retries = self._resolve_retries(
            max_retries,
            self._core_client.max_retries_upload,
        )

        is_temp = False
        if isinstance(file_path, (bytes, bytearray)):
            temporary_file = tempfile.NamedTemporaryFile(delete=False)
            try:
                temporary_file.write(file_path)
            finally:
                temporary_file.close()
            file_path = temporary_file.name
            is_temp = True

        try:
            total_size = os.path.getsize(file_path)
            boundary = uuid.uuid4().hex
            header = (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="{file_name}"\r\n'
                f"Content-Type: application/octet-stream\r\n"
                f"\r\n"
            ).encode()
            footer = f"\r\n--{boundary}--\r\n".encode()
            content_length = len(header) + total_size + len(footer)
            last_exception: Exception | None = None

            for attempt in range(1, retries + 1):
                try:
                    async def body_stream():
                        yield header
                        progress = None

                        if show_progress:
                            if tqdm is None:
                                self.logger.warning(
                                    "Progress display requires tqdm: pip install fastrub[tqdm]"
                                )
                            else:
                                progress = tqdm(
                                    total=total_size,
                                    unit="B",
                                    unit_scale=True,
                                    desc="Uploading",
                                )

                        try:
                            async with aiofiles.open(file_path, "rb") as file:
                                while True:
                                    chunk = await file.read(chunk_size)
                                    if not chunk:
                                        break
                                    if progress is not None:
                                        progress.update(len(chunk))
                                    yield chunk
                        finally:
                            if progress is not None:
                                progress.close()

                        yield footer

                    async with self._rate_sem:
                        client = self._client
                        if client is None or client.is_closed:
                            raise RuntimeError("HTTP client is not available")

                        response = await client.post(
                            url,
                            content=body_stream(),
                            headers={
                                "Content-Type": f"multipart/form-data; boundary={boundary}",
                                "Content-Length": str(content_length),
                            },
                            timeout=None,
                        )

                    if self._is_retryable_status(response.status_code) and attempt < retries:
                        wait_time = self._retry_delay(attempt, response)
                        self.logger.warning(
                            "Upload HTTP error (%s/%s): %s. Retrying in %.2fs",
                            attempt,
                            retries,
                            response.status_code,
                            wait_time,
                        )
                        await asyncio.sleep(wait_time)
                        continue

                    if not response.is_success:
                        raise ServerRubikaError({
                            "status": "ERROR",
                            "detail": response.text,
                        })

                    try:
                        result = response.json()
                    except (ValueError, TypeError) as exc:
                        raise ServerRubikaError(
                            "Error Converting Upload Response To JSON"
                        ) from exc

                    if not isinstance(result, dict) or "data" not in result:
                        raise ServerRubikaError(result)

                    self.logger.info("آپلود با موفقیت انجام شد")
                    return result["data"]

                except Exception as exc:
                    if isinstance(exc, ServerRubikaError):
                        raise

                    if not self._is_retryable_exception(exc):
                        raise

                    last_exception = exc
                    if attempt >= retries:
                        break

                    wait_time = self._retry_delay(attempt)
                    self.logger.warning(
                        "Upload failed (%s/%s): %s. Retrying in %.2fs",
                        attempt,
                        retries,
                        exc,
                        wait_time,
                    )
                    await asyncio.sleep(wait_time)

            raise last_exception or RuntimeError("All upload retries failed")

        finally:
            if is_temp:
                try:
                    os.remove(file_path)
                except FileNotFoundError:
                    pass
