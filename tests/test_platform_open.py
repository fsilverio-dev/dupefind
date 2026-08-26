from pathlib import Path, PurePosixPath, PureWindowsPath
from io import StringIO
import tempfile
import unittest
from unittest.mock import patch

from dupefind.cli import interactive_groups
from dupefind.directory_models import EmptyDirectoryRecord
from dupefind.duplicates import DuplicateGroup
from dupefind.platform_open import open_containing_folder, open_group_folders
from dupefind.scanner import FileRecord


class HostNeutralPath:
    """Minimal path double that preserves the target platform's path spelling."""

    def __init__(self, absolute_path, parent=None):
        self._absolute_path = absolute_path
        self.parent = parent if parent is not None else self

    def absolute(self):
        return self._absolute_path


class PlatformOpenTests(unittest.TestCase):
    def test_windows_reveals_selected_file_in_explorer(self):
        folder = HostNeutralPath(PureWindowsPath(r"C:\files"))
        path = HostNeutralPath(PureWindowsPath(r"C:\files\example.txt"), folder)
        with patch("dupefind.platform_open.sys.platform", "win32"), patch(
                "dupefind.platform_open.subprocess.Popen") as launch:
            open_containing_folder(path)
        launch.assert_called_once_with(["explorer.exe", "/select,C:\\files\\example.txt"])

    def test_macos_and_linux_use_platform_file_manager(self):
        folder = HostNeutralPath(PurePosixPath("/files"))
        path = HostNeutralPath(PurePosixPath("/files/example.txt"), folder)
        with patch("dupefind.platform_open.sys.platform", "darwin"), patch(
                "dupefind.platform_open.subprocess.Popen") as launch:
            open_containing_folder(path)
        launch.assert_called_once_with(["open", "-R", "/files/example.txt"])
        with patch("dupefind.platform_open.sys.platform", "linux"), patch(
                "dupefind.platform_open.subprocess.Popen") as launch:
            open_containing_folder(path)
        launch.assert_called_once_with(["xdg-open", "/files"])

    def test_open_all_deduplicates_folders_and_confirms_large_groups(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = root / "one", root / "two"
            other = root / "other" / "three"
            other.parent.mkdir()
            group = DuplicateGroup("hash", 1, (
                FileRecord(first, 1, None, 0), FileRecord(second, 1, None, 0),
                FileRecord(other, 1, None, 0),
            ))
            with patch("dupefind.platform_open.open_folder") as open_folder:
                self.assertEqual(open_group_folders(group), 2)
            self.assertEqual(open_folder.call_count, 2)

            large = DuplicateGroup("large", 1, tuple(
                FileRecord(root / str(index) / "file", 1, None, 0) for index in range(11)
            ))
            with patch("dupefind.platform_open.open_folder") as open_folder:
                self.assertEqual(open_group_folders(large, confirm=lambda count: False), 0)
            open_folder.assert_not_called()

    def test_interactive_o_and_a_dispatch_only_explicit_folder_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "file"
            group = DuplicateGroup("hash", 1, (FileRecord(path, 1, None, 0),))
            commands = iter(["H", "HELP", "?", "O", "A", "Q"])
            output = StringIO()
            with patch("dupefind.cli.open_containing_folder") as reveal, patch(
                    "dupefind.cli.open_group_folders", return_value=1) as open_all:
                interactive_groups([group], input_func=lambda prompt: next(commands), stream=output)
            reveal.assert_called_once_with(path)
            open_all.assert_called_once()
            self.assertEqual(output.getvalue().count("Interactive commands"), 3)
            self.assertIn("G <number>   Go to duplicate group", output.getvalue())
            self.assertIn("H / ?        Show this help", output.getvalue())
            self.assertIn("Opened containing folder.", output.getvalue())

    def test_interactive_empty_directory_reveal_is_explicit_and_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            empty = EmptyDirectoryRecord(Path(directory), 1, None, 0, True, True)
            commands = iter(["E 1", "E 2", "Q"])
            output, errors = StringIO(), StringIO()
            with patch("dupefind.cli.open_folder") as open_folder:
                interactive_groups([], empty_directories=[empty],
                                   input_func=lambda prompt: next(commands), stream=output,
                                   error_stream=errors)
            open_folder.assert_called_once_with(empty.path)
            self.assertIn("Opened empty directory.", output.getvalue())
            self.assertIn("out of range", errors.getvalue())
