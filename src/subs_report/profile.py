"""Profile build_report on the full tournament: `make profile` and `make memprofile`.

    python -m subs_report.profile cpu    # cProfile: which functions run, how often, how long
    python -m subs_report.profile mem    # memray: what is in memory at the peak
    python -m subs_report.profile both   # both (make perf-before and perf-after save this)

Both trace only build_report, the same thing `make perf` measures. Loading the
tournament into the fake feed (the server's side) happens before tracing
starts, so it doesn't show up, and the report's output is thrown away as it's
written, as in `make perf`.

`mem` writes memprofile.bin and prints a summary of it. File paths in the
summary are relative to this repository, so the output is safe to commit. You
can run memray's own reporters on the same file, for example
`memray flamegraph memprofile.bin`, which writes a page you can open in a
browser, `memray summary memprofile.bin`, or `memray tree memprofile.bin`,
which is interactive (q quits). Those show full paths on your machine, so
don't commit their output.
"""

import cProfile
import io
import os
import pstats
import sys
import sysconfig
from collections import defaultdict
from pathlib import Path

import memray

from .__main__ import DEFAULT_TOURNAMENT
from .client import FeedClient
from .report import build_report

MEM_FILE = Path("memprofile.bin")
REPO_DIR = Path(__file__).resolve().parents[2]
STDLIB_DIR = Path(sysconfig.get_paths()["stdlib"]).resolve()
SKIP = {Path(__file__).resolve()}  # this file's own frames, outside build_report


def cpu(top: int = 20) -> str:
    client = FeedClient.from_file(DEFAULT_TOURNAMENT)
    profiler = cProfile.Profile()
    with open(os.devnull, "w") as out:
        profiler.runcall(build_report, client, out)
    text = io.StringIO()
    stats = pstats.Stats(profiler, stream=text).strip_dirs().sort_stats("cumulative")
    stats.print_stats(top)
    return "CPU profile (cProfile), full tournament, sorted by cumulative time\n" + text.getvalue()


def record_memory(path: Path = MEM_FILE) -> None:
    """Write a memray profile of build_report to `path`.

    It runs the report the way `make perf` does (an untraced warm-up first,
    output checked and thrown away as it's written), so the peak here is
    close to make perf's full-tournament peak.
    """
    from .perf import Checker, tournaments

    tournament = tournaments()[1]
    build_report(FeedClient(tournament), Checker())
    client, out = FeedClient(tournament), Checker()
    path.unlink(missing_ok=True)
    with memray.Tracker(path, trace_python_allocators=True):
        build_report(client, out)


def shown_path(filename: str) -> str:
    """A path that doesn't reveal where things live on your machine."""
    if filename.startswith("<"):
        return filename  # code Python generated, like a dataclass's __init__
    path = Path(filename).resolve()
    for base, prefix in ((REPO_DIR, ""), (STDLIB_DIR, "<python>/")):
        try:
            return prefix + str(path.relative_to(base))
        except ValueError:
            pass
    return path.name


def memory_summary(path: Path = MEM_FILE, top: int = 15) -> str:
    """What build_report held at its peak, by the function that allocated it."""
    reader = memray.FileReader(str(path))
    own: dict[tuple[str, str], int] = defaultdict(int)
    total: dict[tuple[str, str], int] = defaultdict(int)
    blocks: dict[tuple[str, str], int] = defaultdict(int)
    for record in reader.get_high_watermark_allocation_records(merge_threads=True):
        stack = [
            (function, shown_path(filename))
            for function, filename, _ in record.stack_trace()
            if Path(filename).resolve() not in SKIP
        ]
        if not stack:
            stack = [("(not in Python code)", "")]
        own[stack[0]] += record.size
        blocks[stack[0]] += record.n_allocations
        for place in set(stack):
            total[place] += record.size

    peak = reader.metadata.peak_memory
    lines = [
        f"Memory profile (memray), full tournament: peak {peak / 1024:,.1f} KB",
        "total: held at the peak by this function and everything it called",
        "own:   held at the peak by allocations in this function itself",
        "",
        f"{'total':>10}{'own':>10}{'blocks':>8}  function (file)",
    ]
    for place in sorted(total, key=lambda p: (-total[p], p))[:top]:
        function, file = place
        where = f" ({file})" if file else ""
        sizes = f"{total[place] / 1024:>8.1f}KB{own[place] / 1024:>8.1f}KB{blocks[place]:>8}"
        lines.append(f"{sizes}  {function}{where}")
    return "\n".join(lines) + "\n"


def mem() -> str:
    record_memory()
    note = f"Wrote {MEM_FILE} (not for committing; see `memray flamegraph {MEM_FILE}`)."
    return memory_summary() + "\n" + note + "\n"


def main(argv: list[str]) -> int:
    if argv == ["cpu"]:
        print(cpu())
    elif argv == ["mem"]:
        print(mem())
    elif argv == ["both"]:
        print(cpu())
        print(mem())
    else:
        print("usage: python -m subs_report.profile cpu|mem|both", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
