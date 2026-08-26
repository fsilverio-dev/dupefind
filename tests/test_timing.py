from io import StringIO
import unittest

from dupefind.reporter import print_report
from dupefind.timing import ScanTimer, ScanTimings, format_duration


class TimingTests(unittest.TestCase):
    def test_format_duration_uses_requested_human_readable_forms(self):
        self.assertEqual(format_duration(12.4), "12.4s")
        self.assertEqual(format_duration(494), "08m 14s")
        self.assertEqual(format_duration(4365), "01h 12m 45s")

    def test_phase_timings_use_injected_monotonic_clock(self):
        values = iter((0.0, 18.0, 25.0, 786.0))
        timer = ScanTimer(clock=lambda: next(values))
        timer.start()
        timer.begin_candidate_checking()
        timer.on_progress("verify_start", total_bytes=100)
        timings = timer.finish()
        self.assertEqual(timings, ScanTimings(18.0, 7.0, 761.0, 786.0))

    def test_terminal_summary_includes_timing_breakdown(self):
        stream = StringIO()
        timings = ScanTimings(18, 7, 761, 786)
        print_report([], 0, 0, stream, timings=timings)
        output = stream.getvalue()
        self.assertIn("Timing", output)
        self.assertIn("Discovery:              18.0s", output)
        self.assertIn("Candidate checking:     7.0s", output)
        self.assertIn("Full verification:      12m 41s", output)
        self.assertIn("Total elapsed:          13m 06s", output)

    def test_directory_analysis_is_timed_with_the_same_monotonic_clock(self):
        values = iter((0.0, 2.0, 5.0, 11.0, 17.0))
        timer = ScanTimer(clock=lambda: next(values))
        timer.start()
        timer.begin_candidate_checking()
        timer.on_progress("verify_start")
        timer.begin_directory_analysis()
        timings = timer.finish()
        self.assertEqual(timings, ScanTimings(2.0, 3.0, 6.0, 17.0, 6.0))
