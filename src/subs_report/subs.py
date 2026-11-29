"""Substitutions, and how to read them from the feed's raw format.

The match feed sends each substitution as one line of `key=value` pairs:

    id=s-aceae6;match=m001;date=2026-06-11;stadium=st08;team=t39;minute=56;slot=1

`minute` is the match clock, so stoppage time looks like `90+2` and extra
time like `105`. `slot` is 1 for a team's first substitution of the match,
2 for its second, and so on.

parse_sub turns that line into a Sub. Parsing is the CPU cost that
`make perf` counts, so every parse goes through this function.
"""

from dataclasses import dataclass

from .meter import METER


@dataclass(frozen=True)
class Sub:
    id: str
    match_id: str
    date: str
    stadium_id: str
    team_id: str
    clock: str  # as the feed sends it: "56", "45+2", "105"
    slot: int

    @property
    def minute(self) -> int:
        """Minutes played when the substitution happened. Stoppage time counts: 90+2 is 92."""
        base, _, extra = self.clock.partition("+")
        return int(base) + int(extra or 0)


def parse_sub(raw: str) -> Sub:
    """Decode one raw substitution line. Each call counts as one parse."""
    METER.parses += 1
    fields = dict(pair.split("=", 1) for pair in raw.split(";"))
    return Sub(
        id=fields["id"],
        match_id=fields["match"],
        date=fields["date"],
        stadium_id=fields["stadium"],
        team_id=fields["team"],
        clock=fields["minute"],
        slot=int(fields["slot"]),
    )
