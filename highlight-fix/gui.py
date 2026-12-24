"""Desktop controls for the highlight-fix listener."""
import argparse
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

ROOT = Path(__file__).resolve().parent


class App:
    def __init__(self, root: tk.Tk, dry_run: bool = False):
        self.root = root
        self.child: subprocess.Popen | None = None
        self.messages: queue.Queue[str] = queue.Queue()
        self.closing = False
        root.title("Highlight Fix")
        root.minsize(480, 300)
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Highlight Fix", font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Select text in another app and press your configured hotkey.").pack(anchor="w", pady=6)
        self.context = tk.BooleanVar(value=True)
        self.dry = tk.BooleanVar(value=dry_run)
        ttk.Checkbutton(frame, text="Contextual correction (local Ollama)", variable=self.context).pack(anchor="w")
        ttk.Checkbutton(frame, text="Preview only, without pasting", variable=self.dry).pack(anchor="w")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=10)
        self.start = ttk.Button(buttons, text="Start hotkey", command=self.start_listener)
        self.start.pack(side="left")
        self.stop = ttk.Button(buttons, text="Stop", command=self.stop_listener, state="disabled")
        self.stop.pack(side="left", padx=8)
        self.status = ttk.Label(buttons, text="Stopped")
        self.status.pack(side="left")
        self.log = tk.Text(frame, height=8, width=60, state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True)
        self.write("Contextual mode needs a running local Ollama model. If unavailable, fast spelling is used.")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)

    def write(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start_listener(self) -> None:
        if self.child is not None:
            return
        python = Path(sys.executable)
        if python.name.lower() == "pythonw.exe":
            python = python.with_name("python.exe")
        args = [str(python), "main.py", "--mode", "ollama" if self.context.get() else "fast"]
        if self.dry.get():
            args.append("--dry-run")
        env = dict(os.environ, HIGHLIGHT_FIX_GUI="1", PYTHONUNBUFFERED="1", PYTHONUTF8="1")
        try:
            self.child = subprocess.Popen(args, cwd=ROOT, env=env, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as exc:
            self.write(str(exc))
            return
        child = self.child
        def read() -> None:
            assert child.stdout is not None
            for line in child.stdout:
                self.messages.put(line.rstrip())
            child.stdout.close()
        threading.Thread(target=read, daemon=True).start()
        self.start.configure(state="disabled")
        self.stop.configure(state="normal")
        self.status.configure(text="Starting…")

    def stop_listener(self) -> None:
        if self.child and self.child.poll() is None and self.child.stdin:
            try:
                self.child.stdin.write("stop\n")
                self.child.stdin.flush()
            except (OSError, ValueError):
                pass
            self.status.configure(text="Stopping…")
            self.stop.configure(state="disabled")

    def poll(self) -> None:
        while True:
            try:
                line = self.messages.get_nowait()
            except queue.Empty:
                break
            self.write(line)
            if "Listening for" in line:
                self.status.configure(text="Listening")
        if self.child is not None and self.child.poll() is not None:
            if self.child.stdin:
                self.child.stdin.close()
            self.child = None
            self.start.configure(state="normal")
            self.stop.configure(state="disabled")
            self.status.configure(text="Stopped")
        if self.closing and self.child is None:
            self.root.destroy()
            return
        self.root.after(100, self.poll)

    def close(self) -> None:
        self.closing = True
        self.stop_listener()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    window = tk.Tk()
    App(window, args.dry_run)
    window.mainloop()
