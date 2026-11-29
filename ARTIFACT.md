# HW5 Artifact

The artifact has two halves:

- **The substitution report** (Tasks 1 to 3): make a working program cheaper, choose which cost to give up, and set a budget that keeps it cheap. Submitted to **HW5 Artifact** on Gradescope.
- **Opportunity Cost**: a project you make, in any medium. Submitted through the HW5 Opportunity Cost form, with two short questions about it.

The report is required. Opportunity Cost has a small required minimum, and past it, how much time it gets is up to you (see [README.md](README.md)).

---

# Part 1: The Substitution Report

## The report

`build_report` in [`src/subs_report/report.py`](src/subs_report/report.py) writes a report on every substitution made at the 2026 World Cup, with three sections:

1. **Early substitutions**: every substitution that came more than 10 minutes before its own team's average, one per line, with the stadium where it happened
2. **Substitutions per team**
3. **Average substitution minute per team**

Run `make report` to see it. The data is real: [`data/SOURCE.md`](data/SOURCE.md) says where it comes from and what was changed. The report is correct, and the tests in `tests/` check that. It's also expensive.

Section 1 can't judge a team's substitutions until it knows that team's average. The starter handles that by reading the tournament's substitutions twice: a **first pass** that works out the averages, and a **second pass** that uses them. Keep that in mind for Task 2.

## The match feed

The report gets all its data from a match feed, through the client in [`client.py`](src/subs_report/client.py). In production, every method call would be an HTTP request to a data provider's server: one **round trip**. Here the server is a fake that holds the tournament in memory, so nothing is actually slow. Instead, every call is counted.

| Call | Returns |
|------|---------|
| `list_sub_ids()` | every substitution id in the tournament |
| `get_sub(sub_id)` | one substitution |
| `get_subs(sub_ids)` | up to 25 substitutions in one call |
| `list_subs(page)` | one page of 25 substitutions in the order they happened, and the number of the next page |
| `list_subs_by_team(page)` | one page of 25 substitutions grouped by team, and the number of the next page |
| `get_team(team_id)` | one team's id, name, and group |
| `get_stadium(stadium_id)` | one stadium's id, name, and city |
| `export_all()` | every substitution in the tournament in one call |

Read the docstrings in `client.py` for the details. They are the feed's documentation, and they say what it promises.

Substitutions arrive as raw lines of text. [`parse_sub`](src/subs_report/subs.py) turns a raw line into a `Sub`. Parsing is the CPU work this program does, so every parse is counted too.

## What `make perf` counts

`make perf` runs your `build_report` twice: on the tournament's first 26 matches (243 substitutions), and on all 104 (1,000 substitutions). For each run, it reports:

- **Round trips**: calls to the feed, by endpoint
- **Parses**: calls to `parse_sub`
- **Peak memory**: the most memory your report held at once while it ran, measured with [memray](https://bloomberg.github.io/memray/)
- **Data received**: the size of everything the feed sent back
- **Wall time and CPU time**, for information only
- **Report correct**: whether the output matches what it should say

Why counts instead of times? Timing a program measures the computer it ran on as much as the program. Your laptop, CI, and Gradescope run at different speeds, and the same computer gives a different time on every run. A count of round trips or parses comes out the same everywhere, so it can be a target. Peak memory is a real measurement, but inside the dev container it comes out the same on every run too. In class you saw (or will see) how much real time varies from run to run. This assignment uses a model of the costs instead.

The report's output isn't stored by `make perf`. It's checked line by line as it's written, so printing doesn't count toward your peak memory.

## Targets

`make perf` compares your numbers with three targets:

| Target | Met when |
|--------|----------|
| **CPU** | at most 2 parses per substitution, on both runs |
| **Round trips** | at most one pass of pages (substitutions divided by 25, rounded up), plus one call for each team and for each stadium the report names, plus one more call, on both runs. That's 75 for the first 26 matches and 105 for all 104 |
| **Memory** | going from 26 matches to all 104 adds at most 25 bytes of peak memory per extra substitution |

The memory target is about how memory grows, not how much the report holds. A report whose memory grows with every substitution it reads will eventually run out, however small it looks today.

`make perf` also shows whether the report still passes the **Broadcast Stats check**, another team's check on the report's output (see Task 2).

**Meeting every target isn't expected.** Everyone can meet the CPU target, in Task 1. Of the round-trip target, the memory target, and the Broadcast Stats check, you can keep two but not all three. Choosing which one to give up is Task 2, not a sign that you missed something.

## Rules

Each rule closes a way to make a number in `make perf` go down without making the report any cheaper.

- **Change only `src/subs_report/report.py` and `src/subs_report/budget.py`**, plus the files the tasks ask you to commit. You may add functions, classes, and imports in those two files, but not new files of code. *Why:* the feed client, the parser, and the counters are the model of the costs, so changing them changes the measurement, not the report. The autograder uses its own copies of every other file anyway.
- **Get all the data from the feed, through the client's public methods.** *Why:* in production the data lives on the provider's server. The data file and the client's private attributes are the fake server's side, which a real report couldn't reach, and reading them skips the round trips a real report would have to make.
- **Parse with `parse_sub`.** *Why:* it's where the CPU cost is counted. Parsing some other way hides the cost rather than removing it.
- **Keep the report's data in the report's own memory.** *Why:* peak memory measures the report's own process. Data moved somewhere else still takes up space, just where it isn't counted.
- **Leave the counters in `meter.py` alone.** *Why:* they are the measurement. Changing them changes the numbers, not the costs.
- **The report must stay correct for any tournament**, not just the one you can see. *Why:* a report that is only right for the data it was tuned on isn't right. The autograder also runs it on tournaments you haven't seen, with different numbers of teams, matches, and stadiums.

`make perf` checks some of these itself. When it finds something, it says what and where, and Task 2 isn't done until that's gone. The autograder checks the rest.

---

## Task 1: Measure, then remove the waste

**Before you change anything**, record what the starter costs:

```bash
make perf-before
```

This writes `perf_before.txt` and `profile_before.txt`, and your final repository needs both. Don't run it again once you've started changing the report, since it would record your version instead of the starter. `perf_before.txt` is the `make perf` table. `profile_before.txt` holds two profiles of the report on the full tournament, which you can also print on their own:

- **`make profile`**: a CPU profile from Python's [cProfile](https://docs.python.org/3/library/profile.html). It lists the functions that ran, how many times each was called, and how long they took, sorted by cumulative time.
- **`make memprofile`**: a memory profile from memray. It lists the functions holding memory at the moment of the peak: `total` counts everything a function and the functions it called were holding, `own` only what the function allocated itself.

Read the table and both profiles. Where do the round trips come from? How many times is each substitution parsed, and why? What is the report holding when its memory peaks?

The profiles are for finding where costs come from. Their timings vary from run to run, and the memory profile's peak comes out a little different from `make perf`'s, because it runs only the full tournament, without `make perf`'s smaller run first. The number the targets and the grader use is **Peak memory** in `make perf`.

Then make two changes:

1. **Look up each team and each stadium only once.** The starter asks the feed for a team's name every time it needs it.
2. **Parse each substitution at most once per pass.** The starter's first pass parses every substitution twice (once for the counts, once for the averages), and its second pass works out the averages again before using them.

**Done when:** `make perf` shows the CPU target met, and `make check` still passes.

Round trips will drop a lot but still miss the target: the report still fetches one substitution per round trip. Memory won't change much yet.

## Task 2: Round trips, memory, or the Broadcast Stats check

### The Broadcast Stats team

The report has a reader you don't maintain. The Broadcast Stats team runs [`consumers/broadcast_notes.py`](consumers/broadcast_notes.py) on the report to write a short note on each match day's early substitutions for the evening highlights show. They asked that their check, [`consumers/test_broadcast_notes.py`](consumers/test_broadcast_notes.py), run whenever the report changes. It runs in `make check`, in CI, and on Gradescope as **Downstream**. Don't edit the consumer: it isn't yours, and the autograder uses its own copy.

Decide how much their check matters to you before you change the report, not after it fails. More than one team's notes is at stake. How you treat the teams that depend on your report tells everyone else whether they can depend on it too. Breaking a downstream team is sometimes the right call, if what you gain is worth it and you tell them. Do it often, though, and people stop trusting the report and build their own. If you break their check, you say so in Task 3, and [WRITTEN.md](WRITTEN.md) asks you to answer for it.

### The three costs

Now change how the report gets its substitutions. The starter's second pass needs the substitutions again. It can **keep** what the first pass read, which costs memory that grows with the tournament, or **fetch them again**, which costs round trips. Or you can find a way to need them only once. The feed's docstrings in `client.py` say what each endpoint returns.

You can keep two of the round-trip target, the memory target, and the Broadcast Stats check, and you choose which one to give up.

A few hints:

- If your memory score is lower than you expected, run `make memprofile` and compare it with the memory profile in `profile_before.txt` before you change anything else. It shows what the report is holding at the peak and which function put it there, which is usually more than you'd guess from reading the code. A list that is still alive after the loop that filled it still counts toward the peak.
- Plain loops are enough for Task 2. You don't need generators.
- Keep running `make check`.

### The Task 2 score

`make perf` prints a **Task 2 score** out of 100, which shows how much the cost you gave up comes to. You get a score once the report is correct and meets at least one of the round-trip and memory targets. The score then depends on the other cost:

| Target you met | Other cost | 80 at | 100 at or below |
|----------------|------------|-------|-----------------|
| Round trips | full-tournament peak memory, compared with the starter's | 1.5 times the starter's | 0.75 times the starter's |
| Memory | round trips, compared with the round-trip target | 2 times the target | 1.4 times the target |

Between the two numbers the score goes up in a straight line. Past the 80 point it's 0, so one cost can't be bought at any price in the other. The score stops at 100, so going further down doesn't raise it.

If you meet both targets, the better of the two scores counts, and that can be 100. Meeting both is possible, but only by breaking the Broadcast Stats check, which the score doesn't count. Task 3 is where you say whether breaking it is allowed.

The score is a signal for course staff, not your grade. Task 2 is one part of the artifact, and [RUBRIC.md](RUBRIC.md) says what each part is worth.

**Done when:** `make perf` shows two of these three:

- the round-trip target met
- the memory target met
- the Broadcast Stats check passing

with a Task 2 score above 0, the CPU target still met, and no problems from its rule checks. CI's **Performance** job checks the same thing. If the one you gave up is the Broadcast Stats check, `make check` and CI's Downstream job fail until your budget allows it, in Task 3.

## Task 3: Record it, and set a budget

### Record the costs

When Task 2 is done:

```bash
make perf-after
```

This writes `perf_after.txt` and `profile_after.txt`. Commit both.

The profile files show file paths relative to your repository, so they don't show your username or folders. If one shows a full path from your computer (`/Users/...` or `/home/...`), it didn't come from `make perf-before` or `make perf-after`; please run that again.

### The performance budget

Tasks 1 and 2 made the report cheaper. A budget keeps it that way: a limit on each cost, which CI checks every time it runs, so that a later change that makes the report cost more fails CI before anyone merges it.

There are two common ways to set one:

- From the **baseline**: what the report costs now, plus some headroom. This catches any change that makes the report more expensive than it is today.
- From the **requirement**: the most the report is allowed to cost. This catches only changes that go past what's allowed.

You don't type the budget's numbers yourself. The policy is code, in [`src/subs_report/budget.py`](src/subs_report/budget.py), and a tool works out the numbers. The first function there is written for you, and you write the other two:

1. **`from_requirement(run)`**, written for you: a budget from the most this assignment allows. Its docstring says where each limit comes from. You don't need to change it.
2. **`from_baseline(cost)`**: a budget from the report's costs now. `cost` holds the full tournament's round trips, parses, and peak memory in bytes, as `make perf` counts them, and whether the report breaks the Broadcast Stats check. The headroom is your choice: a fixed amount, a percentage, none, or something different for each cost.
3. **`chosen(cost, run)`**: the budget CI enforces. It can be either of the other two, the stricter of the two, or a different choice for each cost, but no cost in it can be higher than `from_requirement`'s, since that's the most the assignment allows. `make perf` and CI check this. Say why you chose it in its docstring, after "Why I chose it:".

**Breaking changes.** A budget also says whether the report may break the Broadcast Stats check: the `breaking_changes` field of `Costs`. `from_requirement` sets it to `False`, since the Broadcast Stats team asked for their check to keep passing. If your report breaks their check and you've decided that's acceptable, set `breaking_changes=True` in what `chosen` returns, and say why after "Why I chose it:". Then `make check`, CI's Downstream job, and the autograder accept the failing check. If your report doesn't break it, leave it `False`, so that a later change that does break it fails CI. `make perf` and CI check this too.

Then run:

```bash
make budget
```

Commit `budget.py` and the `perf_budget.toml` it wrote.

**When `make budget` runs, and what frozen means.** `make budget` runs only when you run it. It measures the report the same way `make perf` does, calls your `chosen` on the full tournament's costs, and writes both the costs it recorded and the budget `chosen` returned to `perf_budget.toml`. From then on, the numbers in that file stay fixed, even if you change the report or `budget.py`, until you run `make budget` again. CI and the grader only read the file; they never recompute it. That's on purpose: if CI worked out a baseline budget again from every new run, the budget would move with the report, and the report could never go over it.

So run `make budget` after Task 2, when the report costs what you want it to cost. If you change the report after that, `make perf` tells you the recorded costs no longer match, and you decide whether to run `make budget` again.

**Headroom.** Round trips and parses come out the same on every computer. Peak memory doesn't quite: in the dev container it matches CI and Gradescope exactly, but if you run `make perf` outside the container it can come out about 1 KB different. Real projects have the same problem, since a laptop and a CI server rarely measure the same, and that's one reason a budget often can't have zero headroom. Here the difference comes partly from the fake feed and from how memray counts, but a budget still has to allow for it.

`make perf` shows the budget, the recorded costs, and the costs now, and says whether the report is within the budget. CI's **Performance** job fails if the report goes over it. The autograder checks that `perf_budget.toml` is there, that its budget is what your `chosen` gives for the costs recorded in it (so the file came from your code), and that the report is within it. `make perf` also prints a note if the file doesn't match `budget.py`, if the report's costs have changed since you ran `make budget`, or if `chosen` doesn't say why.

[WRITTEN.md](WRITTEN.md) has a question about your budget.

---

# Part 2: Opportunity Cost

Make something that reflects on this course, the CS department, or technical education through the lens of ideas we have studied together.

You have to make something, but it can be small. An unpolished project is entirely acceptable, provided it reflects genuine thought, connects to the course in some identifiable way, and is something you actually made rather than a placeholder. The bar is not quality; it is sincerity. A limerick about the course is enough, if it's yours and it says something.

### What to make

Your project should engage with at least one concept from the course, as it shows up here at Brandeis: in this course, in the CS department, or in the experience of being a CS student here. Relevant concepts include:

- Automation
- Abstraction
- Specification
- Testing and verification
- Cognitive or technical offloading
- Documentation
- Error discovery
- Efficiency and optimization
- Impact of automation on humans

It can take almost any form: a small script or tool, a poster, a poem or short essay, a lightweight web page, a letter to future students, a map or collage, or a prototype that questions what should or should not be automated. Technical and non-technical work are equally welcome.

It should be for someone, even if that audience is broad or imagined: future students in this course, current or future CS majors, dual majors navigating the department, seniors finishing the program, your past self, or faculty and staff.

**Not sure where to start?** A few suggestions. Adapt them, or come up with your own within the guidelines above.

- *[Pipelines]* Build a small tool or pipeline that automates a process you go through repeatedly as a CS student: a script that checks your code against a style guide before submission, a pipeline that organizes your course materials, or a tool that enforces a workflow currently done by hand.
- *[Specification / Testing]* Write a specification for something that exists but is underspecified: a course policy, an academic integrity rule, or an unwritten norm in CS student life. Then either produce something that could evaluate or enforce it (a rubric, a script, a form), or make the case that the underspecification is intentional and a good thing.
- *[Error Discovery / Documentation]* Draft a bug report for something you run into regularly as a CS student: a course policy, a department process, or a piece of campus infrastructure. Note where it should be submitted and what you would hope would happen.
- *[Optimization / Goodhart's Law]* Map the COSI major requirements and annotate them from a finishing student's perspective. What does the curriculum optimize for, what is missing, and what surprised you?
- *[Efficiency]* Pick one part of your routine as a student that you've made efficient on purpose, such as how you study, commute, or eat, and make something that shows what the efficient version gave up.

### Submitting it

Submit your project through the **HW5 Opportunity Cost form** linked in the README: a file upload, or a link to a repository, site, or document. If your project doesn't fit either one, for example a physical object, describe it in the form and plan to bring it to the last day of class or arrange a drop-off at the instructor's office.

The form also asks two questions about your project. Your answers can be short, as long as each one fully answers the question for your project.

1. **What you made.** Describe your project, who it is for, and where a course concept shows up in it.
2. **Your time.** Describe how you decided how much time to spend on this project, and, if it was less than you spent on other homeworks, what else you did (or plan to do) with that time.

The essay in [WRITTEN.md](WRITTEN.md) draws on this half too.

### Optional sharing

Particularly strong projects may be invited for optional future sharing within the course or department: on Moodle, displayed in the department building, or on a course or department page. You will always be asked first. Sharing is optional and has no effect on your grade.
