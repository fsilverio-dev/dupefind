"""Formatting and CLI value parsing."""

from __future__ import annotations

from datetime import datetime
import re


def human_size(size: int) -> str:
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{size} B"
        value /= 1024
    raise AssertionError("unreachable")


def parse_size(value: str) -> int:
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(B|KB|MB|GB|TB)?\s*", value, re.I)
    if not match:
        raise ValueError("size must look like 10MB, 1GB, or 500")
    number, unit = match.groups()
    powers = {"B": 0, "KB": 1, "MB": 2, "GB": 3, "TB": 4}
    return int(float(number) * (1024 ** powers[(unit or "B").upper()]))


def format_time(timestamp: float | None) -> str:
    return "N/A" if timestamp is None else datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
