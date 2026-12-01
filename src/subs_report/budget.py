"""Task 3: the report's performance budget, as code.

A budget is a limit on each cost make perf counts: round trips, parses, and
peak memory, on the full tournament, plus whether breaking the Broadcast
Stats team's check (consumers/) is allowed. CI fails when the report goes over it, so
a later change that makes the report cost more is caught before it's merged.
ARTIFACT.md, Task 3, says more.

You write the policy here: how to get from the report's costs to a budget. You
don't type the numbers yourself. `make budget` runs `chosen` on what the report
costs now and writes the costs and the budget to perf_budget.toml.

That file is frozen: its numbers stay the same until you run `make budget`
again, even if you change the report or this file. CI and the grader only read
it; they never recompute it. (If CI recomputed a baseline budget from every new
run, the budget would move with the report, and the report could never go over
it.)

Each function returns a Costs (defined in perf.py), for example
Costs(round_trips=120, parses=900, peak_memory=150_000, breaking_changes=False).
Peak memory is in bytes. Fractions are rounded down when the file is written.
breaking_changes=True lets the Broadcast Stats team's check fail without
failing CI.
"""

from .perf import MEMORY_NOISE, MEMORY_SCORE, PARSES_PER_SUB, ROUND_TRIP_SCORE, STARTER_PEAK, Costs, RunInfo


def from_requirement(run: RunInfo) -> Costs:
    """A budget based on the requirement: the most the assignment allows.

    Written for you; you don't need to change it. `run` says how many
    substitutions the full tournament has, and its round-trip target. Each
    limit comes from perf.py:

    - round trips and peak memory: the point past which that cost's Task 2
      score is 0 (2x the round-trip target, 1.5x the starter's peak)
    - parses: the CPU target, 2 per substitution
    - breaking changes: not allowed, since the Broadcast Stats team asked for
      the report to keep working for them
    """
    return Costs(
        round_trips=ROUND_TRIP_SCORE[0] * run.round_trip_target,
        parses=PARSES_PER_SUB * run.subs,
        peak_memory=MEMORY_SCORE[0] * STARTER_PEAK,
        breaking_changes=False,
    )


def from_baseline(cost: Costs) -> Costs:
    """A budget based on the baseline: what the report costs now.

    `cost` is the full tournament's round trips, parses, and peak memory, as
    make perf counts them, and whether the report breaks the Broadcast Stats
    team's check (cost.breaking_changes). How much headroom to add on top of each is up to
    you: a fixed amount, a percentage, none, or something different per line.

    Round trips and parses come out the same on every computer. Peak memory
    can differ by about 1 KB between your laptop and the dev container (and
    CI runs in the container).

    Headroom per line:

    - round trips and parses: none. They are counts, the same on every
      computer, so any increase is a real change to the report.
    - peak memory: MEMORY_NOISE (2 KB), enough for the laptop/container
      difference and no more.
    - breaking changes: allowed only if the report already breaks the check.
    """
    return Costs(
        round_trips=cost.round_trips,
        parses=cost.parses,
        peak_memory=cost.peak_memory + MEMORY_NOISE,
        breaking_changes=cost.breaking_changes,
    )


def chosen(cost: Costs, run: RunInfo) -> Costs:
    """The budget CI enforces: make budget writes what this returns to perf_budget.toml.

    It can be from_baseline, from_requirement, the stricter of the two, or a
    different choice for each line. make perf and CI check two things about
    it: no line is looser than from_requirement's, and breaking_changes is
    True only if the report really does break the Broadcast Stats team's check.

    Why I chose it: the stricter of the two on every line. The requirement
    only says when the report becomes unacceptable; on its own it would let
    round trips grow from 144 to 210 and peak memory grow about tenfold
    without CI noticing. The baseline catches any regression from what the
    report costs today, and taking the minimum with the requirement keeps
    every line within what the assignment allows even if the baseline were
    ever measured on a more expensive report. breaking_changes stays False:
    this report keeps the Broadcast Stats team's check passing, and a later
    change that breaks it should fail CI rather than slip through.
    """
    base = from_baseline(cost)
    limit = from_requirement(run)
    return Costs(
        round_trips=min(base.round_trips, limit.round_trips),
        parses=min(base.parses, limit.parses),
        peak_memory=min(base.peak_memory, limit.peak_memory),
        breaking_changes=cost.breaking_changes,
    )
