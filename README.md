[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/15315980484c-lgtm/sliding15-makefun/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/15315980484c-lgtm/sliding15-makefun/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

# sliding15-makefun

Optimal solver for the 4x4 sliding 15-puzzle, built for speed. The
repository is plain source text only (well under 1 MiB): `main.py`
embeds a small C solver as a string, compiles it into a temporary
directory at startup, and pipes stdin through it. Without a C compiler
it falls back to a pure-Python solver (correct, but slower).

## Problem

Standard input contains one or more 4x4 boards back to back. Each board
is 16 integers `0..15` (`0` is the blank), whitespace separated, with no
separator between boards. For each board the program prints one integer:
the minimum number of single-tile slides needed to reach the solved
board `1 2 ... 15 0`.

Example input:

```
2 3 7 4
1 5 0 8
9 6 10 12
13 14 11 15
```

Output:

```
9
```

## Approach

Manhattan / linear-conflict IDA* is far too slow for random boards of
optimal depth 40-60, so the heuristic is an **additive (disjoint)
pattern database**:

- Tiles are partitioned into three disjoint groups of five:
  `{1,2,5,6,9}`, `{3,4,7,8,12}`, `{10,11,13,14,15}`.
- For each group, a pattern database stores, for every placement of
  the group's tiles plus the blank, the minimum number of moves *of
  group tiles* needed to bring them home; moves of other tiles cost 0
  in the abstraction.
- Because every real slide moves a tile of exactly one group, the sum
  of the three PDB values is an admissible heuristic, much stronger
  than Manhattan distance.
- No table is shipped. The embedded C program builds the tables at
  startup: since blank movement through other tiles is free, BFS only
  needs canonical states (group-tile positions plus the representative
  of the blank's free region, ~0.87M states per group instead of
  P(16,6) = 5.76M), then fills every blank position from its region's
  value. The second group is the left-right mirror of the first, so
  its table is produced by reflecting the first instead of a third BFS.
- Search is A* over the board packed into a 64-bit integer, with the
  group indices updated incrementally per move, an open-addressing
  best-`g` hash for duplicate detection, and tie-breaking toward
  larger `g`. Unsolvable boards are rejected up front by parity.
- Fallback: with no `cc`/`gcc`/`clang` available, `main.py` runs a
  pure-Python A* with Manhattan distance plus linear conflicts.

## Run

```
python3 main.py < input.txt
```

## Tests

```
python3 test_main.py
# or
python3 -m pytest test_main.py
```

## License

MIT, see `LICENSE`.
