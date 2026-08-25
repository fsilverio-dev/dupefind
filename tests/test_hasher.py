from pathlib import Path
import tempfile
import unittest

from dupefind.hasher import full_sha256, sample_sha256


class HasherTests(unittest.TestCase):
    def test_full_hash_distinguishes_same_size_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right = root / "left", root / "right"
            left.write_bytes(b"a" * 1024)
            right.write_bytes(b"b" * 1024)
            self.assertNotEqual(full_sha256(left), full_sha256(right))

    def test_large_sample_includes_file_end(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first"
            second = Path(directory) / "second"
            first.write_bytes(b"a" * 131072 + b"x")
            second.write_bytes(b"a" * 131072 + b"y")
            self.assertNotEqual(sample_sha256(first, first.stat().st_size), sample_sha256(second, second.stat().st_size))

    def test_full_hash_reports_buffered_bytes_when_requested(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data"
            path.write_bytes(b"x" * 10)
            chunks = []
            full_sha256(path, chunk_size=4, on_chunk=chunks.append)
            self.assertEqual(chunks, [4, 4, 2])
