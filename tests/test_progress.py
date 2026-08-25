from io import StringIO
import unittest

from dupefind.progress import TerminalProgress


class ProgressTests(unittest.TestCase):
    def test_non_interactive_stream_produces_no_progress_output(self):
        stream = StringIO()
        progress = TerminalProgress(stream)
        progress.start(__file__)
        progress.update("discover", files=3, bytes=30)
        progress.finish()
        self.assertEqual(stream.getvalue(), "")
