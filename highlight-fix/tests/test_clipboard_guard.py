"""Clipboard guard tests without a desktop session."""
import sys
import types
import unittest
from unittest.mock import Mock, patch

from clipboard_ops import check_text_clipboard


class ClipboardGuardTests(unittest.TestCase):
    def read(self, text, opens=(True,)):
        user = Mock()
        user.OpenClipboard.side_effect = opens
        # Other formats may coexist with text and must not be enumerated.
        user.EnumClipboardFormats.return_value = 2  # bitmap
        clip = types.SimpleNamespace(paste=Mock(return_value=text))
        with patch("clipboard_ops.sys.platform", "win32"), \
             patch("clipboard_ops.ctypes.windll", types.SimpleNamespace(user32=user), create=True), \
             patch.dict(sys.modules, {"pyperclip": clip}), patch("clipboard_ops.time.sleep") as sleep:
            try:
                result = check_text_clipboard()
            except ValueError as exc:
                result = exc
        return result, user, sleep

    def test_text_with_secondary_formats(self):
        result, user, _ = self.read("plain text")
        self.assertEqual(result, "plain text")
        user.EnumClipboardFormats.assert_not_called()
        user.CloseClipboard.assert_called_once()

    def test_image_only_or_empty(self):
        for text in ("", None):
            with self.subTest(text=text):
                result, _, _ = self.read(text, opens=[True] * 5)
                self.assertIsInstance(result, ValueError)

    def test_transient_lock(self):
        result, user, sleep = self.read("text", opens=[False, False, True])
        self.assertEqual(result, "text")
        self.assertEqual(user.OpenClipboard.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_persistent_lock(self):
        result, user, _ = self.read("text", opens=[False] * 5)
        self.assertIsInstance(result, ValueError)
        user.CloseClipboard.assert_not_called()
