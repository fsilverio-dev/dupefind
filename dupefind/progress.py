"""Throttled terminal rendering for scan progress events."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import TextIO

from .timing import format_duration
from .utils import human_size


class TerminalProgress:
    """Render compact in-place progress only when the output stream is a TTY."""

    def __init__(self, stream: TextIO = sys.stdout, *, enabled: bool | None = None,
                 refresh_interval: float = 0.125) -> None:
        self.stream = stream
        self.enabled = bool(getattr(stream, "isatty", lambda: False)()) if enabled is None else enabled
        self.refresh_interval = refresh_interval
        self._last_refresh = 0.0
        self._last_width = 0
        self._phase = "discover"
        self._files = self._bytes = self._processed = self._total = 0
        self._hashed = self._confirmed = 0
        self._started = False
        self._started_at = 0.0

    def start(self, root: Path | None) -> None:
        if not self.enabled:
            return
        self._started = True
        self._started_at = time.perf_counter()
        heading = "DupeFind - scanning"
        if root is not None:
            heading += f" {root.absolute()}"
        print(heading + "\n", file=self.stream)
        self._render(force=True)

    def update(self, event: str, **details: int) -> None:
        if not self.enabled:
            return
        if event == "discover":
            self._phase = "discover"
            self._files = details["files"]
            self._bytes = details["bytes"]
        elif event == "candidate_start":
            self._phase = "candidates"
            self._processed = 0
            self._total = details["total"]
        elif event == "candidate":
            self._processed = details["processed"]
            self._total = details["total"]
        elif event == "verify_start":
            self._phase = "verify"
            self._hashed = self._confirmed = 0
            self._total = details["total_bytes"]
        elif event == "verify":
            self._hashed = details["hashed_bytes"]
            self._total = details["total_bytes"]
            self._confirmed = details["groups_confirmed"]
        elif event == "directory_start":
            self._phase = "directory"
            self._hashed = 0
            self._total = details["total_bytes"]
        elif event == "directory":
            self._hashed = details["hashed_bytes"]
            self._total = details["total_bytes"]
        else:
            return
        complete = ((self._phase == "candidates" and self._processed >= self._total) or
                    (self._phase in {"verify", "directory"} and self._hashed >= self._total))
        self._render(force=complete or event.endswith("_start"))

    def finish(self) -> None:
        if self.enabled and self._started:
            self.stream.write("\n")
            self.stream.flush()
            self._started = False

    def _render(self, *, force: bool = False) -> None:
        now = time.perf_counter()
        if not force and now - self._last_refresh < self.refresh_interval:
            return
        self._last_refresh = now
        spinner = "|/-\\"[int(now * 8) % 4]
        if self._phase == "discover":
            text = f"[1/4] Discovering files... {spinner}  {self._files:,} files | {human_size(self._bytes)}"
        elif self._phase == "candidates":
            text = f"[2/4] Checking candidates {self._bar(self._processed, self._total)}  {self._processed:,} / {self._total:,} files"
        elif self._phase == "verify":
            text = f"[3/4] Verifying duplicates {self._bar(self._hashed, self._total)}  {human_size(self._hashed)} / {human_size(self._total)}"
            if self._confirmed:
                text += f" | Duplicate groups confirmed: {self._confirmed:,}"
        else:
            text = f"[4/4] Analyzing directory structure {self._bar(self._hashed, self._total)}  {human_size(self._hashed)} / {human_size(self._total)}"
        text += f" | elapsed {format_duration(now - self._started_at)}"
        self._last_width = max(self._last_width, len(text))
        self.stream.write("\r" + text.ljust(self._last_width))
        self.stream.flush()

    @staticmethod
    def _bar(current: int, total: int, width: int = 20) -> str:
        percent = 100 if total == 0 else min(100, int(current * 100 / total))
        filled = int(percent * width / 100)
        return f"[{'#' * filled}{'-' * (width - filled)}] {percent:3d}%"
