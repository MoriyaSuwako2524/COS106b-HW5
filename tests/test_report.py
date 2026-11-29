"""Tests for build_report.

The report's three sections are described in report.py. Section 1 promises
every early substitution, but no particular order, so it is compared as a set.
Sections 2 and 3 list teams alphabetically, so they are compared line for line.
"""

import io
from pathlib import Path

import pytest

from subs_report.__main__ import DEFAULT_TOURNAMENT
from subs_report.client import FeedClient
from subs_report.report import build_report
from subs_report.tournament import Tournament

EXPECTED = Path(__file__).parent / "expected_report.txt"


def report_for(client: FeedClient) -> str:
    out = io.StringIO()
    build_report(client, out)
    return out.getvalue()


def sections(report: str) -> list[list[str]]:
    """The report split at blank lines: [title], [section 1], [section 2], [section 3]."""
    return [block.splitlines() for block in report.strip("\n").split("\n\n")]


@pytest.fixture(scope="module")
def shipped():
    """The report for the shipped tournament, and the report it should match."""
    return sections(report_for(FeedClient.from_file(DEFAULT_TOURNAMENT))), sections(EXPECTED.read_text())


def test_title(shipped):
    actual, expected = shipped
    assert actual[0] == expected[0]


def test_early_subs(shipped):
    actual, expected = shipped
    assert actual[1][0] == expected[1][0], "section 1 header"
    assert sorted(actual[1][1:]) == sorted(expected[1][1:])


def test_subs_per_team(shipped):
    actual, expected = shipped
    assert actual[2] == expected[2]


def test_average_minute(shipped):
    actual, expected = shipped
    assert actual[3] == expected[3]


def test_four_sections(shipped):
    actual, _ = shipped
    assert len(actual) == 4


# A tournament small enough to check by hand, with made-up teams. Blue Team's
# substitutions come at 46, 70, 80, and 84 minutes (average 70), so only the
# 46th-minute one is more than 10 before its average. Red Team's come at 72,
# 75, and 90+3, which counts as 93 (average 80), and none of them is early.


def sub(sub_id: str, match: str, team: str, minute: str, slot: int) -> str:
    date = f"2026-06-1{match[-1]}"
    return f"id={sub_id};match={match};date={date};stadium=st01;team={team};minute={minute};slot={slot}"


SMALL = Tournament(
    "Test Cup",
    [("t01", "Blue Team", "Group A"), ("t02", "Red Team", "Group A")],
    [("st01", "Gillette Stadium", "Boston (Foxborough)")],
    ["m001", "m002"],
    [
        sub("s-000001", "m001", "t01", "46", 1),
        sub("s-000002", "m001", "t02", "72", 1),
        sub("s-000003", "m001", "t01", "70", 2),
        sub("s-000004", "m001", "t02", "75", 2),
        sub("s-000005", "m002", "t01", "80", 1),
        sub("s-000006", "m002", "t01", "84", 2),
        sub("s-000007", "m002", "t02", "90+3", 1),
    ],
)


def test_small_tournament():
    assert sections(report_for(FeedClient(SMALL))) == [
        ["Substitution report: Test Cup"],
        [
            "Early substitutions (more than 10 minutes before the team's average)",
            "  2026-06-11  s-000001  Blue Team                   46'  (average 70.0)  Gillette Stadium",
        ],
        [
            "Substitutions per team",
            "  Blue Team                    4",
            "  Red Team                     3",
        ],
        [
            "Average substitution minute",
            "  Blue Team                 70.0",
            "  Red Team                  80.0",
        ],
    ]
