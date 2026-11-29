"""Counts what the report costs.

The fake match feed (client.py) and parse_sub (subs.py) add to METER every
time they run. `make perf` resets it, runs your report, and reads it back.
Your code should never need to touch it.
"""

from collections import Counter


class Meter:
    """Running totals for one report run."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.calls: Counter[str] = Counter()  # round trips, by endpoint
        self.bytes_received = 0  # size of every response body
        self.parses = 0  # calls to parse_sub

    @property
    def round_trips(self) -> int:
        return sum(self.calls.values())


METER = Meter()
