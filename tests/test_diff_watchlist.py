import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (
    ROOT
    / "skills"
    / "whatcameofit-research-delta-brief"
    / "scripts"
    / "diff_watchlist.py"
)
FIXTURES = ROOT / "tests" / "fixtures" / "mcp"


class DiffWatchlistTest(unittest.TestCase):
    def test_dedupes_filters_and_separates_streams(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--previous",
                str(FIXTURES / "events_previous.json"),
                "--current",
                str(FIXTURES / "events_current.json"),
                "--since",
                "2026-01-01",
                "--format",
                "json",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        # Prior NCT01000001 and pre-window 2025-12-20 NCT00009999 are excluded.
        # NCT02000002 matched both Metformin and Type 2 Diabetes -> deduped to 1 trial event.
        self.assertEqual(data["total_new"], 3)
        self.assertEqual(data["counts"], {"trial": 1, "paper": 1, "news": 1})
        self.assertEqual(data["quiet_subjects"], ["Berberine"])

        trial = data["streams"]["trial"][0]
        self.assertEqual(trial["event_key"], "trial:NCT02000002:results_posted")
        self.assertEqual(trial["subjects"], ["Metformin", "Type 2 Diabetes"])

    def test_markdown_output_keeps_news_separate(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--previous",
                str(FIXTURES / "events_previous.json"),
                "--current",
                str(FIXTURES / "events_current.json"),
                "--since",
                "2026-01-01",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        md = proc.stdout
        self.assertIn("## Trial registry milestones", md)
        self.assertIn("## Peer-reviewed papers", md)
        self.assertIn("## Matched news headlines (separate from clinical results)", md)
        self.assertIn("NCT02000002", md)
        self.assertIn("Berberine", md)
        self.assertNotIn("NCT00009999", md)
        self.assertNotIn("NCT01000001", md)


if __name__ == "__main__":
    unittest.main()
