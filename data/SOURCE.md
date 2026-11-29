# Where the data comes from

`worldcup2026.txt` is real: every substitution made at the 2026 FIFA World Cup
(Canada, Mexico, and the USA, June 11 to July 19, 2026), 104 matches in all.

It was converted from the openfootball project's `2026/worldcup-full.json` and
`2026/worldcup.stadiums.json`, at commit `516d3825c3bd23fdc298c4014e84bde78f2d4965`
of <https://github.com/openfootball/worldcup.json>. openfootball dedicates its
data to the public domain.

What changed in the conversion:

- Players' names are left out. A substitution keeps only its match, date,
  stadium, team, minute, and slot.
- Teams and stadiums get short ids (`t27`, `st08`). Stadiums use their usual
  names (Gillette Stadium), not the names FIFA used during the tournament
  (Boston Stadium).
- Matches are numbered in kickoff order, and substitutions are listed in the
  order they happened.
- Substitution ids (`s-aceae6`) are made up.

openfootball's data is kept by volunteers and may have mistakes. If you find
one, it doesn't change the assignment: the report and its tests use this file
as it is.
