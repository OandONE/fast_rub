import unittest
from unittest.mock import patch

from fast_rub.pyrubi.utils.generate_device_name import (
    _BROWSERS,
    _MOBILE_DEVICES,
    generate_device_name,
)


class DeviceNameTests(unittest.TestCase):
    def test_web_and_pwa_use_browser_version_ranges(self):
        with patch(
            "fast_rub.pyrubi.utils.generate_device_name.random.choice",
            return_value="Chrome",
        ), patch(
            "fast_rub.pyrubi.utils.generate_device_name.random.randint",
            return_value=120,
        ):
            self.assertEqual(generate_device_name("web"), "Chrome 120")
            self.assertEqual(generate_device_name("PWA"), "Chrome 120")
        self.assertIn("Chrome", _BROWSERS)

    def test_mobile_platforms_choose_known_device_names(self):
        with patch(
            "fast_rub.pyrubi.utils.generate_device_name.random.choice",
            side_effect=lambda values: values[0],
        ):
            self.assertEqual(generate_device_name("android"), _MOBILE_DEVICES[0])
            self.assertEqual(generate_device_name("rubx"), _MOBILE_DEVICES[0])


if __name__ == "__main__":
    unittest.main()
