"""Tournaments: reading tournament files.

A tournament file looks like this:

    tournament World Cup 2026
    team t27|Mexico|Group A
    ...
    stadium st08|Estadio Azteca|Mexico City
    ...
    match m001|2026-06-11|t27|t39|st08
    sub id=s-aceae6;match=m001;date=2026-06-11;stadium=st08;team=t39;minute=56;slot=1
    ...

Matches are numbered in kickoff order, and substitutions appear in the order
they happened. Only the fake feed (client.py) and `make perf` read tournament
files. The report gets its data from the feed.

The data is real: data/SOURCE.md says where it comes from.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class Tournament:
    name: str
    teams: list[tuple[str, str, str]]  # (id, name, group)
    stadiums: list[tuple[str, str, str]]  # (id, name, city)
    matches: list[str]  # match ids, in kickoff order
    raw_subs: list[str]  # in the order they happened

    def first_matches(self, n: int) -> "Tournament":
        """The same tournament cut off after its first n matches."""
        kept = set(self.matches[:n])
        return Tournament(
            f"{self.name}, first {n} matches",
            self.teams,
            self.stadiums,
            self.matches[:n],
            [raw for raw in self.raw_subs if raw.split(";", 2)[1].removeprefix("match=") in kept],
        )


def read_tournament(path: Path) -> Tournament:
    name = ""
    teams, stadiums, matches, raw_subs = [], [], [], []
    for line in Path(path).read_text().splitlines():
        kind, _, rest = line.partition(" ")
        if kind == "tournament":
            name = rest
        elif kind == "team":
            tid, team, group = rest.split("|")
            teams.append((tid, team, group))
        elif kind == "stadium":
            sid, stadium, city = rest.split("|")
            stadiums.append((sid, stadium, city))
        elif kind == "match":
            matches.append(rest.split("|", 1)[0])
        elif kind == "sub":
            raw_subs.append(rest)
    return Tournament(name, teams, stadiums, matches, raw_subs)
