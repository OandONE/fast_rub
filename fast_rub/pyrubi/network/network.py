"""
pyrubi network layer - completely standalone, no inheritance from Fast Rub.
Uses httpx2, with retry, rate limiting, and structured logging
"""
from __future__ import annotations
import asyncio
import json
import logging
import os
from typing import Any, TYPE_CHECKING, cast
import aiofiles
import httpx2
try:
    from tqdm.asyncio import tqdm
except ImportError:
    tqdm = None
from ..utils import Utils, Configs
from ...utils import Utils as UtilsFastRub
from ...exceptions.pyrubi import PyrubiUploadError, PyrubiDownloadError
from .helper import Helper
if TYPE_CHECKING:
    from ..client.client import Client

class Network:
    def __init__(
        self,
        client: 'Client',
        *,
        max_retries: int = 5,
        rate_limit: int = 20,
        logger: logging.Logger | None = None,
        max_retries_upload: int | None = None,
        max_retries_download: int | None = None
    ) -> None:
        self.client = client
        self.session_data = client.session_data
        self.crypto = client.crypto
        self.platform = client.platform
        self.api_version = client.api_version
        self.time_out = client.time_out
        self.show_progress_bar = client.show_progress_bar
        self.max_retries_upload = max_retries_upload or max_retries
        self.max_retries_download = max_retries_download or max_retries
        self.proxy: str | None = None
        if client.proxy:
            if isinstance(client.proxy, dict):
                self.proxy = client.proxy.get('http') or client.proxy.get('https') or list(client.proxy.values())[0]
            else:
                self.proxy = client.proxy
            if self.proxy:
                os.environ['HTTP_PROXY'] = self.proxy
                os.environ['HTTPS_PROXY'] = self.proxy
                os.environ['ALL_PROXY'] = self.proxy
        self._client: httpx2.AsyncClient | None = None
        self._client_lock = asyncio.Lock()
        self.max_retries = max_retries
        self._rate_sem = asyncio.Semaphore(rate_limit)
        self.logger = logger or logging.getLogger('pyrubi.network')
        self._closed = False
        self._configs = Configs()

    async def _get_client(self) -> httpx2.AsyncClient:
        # Serialize client creation and shutdown so a request cannot recreate
        # the HTTP client after this Network instance has been closed
        async with self._client_lock:
            if self._closed:
                raise RuntimeError("Pyrubi Network is closed")

            if self._client is None or self._client.is_closed:
                self._client = httpx2.AsyncClient(
                    timeout=httpx2.Timeout(
                        connect=10.0,
                        read=float(self.time_out),
                        write=10.0,
                        pool=10.0,
                    ),
                    limits=httpx2.Limits(
                        max_connections=100,
                        max_keepalive_connections=20,
                    ),
                    http1=True,
                    proxy=self.proxy,
                )

            return self._client

    async def close(self) -> None:
        """Permanently close this Network instance and its HTTP client."""
        async with self._client_lock:
            if self._closed:
                return

            self._closed = True
            client, self._client = self._client, None

        if client is not None and not client.is_closed:
            await client.aclose()

    async def get_url_content(self, url: str) -> bytes:
        """Fetch raw URL content using the managed HTTP client"""
        client = await self._get_client()
        async with self._rate_sem:
            response = await client.get(url)
        response.raise_for_status()
        return response.content

    async def request(self, method: str, input: dict[str, Any] | None=None, tmp_session: bool=False, attempt: int=0, max_attempt: int=2) -> dict[str, Any]:
        """
        Encrypt + send request to the Rubika API.
        Signature matches the original pyrubi network for drop‑in compatibility.
        """
        if input is None:
            input = {}
        input = UtilsFastRub.clean_dict(input)

        # Pyrubi uses GUIDs, not Bot API chat IDs. Validate all GUID-shaped
        # fields through Pyrubi's own utility before sending the request
        if self.client.config.validate_chat_id:
            def validate_guid_fields(value: Any, field_name: str = "") -> None:
                if isinstance(value, dict):
                    for key, nested_value in value.items():
                        validate_guid_fields(nested_value, str(key))
                elif isinstance(value, list):
                    if field_name.endswith("_guids"):
                        for guid in value:
                            if guid is not None:
                                Utils.check_guid_raise(guid)
                    else:
                        for nested_value in value:
                            validate_guid_fields(nested_value, field_name)
                elif field_name.endswith("_guid") and value is not None:
                    Utils.check_guid_raise(value)

            validate_guid_fields(input)

        url = Helper.get_api_server()
        platform = self.platform.lower()
        api_version = self.api_version
        if platform in ('rubx', 'rubikax'):
            client = dict(self._configs.clients['android'])
            client['package'] = 'ir.rubx.bapp'
        elif platform == 'android':
            client = dict(self._configs.clients['android'])
        else:
            client = dict(self._configs.clients['web'])
        auth_key = 'tmp_session' if tmp_session else 'auth'
        auth_value = self.crypto.auth if tmp_session else self.crypto.changeAuthType(self.session_data['auth']) if api_version > 5 else self.session_data['auth']
        payload = {'api_version': str(api_version), auth_key: auth_value, 'data_enc': self.crypto.encrypt(json.dumps({'method': method, 'input': input, 'client': client}))}
        headers = {'Referer': 'https://web.rubika.ir/', 'Content-Type': 'application/json; charset=utf-8', 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)'}
        if not tmp_session and api_version > 5:
            payload['sign'] = self.crypto.makeSignFromData(payload['data_enc'])
        payload = await self.client._trigger_before_send_request(method='POST', data=cast(dict[str, Any], payload), url=url, api_method=method)
        client = await self._get_client()
        last_exc: Exception | None = None
        for retry in range(attempt, max_attempt + 1):
            try:
                async with self._rate_sem:
                    resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                body = resp.json()
                decrypted = self.crypto.decrypt(body['data_enc'])
                result = json.loads(decrypted)
                if result['status'] == 'OK':
                    data = result['data']
                    if tmp_session:
                        data['tmp_session'] = self.crypto.auth
                    await self.client._trigger_after_send_request(method='POST', data=cast(dict[str, Any], payload), url=url, api_method=method, result=data)
                    return data
                Utils.raise_error(result)
            except (httpx2.RequestError, httpx2.HTTPStatusError, ValueError) as exc:
                # Match BotConfig.retry_on_timeout semantics for transport/timeouts
                if isinstance(exc, (httpx2.ReadError, httpx2.ConnectError, httpx2.TimeoutException)) and not self.client.config.retry_on_timeout:
                    raise
                last_exc = exc
                self.logger.warning('Request attempt %d/%d failed: %s', retry + 1, max_attempt, exc)
                if retry >= max_attempt:
                    break
                await asyncio.sleep(1.0)
        raise httpx2.NetworkError(f'Request failed after {max_attempt} attempts') from last_exc

    async def upload(self, file: str | bytes, file_name: str | None=None, chunk_size: int=131072, show_progress_bar: bool=False, max_attempts: int | None=None) -> dict[str, Any] | None:
        """
        Upload a file to the Rubika CDN. Replaces the old aiohttp-based upload.
        """
        if isinstance(file, str):
            if Utils.checkLink(url=file):
                client = await self._get_client()
                resp = await client.get(file)
                resp.raise_for_status()
                file_bytes: bytes = resp.content
                mime = Utils.getMimeFromByte(file_bytes)
                file_name = file_name or Utils.generateFileName(mime=mime)
                file = file_bytes
            else:
                file_name = file_name or file
                async with aiofiles.open(file, 'rb') as fh:
                    file = await fh.read()
                mime = Utils.getMimeFromByte(file)
        elif isinstance(file, bytes):
            mime = Utils.getMimeFromByte(file)
            file_name = file_name or Utils.generateFileName(mime=mime)
        else:
            raise FileNotFoundError('Enter a valid path, url, or bytes.')
        max_attempts = max_attempts or self.max_retries_upload
        for attempt in range(max_attempts):
            try:
                slot = await self.client.request_send_file(file_name=file_name, mime=mime, size=len(file))
                total_parts = (len(file) + chunk_size - 1) // chunk_size
                base_headers = {'auth': self.session_data['auth'], 'access-hash-send': slot['access_hash_send'], 'file-id': slot['id']}
                pbar = None
                if not self.show_progress_bar is None:
                    show_progress_bar = self.show_progress_bar
                if show_progress_bar and attempt == max_attempts - 1:
                    if tqdm is None:
                        print("The tqdm library is not installed! for install: 'pip install fastrub[tqdm]' or 'pip install tqdm'")
                        pbar = None
                    else:
                        pbar = tqdm(desc=f'Uploading {file_name}', total=len(file), unit='B', unit_scale=True, unit_divisor=1024)
                client = await self._get_client()
                upload_url = slot['upload_url']
                for part_number in range(1, total_parts + 1):
                    start = (part_number - 1) * chunk_size
                    end = min(start + chunk_size, len(file))
                    chunk = file[start:end]
                    headers = base_headers.copy()
                    headers['chunk-size'] = str(end - start)
                    headers['part-number'] = str(part_number)
                    headers['total-part'] = str(total_parts)
                    resp = await client.post(upload_url, content=chunk, headers=headers)
                    if pbar:
                        pbar.update(len(chunk))
                    if resp.status_code != 200:
                        if pbar:
                            pbar.close()
                        raise PyrubiUploadError(f'Upload failed with status code {resp.status_code}')
                    if part_number == total_parts:
                        result = resp.json()
                        if pbar:
                            pbar.close()
                        if not result.get('data'):
                            raise PyrubiUploadError('Upload response missing data')
                        return {
                            **slot,
                            "file": file,
                            "access_hash_rec": result["data"]["access_hash_rec"],
                            "file_name": file_name,
                            "mime": mime,
                            "size": len(file),
                        }
                if pbar:
                    pbar.close()
                return None
            except Exception as exc:
                self.logger.warning('Upload attempt %d/%d failed: %s', attempt + 1, max_attempts, exc)
                if attempt >= max_attempts - 1:
                    if isinstance(exc, PyrubiUploadError):
                        raise
                    raise PyrubiUploadError(
                        f'Failed to upload the file after {max_attempts} attempts!'
                    ) from exc
                await asyncio.sleep(1.0)
        return None

    async def download(self, access_hash_rec: str, file_id: str, dc_id: str, size: int, file_name: str, chunk_size: int=262143, max_attempts: int | None=None, show_progress_bar: bool=False) -> bytes | None:
        """
        Download a file from the Rubika CDN.  Replaces the old aiohttp‑based download.
        """
        url = f'https://messenger{dc_id}.iranlms.ir/GetFile.ashx'
        headers = {'auth': self.session_data['auth'], 'access-hash-rec': access_hash_rec, 'dc-id': dc_id, 'file-id': file_id, 'Host': f'messenger{dc_id}.iranlms.ir', 'client-app-name': 'Main', 'client-app-version': '3.5.7', 'client-package': 'app.rbmain.a', 'client-platform': 'Android', 'Connection': 'Keep-Alive', 'Content-Type': 'application/json', 'User-Agent': 'okhttp/3.12.1'}
        pbar = None
        if not self.show_progress_bar is None:
            show_progress_bar = self.show_progress_bar
        if show_progress_bar:
            if tqdm is None:
                print("The tqdm library is not installed! for install: 'pip install fastrub[tqdm]' or 'pip install tqdm'")
                pbar = None
            else:
                pbar = tqdm(desc=f'Downloading {file_name}', total=size, unit='B', unit_scale=True, unit_divisor=1024)
        max_attempts = max_attempts or self.max_retries_download
        try:
            client = await self._get_client()
            for retry in range(max_attempts):
                # A failed attempt must never contaminate the next one
                data = bytearray()
                try:
                    async with client.stream('POST', url, headers=headers) as resp:
                        resp.raise_for_status()
                        async for chunk in resp.aiter_bytes(chunk_size):
                            if not chunk:
                                continue
                            remaining = size - len(data)
                            accepted_chunk = chunk[:remaining] if remaining > 0 else b''
                            data.extend(accepted_chunk)
                            if pbar and accepted_chunk:
                                pbar.update(len(accepted_chunk))
                            if len(data) >= size:
                                return bytes(data[:size])

                    if len(data) < size:
                        raise IOError(
                            f'Incomplete download: received {len(data)} of {size} bytes.'
                        )
                    return bytes(data[:size]) if data else None
                except Exception as exc:
                    self.logger.warning(
                        'Download attempt %d/%d failed: %s', retry + 1, max_attempts, exc
                    )
                    if retry >= max_attempts - 1:
                        raise PyrubiDownloadError('Failed to download the file!') from exc
                    if pbar:
                        pbar.reset(total=size)
                    await asyncio.sleep(1.0)
            return None
        finally:
            if pbar:
                pbar.close()
