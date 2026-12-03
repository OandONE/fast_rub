import random
from typing import Literal

_BROWSERS: dict[str, tuple[int, int]] = {
    "Chrome": (90, 160),
    "Firefox": (100, 160),
    "Edge": (90, 160),
    "Opera": (80, 130),
    "Safari": (14, 30),
    "Brave": (1, 3),
    "Vivaldi": (4, 8),
    "Yandex": (22, 26),
    "Samsung Internet": (15, 27),
    "UC Browser": (12, 15),
    "DuckDuckGo": (5, 7),
}

_MOBILE_DEVICES: tuple[str, ...] = (
    "Xiaomi Redmi Note 9S",
    "Xiaomi Redmi Note 10 Pro",
    "Xiaomi Redmi Note 11",
    "Xiaomi Redmi Note 12 Pro",
    "Xiaomi Redmi Note 13",
    "Xiaomi Mi 10T",
    "Xiaomi Mi 11",
    "Xiaomi 12T Pro",
    "POCO X3 Pro",
    "POCO X5 Pro",
    "POCO F4",
    "Samsung Galaxy S20",
    "Samsung Galaxy S21",
    "Samsung Galaxy S22 Ultra",
    "Samsung Galaxy S23",
    "Samsung Galaxy A32",
    "Samsung Galaxy A52",
    "Samsung Galaxy A54",
    "Samsung Galaxy M32",
    "Google Pixel 6",
    "Google Pixel 6 Pro",
    "Google Pixel 7",
    "Google Pixel 7 Pro",
    "Google Pixel 8",
    "OnePlus 9",
    "OnePlus 10 Pro",
    "OnePlus 11",
    "Motorola Edge 30",
    "Motorola Moto G84",
    "Realme GT Neo 3",
    "Realme 11 Pro",
    "Huawei P30 Pro",
    "Huawei Nova 9",
    "iPhone 12",
    "iPhone 13",
    "iPhone 14 Pro",
    "iPhone 15",
)


def generate_device_name(
    platform: Literal['web', 'rubx', 'android', 'PWA']
) -> str:
    """یک اسم تصادفی برای اسم دیوایس نشست روبیکا برمیگردونه مثل: 'Chrome 156' یا 'Xiaomi Redmi Note 9S'"""
    if platform.lower() in ("web", "pwa"):
        browser = random.choice(tuple(_BROWSERS))
        lo, hi = _BROWSERS[browser]
        return f"{browser} {random.randint(lo, hi)}"

    return random.choice(_MOBILE_DEVICES)
