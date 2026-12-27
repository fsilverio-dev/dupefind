import os
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dupefind.cli import main
from dupefind.duplicates import find_duplicates


class FileFilterTests(unittest.TestCase):
    def test_mixed_tree(self):
        files = {
            "área.JpG": b"picture",
            "clip.MP4": b"movie",
            "custom.XYZ": b"custom",
            "bundle.TAR.GZ": b"bundle",
            "tiny.jpg": b"x",
            "README": b"extensionless",
            "other.unknown": b"first",
        }
        expected = {"área.JpG", "clip.MP4", "custom.XYZ", "bundle.TAR.GZ"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tree"
            for name in ("left", "right", "different"):
                tree = root / name
                (tree / "empty").mkdir(parents=True)
                for filename, contents in files.items():
                    if name == "different" and filename == "other.unknown":
                        contents = b"other"  # Same size, different content.
                    (tree / filename).write_bytes(contents)
            (root / "only-excluded").mkdir()
            (root / "only-excluded" / "README").write_bytes(b"extensionless")
            args = [str(root), "--no-report", "--no-progress"]
            filters = ["--category", "IMAGES", "--category", "video",
                       "--extension", ".xyz", "--extension", "tar.gz", "--min-size", "2B"]

            output = io.StringIO()
            with patch("dupefind.cli.find_duplicates", wraps=find_duplicates) as detector:
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main(args + filters), 0)
            detector.assert_called_once()
            candidates = detector.call_args.args[0]
            self.assertEqual({record.path.name for record in candidates}, expected)
            self.assertEqual(len(candidates), 3 * len(expected))
            self.assertRegex(output.getvalue(), r"Empty directories:\s+3\n")
            self.assertRegex(output.getvalue(), r"Duplicate directory groups:\s*1\n")
            self.assertRegex(output.getvalue(), r"Duplicate directories:\s+2\n")
            directory_report = output.getvalue().split("DUPLICATE DIRECTORY GROUP #1", 1)[1]
            self.assertIn(f"    {root / 'left'}\n", directory_report)
            self.assertIn(f"    {root / 'right'}\n", directory_report)

            for label, extra_args, expected_names in (
                ("unfiltered", [], set(files)),
                ("filtered", filters + ["--no-directory-duplicates"], expected),
            ):
                report = Path(tmp) / f"{label}.json"
                result = subprocess.run(
                    [sys.executable, "-m", "dupefind.cli", *args, *extra_args,
                     "--json", str(report)],
                    check=True, capture_output=True, encoding="utf-8",
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                )
                rows = json.loads(report.read_text(encoding="utf-8"))
                if label == "filtered":
                    self.assertRegex(result.stdout, r"Duplicate directory groups:\s*0\n")
                self.assertEqual({row["filename"] for row in rows}, expected_names)
