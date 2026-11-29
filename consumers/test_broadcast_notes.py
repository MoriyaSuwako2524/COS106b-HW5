"""The Broadcast Stats team's check against the current report.

Builds the report for the shipped tournament and compares the notes it
produces with the ones commentators got from the report before any changes
(expected_notes.txt).
"""

import io
import sys
from pathlib import Path

from subs_report.__main__ import DEFAULT_TOURNAMENT
from subs_report.client import FeedClient
from subs_report.report import build_report

sys.path.insert(0, str(Path(__file__).parent))
from broadcast_notes import notes  # noqa: E402

EXPECTED = Path(__file__).parent / "expected_notes.txt"


def test_notes_unchanged():
    out = io.StringIO()
    build_report(FeedClient.from_file(DEFAULT_TOURNAMENT), out)
    assert notes(out.getvalue()) == EXPECTED.read_text().splitlines()
