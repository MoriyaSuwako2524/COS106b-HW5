"""On-air notes about early substitutions, one per match day.

Owned by the Broadcast Stats team, not by the report's maintainers. They read
the tournament substitution report (what `python -m subs_report` prints) and
write a short note for each match day that had early substitutions, for the
evening highlights show.

    python consumers/broadcast_notes.py REPORT_FILE

test_broadcast_notes.py is their check that the report still works for them.
They asked that it run whenever the report changes.
"""

import sys
from itertools import groupby
from pathlib import Path

EARLY_HEADER = "Early substitutions"


def early_subs(report: str) -> list[tuple[str, str, str, str]]:
    """(date, substitution id, team name, stadium) for each line of the early-substitutions section."""
    lines = report.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(EARLY_HEADER)) + 1
    rows = []
    for line in lines[start:]:
        if not line.strip():
            break
        date, sub_id, rest = line.split(maxsplit=2)
        before, _, stadium = rest.partition(")  ")
        name = before.split("  (average", 1)[0].rsplit(None, 1)[0]
        rows.append((date, sub_id, name, stadium))
    return rows


def notes(report: str) -> list[str]:
    """One note per match day with early substitutions, in date order."""
    result = []
    # Early substitutions come out in the order they happened, so each match
    # day's are next to each other.
    for date, day in groupby(early_subs(report), key=lambda row: row[0]):
        day = list(day)
        teams = sorted({name for _, _, name, _ in day})
        stadiums = sorted({stadium for *_, stadium in day})
        result.append(
            f"{date}: {len(day)} early substitution{'s' if len(day) != 1 else ''}, "
            f"by {', '.join(teams)}, at {', '.join(stadiums)}."
        )
    return result


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[7].strip(), file=sys.stderr)
        return 2
    for note in notes(Path(argv[0]).read_text()):
        print(note)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
