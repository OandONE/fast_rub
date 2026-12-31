"""Main Bot API Client composed from focused mixins."""

from weakref import WeakValueDictionary

from ._common import *  # noqa: F403
from .chats import ChatMethods
from .files import FileMethods
from .handlers import HandlerMethods
from .internal import InternalMethods
from .lifecycle import LifecycleMethods
from .messages import MessageMethods
from .updates import UpdateMethods
from .utils import UtilityMethods
from .webhooks import WebhookMethods


class Client(
    LifecycleMethods,
    InternalMethods,
    ChatMethods,
    FileMethods,
    MessageMethods,
    HandlerMethods,
    UpdateMethods,
    UtilityMethods,
    WebhookMethods
):
    """
    Client is the main interface of fast_rub for interacting with the Rubika Bot API.

    کلاس Client هستهٔ اصلی کتابخانه fast_rub است و تمام ارتباطات با Bot API روبیکا
    از طریق این کلاس انجام می‌شود.

    مسئولیت‌های اصلی:
    - مدیریت سشن، توکن و تنظیمات اولیه ربات
    - ارسال پیام، فایل، رسانه، نظرسنجی و سایر انواع محتوا
    - دریافت آپدیت‌ها (پیام، دکمه)
    - مدیریت هندلرها و توزیع آپدیت‌ها
    - کنترل لاگ‌ها، تایم‌اوت، پراکسی و retry

    این کلاس هم به صورت async و هم sync قابل استفاده است.
    بیشتر متدها به صورت async پیاده‌سازی شده‌اند اما با استفاده از

    مدل دریافت آپدیت‌ها:
    - on_message():
        دریافت پیام‌های جدید با polling
    - on_message_updates():
        دریافت پیام‌ها از طریق fast_rub webhook
    - on_button():
        دریافت کلیک‌های دکمه (Inline Keyboard)

    فعال یا غیرفعال بودن هر نوع آپدیت با فلگ‌های داخلی مشخص می‌شود
    و در صورت ثبت نشدن هندلر مناسب، اجرای کلاینت متوقف خواهد شد.

    Parameters
    ----------
    name_session : str | SessionConfig
        نام سشن؛ با دریافت str یک SessionConfig به‌صورت خودکار ساخته می‌شود

    token : Optional[str]
        توکن ربات (در صورت نبود، از فایل سشن خوانده می‌شود)

    user_agent : Optional[str]
        مقدار User-Agent برای درخواست‌های HTTP

    time_out : float = 60.0
        تایم‌اوت درخواست‌ها (بر حسب ثانیه)

    display_welcome : bool = False
        نمایش پیام خوش‌آمدگویی هنگام شروع

    save_logs : Optional[bool]
        ذخیره لاگ‌ها در فایل

    view_logs : Optional[bool]
        نمایش لاگ‌ها در کنسول

    proxy : Optional[str]
        پراکسی برای ارتباطات شبکه

    main_parse_mode : Literal['Markdown', 'HTML', 'Null', None] = "Null"
        پارس مود پیش‌فرض پیام‌ها
        اگر مقدار 'Null' باشد، پارس مود هر متد به صورت جداگانه اعمال می‌شود

    base_urls : list = [
            "https://botapi.rubika.ir/", # "https://messengerg2b1.iranlms.ir/"
        ]
        لیست آدرس های اصلی برای ارسال درخواست

    max_retries : int = 5
        حداکثر تعداد تلاش مجدد در خطاهای شبکه

    show_progress: Optional[bool]
        نمایش لاگ های ارسال انواع فایل 
    
    keeper_messages_ram: int = 5_000
        تعداد پیام ها برای ذخیره شدن در لیست از سمت پروسس های گرفتن پیام ها برای متود گت مسیج در رم
    
    keeper_messages_db: int = 0
        تعداد پیام ها برای ذخیره شدن در لیست از سمت پروسس های گرفتن پیام ها برای متود گت مسیج در دیتابیس
    
    logger: logging.Logger | None = None
        لاگر اختصاصی برای لاگ های فست روب
    
    offset_id: Optional[str] = None
        آفست آیدی برای گرفتن پیام های پولینگ
    
    save_offset_id: bool = True
        ذخیره شدن آفست آیدی در دیتابیس
    
    wait_manager: Optional[WaitManager] = None
        مدیریت ایستادن بین ارسال درخواست ها
    
    defult_wait: Optional[float] = None
        مقدار پیشفرض ایستادن بین درخواست ها
    
    webhook: Optional[WebhookConfig] = None
        تنظیمات وبهوک

    auto_failover: AutoFailoverConfig | None = None
        Failover timing settings; enable handlers with @bot.failover_on_message(). / تنظیمات زمانی؛ فعال‌سازی با دکوراتور اختصاصی.
    
    poll_interval: float = 0.0
        زمان ایستادن بین گرفتن پیام ها
    
    drop_pending_updates: bool = True
        نادیده گرفتن آپدیت‌های معوق فقط هنگام شروع هر اجرای Polling

    max_update_age: float | None = None
        حداکثر عمر آپدیت Polling به ثانیه؛ پیش‌فرض بدون محدودیت است

    ssl_verify: bool = True
        احراز هویت SSL
    
    cache: Cache | None = None
        کلاس کش برای مدیریت کش
    
    max_retries_upload: int | None
        حداکثر تلاش برای آپلود فایل
    
    max_retries_download: int | None
        حداکثر تلاش برای دانلود فایل
    
    config: BotConfig | None
        کانفیگ تنظیمات اختصاصی ربات
    
    enable_stats: bool = False
        آمار در پنل HTML
    
    stats_db_path: str | None = None
        دیتابیس آمار

    dry_run: bool = False
        حالت شبیه‌سازی (Dry Run) - ربات بدون توکن واقعی و بدون اینترنت اجرا می‌شود.
        آپدیت‌ها را با bot.mock.receive_text(...) شبیه‌سازی کنید؛
        همهٔ ارسال‌های ربات در bot.mock.sent و همهٔ درخواست‌ها در bot.mock.requests ثبت می‌شوند.
    
    network_limits: httpx2.Limits | None = None
        لیمیت نتورک برای ارسال درخواست ها
        در صورت تنظیم نشدن به صورت پیشفرض بهترین انتخاب برای ربات های بزرگ تنظیم میشود
    
    default_disable_notification: bool | None = None
        غیرفعال کردن اعلان به صورت پیشفرض
    
    network_rate_limit: int = 20
        محدودیت تعداد تسک همزمان در شبکه(نتورک)
    
    error_reporting: Literal["auto", "full", "quiet"] = "auto"
        نحوه گزارش ارور

    Configuration groups (keyword-only)
    ------------------------------------
    network_config, logging_config, polling_config, message_config,
    storage_config, stats_config, transfer_config, wait_config
        کانفیگ‌های گروهی؛ در صورت ارائه هر کانفیگ، مقادیر همان گروه از آن
        خوانده می‌شوند و مقادیر متناظر قدیمی نادیده گرفته می‌شوند.

    ورودی‌های قدیمی برای سازگاری حفظ شده‌اند.
    """
    # ═══════════════════════════════════
    # region 🚀 Start & Stop | شروع و توقف
    # ═══════════════════════════════════
    def __init__(
        self,
        name_session: str | SessionConfig,
        token: str | None = None,
        user_agent: str | None = None,
        time_out: float = 60.0,
        display_welcome: bool = False,
        save_logs: bool | None = None,
        view_logs: bool | None = None,
        proxy: str | None = None,
        main_parse_mode: Literal['Markdown', 'HTML', "Null", None] = "Null",
        base_urls: list = [
            "https://botapi.rubika.ir/",
            # "https://messengerg2b1.iranlms.ir/"
        ],
        max_retries: int = 5,
        show_progress: bool | None = None,
        keeper_messages_ram: int = 5_000,
        keeper_messages_db: int = 0,
        logger: logging.Logger | None = None,
        offset_id: str | None = None,
        save_offset_id: bool = True,
        wait_manager: WaitManager | None = None,
        defult_wait: float | None = None,
        webhook: WebhookConfig | None = None,
        poll_interval: float = 0.0,
        ssl_verify: bool = True,
        cache: Cache | None = None,
        max_retries_upload: int | None = None,
        max_retries_download: int | None = None,
        config: BotConfig | None = None,
        enable_stats: bool = False,
        stats_db_path: str | None = None,
        dry_run: bool = False,
        network_limits: httpx2.Limits | None = None,
        default_disable_notification: bool | None = None,
        auto_failover: AutoFailoverConfig | None = None,
        network_rate_limit: int = 20,
        error_reporting: Literal["auto", "full", "quiet"] = "auto",
        *,
        drop_pending_updates: bool = True,
        max_update_age: float | None = None,
        network_config: NetworkConfig | None = None,
        logging_config: LoggingConfig | None = None,
        polling_config: PollingConfig | None = None,
        message_config: MessageConfig | None = None,
        storage_config: StorageConfig | None = None,
        stats_config: StatsConfig | None = None,
        wait_config: WaitConfig | None = None,
    ):
        """Create a client / ساخت کلاینت ربات"""
        if isinstance(name_session, SessionConfig):
            if token is not None:
                raise TypeError(
                    "وقتی name_session از نوع SessionConfig است، token را داخل همان کانفیگ قرار دهید"
                )
            session_settings = name_session
        elif isinstance(name_session, str):
            session_settings = SessionConfig(name_session=name_session, token=token)
        else:
            raise TypeError("name_session باید از نوع str یا SessionConfig باشد")

        network_settings = _select_config(
            network_config,
            NetworkConfig(
                user_agent=user_agent,
                time_out=time_out,
                proxy=proxy,
                base_urls=base_urls,
                max_retries=max_retries,
                ssl_verify=ssl_verify,
                network_limits=network_limits,
                network_rate_limit=network_rate_limit,
                max_retries_upload=max_retries_upload,
                max_retries_download=max_retries_download,
            ),
            "network_config",
        )
        logging_settings = _select_config(
            logging_config,
            LoggingConfig(
                save_logs=save_logs, view_logs=view_logs,
                logger=logger, error_reporting=error_reporting,
            ),
            "logging_config",
        )
        polling_settings = _select_config(
            polling_config,
            PollingConfig() if polling_config is not None else PollingConfig(
                poll_interval=poll_interval,
                offset_id=offset_id,
                save_offset_id=save_offset_id,
                drop_pending_updates=drop_pending_updates,
                max_update_age=max_update_age,
            ),
            "polling_config",
        )
        message_settings = _select_config(
            message_config,
            MessageConfig(
                main_parse_mode=main_parse_mode,
                default_disable_notification=default_disable_notification,
            ),
            "message_config",
        )
        storage_settings = _select_config(
            storage_config,
            StorageConfig(
                keeper_messages_ram=keeper_messages_ram,
                keeper_messages_db=keeper_messages_db,
            ),
            "storage_config",
        )
        stats_settings = _select_config(
            stats_config,
            StatsConfig(enable_stats=enable_stats, stats_db_path=stats_db_path),
            "stats_config",
        )
        wait_settings = _select_config(
            wait_config,
            WaitConfig(wait_manager=wait_manager, defult_wait=defult_wait),
            "wait_config",
        )

        self.session_config = session_settings
        self.network_config = network_settings
        self.logging_config = logging_settings
        self.polling_config = polling_settings
        self.message_config = message_settings
        self.storage_config = storage_settings
        self.stats_config = stats_settings
        self.wait_config = wait_settings

        self.name_session = session_settings.name_session
        self.token = session_settings.token
        self.save_logs = logging_settings.save_logs
        self.view_logs = logging_settings.view_logs
        self.display_welcome = display_welcome
        self.time_out = network_settings.time_out
        self.user_agent = network_settings.user_agent
        self.proxy = network_settings.proxy
        self.show_progress = show_progress
        self.main_parse_mode: Literal['Markdown', 'HTML', 'Null', None] = message_settings.main_parse_mode
        self.max_retries = network_settings.max_retries
        self.max_retries_upload = network_settings.max_retries_upload
        self.max_retries_download = network_settings.max_retries_download
        self.keeper_messages_ram = storage_settings.keeper_messages_ram
        self.base_urls: list[str] = network_settings.base_urls
        self.offset_id = polling_settings.offset_id
        self.save_offset_id = polling_settings.save_offset_id
        self.drop_pending_updates = polling_settings.drop_pending_updates
        self.max_update_age = polling_settings.max_update_age
        self.keeper_messages_db = storage_settings.keeper_messages_db
        self.wait_manager = wait_settings.wait_manager
        self.defult_wait = wait_settings.defult_wait
        from ..conversation import ConversationManager
        self._conversation_manager = ConversationManager()
        self._cache = cache
        self.webhook = webhook
        self.auto_failover = auto_failover
        self._auto_failover_defaults = {
            "check_interval": 5.0,
            "failure_timeout": 15.0,
            "recovery_successes": 5,
        }
        # Keep a lock only while a delivery or a waiter holds a reference to it
        self._auto_failover_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
        self._auto_failover_pipeline_keys: set[str] = set()
        self._auto_failover_pipeline_order = deque()
        self._auto_failover_conversation_keys: set[str] = set()
        self._auto_failover_conversation_order = deque()
        self._auto_failover_polling_failure_since: float | None = None
        self.poll_interval = polling_settings.poll_interval
        self.ssl_verify = network_settings.ssl_verify
        self.state = {}
        self.template = TemplateEngine(self)
        self._on_ready_handlers = []
        self._on_start_handlers = []
        self._on_error_handlers = []
        self._on_run_handlers = []
        self._on_live_handlers = []
        self._on_shutdown_handlers = []
        self._on_closed_handlers = []
        self._before_run_handlers = []
        self._after_run_handlers = []
        self._message_handlers_polling = []
        self._message_handlers_failover = []
        self._button_handlers = []
        self._button_handlers_url = []
        self._webhook_handlers_url = []
        self._edit_handlers = []
        self._edit_handlers_ = []
        self._message_handlers_webhook = []
        self._before_send_handlers = []
        self._before_send_request_handlers = []
        self._after_send_request_handlers = []
        self._after_send_handlers = []
        self._loaded_plugins = []
        self._log_handlers = []
        self._is_started = False
        self._is_starting = False
        self.config = config or BotConfig()
        self.enable_stats = stats_settings.enable_stats
        self.stats_db_path = stats_settings.stats_db_path
        self.stats: StatsTracker | None = None
        self._dashboard: "Dashboard | None" = None
        self._dashboard_task: asyncio.Task | None = None
        self._admin: AdminPanel | None = None
        self._admin_task: asyncio.Task | None = None
        self.dry_run = dry_run
        self.network_limits = network_settings.network_limits
        self._pending_tasks: set[asyncio.Task] = set()
        self.default_disable_notification = message_settings.default_disable_notification
        self.network_rate_limit = network_settings.network_rate_limit
        self.error_reporting = logging_settings.error_reporting
        self._error_report_state: dict[str, dict[str, Any]] = {}
        self._error_hint_shown = False
        if logging_settings.logger is not None:
            self.logger = logging_settings.logger
        else:
            self.logger = logging.getLogger("fast_rub")
        self.mock: MockNetwork = MockNetwork(client=self, logger=self.logger)


wrap_all_async_methods(Client)
