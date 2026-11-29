"""Print the substitution report: python -m subs_report [TOURNAMENT_FILE]"""

import sys
from pathlib import Path

from .client import FeedClient
from .report import build_report

DEFAULT_TOURNAMENT = Path(__file__).resolve().parents[2] / "data" / "worldcup2026.txt"


def main(argv: list[str]) -> int:
    path = Path(argv[0]) if argv else DEFAULT_TOURNAMENT
    build_report(FeedClient.from_file(path), sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
