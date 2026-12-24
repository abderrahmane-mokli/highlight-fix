"""Configuration loading and validation."""
from dataclasses import dataclass
import json
from pathlib import Path


@dataclass(frozen=True)
class Config:
    hotkey: str
    mode: str
    restore_clipboard: bool
    ignore_path: Path
    model: str


def load_config(path: Path) -> Config:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Config must be a JSON object")
    hotkey = data.get("hotkey", "<alt>+q")
    mode = data.get("mode", "fast")
    restore = data.get("restore_clipboard", True)
    ignore = data.get("ignore_path", "ignore.txt")
    model = data.get("model", "llama3.2")
    keys = hotkey.split("+") if isinstance(hotkey, str) else []
    mods = {"<alt>", "<ctrl>", "<shift>", "<cmd>"}
    if (len(keys) < 2 or any(k not in mods for k in keys[:-1])
            or len(set(keys[:-1])) != len(keys[:-1])
            or len(keys[-1]) != 1 or keys[-1] not in "abcdefghijklmnopqrstuvwxyz0123456789"):
        raise ValueError("Hotkey must use modifiers and one letter or digit, e.g. <alt>+q")
    if mode not in ("fast", "ollama") or type(restore) is not bool:
        raise ValueError("Invalid mode or restore_clipboard")
    if not isinstance(ignore, str) or not ignore or not isinstance(model, str) or not model.strip():
        raise ValueError("ignore_path and model must be nonempty strings")
    ignore_path = (path.resolve().parent / ignore).resolve()
    if not ignore_path.is_file():
        raise ValueError(f"Ignore file not found: {ignore_path}")
    return Config(hotkey, mode, restore, ignore_path, model)


def load_ignored(path: Path) -> set[str]:
    return {line.strip().casefold() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")}
