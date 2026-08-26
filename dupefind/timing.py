"""Monotonic timing for a DupeFind scan's high-level phases."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Callable


@dataclass(frozen=True)
class ScanTimings:
    discovery: float
    candidate_checking: float
    full_verification: float
    total: float
    directory_analysis: float = 0.0


def format_duration(seconds: float) -> str:
    """Format a duration without relying on wall-clock time."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    whole_seconds = int(seconds)
    minutes, seconds_part = divmod(whole_seconds, 60)
    if minutes < 60:
        return f"{minutes:02d}m {seconds_part:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}h {minutes:02d}m {seconds_part:02d}s"


class ScanTimer:
    """Measure phase boundaries from monotonic clocks and existing progress events."""

    def __init__(self, clock: Callable[[], float] = perf_counter) -> None:
        self._clock = clock
        self._started_at: float | None = None
        self._candidate_started_at: float | None = None
        self._verification_started_at: float | None = None
        self._discovery: float | None = None
        self._candidate_checking: float | None = None
        self._full_verification: float | None = None
        self._directory_started_at: float | None = None

    def start(self) -> None:
        self._started_at = self._clock()

    def begin_candidate_checking(self) -> None:
        self._require_started()
        now = self._clock()
        self._discovery = now - self._started_at
        self._candidate_started_at = now

    def on_progress(self, event: str, **_details: int) -> None:
        if event != "verify_start" or self._verification_started_at is not None:
            return
        self._require_started()
        now = self._clock()
        if self._candidate_started_at is None:
            self.begin_candidate_checking()
            now = self._clock()
        self._candidate_checking = now - self._candidate_started_at
        self._verification_started_at = now

    def begin_directory_analysis(self) -> None:
        self._require_started()
        now = self._clock()
        if self._verification_started_at is None:
            self.on_progress("verify_start")
            now = self._clock()
        self._full_verification = now - self._verification_started_at
        self._directory_started_at = now

    def finish(self) -> ScanTimings:
        self._require_started()
        now = self._clock()
        if self._candidate_started_at is None:
            self._discovery = now - self._started_at
            self._candidate_started_at = now
        if self._verification_started_at is None:
            self._candidate_checking = now - self._candidate_started_at
            self._verification_started_at = now
        if self._full_verification is None:
            self._full_verification = now - self._verification_started_at
        return ScanTimings(
            discovery=self._discovery if self._discovery is not None else 0.0,
            candidate_checking=(self._candidate_checking
                                if self._candidate_checking is not None else 0.0),
            full_verification=self._full_verification,
            total=now - self._started_at,
            directory_analysis=(now - self._directory_started_at
                                if self._directory_started_at is not None else 0.0),
        )

    def _require_started(self) -> None:
        if self._started_at is None:
            raise RuntimeError("scan timer has not been started")
