# HW5 Makefile - substitution report
#
# Every target is a short command you could also type yourself. Run `make help`
# to list them. The tools (pytest, ruff, memray) are already installed in the dev
# container, so there is nothing to set up first.

.PHONY: help report test consumer lint check perf budget perf-before perf-after profile memprofile clean

# Let Python find the subs_report package in src/
export PYTHONPATH := $(CURDIR)/src

help:
	@echo "make report       print the report for the 2026 World Cup (data/worldcup2026.txt)"
	@echo "make test         run the report's tests (tests/)"
	@echo "make consumer     run the Broadcast Stats team's check (consumers/)"
	@echo "make lint         run the linter"
	@echo "make check        lint + test + consumer, the same checks CI runs first"
	@echo "make perf         count what the report costs and compare with the targets"
	@echo "make budget       run budget.py's chosen on the report's costs now and write perf_budget.toml"
	@echo "make perf-before  save make perf and both profiles to perf_before.txt, profile_before.txt"
	@echo "make perf-after   save make perf and both profiles to perf_after.txt, profile_after.txt"
	@echo "make profile      CPU profile of the report (cProfile): calls and time per function"
	@echo "make memprofile   memory profile of the report (memray): what is held at the peak"
	@echo "make clean        remove caches"

report:
	python -m subs_report

test:
	pytest

# If the check fails, this passes only when perf_budget.toml allows breaking
# changes (Task 3).
consumer:
	pytest consumers/ || python -m subs_report.perf --breaking-allowed

lint:
	ruff check src/ tests/ consumers/

check: lint test consumer

perf:
	python -m subs_report.perf

# Task 3. Runs only when you run it. CI and the grader read perf_budget.toml
# and never recompute it, so its numbers stay fixed until you run this again.
budget:
	python -m subs_report.perf --budget

perf-before:
	python -m subs_report.perf | tee perf_before.txt
	python -m subs_report.profile both > profile_before.txt
	@echo "Saved perf_before.txt and profile_before.txt. Commit both."

perf-after:
	python -m subs_report.perf | tee perf_after.txt
	python -m subs_report.profile both > profile_after.txt
	@echo "Saved perf_after.txt and profile_after.txt. Commit both."

profile:
	python -m subs_report.profile cpu

memprofile:
	python -m subs_report.profile mem

clean:
	rm -rf .pytest_cache .ruff_cache memprofile.bin memprofile.html
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
