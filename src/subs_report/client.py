"""A fake client for the match feed.

In production this would talk to a data provider's server over the network,
and every method call would be one HTTP request: one round trip. Here the
"server" is one tournament held in memory, so nothing is slow and nothing goes
over a network. Instead, every call is counted (see meter.py), and `make perf`
reports the counts.

Substitutions come back in the feed's raw format. Use parse_sub (subs.py) to
read them.
"""

import json
from pathlib import Path

from .meter import METER
from .tournament import Tournament, read_tournament

PAGE_SIZE = 25  # substitutions per page from list_subs
MAX_BATCH = 25  # most ids get_subs accepts at once


class NotFound(Exception):
    """The feed has no such substitution, team, stadium, or page."""


class FeedClient:
    """One tournament's substitutions, served the way the match feed serves them."""

    def __init__(self, tournament: Tournament) -> None:
        self.tournament = tournament.name
        # The server's side. Responses are built fresh on every call, as if
        # they had just arrived over the network.
        self._raw = [raw.encode() for raw in tournament.raw_subs]
        self._ids = [raw.split(";", 1)[0].removeprefix("id=") for raw in tournament.raw_subs]
        self._team_of = [raw.split("team=", 1)[1].split(";", 1)[0] for raw in tournament.raw_subs]
        self._index = {sub_id: i for i, sub_id in enumerate(self._ids)}
        self._by_team = sorted(range(len(self._raw)), key=lambda i: (self._team_of[i], i))
        self._teams = {tid: (name, group) for tid, name, group in tournament.teams}
        self._stadiums = {sid: (name, city) for sid, name, city in tournament.stadiums}

    @classmethod
    def from_file(cls, path: str | Path) -> "FeedClient":
        return cls(read_tournament(Path(path)))

    def _receive(self, endpoint: str, size: int) -> None:
        METER.calls[endpoint] += 1
        METER.bytes_received += size

    def _sub(self, i: int) -> str:
        return self._raw[i].decode()

    def list_sub_ids(self) -> list[str]:
        """Every substitution id in the tournament, in the order they happened."""
        ids = list(self._ids)
        self._receive("list_sub_ids", sum(len(sub_id) + 3 for sub_id in ids))
        return ids

    def get_sub(self, sub_id: str) -> str:
        """One substitution, as a raw line."""
        if sub_id not in self._index:
            raise NotFound(f"no substitution {sub_id!r}")
        raw = self._sub(self._index[sub_id])
        self._receive("get_sub", len(raw))
        return raw

    def get_subs(self, sub_ids: list[str]) -> list[str]:
        """Up to MAX_BATCH substitutions in one call, as raw lines.

        The order of the results is not guaranteed.
        """
        if len(sub_ids) > MAX_BATCH:
            raise ValueError(f"get_subs takes at most {MAX_BATCH} ids, got {len(sub_ids)}")
        for sub_id in sub_ids:
            if sub_id not in self._index:
                raise NotFound(f"no substitution {sub_id!r}")
        found = sorted(
            (self._index[sub_id] for sub_id in sub_ids),
            key=lambda i: (self._team_of[i], self._ids[i]),
        )
        raws = [self._sub(i) for i in found]
        self._receive("get_subs", sum(len(raw) for raw in raws) + 2)
        return raws

    def list_subs(self, page: int) -> dict:
        """One page of the tournament's substitutions, in the order they happened.

        Pages are numbered from 0. Returns {"subs": [raw lines], "next_page": n},
        where next_page is None on the last page.
        """
        start = page * PAGE_SIZE
        if page < 0 or (start >= len(self._raw) and page != 0):
            raise NotFound(f"no page {page}")
        raws = [self._sub(i) for i in range(start, min(start + PAGE_SIZE, len(self._raw)))]
        next_page = page + 1 if start + PAGE_SIZE < len(self._raw) else None
        self._receive("list_subs", sum(len(raw) for raw in raws) + 30)
        return {"subs": raws, "next_page": next_page}

    def list_subs_by_team(self, page: int) -> dict:
        """One page of the tournament's substitutions, grouped by team.

        All of one team's substitutions come together, in the order they
        happened, then the next team's. Teams come in id order (t01, t02, ...),
        and a team's substitutions can run over from one page to the next.
        Pages are numbered from 0 and look like list_subs pages.
        """
        start = page * PAGE_SIZE
        if page < 0 or (start >= len(self._raw) and page != 0):
            raise NotFound(f"no page {page}")
        raws = [self._sub(i) for i in self._by_team[start : start + PAGE_SIZE]]
        next_page = page + 1 if start + PAGE_SIZE < len(self._raw) else None
        self._receive("list_subs_by_team", sum(len(raw) for raw in raws) + 30)
        return {"subs": raws, "next_page": next_page}

    def get_team(self, team_id: str) -> dict:
        """One team: {"id": ..., "name": ..., "group": ...}."""
        if team_id not in self._teams:
            raise NotFound(f"no team {team_id!r}")
        name, group = self._teams[team_id]
        body = {"id": team_id, "name": name, "group": group}
        self._receive("get_team", len(json.dumps(body)))
        return body

    def get_stadium(self, stadium_id: str) -> dict:
        """One stadium: {"id": ..., "name": ..., "city": ...}."""
        if stadium_id not in self._stadiums:
            raise NotFound(f"no stadium {stadium_id!r}")
        name, city = self._stadiums[stadium_id]
        body = {"id": stadium_id, "name": name, "city": city}
        self._receive("get_stadium", len(json.dumps(body)))
        return body

    def export_all(self) -> str:
        """Every substitution in the tournament in one response, one raw line each.

        Export lines are full records: the usual fields plus the team's and the
        stadium's details. parse_sub reads them like any other raw line.
        """
        body = "\n".join(self._full_record(i) for i in range(len(self._raw)))
        self._receive("export_all", len(body))
        return body

    def _full_record(self, i: int) -> str:
        raw = self._sub(i)
        team_name, group = self._teams[self._team_of[i]]
        stadium_id = raw.split("stadium=", 1)[1].split(";", 1)[0]
        stadium_name, city = self._stadiums[stadium_id]
        return (
            f"{raw};team_name={team_name};group={group};stadium_name={stadium_name};city={city};"
            "source=feed;status=confirmed;revision=1;review=none"
        )
