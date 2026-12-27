import re
import time
import asyncio
from collections import defaultdict, deque
from enum import Enum

from ..core.async_sync import wrap_all_async_methods


class SpamViolation(Enum):
    """انواع تخلفات اسپم"""
    FLOOD = "flood"              # پیام پشت سر هم
    RATE_LIMIT = "rate_limit"    # تعداد بیش از حد
    DUPLICATE = "duplicate"      # پیام تکراری
    LONG_MESSAGE = "long_msg"    # پیام خیلی طولانی
    LINK_SPAM = "link_spam"      # لینک اسپم
    MENTION_SPAM = "mention_spam"  # منشن اسپم
    BOT_SPAM = "bot_spam"       # دستورات ربات


class AntiSpamRule:
    """یه قانون ضد اسپم"""
    def __init__(self, violation: SpamViolation, max_count: int, window: float, mute_duration: float):
        self.violation = violation
        self.max_count = max_count
        self.window = window
        self.mute_duration = mute_duration


class AntiSpam:
    """
    سیستم ضد اسپم پیشرفته برای ربات‌های روبیکا.

    ویژگی‌ها:
    - تشخیص Flood (پیام پشت سر هم)
    - تشخیص Rate Limit (تعداد بیش از حد)
    - تشخیص پیام تکراری
    - تشخیص پیام طولانی
    - تشخیص لینک و منشن اسپم
    - سکوت خودکار با مدت زمان قابل تنظیم
    - پشتیبانی از گروه و پی‌وی
    - پاکسازی خودکار حافظه
    - قابلیت افزودن قوانین سفارشی
    """
    RUBIKA_LINK = re.compile(r"rubika\.ir/[^\s]+")
    USERNAME = re.compile(r"@[a-zA-Z0-9_]{4,32}")
    MENTION = re.compile(r"\[([^\]]+)\]\(u[a-zA-Z0-9]+\)")

    def __init__(
        self,
        flood_max: int = 3,
        flood_window: float = 2.0,
        rate_max: int = 5,
        rate_window: float = 10.0,
        duplicate_window: float = 30.0,
        max_message_length: int = 2000,
        link_max: int = 3,
        link_window: float = 60.0,
        mention_max: int = 5,
        mention_window: float = 60.0,
        
        mute_duration: float = 60.0,
        auto_clear_interval: int = 30,
    ):
        self.rules: list[AntiSpamRule] = [
            AntiSpamRule(SpamViolation.FLOOD, flood_max, flood_window, mute_duration),
            AntiSpamRule(SpamViolation.RATE_LIMIT, rate_max, rate_window, mute_duration),
            AntiSpamRule(SpamViolation.LINK_SPAM, link_max, link_window, mute_duration),
            AntiSpamRule(SpamViolation.MENTION_SPAM, mention_max, mention_window, mute_duration),
        ]
        
        self.duplicate_window = duplicate_window
        self.max_message_length = max_message_length
        self.mute_duration = mute_duration
        
        history_size = max(flood_max, rate_max, link_max, mention_max)
        self._messages: dict[str, deque] = defaultdict(lambda: deque(maxlen=history_size))
        # Keep the text of recent messages so LINK/MENTION rules can count
        # links and mentions that were actually sent in the window.
        self._texts: dict[str, deque] = defaultdict(lambda: deque(maxlen=history_size))
        self._muted: dict[str, float] = {}
        self._last_messages: dict[str, tuple[float, str]] = {}
        
        self._auto_clear_task: asyncio.Task | None = None
        self._auto_clear_interval = auto_clear_interval
    
    def add_rule(self, rule: AntiSpamRule):
        """افزودن قانون سفارشی"""
        self.rules.append(rule)
    
    def remove_rule(self, violation: SpamViolation):
        """حذف یه قانون"""
        self.rules = [r for r in self.rules if r.violation != violation]
    
    def check(
        self,
        chat_id: str,
        user_id: str,
        message: str,
        is_private: bool = False
    ) -> tuple[bool, str | None, SpamViolation | None]:
        """
        بررسی اسپم بودن پیام.
        
        Args:
            chat_id: آیدی چت
            user_id: آیدی کاربر (برای پی‌وی همون chat_id)
            message: متن پیام
            is_private: آیا پی‌وی هست؟
            
        Returns:
            (is_spam, reason, violation_type)
        """
        now = time.time()
        if not isinstance(message, str):
            message = "" if message is None else str(message)
        key = f"{chat_id}:{user_id}" if not is_private else f"private:{chat_id}"

        if key in self._muted:
            if now < self._muted[key]:
                remaining = int(self._muted[key] - now)
                return True, f"⏳ {remaining} ثانیه دیگر سکوت هستید.", None
            del self._muted[key]
        
        if len(message) > self.max_message_length:
            self._mute(key, now, self.mute_duration)
            return True, f"📏 پیام بیش از حد طولانی است ({self.max_message_length} کاراکتر).", SpamViolation.LONG_MESSAGE
        
        if message and key in self._last_messages:
            last_time, last_msg = self._last_messages[key]
            if now - last_time <= self.duplicate_window and last_msg == message:
                return True, "🔄 پیام تکراری.", SpamViolation.DUPLICATE
        
        self._messages[key].append(now)
        self._texts[key].append((now, message))
        self._last_messages[key] = (now, message)
        
        for rule in self.rules:
            count = self._count_violations(key, rule)
            if count >= rule.max_count:
                self._mute(key, now, rule.mute_duration)
                reason = self._get_reason(rule)
                return True, reason, rule.violation
        
        return False, None, None
    
    def _count_violations(self, key: str, rule: AntiSpamRule) -> int:
        """شمارش تخلفات یه قانون خاص"""
        now = time.time()

        if rule.violation in (SpamViolation.FLOOD, SpamViolation.RATE_LIMIT):
            return sum(1 for t in self._messages[key] if now - t <= rule.window)

        elif rule.violation == SpamViolation.LINK_SPAM:
            return sum(
                len(self.RUBIKA_LINK.findall(text))
                for timestamp, text in self._texts.get(key, ())
                if now - timestamp <= rule.window
            )

        elif rule.violation == SpamViolation.MENTION_SPAM:
            return sum(
                len(self.MENTION.findall(text)) + len(self.USERNAME.findall(text))
                for timestamp, text in self._texts.get(key, ())
                if now - timestamp <= rule.window
            )

        return 0
    
    def _mute(self, key: str, now: float, duration: float):
        """سکوت کردن کاربر"""
        self._muted[key] = now + duration
    
    def _get_reason(self, rule: AntiSpamRule) -> str:
        """دریافت پیام مناسب برای هر تخلف"""
        reasons = {
            SpamViolation.FLOOD: f"⚡ ارسال سریع پیام. {int(rule.mute_duration)} ثانیه سکوت شدید.",
            SpamViolation.RATE_LIMIT: f"📊 تعداد پیام‌های بیش از حد. {int(rule.mute_duration)} ثانیه سکوت شدید.",
            SpamViolation.LINK_SPAM: f"🔗 لینک اسپم. {int(rule.mute_duration)} ثانیه سکوت شدید.",
            SpamViolation.MENTION_SPAM: f"👤 منشن اسپم. {int(rule.mute_duration)} ثانیه سکوت شدید.",
            SpamViolation.DUPLICATE: "🔄 پیام تکراری.",
            SpamViolation.LONG_MESSAGE: f"📏 پیام بیش از حد طولانی.",
        }
        return reasons.get(rule.violation, f"🚫 اسپم. {int(rule.mute_duration)} ثانیه سکوت شدید.")
    
    def unmute(self, chat_id: str, user_id: str | None = None):
        """لغو سکوت کاربر"""
        key = f"{chat_id}:{user_id}" if user_id else f"private:{chat_id}"
        self._muted.pop(key, None)
    
    def is_muted(self, chat_id: str, user_id: str | None = None) -> bool:
        """چک وضعیت سکوت"""
        key = f"{chat_id}:{user_id}" if user_id else f"private:{chat_id}"
        if key in self._muted:
            if time.time() < self._muted[key]:
                return True
            del self._muted[key]
        return False
    
    def reset(self, chat_id: str | None = None, user_id: str | None = None):
        """ریست آمار"""
        if chat_id and user_id:
            key = f"{chat_id}:{user_id}"
            self._messages.pop(key, None)
            self._texts.pop(key, None)
            self._muted.pop(key, None)
            self._last_messages.pop(key, None)
        elif chat_id:
            keys = [
                k for k in (
                    set(self._messages) | set(self._texts)
                    | set(self._muted) | set(self._last_messages)
                )
                if k.startswith(f"{chat_id}:") or k == f"private:{chat_id}"
            ]
            for k in keys:
                self._messages.pop(k, None)
                self._texts.pop(k, None)
                self._muted.pop(k, None)
                self._last_messages.pop(k, None)
        else:
            self._messages.clear()
            self._texts.clear()
            self._muted.clear()
            self._last_messages.clear()
    
    async def start_auto_clear(self):
        """شروع پاکسازی خودکار"""
        if self._auto_clear_task is None:
            self._auto_clear_task = asyncio.create_task(self._auto_clear_loop())
    
    def _clear_expired(self, now: float) -> None:
        """حذف وضعیت‌هایی که از پنجرهٔ زمانی مربوط به خود خارج شده‌اند"""
        expired = [key for key, muted_until in self._muted.items() if now > muted_until]
        for key in expired:
            self._muted.pop(key, None)

        max_window = max((rule.window for rule in self.rules), default=60)

        for key, history in list(self._messages.items()):
            active = [timestamp for timestamp in history if now - timestamp <= max_window]
            if active:
                self._messages[key] = deque(active, maxlen=history.maxlen)
            else:
                self._messages.pop(key, None)

        for key, history in list(self._texts.items()):
            active = [
                (timestamp, message)
                for timestamp, message in history
                if now - timestamp <= max_window
            ]
            if active:
                self._texts[key] = deque(active, maxlen=history.maxlen)
            else:
                self._texts.pop(key, None)

        expired_last_messages = [
            key
            for key, (timestamp, _) in self._last_messages.items()
            if now - timestamp > self.duplicate_window
        ]
        for key in expired_last_messages:
            self._last_messages.pop(key, None)

    async def _auto_clear_loop(self):
        """حلقه پاکسازی خودکار"""
        while True:
            await asyncio.sleep(self._auto_clear_interval)
            self._clear_expired(time.time())
    
    async def stop_auto_clear(self):
        """توقف پاکسازی خودکار"""
        if self._auto_clear_task:
            self._auto_clear_task.cancel()
            try:
                await self._auto_clear_task
            except asyncio.CancelledError:
                pass
            self._auto_clear_task = None

wrap_all_async_methods(AntiSpam)
