"""Offline correction engines and protected text spans."""
from abc import ABC, abstractmethod
from importlib.resources import as_file, files
import json
import logging
from pathlib import Path
import re
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

log = logging.getLogger(__name__)

GUARDS = re.compile(
    r"\x60{3}[\s\S]*?\x60{3}|~~~[\s\S]*?~~~|\x60[^\x60\n]*\x60|"
    r"\$\$[\s\S]*?\$\$|(?<!\\)\$[^$\n]+\$|"
    r"(?:https?://|www\.)[^\s\x60<>]+|"
    r"(?:[A-Za-z]:[\\/]|(?:\.\.?/|/))[\w./\\-]+|"
    r"\b[\w.-]+(?:[/\\][\w.-]+)+|\b[\w-]+\.[A-Za-z0-9]{1,8}\b",
    re.IGNORECASE,
)
WORD = re.compile(r"\b[\w]+(?:'[\w]+)*\b", re.UNICODE)
BOUNDARY = re.compile(r"(^|[.!?][ \t]+)([a-z])")


class Corrector(ABC):
    @abstractmethod
    def correct(self, text: str) -> str:
        """Return corrected text."""


class FastCorrector(Corrector):
    def __init__(self, ignored: set[str], dictionary: Path | None = None):
        try:
            from symspellpy import SymSpell
            self.spell = SymSpell(max_dictionary_edit_distance=1, prefix_length=7)
            if dictionary is None:
                resource = files("symspellpy").joinpath("frequency_dictionary_en_82_765.txt")
                with as_file(resource) as path:
                    loaded = self.spell.load_dictionary(str(path), 0, 1)
            else:
                loaded = self.spell.load_dictionary(str(dictionary), 0, 1)
            if not loaded:
                raise ValueError("dictionary could not be loaded")
        except (ImportError, OSError, ValueError) as exc:
            raise RuntimeError(f"Install symspellpy with its English dictionary: {exc}") from exc
        self.ignored = {word.casefold() for word in ignored}

    def _plain(self, text: str, start: bool) -> str:
        from symspellpy import Verbosity

        def replace(match: re.Match[str]) -> str:
            word = match.group()
            if (word.casefold() in self.ignored or not word.isascii()
                    or not (word.islower() or word.istitle()) or "_" in word
                    or any(c.isdigit() for c in word)):
                return word
            candidates = self.spell.lookup(word.lower(), Verbosity.TOP, max_edit_distance=1)
            if not candidates:
                return word
            result = candidates[0].term
            return result.capitalize() if word.istitle() else result

        text = WORD.sub(replace, text)
        text = re.sub(r" +([,.;:!?])", r"\1", text)
        text = re.sub(r"([,;!?])(?=[A-Za-z])", r"\1 ", text)
        def capitalize(m: re.Match[str]) -> str:
            if not start and m.start() == 0:
                return m.group()
            return m[1] + m[2].upper()
        return BOUNDARY.sub(capitalize, text)

    def correct(self, text: str) -> str:
        parts: list[str] = []
        end = 0
        for match in GUARDS.finditer(text):
            parts.extend((self._plain(text[end:match.start()], end == 0), match.group()))
            end = match.end()
        parts.append(self._plain(text[end:], end == 0))
        result = "".join(parts)
        # Avoid adding punctuation to single words or protected spans.
        if re.search(r"[A-Za-z]+[ \t]+[A-Za-z]+[ \t]*$", parts[-1]):
            tail = len(result.rstrip())
            result = result[:tail] + "." + result[tail:]
        return result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Ollama redirects are disabled")


class OllamaCorrector(Corrector):
    def __init__(self, fallback: Corrector, model: str, timeout: float = 3):
        self.fallback, self.model, self.timeout = fallback, model, timeout
        self.http = build_opener(ProxyHandler({}), NoRedirect())

    def correct(self, text: str) -> str:
        parts: list[str] = []
        end = 0
        try:
            for match in GUARDS.finditer(text):
                parts.extend((self._segment(text[end:match.start()]), match.group()))
                end = match.end()
            parts.append(self._segment(text[end:]))
            return "".join(parts)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.warning("Local Ollama unavailable or invalid (%s); using fast", exc)
            return self.fallback.correct(text)

    def _segment(self, text: str) -> str:
        core = text.strip()
        if not core:
            return text
        payload = json.dumps({"model": self.model, "stream": False, "prompt":
            "Edit the text for spelling, grammar and context. Read the whole passage. "
            "Replace a misused word with the word that fits the surrounding sentence, "
            "including correctly spelled words used incorrectly. Preserve meaning, tone, "
            "names and formatting. Return only the corrected text, with no explanation.\n\n" + core}).encode()
        request = Request("http://127.0.0.1:11434/api/generate", data=payload,
                          headers={"Content-Type": "application/json"})
        with self.http.open(request, timeout=self.timeout) as response:
            result = json.load(response)["response"]
        if not isinstance(result, str) or not result.strip():
            raise ValueError("empty or invalid response")
        return text[:len(text) - len(text.lstrip())] + result.strip() + text[len(text.rstrip()):]


def make_corrector(mode: str, ignored: set[str], model: str) -> Corrector:
    if mode not in ("fast", "ollama"):
        raise ValueError(f"Unknown engine: {mode}")
    fast = FastCorrector(ignored)
    return fast if mode == "fast" else OllamaCorrector(fast, model)

