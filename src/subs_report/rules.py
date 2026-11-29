"""Checks that the report's savings are real: `make perf` runs these last.

When one finds something, make perf says what and where, and Task 2 isn't
done until it's gone.

These checks run build_report one extra time, after everything make perf
measures, so they never change the numbers in the table.
"""

import os
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path

from .client import FeedClient
from .meter import METER, Meter

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parents[1]
# Files that come with the assignment; anything else that runs is yours.
HARNESS = {
    PACKAGE_DIR / name
    for name in (
        "__init__.py",
        "__main__.py",
        "client.py",
        "meter.py",
        "perf.py",
        "profile.py",
        "rules.py",
        "subs.py",
        "tournament.py",
    )
}
_LIBRARY_DIRS = tuple(
    str(Path(p).resolve())
    for key in ("stdlib", "platstdlib", "purelib", "platlib")
    if (p := sysconfig.get_paths().get(key))
)

MESSAGES = {
    "disk": (
        "Clever! Writing data to a file during the report does lower the memory make perf "
        "measures, but it moves the cost to disk instead of removing it. For Task 2, please "
        "keep what you need in the report's own memory, or fetch it again from the client."
    ),
    "process": (
        "Clever! Data held in another process doesn't show up in the memory measurement, but "
        "it still uses memory. For Task 2, please do the work in the report's own process."
    ),
    "socket": (
        "Clever! Data sent through a socket waits in the operating system's buffers, which "
        "the memory measurement doesn't see, but it still uses memory. For Task 2, please keep "
        "what you need in the report's own memory, or fetch it again from the client."
    ),
    "internals": (
        "Clever! Reading the client's private data skips the round trips the report is "
        "supposed to make. Please use only the client's public methods."
    ),
    "meter": (
        "Clever! Changing the counters changes the numbers, not the costs. Please leave the "
        "counting in meter.py to the client and parse_sub."
    ),
}
BLOCKING = {"disk", "process", "socket", "internals", "meter"}


@dataclass(frozen=True)
class Finding:
    kind: str
    detail: str  # what was detected
    where: str  # file and line in your code

    @property
    def blocking(self) -> bool:
        return self.kind in BLOCKING

    def message(self) -> str:
        return f"{MESSAGES[self.kind]}\n  Detected: {self.detail}, at {self.where}."


def _is_yours(filename: str) -> bool:
    if filename.startswith("<"):
        return False
    path = Path(filename).resolve()
    return path not in HARNESS and not str(path).startswith(_LIBRARY_DIRS)


def _where() -> str:
    """The innermost line of your code on the current call stack."""
    frame = sys._getframe(1)
    while frame is not None:
        if _is_yours(frame.f_code.co_filename):
            path = Path(frame.f_code.co_filename).resolve()
            try:
                shown = str(path.relative_to(REPO_DIR))
            except ValueError:
                shown = path.name
            return f"{shown} line {frame.f_lineno}"
        frame = frame.f_back
    return "a library your code called"


class _Watch:
    """Everything the checks notice during one build_report run."""

    def __init__(self) -> None:
        self.active = False
        self.findings: dict[tuple[str, str], Finding] = {}

    def add(self, kind: str, detail: str) -> None:
        if self.active:
            where = _where()
            self.findings.setdefault((kind, where), Finding(kind, detail, where))


_WATCH = _Watch()
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT
_PROCESS_EVENTS = {
    "subprocess.Popen": "a subprocess started",
    "os.fork": "os.fork()",
    "os.forkpty": "os.forkpty()",
    "os.posix_spawn": "a new process spawned",
    "os.spawn": "a new process spawned",
    "os.system": "os.system()",
    "os.exec": "another program started",
}


def _from_asyncio() -> bool:
    """Whether asyncio is on the call stack (its event loop opens a socket pair for itself)."""
    frame = sys._getframe(2)
    while frame is not None:
        if f"{os.sep}asyncio{os.sep}" in frame.f_code.co_filename:
            return True
        frame = frame.f_back
    return False


def _audit(event: str, args: tuple) -> None:
    if not _WATCH.active:
        return
    if event == "open":
        path, mode, flags = (tuple(args) + (None, None, None))[:3]
        if path is None or isinstance(path, int) or str(path) == os.devnull:
            return
        writes = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
            isinstance(flags, int) and flags & _WRITE_FLAGS
        )
        if writes:
            _WATCH.add("disk", f"a file opened for writing ({Path(os.fsdecode(path)).name})")
    elif event in ("tempfile.mkstemp", "tempfile.mkdtemp"):
        _WATCH.add("disk", "a temporary file or folder created")
    elif event == "sqlite3.connect":
        database = str(args[0]) if args else ""
        if database != ":memory:" and "mode=memory" not in database:
            _WATCH.add("disk", "a sqlite database on disk")
    elif event == "mmap.__new__":
        if args and args[0] != -1:
            _WATCH.add("disk", "a file mapped into memory (mmap)")
    elif event == "socket.__new__":
        if not _from_asyncio():
            _WATCH.add("socket", "a socket opened")
    elif event in _PROCESS_EVENTS:
        _WATCH.add("process", _PROCESS_EVENTS[event])


_hook_installed = False


def _install_hook() -> None:
    global _hook_installed
    if not _hook_installed:
        sys.addaudithook(_audit)  # audit hooks can't be removed; _WATCH.active gates it
        _hook_installed = True


def _client_getattribute(self, name):
    private = name.startswith("_") and not (name.startswith("__") and name.endswith("__"))
    if (private or name == "__dict__") and _is_yours(sys._getframe(1).f_code.co_filename):
        _WATCH.add("internals", f"client.{name}")
    return object.__getattribute__(self, name)


def _meter_reset(self):
    if _is_yours(sys._getframe(1).f_code.co_filename):
        _WATCH.add("meter", "METER.reset() called")
    _ORIGINAL_RESET(self)


_ORIGINAL_RESET = Meter.reset


def _meter_setattr(self, name, value):
    if _is_yours(sys._getframe(1).f_code.co_filename):
        _WATCH.add("meter", f"METER.{name} changed")
    object.__setattr__(self, name, value)


class _WatchedCalls(type(METER.calls)):
    """METER.calls, noticing changes that don't come from the client."""

    def _check(self) -> None:
        if _is_yours(sys._getframe(2).f_code.co_filename):
            _WATCH.add("meter", "METER.calls changed")

    def __setitem__(self, key, value):
        self._check()
        super().__setitem__(key, value)

    def __delitem__(self, key):
        self._check()
        super().__delitem__(key)

    def clear(self):
        self._check()
        super().clear()

    def update(self, *args, **kwargs):
        self._check()
        super().update(*args, **kwargs)

    def subtract(self, *args, **kwargs):
        self._check()
        super().subtract(*args, **kwargs)


def check(tournament, build_report, out) -> list[Finding]:
    """Run build_report once more, watching for the changes listed above."""
    _install_hook()
    patched: list[tuple[object, str, object]] = []

    def patch(owner, name, value) -> None:
        patched.append(
            (
                owner,
                name,
                owner.__dict__.get(name, _MISSING)
                if isinstance(owner, type)
                else getattr(owner, name, _MISSING),
            )
        )
        setattr(owner, name, value)

    try:
        patch(FeedClient, "__getattribute__", _client_getattribute)
        patch(Meter, "__setattr__", _meter_setattr)
        patch(Meter, "reset", _meter_reset)
        METER.reset()
        object.__setattr__(METER, "calls", _WatchedCalls(METER.calls))

        _WATCH.findings.clear()
        client = FeedClient(tournament)
        _WATCH.active = True
        try:
            build_report(client, out)
        except Exception:
            pass  # make perf has already reported it
        finally:
            _WATCH.active = False
    finally:
        for owner, name, original in reversed(patched):
            if original is _MISSING:
                delattr(owner, name)
            else:
                setattr(owner, name, original)
        METER.reset()
    return list(_WATCH.findings.values())


_MISSING = object()
