# Homework 5: Grading Rubric

This assignment is evaluated using **two independent letter grades**, as
described in the syllabus:

* **Artifact Grade**: evaluates both halves of what you made: the substitution
  report work and your Opportunity Cost project
* **Written Reflection Grade**: evaluates your reasoning about tradeoffs,
  honest self-assessment, and engagement with Hyrum's Law, Goodhart's Law, and
  Ellul

These two grades measure *different learning outcomes*. They are not averaged
mechanically, and strong performance in one does not automatically imply strong
performance in the other.

---

## Part A: Artifact Grade

This grade looks at the two halves together. The report is graded like any
other assignment's artifact. For Opportunity Cost, a small, sincere project
gets full credit; a bigger one doesn't raise the grade.

For the substitution report, **you aren't expected to keep round trips, memory,
and the Broadcast Stats check all at once**. Choosing which one to give up is
part of the task.
You are **not** graded on how far below the targets your numbers go, and the
Task 2 score in `make perf` is a signal, not a grade. You *are* graded on
whether the report stays correct, whether your changes reduce real costs rather
than the counters, and whether your budget comes from a policy you chose.

For the Opportunity Cost project, the bar is sincerity, not polish: something
small that you actually made is enough.

### Artifact Grade: A+ / A / A-

You will receive an A-range artifact grade if **most** of the following are
true:

- The report is correct, including on the tournaments you haven't seen, and
  Task 1's CPU target is met
- Task 2 keeps two of the round-trip target, the memory target, and the
  Broadcast Stats check, with a Task 2 score above 0
- The improvements come from reading the data less wastefully, not from going
  around the feed, `parse_sub`, the counters, or the data file, or from moving
  data where `make perf` can't count it
- If the Broadcast Stats check fails, your budget allows it
  (`breaking_changes`) and `chosen` says why
- `from_baseline` and `chosen` are written, `chosen` says why you chose it and
  goes no higher than `from_requirement`, and `perf_budget.toml` came from
  `make budget` and the report is within it
- The perf and profile files are committed, and `perf_before.txt` and
  `profile_before.txt` record the starter
- The Opportunity Cost project is something you actually made, connected to a
  course idea as it shows up here at Brandeis, and made for someone, even if
  that audience is broad or imagined

---

### Artifact Grade: B+ / B / B-

You will receive a B-range artifact grade if **most** of the following are
true:

- The report is correct, and Task 1 is done, but Task 2 is incomplete, or the
  other cost is past the point where the Task 2 score drops to 0
- Some improvements depend on the data you can see, or only move a cost
  somewhere `make perf` can't count it
- The budget is missing, typed by hand, or has no reason
- The perf files or the profile files are missing
- The Opportunity Cost project reads more like a placeholder than something
  you made

---

### Artifact Grade: C+ / C

You will receive a C-range artifact grade if:

- The report is no longer correct, or only Task 1 is attempted

---

### Artifact Grade: D / E

You will receive a D or E artifact grade if:

- The report work is missing or doesn't run
- No Opportunity Cost project is submitted

---

## Written Reflection Grade

This grade evaluates your thinking. A thoughtful reflection on partial work can
earn an A. A superficial reflection on complete work will not.

### Reflection Grade: A+ / A / A-

You will receive an A-range reflection grade if **most** of the following are
true:

- The self-assessment is honest and specific
- Your Task 2 answer uses Hyrum's Law to say what your choice cost and who
  pays for it (or, if you kept all three, what you gave up instead), not just
  which number went down
- Your budget answer describes a specific change that stays within your budget
  and still makes the report worse, and what would really have to catch it
- Your answers in the Opportunity Cost form explain your choices. A small
  project with short, honest answers is enough
- The essay explains what Ellul means by the technical imperative from the
  reading itself, not from the quoted sentence alone
- The essay argues where his claim holds and where it breaks down, grounded in
  specific moments from both halves of the assignment, and says what your
  answer changes for you

An A+ goes to a reflection that does all of this and goes past the minimum
somewhere, in a direction you choose. Length alone doesn't count.

---

### Reflection Grade: B+ / B / B-

You will receive a B-range reflection grade if **most** of the following are
true:

- The self-assessment is present but general
- The Task 2 answer describes the choice in numbers alone, without saying who
  pays for it
- The budget answer stays general, without a specific change
- The essay's account of the technical imperative restates the quote, or a
  general idea of efficiency, rather than Ellul's argument
- The essay doesn't take on the strongest case against its own position, or
  stays general about the assignment

---

### Reflection Grade: C+ / C

You will receive a C-range reflection grade if:

- Answers are brief or vague enough that it's unclear what you did or why
- One or more questions are skipped
- The essay doesn't engage with the reading, or falls far short of 400 words

---

### Reflection Grade: D / E

You will receive a D or E reflection grade if:

- The reflection is missing, or clearly generic
- It shows no engagement with the assignment or the reading

---

## How to Interpret the Two Grades

You will receive two separate letter grades for HW5: one for the artifact and
one for the reflection.

Examples:

* **Artifact: A, Reflection: A**: correct report work with a budget, a sincere
  Opportunity Cost project, and a reflection that reasons about both
* **Artifact: B, Reflection: A**: Task 2 is unfinished, but the reflection
  shows you understand the tradeoff you were facing
* **Artifact: A, Reflection: B**: Task 2 is done, but the reflection
  explains what changed rather than why

---

## Final Note

This is the last assignment of the semester. Half of it is about what a
measurement can tell you, and half is about what it can't. How much time the
second half gets, past its minimum, is your call.
