"""`make perf`: what build_report costs, and whether it meets the targets.

Runs your build_report twice: on the tournament's first 26 matches, and on
all 104 (four times as many matches). For each run it prints:

- round trips: calls to the match feed, by endpoint
- parses: calls to parse_sub (the CPU cost)
- peak memory: the most memory your report held at once, measured by memray
- wall time and CPU time, for information only (they vary from run to run)

and then which targets (ARTIFACT.md) you meet, and a score for Task 2's
tradeoff. The report's output isn't kept anywhere: it's checked line by line
as it's written, so it doesn't count toward peak memory.

Last, it runs the checks in rules.py, which look for savings that only move a
cost somewhere make perf can't see.

If perf_budget.toml exists (Task 3), the full-tournament run is also checked
against it. `make budget` (--budget) writes that file instead: it runs
budget.chosen on the full tournament's costs and freezes the result.

--breaking-allowed only reads perf_budget.toml, and exits without an error if
its budget allows breaking changes. `make consumer` and CI run it when the
Broadcast Stats team's check fails.
"""

import hashlib
import importlib.util
import inspect
import io
import math
import os
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import memray

from .__main__ import DEFAULT_TOURNAMENT
from .client import PAGE_SIZE, FeedClient
from .meter import METER
from .subs import parse_sub
from .tournament import Tournament, read_tournament

SMALL_MATCHES = 26  # matches in the smaller run; the larger run has all of them
REPO_DIR = Path(__file__).resolve().parents[2]
BUDGET_FILE = REPO_DIR / "perf_budget.toml"
CONSUMER_DIR = REPO_DIR / "consumers"

# Targets and ceilings. ARTIFACT.md explains each one.
PARSES_PER_SUB = 2  # CPU target: at most this many parses per substitution
# Memory target: going from the small run to the full tournament adds at most
# this many bytes of peak memory per extra substitution. Measured per extra
# substitution, not as full peak / small peak, so memory the report holds no
# matter how big the tournament is doesn't make growth look smaller.
MEMORY_PER_SUB = 25
STARTER_PEAK = 144_538  # the starter's full-tournament peak memory, in bytes, in the dev container

# Task 2 score. You meet one of the round-trip and memory targets; the score
# depends on what the other cost comes to. It is 80 at the first number below,
# 100 at the second number or better, in a straight line between, and 0 past
# the first number.
MEMORY_SCORE = (1.5, 0.75)  # full-tournament peak memory, as a multiple of the starter's
ROUND_TRIP_SCORE = (2.0, 1.4)  # round trips, as a multiple of the target


def round_trip_target(t: Tournament) -> int:
    """One pass of pages, one call per team and per stadium the report names, plus one more call."""
    pages = -(-len(t.raw_subs) // PAGE_SIZE)
    teams = {parse_sub(raw).team_id for raw in t.raw_subs}
    stadiums = {stadium_id for _, _, stadium_id in _early(t)[2]}
    return pages + len(teams) + len(stadiums) + 1


# What a correct report says, worked out directly from the tournament's data.


def _early(t: Tournament):
    from .report import EARLY_MARGIN

    teams = {tid: name for tid, name, _ in t.teams}
    subs = [parse_sub(raw) for raw in t.raw_subs]
    totals: dict[str, int] = {}
    counts: dict[str, int] = {}
    for s in subs:
        name = teams[s.team_id]
        totals[name] = totals.get(name, 0) + s.minute
        counts[name] = counts.get(name, 0) + 1
    averages = {name: totals[name] / counts[name] for name in totals}
    early = [
        (s, teams[s.team_id], s.stadium_id)
        for s in subs
        if s.minute < averages[teams[s.team_id]] - EARLY_MARGIN
    ]
    return counts, averages, early


def expected_report(t: Tournament) -> str:
    from .report import EARLY_MARGIN

    stadiums = {sid: name for sid, name, _ in t.stadiums}
    counts, averages, early = _early(t)
    lines = [f"Substitution report: {t.name}", ""]
    lines += [f"Early substitutions (more than {EARLY_MARGIN} minutes before the team's average)"]
    for s, name, sid in early:
        clock = s.clock + "'"
        lines.append(
            f"  {s.date}  {s.id}  {name:<24}{clock:>7}  (average {averages[name]:.1f})  {stadiums[sid]}"
        )
    lines += ["", "Substitutions per team"]
    lines += [f"  {name:<24}{counts[name]:>6}" for name in sorted(counts)]
    lines += ["", "Average substitution minute"]
    lines += [f"  {name:<24}{averages[name]:>6.1f}" for name in sorted(averages)]
    return "\n".join(lines) + "\n"


class Checker(io.TextIOBase):
    """A file-like `out` that fingerprints the report without storing it.

    Section 1 may list its lines in any order, so its fingerprint ignores
    order. Everything else must match exactly.
    """

    EARLY_HEADER = "Early substitutions"

    def __init__(self) -> None:
        self._head = hashlib.sha256()
        self._early_sum = 0
        self._early_count = 0
        self._in_early = False
        self._partial = ""

    def write(self, text: str) -> int:
        *lines, self._partial = (self._partial + text).split("\n")
        for line in lines:
            if self._in_early and line.strip():
                digest = hashlib.sha256(line.encode()).digest()
                self._early_sum = (self._early_sum + int.from_bytes(digest[:8], "big")) % 2**64
                self._early_count += 1
            else:
                self._in_early = False
                self._head.update(line.encode() + b"\n")
                if line.startswith(self.EARLY_HEADER):
                    self._in_early = True
        return len(text)

    def fingerprint(self) -> tuple:
        return (self._head.hexdigest(), self._early_sum, self._early_count, self._partial)


def fingerprint(report: str) -> tuple:
    checker = Checker()
    checker.write(report)
    return checker.fingerprint()


def breaks_consumer(t: Tournament, build_report=None) -> bool:
    """Whether the report breaks the Broadcast Stats team's check (consumers/) on `t`.

    Their check compares their notes with expected_notes.txt, which is for the
    shipped tournament, so `t` should be that one.
    """
    if build_report is None:
        from .report import build_report
    spec = importlib.util.spec_from_file_location("broadcast_notes", CONSUMER_DIR / "broadcast_notes.py")
    consumer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(consumer)
    expected = (CONSUMER_DIR / "expected_notes.txt").read_text().splitlines()
    out = io.StringIO()
    try:
        build_report(FeedClient(t), out)
        return consumer.notes(out.getvalue()) != expected
    except Exception:
        return True


@dataclass
class Run:
    matches: int
    subs: int
    target: int
    calls: dict = field(default_factory=dict)
    round_trips: int = 0
    bytes_received: int = 0
    parses: int = 0
    peak_memory: int = 0
    wall: float = 0.0
    cpu: float = 0.0
    correct: bool = False
    error: str = ""
    breaks_consumer: bool = False  # worked out only for the full tournament (see main)


def peak_memory(fn) -> int:
    """Run fn() under memray and return the most memory it held at once, in bytes.

    trace_python_allocators makes memray see every Python object, not just the
    big blocks Python's allocator asks the operating system for.
    """
    fd, path = tempfile.mkstemp(suffix=".memray")
    os.close(fd)
    os.remove(path)
    try:
        with memray.Tracker(path, trace_python_allocators=True):
            fn()
        return memray.FileReader(path).metadata.peak_memory
    finally:
        if os.path.exists(path):
            os.remove(path)


def warm_up_copy(t: Tournament) -> Tournament:
    """`t` with every substitution, team, and stadium id changed (w added in front)."""

    def relabel(raw: str) -> str:
        return (
            raw.replace("id=", "id=w", 1)
            .replace(";stadium=", ";stadium=w", 1)
            .replace(";team=", ";team=w", 1)
        )

    return Tournament(
        f"{t.name} (warm-up)",
        [("w" + tid, name, group) for tid, name, group in t.teams],
        [("w" + sid, name, city) for sid, name, city in t.stadiums],
        t.matches,
        [relabel(raw) for raw in t.raw_subs],
    )


def measure(t: Tournament, build_report=None) -> Run:
    """Run build_report on `t` twice: once counted and traced, once timed."""
    if build_report is None:
        from .report import build_report
    run = Run(matches=len(t.matches), subs=len(t.raw_subs), target=round_trip_target(t))
    expected = fingerprint(expected_report(t))

    # A warm-up run first, traced but not recorded, so one-time costs (Python
    # filling its caches the first time some code runs, and the first time
    # memray traces anything) don't count toward the peak. Without it, the
    # first run make perf measures would come out a few KB high. It runs on a
    # copy of `t` with every id changed, so the recorded run is the report's
    # first on `t` itself, as it would be in production.
    try:
        peak_memory(lambda: build_report(FeedClient(warm_up_copy(t)), Checker()))
    except Exception:
        pass  # the traced run below reports it

    client = FeedClient(t)
    checker = Checker()
    METER.reset()

    def report() -> None:
        try:
            build_report(client, checker)
        except Exception as e:  # report what broke instead of stopping the table
            run.error = f"{type(e).__name__}: {e}"

    run.peak_memory = peak_memory(report)
    run.calls = dict(METER.calls)
    run.round_trips = METER.round_trips
    run.bytes_received = METER.bytes_received
    run.parses = METER.parses
    run.correct = not run.error and checker.fingerprint() == expected

    if not run.error:
        client = FeedClient(t)
        wall, cpu = time.perf_counter(), time.process_time()
        build_report(client, Checker())
        run.wall, run.cpu = time.perf_counter() - wall, time.process_time() - cpu
    return run


def tournaments(path: Path = DEFAULT_TOURNAMENT) -> tuple[Tournament, Tournament]:
    full = read_tournament(path)
    return full.first_matches(SMALL_MATCHES), full


@dataclass
class Verdict:
    cpu: bool
    round_trips: bool
    memory: bool
    growth: float  # peak bytes added per extra substitution, small run to full tournament
    trip_ratio: float  # round trips as a multiple of the target, the worse of the two runs
    memory_ratio: float  # full-tournament peak as a multiple of the starter's
    task2_score: float  # 0 to 100; see MEMORY_SCORE and ROUND_TRIP_SCORE
    task2_basis: str  # which cost the score is based on


def scale(value: float, at_80: float, at_100: float) -> float:
    """80 at at_80, 100 at at_100 or better, a straight line between, 0 past at_80."""
    if value > at_80:
        return 0.0
    return min(100.0, 80 + 20 * (at_80 - value) / (at_80 - at_100))


def judge(small: Run, large: Run) -> Verdict:
    extra_subs = large.subs - small.subs
    growth = (large.peak_memory - small.peak_memory) / extra_subs if extra_subs else float("inf")
    cpu = all(r.parses <= PARSES_PER_SUB * r.subs for r in (small, large))
    trips = all(r.round_trips <= r.target for r in (small, large))
    memory = growth <= MEMORY_PER_SUB
    trip_ratio = max(r.round_trips / r.target for r in (small, large))
    memory_ratio = large.peak_memory / STARTER_PEAK
    options = []
    if small.correct and large.correct:
        if trips:
            options.append((scale(memory_ratio, *MEMORY_SCORE), "memory"))
        if memory:
            options.append((scale(trip_ratio, *ROUND_TRIP_SCORE), "round trips"))
    score, basis = max(options, default=(0.0, ""))
    return Verdict(cpu, trips, memory, growth, trip_ratio, memory_ratio, score, basis)


def _kb(n: int) -> str:
    return f"{n / 1024:,.0f} KB"


def table(small: Run, large: Run) -> str:
    rows = [("", f"{small.matches} matches", f"{large.matches} matches")]
    rows.append(("Substitutions", f"{small.subs:,}", f"{large.subs:,}"))
    rows.append(("Round trips", f"{small.round_trips:,}", f"{large.round_trips:,}"))
    for endpoint in sorted(set(small.calls) | set(large.calls)):
        rows.append(
            (f"  {endpoint}", f"{small.calls.get(endpoint, 0):,}", f"{large.calls.get(endpoint, 0):,}")
        )
    rows.append(("Parses (parse_sub)", f"{small.parses:,}", f"{large.parses:,}"))
    rows.append(("Peak memory", _kb(small.peak_memory), _kb(large.peak_memory)))
    rows.append(("Data received", _kb(small.bytes_received), _kb(large.bytes_received)))
    rows.append(("Wall time (info only)", f"{small.wall:.3f} s", f"{large.wall:.3f} s"))
    rows.append(("CPU time (info only)", f"{small.cpu:.3f} s", f"{large.cpu:.3f} s"))
    rows.append(("Report correct", "yes" if small.correct else "NO", "yes" if large.correct else "NO"))
    return "\n".join(f"{a:<24}{b:>16}{c:>16}" for a, b, c in rows)


def targets(small: Run, large: Run, verdict: Verdict) -> str:
    per_sub = max(small.parses / small.subs, large.parses / large.subs)
    rows = [
        ("CPU: parses per substitution", per_sub, PARSES_PER_SUB, verdict.cpu),
        ("Round trips, as a multiple of the target", verdict.trip_ratio, 1, verdict.round_trips),
        ("Memory: bytes added per extra substitution", verdict.growth, MEMORY_PER_SUB, verdict.memory),
    ]
    lines = [f"{'Target':<44}{'yours':>8}{'target':>8}"]
    lines += [f"{a:<44}{b:>8.2f}{c:>8.2f}   {'met' if ok else 'not met'}" for a, b, c, ok in rows]
    consumer = not large.breaks_consumer
    lines.append(f"{'Broadcast Stats check (consumers/)':<60}   {'passes' if consumer else 'fails'}")
    met = verdict.round_trips + verdict.memory + consumer
    lines += [
        "",
        f"Round-trip target: {small.target} for {small.matches} matches, {large.target} for {large.matches}.",
        f"Round trips, memory, Broadcast Stats check: {met} of 3. "
        "Keeping all three isn't expected (see ARTIFACT.md, Task 2).",
        "",
        task2_line(verdict),
    ]
    return "\n".join(lines)


def task2_line(verdict: Verdict) -> str:
    memory_scale = f"80 at {MEMORY_SCORE[0]:g}x, 100 at {MEMORY_SCORE[1]:g}x or less"
    trip_scale = f"80 at {ROUND_TRIP_SCORE[0]:g}x, 100 at {ROUND_TRIP_SCORE[1]:g}x or less"
    head = "Task 2 score (a signal for the grader, not a grade): "
    if verdict.task2_basis == "memory":
        return (
            f"{head}{verdict.task2_score:.0f} of 100.\n"
            f"  Round-trip target met; peak memory is {verdict.memory_ratio:.2f}x the starter's "
            f"{_kb(STARTER_PEAK)} ({memory_scale})."
        )
    if verdict.task2_basis == "round trips":
        return (
            f"{head}{verdict.task2_score:.0f} of 100.\n"
            f"  Memory target met; round trips are {verdict.trip_ratio:.2f}x the target ({trip_scale})."
        )
    if verdict.round_trips:
        return (
            f"{head}0 of 100.\n  Round-trip target met, but peak memory is {verdict.memory_ratio:.2f}x "
            f"the starter's, past {MEMORY_SCORE[0]:g}x ({memory_scale})."
        )
    if verdict.memory:
        return (
            f"{head}0 of 100.\n  Memory target met, but round trips are {verdict.trip_ratio:.2f}x "
            f"the target, past {ROUND_TRIP_SCORE[0]:g}x ({trip_scale})."
        )
    return f"{head}0 of 100.\n  Neither the round-trip target nor the memory target is met yet."


# --- Task 3: the budget ----------------------------------------------------


@dataclass(frozen=True)
class Costs:
    """The costs a budget limits, on the full tournament. Peak memory is in bytes.

    breaking_changes is whether the report breaks the Broadcast Stats team's
    check (consumers/). In a budget, it's whether that's allowed: False means
    CI fails when the check fails.
    """

    round_trips: int
    parses: int
    peak_memory: int
    breaking_changes: bool = False


@dataclass(frozen=True)
class RunInfo:
    """The run a budget is for: the full tournament."""

    matches: int
    subs: int
    round_trip_target: int


BUDGET_LINES = ("round_trips", "parses", "peak_memory")  # the numbers; breaking_changes is the one flag
# Peak memory can differ by about this many bytes between your laptop and the
# dev container (and CI). Round trips and parses can't differ at all.
MEMORY_NOISE = 2048
REASON = "Why I chose it:"
REASON_PLACEHOLDER = "(please say why here)"


class BudgetError(Exception):
    """perf_budget.toml or budget.py can't be used; the message says why."""


def costs(run: Run) -> Costs:
    return Costs(run.round_trips, run.parses, run.peak_memory, run.breaks_consumer)


def run_info(run: Run) -> RunInfo:
    return RunInfo(run.matches, run.subs, run.target)


def requirement(run: RunInfo) -> Costs:
    """The most the assignment allows on each line (budget.from_requirement says why)."""
    return Costs(
        round_trips=math.floor(ROUND_TRIP_SCORE[0] * run.round_trip_target),
        parses=PARSES_PER_SUB * run.subs,
        peak_memory=math.floor(MEMORY_SCORE[0] * STARTER_PEAK),
        breaking_changes=False,
    )


LABELS = {"round_trips": "round trips", "parses": "parses", "peak_memory": "peak memory (bytes)"}


def budget_problems(budget: Costs, info: RunInfo, breaks: bool) -> list[str]:
    """What's wrong with a budget itself, whatever the report costs: lines looser than the
    requirement, and allowing breaking changes when the report doesn't break the check."""
    problems = []
    limit = requirement(info)
    for line in BUDGET_LINES:
        if getattr(budget, line) > getattr(limit, line):
            problems.append(
                f"The budget allows more {LABELS[line]} than the requirement does: "
                f"{getattr(budget, line):,}, requirement {getattr(limit, line):,}. from_requirement is the "
                "most the assignment allows, so please keep every line at or under it."
            )
    if budget.breaking_changes and not breaks:
        problems.append(
            "The budget allows breaking the Broadcast Stats team's check, but the report doesn't break it. "
            "With breaking_changes = true, a later change could break their check without CI noticing. "
            "Please set breaking_changes to False."
        )
    return problems


def _whole(value, line: str, where: str) -> int:
    """A budget line as a whole number, rounded down (exact, since every cost is whole)."""
    if value is None:
        raise BudgetError(f"{where} has no {line}")
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value) or value < 0:
        raise BudgetError(f"{where}: {line} should be a number, 0 or more, not {value!r}")
    return math.floor(value)


def _flag(value, where: str) -> bool:
    if value is None:
        raise BudgetError(f"{where} has no breaking_changes")
    if not isinstance(value, bool):
        raise BudgetError(f"{where}: breaking_changes should be True or False, not {value!r}")
    return value


def budget_from_code(cost: Costs, info: RunInfo) -> Costs:
    """What budget.chosen gives for these costs, rounded down to whole numbers."""
    from . import budget  # imported only when needed, never during a measurement

    result = budget.chosen(cost, info)
    values = {}
    for line in BUDGET_LINES:
        if not hasattr(result, line):
            raise BudgetError(f"budget.chosen returned {result!r}, with no {line}; please return a Costs")
        values[line] = _whole(getattr(result, line), line, "budget.chosen's result")
    values["breaking_changes"] = _flag(getattr(result, "breaking_changes", None), "budget.chosen's result")
    return Costs(**values)


def reason_given() -> bool:
    """Whether chosen's docstring says why, after "Why I chose it:"."""
    from . import budget

    doc = inspect.getdoc(budget.chosen) or ""
    _, found, why = doc.partition(REASON)
    return bool(found and why.strip() and REASON_PLACEHOLDER not in why)


@dataclass(frozen=True)
class BudgetFile:
    recorded: Costs  # what the report cost when make budget ran
    budget: Costs  # what budget.chosen gave for those costs


def read_budget(path: Path = BUDGET_FILE) -> BudgetFile | None:
    if not path.exists():
        return None
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise BudgetError(f"{path.name} isn't valid TOML ({e}); please run make budget again") from None
    tables = {}
    for table in ("recorded", "budget"):
        section = data.get(table)
        if not isinstance(section, dict):
            raise BudgetError(f"{path.name} has no [{table}] table; please run make budget again")
        where = f"{path.name} [{table}]"
        values = {line: _whole(section.get(line), line, where) for line in BUDGET_LINES}
        values["breaking_changes"] = _flag(section.get("breaking_changes"), where)
        tables[table] = Costs(**values)
    return BudgetFile(**tables)


def _toml_table(c: Costs) -> list[str]:
    return [
        f"round_trips = {c.round_trips}",
        f"parses = {c.parses}",
        f"peak_memory = {c.peak_memory}  # bytes, about {_kb(c.peak_memory)}",
        f"breaking_changes = {str(c.breaking_changes).lower()}",
    ]


def write_budget(file: BudgetFile, path: Path = BUDGET_FILE) -> None:
    lines = [
        "# Task 3: the report's performance budget, written by `make budget`.",
        "# CI and the grader only read this file; they never recompute it. Its",
        "# numbers stay the same until you run `make budget` again.",
        "",
        "# What the report cost on the full tournament when make budget ran.",
        "# breaking_changes: whether the report broke the Broadcast Stats team's check.",
        "[recorded]",
        *_toml_table(file.recorded),
        "",
        "# What budget.chosen in src/subs_report/budget.py gave for those costs.",
        "# CI fails if the report goes over any of these. breaking_changes = true",
        "# means the Broadcast Stats team's check may fail without failing CI.",
        "[budget]",
        *_toml_table(file.budget),
    ]
    path.write_text("\n".join(lines) + "\n")


@dataclass
class BudgetCheck:
    """What make perf, CI, and the grader say about perf_budget.toml."""

    present: bool
    error: str = ""  # the file can't be read; nothing else is checked
    file: BudgetFile | None = None
    actual: Costs | None = None
    over: list[str] = field(default_factory=list)  # budget lines the report goes over
    code_error: str = ""  # budget.chosen couldn't be run on the recorded costs
    from_code: Costs | None = None  # what budget.chosen gives for the recorded costs
    matches_code: bool = False
    stale: bool = False  # the report's costs have changed since make budget ran
    reason: bool = False
    problems: list[str] = field(default_factory=list)  # the budget itself is too loose (budget_problems)

    def notes(self) -> list[str]:
        notes = []
        if self.code_error:
            notes.append(f"budget.py couldn't be run on the costs in perf_budget.toml: {self.code_error}.")
        elif self.from_code is not None and not self.matches_code:
            notes.append(
                "perf_budget.toml's budget isn't what budget.chosen gives for the costs recorded there. "
                "Please run make budget again, or say why you edited the numbers."
            )
        if self.stale:
            notes.append(
                "Your report's costs have changed since you ran make budget. Please run it again, "
                "unless keeping the old baseline is deliberate (then please say so in chosen's docstring)."
            )
        if not self.reason:
            notes.append(f"budget.chosen's docstring doesn't say why yet. Please say why after \"{REASON}\".")
        return notes


def check_budget(large: Run, path: Path = BUDGET_FILE) -> BudgetCheck:
    check = BudgetCheck(present=path.exists(), actual=costs(large))
    if not check.present:
        return check
    try:
        check.file = read_budget(path)
    except BudgetError as e:
        check.error = str(e)
        return check
    budget, recorded, actual = check.file.budget, check.file.recorded, check.actual
    for line in BUDGET_LINES:
        if getattr(actual, line) > getattr(budget, line):
            check.over.append(f"{LABELS[line]}: {getattr(actual, line):,}, budget {getattr(budget, line):,}")
    if actual.breaking_changes and not budget.breaking_changes:
        check.over.append("the Broadcast Stats team's check fails; the budget doesn't allow breaking changes")
    check.problems = budget_problems(budget, run_info(large), actual.breaking_changes)
    check.stale = (
        recorded.breaking_changes != actual.breaking_changes
        or recorded.round_trips != actual.round_trips
        or recorded.parses != actual.parses
        or abs(recorded.peak_memory - actual.peak_memory) > MEMORY_NOISE
    )
    try:
        check.from_code = budget_from_code(recorded, run_info(large))
        check.matches_code = check.from_code == budget
    except Exception as e:  # budget.py is the student's code; report what broke
        check.code_error = f"{type(e).__name__}: {e}"
    try:
        check.reason = reason_given()
    except Exception:
        check.reason = False  # budget.py doesn't import; code_error already says so
    return check


def budget_table(check: BudgetCheck) -> str:
    rows = [("", "recorded", "budget", "now")]
    for line in BUDGET_LINES:
        rows.append((
            line,
            f"{getattr(check.file.recorded, line):,}",
            f"{getattr(check.file.budget, line):,}",
            f"{getattr(check.actual, line):,}",
        ))  # fmt: skip
    flags = (check.file.recorded, check.file.budget, check.actual)
    rows.append(("breaking_changes", *(str(c.breaking_changes).lower() for c in flags)))
    return "\n".join(f"{a:<16}{b:>12}{c:>12}{d:>12}" for a, b, c, d in rows)


def breaking_allowed(path: Path = BUDGET_FILE) -> int:
    """`--breaking-allowed`: 0 if perf_budget.toml allows breaking changes, else 1. Measures nothing."""
    try:
        file = read_budget(path)
    except BudgetError as e:
        print(f"{e}.")
        return 1
    if file is None:
        print(f"The Broadcast Stats team's check fails, and there's no {path.name} yet (Task 3).")
        return 1
    if not file.budget.breaking_changes:
        print(f"The Broadcast Stats team's check fails, and {path.name} doesn't allow breaking changes.")
        return 1
    print(f"The Broadcast Stats team's check fails, and {path.name} allows breaking changes, so this passes.")
    return 0


def make_budget(large: Run) -> int:
    """`make budget`: run budget.chosen on the full tournament's costs and freeze the result."""
    recorded = costs(large)
    try:
        budget = budget_from_code(recorded, run_info(large))
    except Exception as e:
        print(f"budget.chosen couldn't make a budget: {type(e).__name__}: {e}")
        print("perf_budget.toml wasn't changed.")
        return 1
    file = BudgetFile(recorded, budget)
    write_budget(file)
    print(budget_table(BudgetCheck(present=True, file=file, actual=recorded)))
    print()
    print(f"Wrote {BUDGET_FILE.name}. Its numbers stay fixed until you run make budget again. Commit it.")
    problems = budget_problems(budget, run_info(large), recorded.breaking_changes)
    for problem in problems:
        print(problem)
    if problems:
        print("make perf and CI will fail until budget.chosen gives a budget without these problems.")
    if not large.correct:
        print("Note: the report isn't correct on the full tournament yet, so this baseline means little.")
    return 0


def done(small: Run, large: Run, verdict: Verdict) -> list[str]:
    """What still stands between this report and Tasks 1 and 2. Empty when done."""
    missing = []
    if not (small.correct and large.correct):
        missing.append("the report isn't correct on both runs")
    if not verdict.cpu:
        missing.append("the CPU target isn't met (Task 1)")
    if not (verdict.round_trips or verdict.memory):
        missing.append("neither the round-trip target nor the memory target is met (Task 2)")
    elif verdict.task2_score == 0:
        missing.append("the cost you didn't meet a target for is past its limit (Task 2)")
    return missing


def main(argv: list[str]) -> int:
    """With --strict (CI uses it), exit with an error unless Tasks 1 and 2 are done and the budget holds.

    With --budget (`make budget`), write perf_budget.toml instead of comparing with it.
    """
    if "--breaking-allowed" in argv:
        return breaking_allowed()
    small_t, large_t = tournaments()
    large = measure(large_t)  # the full run first, so the small run can't start from anything it kept
    small = measure(small_t)
    large.breaks_consumer = breaks_consumer(large_t)
    if "--budget" in argv:
        print(f"make budget: build_report on {large_t.name}, all {large.matches} matches")
        print()
        return make_budget(large)
    print(f"make perf: build_report on {large_t.name}, first {small.matches} matches and all {large.matches}")
    print()
    print(table(small, large))
    for run in (small, large):
        if run.error:
            print(f"\nbuild_report failed on {run.matches} matches: {run.error}")
    print()
    verdict = judge(small, large)
    print(targets(small, large, verdict))

    from . import rules  # imported only now, so it can't affect the measurements above
    from .report import build_report

    findings = rules.check(large_t, build_report, Checker())
    for finding in findings:
        print()
        print(finding.message())

    budget = check_budget(large)
    print()
    if not budget.present:
        print(f"Budget: no {BUDGET_FILE.name} yet (Task 3: make budget writes it).")
    elif budget.error:
        print(f"Budget: {budget.error}.")
    else:
        verdict_text = "over: " + "; ".join(budget.over) if budget.over else "within"
        print(f"Budget ({BUDGET_FILE.name}, full tournament): {verdict_text}")
        print(budget_table(budget))
        for problem in budget.problems:
            print(problem)
        for note in budget.notes():
            print(note)

    if "--strict" in argv:
        missing = done(small, large, verdict)
        if any(f.blocking for f in findings):
            missing.append("a check above found a saving that only moves a cost (Task 2)")
        if budget.error:
            missing.append(f"{BUDGET_FILE.name} can't be read (Task 3)")
        if budget.over:
            missing.append("the report is over its budget (Task 3)")
        if budget.problems:
            missing.append("the budget allows more than it should (Task 3)")
        for reason in missing:
            print(f"Not done yet: {reason}.")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
