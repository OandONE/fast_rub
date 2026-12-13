"""WebhookMethods: webhooks responsibilities for the Bot API Client."""

from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


class WebhookMethods:
    async def set_endpoint(
        self: "Client",
        url: str,
        type: Literal[
            "ReceiveUpdate", "GetSelectionItem",
            "ReceiveInlineMessage", "ReceiveQuery",
            "SearchSelectionItems"
        ]
    ) -> props:
        """set endpoint url / تنظیم ادرس اند پوینت"""
        self.logger.debug("set_endpoint called")
        result = await self.network.send_request(
            "updateBotEndpoints",
            {
                "url": url,
                "type": type
            }
        )
        return props(result)

    update_end_point = set_endpoint
    update_endpoint = set_endpoint

    async def setup_webhooks(self: "Client"):
        """خودکار Endpointها رو به روبیکا معرفی می‌کنه (فراخوانی توسط کاربر)"""
        if not self._webhook_server:
            raise RuntimeError("Webhook Server تنظیم نشده. اول webhook=WebhookConfig(...) رو به Client بده.")

        base = self._webhook_server.config.url.rstrip("/")
        prefix = self._webhook_server.config.path_prefix
        
        if self._webhook_server.config.use_token_in_url:
            token = self.token
            endpoints = {
                "ReceiveUpdate": f"{base}{prefix}/message/{token}",
                "ReceiveInlineMessage": f"{base}{prefix}/inline/{token}",
            }
        else:
            endpoints = {
                "ReceiveUpdate": f"{base}{prefix}/message",
                "ReceiveInlineMessage": f"{base}{prefix}/inline",
            }
        
        for endpoint_type, url in endpoints.items():
            await self.update_endpoint(url, endpoint_type) # type: ignore

    # endregion
