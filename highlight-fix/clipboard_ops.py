"""Clipboard transaction for text selections."""
import ctypes
import logging
import sys
import time
from typing import Callable
from uuid import uuid4

log = logging.getLogger(__name__)
SETTLE = 0.15
CLIPBOARD_ATTEMPTS = 5
RETRY_DELAY = 0.05


def check_text_clipboard() -> str:
    """Read the text backup, tolerating secondary formats and temporary locks."""
    import pyperclip

    for attempt in range(CLIPBOARD_ATTEMPTS):
        if sys.platform == "win32":
            user = ctypes.windll.user32
            if not user.OpenClipboard(None):
                if attempt + 1 < CLIPBOARD_ATTEMPTS:
                    time.sleep(RETRY_DELAY)
                    continue
                raise ValueError("Clipboard is busy; try again")
            user.CloseClipboard()
        try:
            # Read after closing the native handle. The backend may also support
            # text formats beyond CF_TEXT and CF_UNICODETEXT.
            backup = pyperclip.paste()
        except Exception as exc:
            if attempt + 1 == CLIPBOARD_ATTEMPTS:
                raise ValueError("Cannot read clipboard text; copy plain text first") from exc
        else:
            if isinstance(backup, str) and backup:
                return backup
            if attempt + 1 == CLIPBOARD_ATTEMPTS:
                raise ValueError("Clipboard is empty or has no readable text")
        time.sleep(RETRY_DELAY)
    raise ValueError("Cannot read clipboard text")


def preserve_edges(original: str, corrected: str) -> str:
    """Keep original outer whitespace, including line endings."""
    left = len(original) - len(original.lstrip())
    right = len(original.rstrip())
    if left >= right:
        return original
    return original[:left] + corrected.strip() + original[right:]


def process_selection(correct: Callable[[str], str], restore: bool = True,
                      dry_run: bool = False) -> tuple[str, str] | None:
    import pyperclip
    from pynput.keyboard import Controller, Key

    keyboard = Controller()
    modifier = Key.cmd if sys.platform == "darwin" else Key.ctrl

    def shortcut(key: str) -> None:
        with keyboard.pressed(modifier):
            keyboard.press(key)
            keyboard.release(key)

    backup = None
    changed = False
    pasted = False
    try:
        backup = check_text_clipboard()
        marker = "highlight-fix-" + uuid4().hex
        changed = True
        pyperclip.copy(marker)
        shortcut("c")
        time.sleep(SETTLE)
        original = pyperclip.paste()
        if original == marker or not original.strip():
            return None
        corrected = preserve_edges(original, correct(original))
        if corrected != original and not dry_run:
            pyperclip.copy(corrected)
            shortcut("v")
            time.sleep(SETTLE)
            pasted = True
        return original, corrected
    finally:
        if (restore or not pasted) and changed and backup is not None:
            for attempt in range(CLIPBOARD_ATTEMPTS):
                try:
                    pyperclip.copy(backup)
                    break
                except Exception:
                    if attempt + 1 == CLIPBOARD_ATTEMPTS:
                        log.error("Clipboard restoration failed; restore your clipboard manually")
                    else:
                        time.sleep(RETRY_DELAY)

