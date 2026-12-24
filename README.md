# highlight-fix

## One-Click Setup

On Windows, double-click `run.bat` to open the Highlight Fix window. Setup runs automatically on first use. Click **Start hotkey**, select text in another app, then press Alt+Q. Click **Stop** to disable the listener. `run_dry_run.bat` opens the window in preview mode.

The window defaults to contextual correction using a locally running Ollama model. Set the installed model name in `config.json`. If Ollama is unavailable, the window reports a fallback to fast spelling correction. Fast mode cannot reliably replace correctly spelled words used in the wrong context. Keep Ollama configured with a local model for offline use.

Install Python 3.10 or newer first.

- **Windows** — Double-click `run.bat` to open the window.
- **macOS/Linux** — Run `chmod +x install.sh run.sh`, then `./install.sh` and `./run.sh`.

Launchers use the repository's `.venv` directly. No activation or PowerShell policy changes are needed. Passing flags to the Windows launcher starts the CLI, such as `run.bat --mode ollama`. On macOS/Linux, open the window with `.venv/bin/python gui.py` after setup.

Setup upgrades pip and installs dependencies from the configured package index. For offline setup, configure pip to use a local wheelhouse with `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` pointing to it. Include a pip wheel if an upgrade is needed.

Windows may show SmartScreen or antivirus warnings for downloaded batch files. Review the scripts and follow your organization's security policy before running them.

The Windows run launchers set up the local environment automatically if it is missing or SymSpell cannot be imported.

### Cleanup / dedupe

If you moved or extracted the project again, open the intended folder and launch its scripts there. Avoid running commands in a stale copy under an old outputs folder. Remove old copies only after checking for custom configuration and ignore lists.

An offline Python hotkey utility for correcting selected text. Press Alt+Q after selecting text in an application. The utility copies the selection, corrects it, pastes changes, and restores the previous text clipboard.

No API keys, telemetry, or remote services are used. The optional Ollama engine connects only to 127.0.0.1:11434.

Select text, press and release Alt+Q, and wait for the paste. Stop with Ctrl+C. Dry run logs corrections without pasting. Console logs contain selected text, so avoid sensitive material.

## Configuration

Edit config.json or pass --config /path/to/config.json. Relative ignore paths resolve beside the config file.

- hotkey uses pynput syntax, for example <alt>+q or <ctrl>+<shift>+q. Use at least one modifier and a letter or digit. Choose a combination unused by your applications or desktop.
- mode is fast by default. Use --mode ollama to select the local Ollama engine. Set model to an already installed local model. An unavailable or invalid response falls back to fast.
- restore_clipboard defaults to true. When false, a successful paste leaves corrected text on the clipboard. Failed or dry-run operations still attempt restoration.
- ignore_path points to a UTF-8 file with one case-insensitive word or identifier per line. Lines beginning with # are comments.

The fast engine uses the English frequency dictionary bundled with symspellpy. Missing dictionary data produces a startup error. The engine protects URLs, common absolute and relative paths, backtick code, fenced code, and dollar-delimited LaTeX spans.

## Architecture

~~~text
main.py             CLI, hotkey listener, worker and diff logging
config.py           JSON validation and ignore-list loading
corrector.py        Fast and local Ollama engines, protected spans
clipboard_ops.py    Copy, correction, paste and restoration
config.json         Defaults
ignore.txt          User dictionary exclusions
tests/              Desktop-free unit tests
~~~

Only one correction runs at a time. The worker waits for the hotkey to be released before sending copy and paste shortcuts. A temporary clipboard marker detects an unchanged clipboard after copy. Restoration is attempted in a finally block.

## Permissions and limitations

- Windows: input hooks usually work in a normal desktop session. Elevated applications may reject input from a non-elevated process. Clipboard text is accepted alongside secondary formats. Only the text is restored, so rich formatting and other formats may be lost.
- macOS: grant Accessibility permission to the terminal or Python host in System Settings. Input Monitoring may also be required. The tool uses Command+C and Command+V.
- Linux: X11 generally needs a working display and a clipboard backend such as xclip or xsel. Wayland often blocks global input hooks and synthetic input. Use an X11 session where permitted.
- Clipboard backup stores text only. On macOS and Linux, rich text, images, and other clipboard formats may be lost. Copy plain text before use. Clipboard managers and other apps can also change the clipboard during a transaction.
- Applications must support standard copy and paste shortcuts. Secure fields, remote desktops, terminals, and slow applications may behave differently. Fixed settle delays cannot guarantee that an application has finished copying or pasting. Check a dry run first.
- Fast correction is English word-frequency based and can overcorrect names or slang. Add exceptions to ignore.txt. Token recognition is heuristic. Ollama may rewrite text despite its prompt, so review its output before relying on it.

## Tests

~~~sh
python -m unittest discover -s tests -v
~~~

The unit suite uses mocks for desktop hooks and network calls. Test the hotkey in a disposable text editor after installing dependencies and granting permissions.

## Troubleshooting

- No hotkey response: check accessibility/input permissions and conflicting shortcuts.
- Clipboard busy or no readable text: the tool retries briefly. Wait for the clipboard manager or copy plain text, then retry. Restoration also retries if the clipboard is busy.
- Missing dictionary: reinstall the pinned symspellpy package from your local wheelhouse.
- Ollama fallback: check that the local service is running and the configured model is installed.
- Linux clipboard errors: install a supported local clipboard backend and check your display session.

## License

MIT. See LICENSE.

