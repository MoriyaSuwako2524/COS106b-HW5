"""The tournament substitution report.

build_report writes three sections:

1. Early substitutions: every substitution that came more than EARLY_MARGIN
   minutes before its team's average, one per line, with the stadium.
2. Substitutions per team.
3. Average substitution minute per team.

Section 1 can't judge a team's substitutions until it knows that team's
average, so the report reads the tournament's substitutions twice. The first
pass works out the averages. The second pass (section 1) uses them.

The report gets all its data from the match feed (client.py). The feed sends
substitutions as raw lines; parse_sub (subs.py) reads them.
"""

from typing import TextIO

from .client import FeedClient
from .subs import Sub, parse_sub

EARLY_MARGIN = 10  # minutes before the team's average


class SubsReport:
    def __init__(self, client: FeedClient) -> None:
        self.average_minutes = None
        self.raw_subs = fetch_subs(client)
        self.counts: dict[str, int] = {}

    def calc_average_minutes(self, client: FeedClient) -> None:
        totals: dict[str, int] = {}
        counts: dict[str, int] = {}
        earliest: dict[str, int] = {}
        names: dict[str, str] = {}
        self.subs: list[tuple[Sub, str]] = []

        for raw in self.raw_subs:
            sub = parse_sub(raw)
            if sub.team_id not in names:
                names[sub.team_id] = team_name(client, sub.team_id)
            name = names[sub.team_id]
            self.subs.append((sub, name))
            minute = sub.minute

            totals[name] = totals.get(name, 0) + minute
            counts[name] = counts.get(name, 0) + 1
            earliest[name] = min(earliest.get(name, minute), minute)

        self.counts = counts
        self.average_minutes = {
            name: total / counts[name] for name, total in totals.items()
        }

        self.team_index = {name: i for i, name in enumerate(totals)}
        self.early_mask = 0

        for name, i in self.team_index.items():
            if earliest[name] < self.average_minutes[name] - EARLY_MARGIN:
                self.early_mask |= 1 << i


def build_report(client: FeedClient, out: TextIO) -> None:
    """Write the report for the client's tournament to `out`."""
    subs = SubsReport(client)
    subs.calc_average_minutes(client)

    print(f"Substitution report: {client.tournament}", file=out)
    print(file=out)
    write_early_subs(client, subs, out)
    print(file=out)
    write_sub_counts(subs.counts, out)
    print(file=out)
    write_average_minutes(subs.average_minutes, out)


def fetch_subs(client: FeedClient) -> list[str]:
    """Every substitution in the tournament, as raw lines."""
    raw_subs = []
    for sub_id in client.list_sub_ids():
        raw_subs.append(client.get_sub(sub_id))
    return raw_subs


def team_name(client: FeedClient, team_id: str) -> str:
    return client.get_team(team_id)["name"]


def stadium_name(client: FeedClient, stadium_id: str) -> str:
    return client.get_stadium(stadium_id)["name"]


# Pass 1: the averages, and sections 2 and 3


def write_sub_counts(counts: dict[str, int], out: TextIO) -> None:
    print("Substitutions per team", file=out)
    for name in sorted(counts):
        print(f"  {name:<24}{counts[name]:>6}", file=out)


def write_average_minutes(averages: dict[str, float], out: TextIO) -> None:
    print("Average substitution minute", file=out)
    for name in sorted(averages):
        print(f"  {name:<24}{averages[name]:>6.1f}", file=out)


# Pass 2: section 1


def write_early_subs(client: FeedClient, subs: SubsReport, out: TextIO) -> None:
    print(f"Early substitutions (more than {EARLY_MARGIN} minutes before the team's average)", file=out)
    averages = subs.average_minutes
    for sub, name in subs.subs:
        if sub.minute < averages[name] - EARLY_MARGIN:
            print(early_line(sub, name, averages[name], stadium_name(client, sub.stadium_id)), file=out)


def early_line(sub: Sub, name: str, average: float, stadium: str) -> str:
    """One line of section 1."""
    return f"  {sub.date}  {sub.id}  {name:<24}{sub.clock + chr(39):>7}  (average {average:.1f})  {stadium}"