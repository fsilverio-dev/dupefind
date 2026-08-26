import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dupefind.duplicates import find_duplicates
from dupefind.hasher import sample_sha256
from dupefind.scanner import scan_files


class DirectoryScannerTests(unittest.TestCase):
    def test_windows_recycle_bin_is_skipped_before_duplicate_hashing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "left").write_bytes(b"same")
            (root / "right").write_bytes(b"same")
            recycled = root / "$RECYCLE.BIN" / "S-1-5-21" / "discarded"
            recycled.parent.mkdir(parents=True)
            recycled.write_bytes(b"same")
            with patch("dupefind.scanner.sys.platform", "win32"):
                records = scan_files(root)
            self.assertEqual({record.path.name for record in records}, {"left", "right"})
            with patch("dupefind.duplicates.sample_sha256", wraps=sample_sha256) as sample:
                find_duplicates(records)
            self.assertTrue(sample.called)
            self.assertTrue(all("$RECYCLE.BIN" not in str(call.args[0]) for call in sample.call_args_list))

    def test_windows_recycle_bin_can_be_explicitly_included_case_insensitively(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recycled = root / "$recycle.bin" / "S-1-5-21" / "discarded"
            recycled.parent.mkdir(parents=True)
            recycled.write_bytes(b"kept only when requested")
            with patch("dupefind.scanner.sys.platform", "win32"):
                self.assertEqual(scan_files(root), [])
                records = scan_files(root, include_trash=True)
            self.assertEqual([record.path.name for record in records], ["discarded"])

    def test_ordinary_trash_like_names_are_not_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("trash", "recycle", "deleted", "old"):
                (root / name).mkdir()
                (root / name / "file").write_bytes(name.encode())
            with patch("dupefind.scanner.sys.platform", "win32"):
                records = scan_files(root)
            self.assertEqual(len(records), 4)

    def test_empty_directory_inventory_is_deepest_first_and_excludes_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Parent" / "Child" / "Leaf").mkdir(parents=True)
            (root / "WithFile").mkdir()
            (root / "WithFile" / "file").write_bytes(b"x")
            (root / "Mixed" / "Empty").mkdir(parents=True)
            (root / "Mixed" / "nonempty").mkdir()
            (root / "Mixed" / "nonempty" / "file").write_bytes(b"x")
            empties = []
            scan_files(root, empty_directories=empties)
            relative = [record.path.relative_to(root).as_posix() for record in empties]
            self.assertEqual(relative, ["Parent/Child/Leaf", "Mixed/Empty", "Parent/Child", "Parent"])
            self.assertEqual(empties[0].label, "LEAF EMPTY")
            self.assertEqual(empties[2].label, "RECURSIVELY EMPTY")
            self.assertNotIn(Path("."), [record.path.relative_to(root) for record in empties])

    def test_empty_inventory_respects_excludes_and_unreadable_branches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "ignored" / "empty").mkdir(parents=True)
            (root / "visible").mkdir()
            (root / "locked").mkdir()
            errors = []
            real_scandir = os.scandir

            def guarded(path):
                if Path(path).name == "locked":
                    raise PermissionError("simulated access denied")
                return real_scandir(path)

            empties = []
            with patch("dupefind.scanner.os.scandir", side_effect=guarded):
                scan_files(root, excluded=["ignored"], empty_directories=empties,
                           on_error=lambda path, error: errors.append(path))
            self.assertEqual([record.path.name for record in empties], ["visible"])
            self.assertEqual(errors, [root / "locked"])

    def test_symlinked_directory_is_not_followed_or_classified_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            (target / "inside").write_bytes(b"not scanned through link")
            link = root / "linked"
            try:
                link.symlink_to(target, target_is_directory=True)
            except OSError as error:
                self.skipTest(f"directory symlinks unavailable: {error}")
            empties = []
            records = scan_files(root, empty_directories=empties)
            self.assertEqual({record.path for record in records}, {(target / "inside").absolute()})
            self.assertNotIn(link.absolute(), {record.path for record in empties})
