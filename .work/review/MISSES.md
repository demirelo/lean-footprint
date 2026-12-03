# Misses and their guards

Each entry: what happened, the guard that now prevents it, and the guard's kind.

## 2026-12-03: timing numbers taken from crashed runs
- What: `CoreProbe.lean` failed in both modes (`enableInitializersExecution` missing). The loop
  printed only `/usr/bin/time` lines, so I read peak-RSS numbers from failed processes.
- Guard (check): `research/2026-12-mathlib/run_coreprobe.sh` stops on a non-zero exit and requires
  the program's own result line. Negative test: a missing setup path makes it exit 1 (run 2026-12-03).

## 2026-12-03: board timestamps written from memory
- What: two Work Board writes used guessed times.
- Guard (check, existing): the Work Board PreToolUse hook refuses times more than a few minutes
  from the clock. Run `date -u +%FT%TZ` immediately before each write.

## 2026-12-03: hard delete in a scratch directory
- What: `rm -rf` in the scratchpad.
- Guard (check, existing): `~/.claude/hooks/no-hard-delete.py` blocks it. Use a new directory or move to the Trash.
