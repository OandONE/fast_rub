"""UtilityMethods: utils responsibilities for the Bot API Client."""

from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


class UtilityMethods:
    async def set_main_parse_mode(
        self: "Client",
        parse_mode: Literal['Markdown', 'HTML', 'Null', None]
    ) -> None:
        """setting parse mode main / تنظیم کردن مقدار اصلی پارس مود

    توجه :
    در صورت تغییر مارکدوان در کلاینت یا متود ست مین پارس مود , پارس مود همیشه روی آن حالت قرار میگیرد
    در صورتی که میخواهید از این حالت خارج شود و از ورودی های متود ها پیروی کند مقدار آن را در متود ست مین پارس مود برابر 'Null' کنید"""
        self.main_parse_mode = parse_mode

    async def start_dashboard(
        self: "Client",
        host: str = "127.0.0.1",
        port: int = 8080,
        backend: Literal["fastapi", "flask"] = "fastapi",
        path_prefix: str = "/dashboard",
    ) -> str:
        """راه‌اندازی داشبورد HTML آمار پیام‌ها

    داشبورد:
    http://{host}:{port}/dashboard
    جیسون خام:
    http://{host}:{port}/dashboard/api/stats?sort=count
    sort: count | today | title = count"""
        if not self.enable_stats or self.stats is None:
            raise RuntimeError(
                "برای استفاده از داشبورد، ابتدا `enable_stats=True` را در Client قرار دهید."
            )
        if self._dashboard_task is not None:
            self.logger.warning("داشبورد قبلاً اجرا شده است.")
            return f"http://{host}:{port}{path_prefix}"

        from ...utils.dashboard import Dashboard

        self._dashboard = Dashboard(
            client=self,
            host=host,
            port=port,
            backend=backend,
            path_prefix=path_prefix,
            logger=self.logger,
        )
        self._dashboard_task = asyncio.create_task(
            self._dashboard.start(),
            name="fastrub_dashboard",
        )
        url = f"http://{host}:{port}{path_prefix}"
        self.logger.info(f"داشبورد آمار در حال اجرا: {url}")
        return url

    async def start_admin(
        self: "Client",
        host: str = "127.0.0.1",
        port: int = 8081,
        backend: Literal["fastapi", "flask"] = "fastapi",
        path_prefix: str = "/admin",
        password: str | None = None,
        session_hours: float = 12.0,
    ) -> str:
        """راه‌اندازی پنل ادمین - لاگ لحظه‌ای، تنظیمات زنده، آمار و ابزارها با احراز هویت داخلی

    پنل:
    http://{host}:{port}/admin
    اگر password ندهید یک رمز قوی تصادفی ساخته و در کنسول چاپ می‌شود.
    پنل به تغییر تنظیمات و ارسال پیام می‌تواند دست بزند - فقط روی شبکهٔ مطمئن بازش کنید."""
        if self._admin_task is not None:
            self.logger.warning("پنل ادمین قبلاً اجرا شده است.")
            return f"http://{host}:{port}{path_prefix}"

        self._admin = AdminPanel(
            client=self,
            host=host,
            port=port,
            backend=backend,
            path_prefix=path_prefix,
            password=password,
            session_hours=session_hours,
            logger=self.logger,
        )
        self._admin_task = asyncio.create_task(
            self._admin.start(),
            name="fastrub_admin",
        )
        url = f"http://{host}:{port}{path_prefix}"
        self.logger.info(f"پنل ادمین در حال اجرا: {url}")
        return url

    async def version_botapi(self: "Client") -> str:
        """getting version botapi / گرفتن نسخه بات ای پی آی"""
        response = await self.network.request(
            url=self.main_url,
            type_send="GET",
            timeout=self.time_out
        )
        version = response.text
        return version

    def add_background_task(
        self: "Client",
        coro: Callable,
        *args,
        delay: float = 0.0,
        **kwargs
    ) -> asyncio.Task:
        """add background task / اضافه کردن تسک بک‌گراند"""
        return self._background.add(coro, *args, delay=delay, **kwargs)

    async def send_request(
        self: "Client",
        method: str,
        data_: dict[str, Any] | None = None
    ) -> dict:
        """ارسال درخواست ها / send request to methods with retry mechanism"""
        return await self.network.send_request(
            method=method,
            data=data_
        )

    send_requests = send_request

    def render(
        self: "Client",
        template: str | Path | FileOpen,
        auto_escape: bool = True,
        **kwargs
    ) -> tuple[str, list[dict[str, Any]]]:
        return self.template.render(
            template,
            auto_escape=auto_escape,
            **kwargs
        )

    @classmethod
    async def from_config(
        cls,
        config: str | dict[str, Any]
    ):
        """ساخت Client از دیکشنری یا فایل JSON."""
        if isinstance(config, str):
            async with aiofiles.open(config, "r") as f:
                content = await f.read()
                config = json.loads(content)

        if not isinstance(config, dict):
            raise TypeError("config باید مسیر فایل JSON یا یک دیکشنری باشد")

        config = dict(config)
        if isinstance(config.get("name_session"), dict):
            config["name_session"] = SessionConfig(**config["name_session"])

        config_types = {
            "network_config": NetworkConfig,
            "logging_config": LoggingConfig,
            "polling_config": PollingConfig,
            "message_config": MessageConfig,
            "storage_config": StorageConfig,
            "stats_config": StatsConfig,
        }
        for key, config_type in config_types.items():
            value = config.get(key)
            if isinstance(value, dict):
                config[key] = config_type(**value)

        wait_values = config.get("wait_config")
        if isinstance(wait_values, dict):
            wait_values = dict(wait_values)
            manager_values = wait_values.get("wait_manager")
            if isinstance(manager_values, dict):
                wait_values["wait_manager"] = WaitManager(**manager_values)
            config["wait_config"] = WaitConfig(**wait_values)

        return cls(**config) # type: ignore
        
    # endregion

    # ═══════════════════════════════════
    # region 🔍 Get Message | گرفتن پیام
    # ═══════════════════════════════════
