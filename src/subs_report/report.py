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


def build_report(client: FeedClient, out: TextIO) -> None:
    """Write the report for the client's tournament to `out`."""
    raw_subs = fetch_subs(client)

    print(f"Substitution report: {client.tournament}", file=out)
    print(file=out)
    write_early_subs(client, raw_subs, out)
    print(file=out)
    write_sub_counts(client, raw_subs, out)
    print(file=out)
    write_average_minutes(client, raw_subs, out)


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


def count_subs(client: FeedClient, raw_subs: list[str]) -> dict[str, int]:
    """Number of substitutions per team name."""
    counts: dict[str, int] = {}
    for raw in raw_subs:
        sub = parse_sub(raw)
        name = team_name(client, sub.team_id)
        counts[name] = counts.get(name, 0) + 1
    return counts


def average_minutes(client: FeedClient, raw_subs: list[str]) -> dict[str, float]:
    """Average substitution minute per team name."""
    totals: dict[str, int] = {}
    counts: dict[str, int] = {}
    for raw in raw_subs:
        sub = parse_sub(raw)
        name = team_name(client, sub.team_id)
        totals[name] = totals.get(name, 0) + sub.minute
        counts[name] = counts.get(name, 0) + 1
    return {name: totals[name] / counts[name] for name in totals}


def write_sub_counts(client: FeedClient, raw_subs: list[str], out: TextIO) -> None:
    print("Substitutions per team", file=out)
    counts = count_subs(client, raw_subs)
    for name in sorted(counts):
        print(f"  {name:<24}{counts[name]:>6}", file=out)


def write_average_minutes(client: FeedClient, raw_subs: list[str], out: TextIO) -> None:
    print("Average substitution minute", file=out)
    averages = average_minutes(client, raw_subs)
    for name in sorted(averages):
        print(f"  {name:<24}{averages[name]:>6.1f}", file=out)


# Pass 2: section 1


def write_early_subs(client: FeedClient, raw_subs: list[str], out: TextIO) -> None:
    print(f"Early substitutions (more than {EARLY_MARGIN} minutes before the team's average)", file=out)
    averages = average_minutes(client, raw_subs)
    for raw in raw_subs:
        sub = parse_sub(raw)
        name = team_name(client, sub.team_id)
        if sub.minute < averages[name] - EARLY_MARGIN:
            print(early_line(sub, name, averages[name], stadium_name(client, sub.stadium_id)), file=out)


def early_line(sub: Sub, name: str, average: float, stadium: str) -> str:
    """One line of section 1."""
    return f"  {sub.date}  {sub.id}  {name:<24}{sub.clock + chr(39):>7}  (average {average:.1f})  {stadium}"
