"""Global hotkey entry point."""
import argparse
import logging
import os
from pathlib import Path
import sys
import threading

from clipboard_ops import process_selection
from config import load_config, load_ignored
from corrector import make_corrector

log = logging.getLogger("highlight-fix")


def main() -> int:
    parser = argparse.ArgumentParser(description="Correct selected text offline")
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    parser.add_argument("--mode", choices=("fast", "ollama"))
    parser.add_argument("--dry-run", action="store_true", help="Copy and log without pasting")
    parser.add_argument("--validate-config", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        cfg = load_config(args.config)
        ignored = load_ignored(cfg.ignore_path)
        if args.validate_config:
            print("Configuration valid")
            return 0
        corrector = make_corrector(args.mode or cfg.mode, ignored, cfg.model)
        from pynput import keyboard
        hotkey = keyboard.HotKey.parse(cfg.hotkey)
        busy = threading.Lock()
        released = threading.Event()
        held: set[object] = set()

        def run() -> None:
            try:
                if not released.wait(timeout=3):
                    log.warning("Hotkey was not released; skipping")
                    return
                result = process_selection(corrector.correct, cfg.restore_clipboard, args.dry_run)
                if result and result[0] != result[1]:
                    log.info("%r -> %r", *result)
            except ValueError as exc:
                log.warning("%s", exc)
            except Exception:
                log.exception("Selection processing failed")
            finally:
                busy.release()

        def activate() -> None:
            if busy.acquire(blocking=False):
                released.clear()
                # Non-daemon worker finishes clipboard restoration on shutdown.
                threading.Thread(target=run).start()

        keys = keyboard.HotKey(hotkey, activate)

        def press(key: object) -> None:
            canonical = listener.canonical(key)
            held.add(canonical)
            keys.press(canonical)

        def release(key: object) -> None:
            canonical = listener.canonical(key)
            keys.release(canonical)
            held.discard(canonical)
            if not held.intersection(hotkey):
                released.set()

        log.info("Listening for %s; Ctrl+C to stop", cfg.hotkey)
        stopping = threading.Event()
        if os.environ.get("HIGHLIGHT_FIX_GUI") == "1":
            def wait_for_stop() -> None:
                sys.stdin.readline()
                stopping.set()
            threading.Thread(target=wait_for_stop, daemon=True).start()
        with keyboard.Listener(on_press=press, on_release=release) as listener:
            try:
                while listener.is_alive() and not stopping.is_set():
                    listener.join(timeout=0.25)
                if stopping.is_set():
                    listener.stop()
            except KeyboardInterrupt:
                listener.stop()
        return 0
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        log.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
