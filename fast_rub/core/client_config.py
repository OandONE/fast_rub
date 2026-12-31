"""Configuration groups for the Bot API Client.

Each class groups related constructor options and provides the regular Client
defaults, so callers only need to override the values they want to change.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Literal

import httpx2

from ..utils.wait_manager import WaitManager


@dataclass
class SessionConfig:
    """Session identity and authentication settings."""

    name_session: str
    token: str | None = None


@dataclass
class NetworkConfig:
    """HTTP transport, concurrency, timeout, and retry settings."""

    user_agent: str | None = None
    time_out: float = 60.0
    proxy: str | None = None
    base_urls: list[str] = field(default_factory=lambda: ["https://botapi.rubika.ir/"])
    max_retries: int = 5
    ssl_verify: bool = True
    network_limits: httpx2.Limits | None = None
    network_rate_limit: int = 20
    max_retries_upload: int | None = None
    max_retries_download: int | None = None


@dataclass
class LoggingConfig:
    """Logging and error-reporting settings."""

    save_logs: bool | None = None
    view_logs: bool | None = None
    logger: logging.Logger | None = None
    error_reporting: Literal["auto", "full", "quiet"] = "auto"


@dataclass
class PollingConfig:
    """Polling offsets, startup backlog and optional age limit in seconds for updates to be processed"""

    poll_interval: float = 0.0
    offset_id: str | None = None
    save_offset_id: bool = True
    drop_pending_updates: bool = True
    max_update_age: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.drop_pending_updates, bool):
            raise TypeError("drop_pending_updates must be a bool")
        age = self.max_update_age
        if age is not None:
            if isinstance(age, bool) or not isinstance(age, (int, float)):
                raise TypeError("max_update_age must be a number or None")
            if age <= 0 or not math.isfinite(age):
                raise ValueError("max_update_age must be positive and finite")


@dataclass
class MessageConfig:
    """Default formatting and notification settings for outgoing messages."""

    main_parse_mode: Literal["Markdown", "HTML", "Null", None] = "Null"
    default_disable_notification: bool | None = None


@dataclass
class StorageConfig:
    """In-memory and database message-keeper limits."""

    keeper_messages_ram: int = 5_000
    keeper_messages_db: int = 0


@dataclass
class StatsConfig:
    """Message statistics storage settings."""

    enable_stats: bool = False
    stats_db_path: str | None = None


@dataclass
class WaitConfig:
    """Request waiting and traffic-management settings."""

    wait_manager: WaitManager | None = None
    defult_wait: float | None = None
