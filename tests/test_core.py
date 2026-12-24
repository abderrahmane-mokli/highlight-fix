"""Desktop-free tests. Run with python -m unittest discover -s tests."""
from contextlib import nullcontext
from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from clipboard_ops import check_text_clipboard, preserve_edges, process_selection
from config import load_config, load_ignored
from corrector import Corrector, FastCorrector, OllamaCorrector, make_corrector


class Echo(Corrector):
    def correct(self, text: str) -> str:
        return text.upper()


class CorrectionTests(unittest.TestCase):
    def setUp(self):
        # Exercise correction logic without requiring a dictionary installation.
        self.fast = FastCorrector.__new__(FastCorrector)
        self.fast.ignored = {"slang"}
        self.fast.spell = Mock()
        self.fast.spell.lookup.side_effect = lambda word, *a, **kw: [
            types.SimpleNamespace(term={"teh": "the"}.get(word, word))]

    def test_guards_and_ignore(self):
        fake = types.SimpleNamespace(Verbosity=types.SimpleNamespace(TOP=0))
        text = "teh slang https://example.com/teh \x60teh\x60 $teh$ $$teh$$ \x60\x60\x60teh\nx\x60\x60\x60"
        with patch.dict(sys.modules, {"symspellpy": fake}):
            result = self.fast.correct(text)
        self.assertEqual(result, "The slang https://example.com/teh \x60teh\x60 $teh$ $$teh$$ \x60\x60\x60teh\nx\x60\x60\x60")
        self.assertNotIn("slang", [c.args[0] for c in self.fast.spell.lookup.call_args_list])

    def test_paths_and_spacing(self):
        fake = types.SimpleNamespace(Verbosity=types.SimpleNamespace(TOP=0))
        with patch.dict(sys.modules, {"symspellpy": fake}):
            self.assertEqual(self.fast.correct(r"teh , word C:\temp\teh"), r"The, word C:\temp\teh")

    def test_fallback(self):
        engine = OllamaCorrector(Echo(), "local")
        engine.http = Mock()
        engine.http.open.side_effect = OSError("offline")
        self.assertEqual(engine.correct("hi"), "HI")
        with self.assertRaises(ValueError):
            make_corrector("bad", set(), "local")

    def test_contextual_request(self):
        engine = OllamaCorrector(Echo(), "local")
        engine.http = Mock()
        engine.http.open.return_value = BytesIO(b'{"response":"Their house is blue."}')
        self.assertEqual(engine.correct("There house is blue."), "Their house is blue.")
        payload = json.loads(engine.http.open.call_args.args[0].data)
        self.assertIn("surrounding sentence", payload["prompt"])
        self.assertIn("There house is blue.", payload["prompt"])

    def test_whitespace(self):
        self.assertEqual(preserve_edges(" \r\nhello \n", " HELLO  "), " \r\nHELLO \n")
        self.assertEqual(preserve_edges(" \n", "x"), " \n")

    @unittest.skipUnless(find_spec("symspellpy"), "symspellpy not installed")
    def test_installed_dictionary(self):
        engine = FastCorrector({"slang"})
        self.assertEqual(engine.correct("teh slang"), "The slang.")


class ConfigTests(unittest.TestCase):
    def test_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            (path.parent / "ignore.txt").write_text("# comment\nSlang\n", encoding="utf8")
            path.write_text("{}", encoding="utf8")
            cfg = load_config(path)
            self.assertEqual(cfg.hotkey, "<alt>+q")
            self.assertEqual(load_ignored(cfg.ignore_path), {"slang"})
            for data in ({"hotkey": "<alt>"}, {"mode": "bad"}, {"restore_clipboard": 1},
                         {"ignore_path": "missing"}, []):
                path.write_text(json.dumps(data), encoding="utf8")
                with self.assertRaises(ValueError):
                    load_config(path)


class ClipboardTests(unittest.TestCase):
    def exercise(self, selection, correct, dry=False):
        state = ["old"]
        clip = types.SimpleNamespace(copy=lambda s: state.__setitem__(0, s), paste=lambda: state[0])
        keyboard = Mock()
        keyboard.pressed.return_value = nullcontext()
        def press(key):
            if key == "c" and selection is not None:
                state[0] = selection
        keyboard.press.side_effect = press
        keys = types.SimpleNamespace(Controller=lambda: keyboard,
                                     Key=types.SimpleNamespace(cmd=1, ctrl=2))
        with patch.dict(sys.modules, {"pyperclip": clip, "pynput.keyboard": keys}), \
             patch("clipboard_ops.check_text_clipboard", side_effect=lambda: state[0]), patch("clipboard_ops.time.sleep"):
            try:
                result = process_selection(correct, dry_run=dry)
            except ValueError:
                result = "error"
        return result, state[0], keyboard

    def test_no_selection(self):
        result, clipboard, _ = self.exercise(None, str.upper)
        self.assertIsNone(result)
        self.assertEqual(clipboard, "old")

    def test_restore_and_dry_run(self):
        for dry in (True, False):
            result, clipboard, keyboard = self.exercise(" hi\n", str.upper, dry)
            self.assertEqual(result, (" hi\n", " HI\n"))
            self.assertEqual(clipboard, "old")
            self.assertEqual(keyboard.press.call_count, 1 if dry else 2)

    def test_exception_restores(self):
        def fail(text):
            raise ValueError("failed")
        result, clipboard, _ = self.exercise("hi", fail)
        self.assertEqual((result, clipboard), ("error", "old"))


if __name__ == "__main__":
    unittest.main()

