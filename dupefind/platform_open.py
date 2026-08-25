"""Small, read-only platform integrations for opening filesystem locations."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Callable

from .duplicates import DuplicateGroup


def open_containing_folder(path: Path) -> None:
    """Reveal a file where supported, without changing it."""
    if sys.platform == "win32":
        subprocess.Popen(["explorer.exe", f"/select,{path.absolute()}"])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path.absolute())])
    else:
        subprocess.Popen(["xdg-open", str(path.parent.absolute())])


def open_folder(path: Path) -> None:
    """Open a directory in the platform file manager without modifying it."""
    folder = path.absolute()
    if sys.platform == "win32":
        subprocess.Popen(["explorer.exe", str(folder)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])


def open_group_folders(group: DuplicateGroup, *, limit: int = 10,
                       confirm: Callable[[int], bool] | None = None) -> int:
    """Open each unique group directory, requiring confirmation above *limit*."""
    folders = sorted({record.path.parent.absolute() for record in group.files}, key=str)
    if len(folders) > limit and (confirm is None or not confirm(len(folders))):
        return 0
    for folder in folders:
        open_folder(folder)
    return len(folders)
