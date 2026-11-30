"""The tournament substitution report.

build_report writes three sections:

1. Early substitutions: every substitution that came more than EARLY_MARGIN
   minutes before its team's average, one per line, with the stadium.
2. Substitutions per team.
3. Average substitution minute per team.

Section 1 can't judge a team's substitutions until it knows that team's
average, so the report reads the tournament's substitutions twice. The first
pass works out the averages. The second pass (section 1) uses them.

Both passes page through the feed with list_subs, in the order the
substitutions happened, and hold one page at a time. The report keeps only
per-team totals, plus each team's and stadium's name, looked up once. Reading
twice costs a second pass of pages in round trips; keeping the substitutions
between passes would cost memory that grows with the tournament.

The report gets all its data from the match feed (client.py). The feed sends
substitutions as raw lines; parse_sub (subs.py) reads them.
"""

from typing import TextIO

from .client import FeedClient
from .subs import Sub, parse_sub

EARLY_MARGIN = 10  # minutes before the team's average


class SubsReport:
    def __init__(self, client: FeedClient) -> None:
        self.client = client
        self.average_minutes: dict[str, float] = {}
        self.counts: dict[str, int] = {}
        self.team_names: dict[str, str] = {}  # team_id -> name, one lookup per team
        self.stadium_names: dict[str, str] = {}  # stadium_id -> name, one lookup per stadium

    def calc_average_minutes(self) -> None:
        """Pass 1: count and average each team's substitutions."""
        totals: dict[str, int] = {}
        counts: dict[str, int] = {}

        page = 0
        while page is not None:
            body = self.client.list_subs(page)
            for raw in body["subs"]:
                sub = parse_sub(raw)
                name = self.team_name(sub.team_id)
                totals[name] = totals.get(name, 0) + sub.minute
                counts[name] = counts.get(name, 0) + 1
            page = body["next_page"]

        self.counts = counts
        self.average_minutes = {
            name: total / counts[name] for name, total in totals.items()
        }

    def team_name(self, team_id: str) -> str:
        if team_id not in self.team_names:
            self.team_names[team_id] = self.client.get_team(team_id)["name"]
        return self.team_names[team_id]

    def stadium_name(self, stadium_id: str) -> str:
        if stadium_id not in self.stadium_names:
            self.stadium_names[stadium_id] = self.client.get_stadium(stadium_id)["name"]
        return self.stadium_names[stadium_id]


def build_report(client: FeedClient, out: TextIO) -> None:
    """Write the report for the client's tournament to `out`."""
    subs = SubsReport(client)
    subs.calc_average_minutes()

    print(f"Substitution report: {client.tournament}", file=out)
    print(file=out)
    write_early_subs(subs, out)
    print(file=out)
    write_sub_counts(subs.counts, out)
    print(file=out)
    write_average_minutes(subs.average_minutes, out)


# Pass 1 works out the averages (SubsReport.calc_average_minutes); these write
# sections 2 and 3 from it.


def write_sub_counts(counts: dict[str, int], out: TextIO) -> None:
    print("Substitutions per team", file=out)
    for name in sorted(counts):
        print(f"  {name:<24}{counts[name]:>6}", file=out)


def write_average_minutes(averages: dict[str, float], out: TextIO) -> None:
    print("Average substitution minute", file=out)
    for name in sorted(averages):
        print(f"  {name:<24}{averages[name]:>6.1f}", file=out)


# Pass 2: section 1


def write_early_subs(subs: SubsReport, out: TextIO) -> None:
    print(f"Early substitutions (more than {EARLY_MARGIN} minutes before the team's average)", file=out)
    averages = subs.average_minutes
    page = 0
    while page is not None:
        body = subs.client.list_subs(page)
        for raw in body["subs"]:
            sub = parse_sub(raw)
            name = subs.team_name(sub.team_id)
            if sub.minute < averages[name] - EARLY_MARGIN:
                stadium = subs.stadium_name(sub.stadium_id)
                print(early_line(sub, name, averages[name], stadium), file=out)
        page = body["next_page"]


def early_line(sub: Sub, name: str, average: float, stadium: str) -> str:
    """One line of section 1."""
    return f"  {sub.date}  {sub.id}  {name:<24}{sub.clock + chr(39):>7}  (average {average:.1f})  {stadium}"
