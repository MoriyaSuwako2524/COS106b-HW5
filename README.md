# HW5: Opportunity Cost

> *When a measure becomes a target, it ceases to be a good measure.*
>
> -- [Goodhart's Law](https://en.wikipedia.org/wiki/Goodhart%27s_law), as put by [Marilyn Strathern](https://doi.org/10.1002/(SICI)1234-981X(199707)5:3%3C305::AID-EUR6%3E3.0.CO;2-4)

This is the last homework of the semester, and it comes in two halves.

In the first half, you'll make a slow program cheaper. A report on every substitution made at the 2026 World Cup works, but it makes far more calls to the match feed than it needs to, does the same work several times, and holds more in memory the bigger the tournament. You'll measure what it costs, with a CPU profiler and a memory profiler to find where the costs come from, and remove the waste. Then you'll find that you can't reduce every cost at once, so you'll have to choose which one to give up. You'll also find that someone else's code depends on the report in a way nobody promised. Last, you'll write a performance budget that CI enforces, so the report stays as cheap as you made it.

In the second half, you'll make something of your own that reflects on this course, the CS department, or technical education, in any medium.

The substitution report is required, and with its written questions it's about half the size of HW2 or HW3. The second half, Opportunity Cost, has a small required minimum: something you actually made, which can be small. Past that, how much time it gets is up to you. An *opportunity cost* is what you give up when you choose one thing over another, and here it's whatever else you could have done with that time. The Opportunity Cost form asks how you decided.

**You aren't expected to meet every target in the report work.** The way the report is built, you can keep two of its round trips, its memory, and another team's check on its output, but not all three. Choosing which one to give up is the task.

**ASSIGNMENT DUE DATE (all parts):** Monday, Nov 30th @ 11:59pm ET

## Learning Objectives

By completing this assignment, you will:

1. **Measure what a program costs before changing it**, and use profilers to find where each cost comes from (Task 1)
2. **Trade one cost against another** when they can't all go down together, and justify the choice for a particular kind of system (Task 2)
3. **Recognize that the people who use a system depend on more than it promises**, as Hyrum's Law predicts, and decide who is responsible when a change breaks them (Task 2 and WRITTEN)
4. **Keep a program's costs from creeping back up** with a performance budget that CI enforces, and choose what to base it on (Task 3)
5. **Tell an improvement in the numbers apart from an improvement in the program**, once a measure has become a target, as Goodhart's Law warns (Tasks 1 to 3 and WRITTEN)
6. **Weigh what efficiency is worth**, in your own time as well as in code, against what its pursuit leaves out (Opportunity Cost and WRITTEN)

## Costs you can count

Each tool in this assignment takes on part of the work of keeping track of what the report costs, and leaves you the rest:

| Tool | What you do | What the tool does |
|---|---|---|
| `make perf` | Read the table | Counts round trips and parses, measures peak memory, and compares them with the targets |
| cProfile (`make profile`) | Find the functions worth changing | Lists every function that ran, how often, and how long it took |
| memray (`make memprofile`) | Find what the report is holding on to | Lists what is in memory at the peak, and which function put it there |
| The budget (`make budget`, CI) | Write the policy in `budget.py` | Turns your policy into numbers, and fails CI whenever the report goes over them |

The report runs, and its output is correct. It's also expensive, and nothing tells you so until you measure it. [ARTIFACT.md](ARTIFACT.md) starts by having you record what it costs before you change anything.

---

## CI/CD

As in earlier homeworks, the checks are defined in a **GitHub Actions** workflow ([`ci.yml`](.github/workflows/ci.yml)), each job runs inside the same Docker image you develop in, and Gradescope runs the same checks when you submit. Reading the workflow file is the most reliable way to know exactly which commands CI runs.

### Running CI on GitHub

In most projects, CI runs automatically every time someone pushes. **In this course it only runs when you start it yourself.** Your repository is private, and GitHub Actions minutes for private repositories come out of your personal GitHub account's free monthly quota, which you may need for other courses. So do your checking in the container (`make check` and `make perf`), and run CI on GitHub when you want to confirm your pushed work.

1. Push your commits to GitHub.
2. On your repository's GitHub page, open the **Actions** tab.
3. Choose the **CI** workflow in the list on the left.
4. Click **Run workflow**, keep the branch set to `main`, and click the green **Run workflow** button.
5. After a few seconds a new run appears; click it to watch each job and read its output.

Each run uses a few minutes of your quota, so run it when you have something to confirm, not after every commit. The comments at the top of [`ci.yml`](.github/workflows/ci.yml) show what the usual automatic trigger looks like.

---

## Assignment Structure

This assignment has four parts:

| Part | Where | Description |
|------|-------|-------------|
| **Artifact: substitution report** | [ARTIFACT.md](ARTIFACT.md), Tasks 1 to 3 | Make the report cheaper and set its budget; submitted to **HW5 Artifact** on Gradescope |
| **Artifact: Opportunity Cost** | [ARTIFACT.md](ARTIFACT.md), "Opportunity Cost" | A project you make, in any medium, with two short questions about it; submitted through the [HW5 Opportunity Cost form](https://forms.gle/CncbZgBHE1TjbqFfA) |
| **Written Reflection** | [WRITTEN.md](WRITTEN.md) | Reflect on the report and the readings, with an essay that draws on both halves; submitted to **HW5 Written** on Gradescope |
| **AI Usage Report** | [HW5 AI usage reporting tool](https://genai.cs.brandeis.edu/prompt/4b533cb6-3be5-4d4b-b07c-fa076632f728) | Required **even if you didn't use AI** |

You can work on the two halves of the artifact in either order. Write your reflection after both, since its essay asks about each.

AI usage reporting should come last. Full instructions for reporting AI usage can be found on Moodle.

---

## Required Reading

- **Jacques Ellul, *The Technological Society*** (1954; English translation 1964), the excerpt posted on Moodle

Read Ellul before writing your reflection. The essay asks you to explain and argue with him.

We read Chapter 1 of *Software Engineering at Google*, "What Is Software Engineering?" ([free online](https://abseil.io/resources/swe-book/html/ch01.html)), for class on Monday, Nov 16. You might find it helpful as a comparison point with Ellul.

*Optional further reading:* Marilyn Strathern, "'Improving Ratings': Audit in the British University System" (1997), the paper that gave Goodhart's Law the form quoted above and applies it to universities. Freely available [here](https://gwern.net/doc/statistics/decision/1997-strathern.pdf). We'll discuss it in class before Thanksgiving break.

---

## Prerequisites & Setup

### Getting your repository

You work in your own **private** copy of the assignment:

1. Go to <https://github.com/brandeis-cosi-106b/hw5-fa26> and click **Use this template → Create a new repository**.
2. Set **Owner** to your own GitHub account, name it (for example `cosi106b-hw5`), and choose **Private**. Your repository must be private, since public repositories let other students see your work.
3. Click **Create repository**, then clone *your* new repository (not `brandeis-cosi-106b/hw5-fa26`) to your computer.

Your copy starts with a single commit and isn't linked to the course repository, so it won't receive changes automatically. See [Required updates](#required-updates) for how to get them.

### Required updates

If bugs in the assignment are discovered after release, course staff may publish fixes. **Applying them is required.** They will be announced with one or more commit IDs. In your repository, inside the container terminal:

```bash
git remote add upstream https://github.com/brandeis-cosi-106b/hw5-fa26.git   # first time only
git fetch upstream
git cherry-pick <commit-id>          # as announced
git push
```

If Git reports a conflict, it's because you edited the same lines as the fix. Open the listed files, keep both your work and the fix, then run `git add <file>` and `git cherry-pick --continue`. Don't use `git merge` or `git pull` with `upstream`: your repository shares no history with it, so every file you changed would conflict. The Gradescope autograder always checks against the updated version, so a fix you skip can make it fail.

### Tools

As in earlier homeworks, all work happens inside a **Docker development container** with every tool preinstalled (Python, pytest, ruff, memray).

**Follow [DOCKER.md](DOCKER.md) to get set up.** If you set up Docker Desktop and VS Code for an earlier homework, you already have everything: open your `cosi106b-hw5` folder in VS Code and reopen it in its container the same way.

Once your container is open, check in its terminal that everything works:

```bash
make report     # prints the report for the 2026 World Cup
make check      # lint, the report's tests, and the consumer check
make perf       # what the report costs
```

`make help` lists every target. Each one is a short command you could type yourself; the [Makefile](Makefile) shows which.

---

## Architecture

```
src/subs_report/
  report.py        the report: you change this (Tasks 1 and 2)
  budget.py        the performance budget's policy: you write this (Task 3)
  client.py        a fake client for the match feed, which counts every call
  subs.py          Sub, and parse_sub, which counts every parse
  perf.py          what `make perf` and `make budget` run, with the targets
  rules.py         the checks `make perf` runs for savings that only move a cost
  profile.py       what `make profile` and `make memprofile` run
  meter.py         the counters that client.py and subs.py add to
  tournament.py    reads the tournament file
  __main__.py      `python -m subs_report` (what `make report` runs)
data/
  worldcup2026.txt every substitution at the 2026 World Cup: 1,000 in 104 matches
  SOURCE.md        where the data comes from
tests/             the report's tests
consumers/         another team's code that reads the report, and their check
```

[ARTIFACT.md](ARTIFACT.md) explains the feed, the costs, the targets, and the rules.

---

## Grading

This assignment is evaluated using **two independent letter grades**:

| Grade | Evaluates |
|-------|-----------|
| **Artifact Grade** | Both halves: the substitution report work and your Opportunity Cost project |
| **Reflection Grade** | Reasoning about tradeoffs, honest self-assessment, engagement with the readings, and your answers in the Opportunity Cost form |

These grades are **not mechanically averaged**. Strong performance in one area does not automatically make up for the other, though a strong written reflection can partially offset incomplete technical work.

**See [RUBRIC.md](RUBRIC.md) for detailed grading criteria.**

### CI Jobs

| Job | What it checks |
|-----|----------------|
| **Code Quality** | `ruff check` passes |
| **Tests** | The report's tests pass |
| **Downstream** | The Broadcast Stats team's check passes, or `perf_budget.toml` allows breaking it (see ARTIFACT.md, Tasks 2 and 3) |
| **Performance** | `make perf` in strict mode: the report is correct, Task 1's target is met, one of Task 2's targets is met with a Task 2 score above 0, its rule checks find no problems, and, once `perf_budget.toml` exists, the report is within its budget |

The starter passes the first three and fails Performance.

### Gradescope Autograder

When you submit your artifact to Gradescope, the autograder runs the same checks with its own copies of every file except `report.py`, `budget.py`, and `perf_budget.toml`, so editing the tests, the client, or `perf.py` changes nothing there. It also runs your report on tournaments you haven't seen.

The autograder score is **not** your artifact grade, in either direction. Passing a check doesn't automatically earn credit, and failing one doesn't automatically lose it. The score is one piece of evidence course staff use alongside [RUBRIC.md](RUBRIC.md), and it can't see your Opportunity Cost project at all.

---

## AI Tools Policy

You may use automation tools to help with this assignment, including both LLM-powered tools and "older" automations (e.g., those built into your IDE). You must document your usage in the AI usage report (see [Assignment Structure](#assignment-structure)).

An LLM can make the numbers in `make perf` go down. Whether the program actually got better, and what was given up to get there, is the part you need to be able to explain.

**Remember**: you need to understand what your submission says and does. You may be asked about it in an oral exam.

---

## Submission

Your final repository should contain:

| File | Description |
|------|-------------|
| **`src/subs_report/report.py`** | Your cheaper report (Tasks 1 and 2) |
| **`src/subs_report/budget.py`**, **`perf_budget.toml`** | Your budget policy, and the budget `make budget` wrote from it (Task 3) |
| **`perf_before.txt`**, **`perf_after.txt`** | `make perf` output before and after your changes (Tasks 1 and 3) |
| **`profile_before.txt`**, **`profile_after.txt`** | The CPU and memory profiles saved with them (Tasks 1 and 3) |

### How to Submit

Review [RUBRIC.md](RUBRIC.md) to understand how you'll be evaluated. HW5 has four parts to submit, all due Monday, Nov 30th @ 11:59pm ET:

- **The substitution report**, to the **HW5 Artifact** assignment on Gradescope. Complete Tasks 1 to 3 in [ARTIFACT.md](ARTIFACT.md) (aim for `make check` to pass and `make perf` to show Tasks 1 and 2 done and the report within its budget), then commit and push:

  ```bash
  git add -A
  git commit -m "Complete HW5: substitution report"
  git push
  ```

  Run the CI workflow on GitHub ([Running CI on GitHub](#running-ci-on-github)) and confirm all jobs pass. Then open the **HW5 Artifact** assignment, choose **GitHub** as the submission method, and select your HW5 repository and the `main` branch. The autograder results appear within a few minutes. You can resubmit as many times as you like before the deadline; your last submission is the one graded.

- **Opportunity Cost**, through the [HW5 Opportunity Cost form](https://forms.gle/CncbZgBHE1TjbqFfA): your project, and your answers to the form's two short questions about it (listed in [ARTIFACT.md](ARTIFACT.md), "Submitting it").

- **The written reflection**, to the **HW5 Written** assignment on Gradescope. Do the required reading, complete [WRITTEN.md](WRITTEN.md) (including the self-assessment), and upload your completed `WRITTEN.md`.

- **The AI usage report**, through the [HW5 AI usage reporting tool](https://genai.cs.brandeis.edu/prompt/4b533cb6-3be5-4d4b-b07c-fa076632f728), **even if you didn't use AI**. Full instructions for reporting AI usage can be found on Moodle.

---

## Resources

- [memray](https://bloomberg.github.io/memray/), which `make perf` and `make memprofile` use to measure memory
- [cProfile](https://docs.python.org/3/library/profile.html), which `make profile` uses
- [openfootball/worldcup.json](https://github.com/openfootball/worldcup.json), where the data comes from
- [Hyrum's Law](https://www.hyrumslaw.com/)
- [git cherry-pick](https://git-scm.com/docs/git-cherry-pick)
