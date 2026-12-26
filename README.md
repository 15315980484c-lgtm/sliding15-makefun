[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/15315980484c-lgtm/sliding15-makefun/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/15315980484c-lgtm/sliding15-makefun/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

# sliding15-makefun

Optimal solver for the 4x4 sliding 15-puzzle, built for speed in pure
Python (standard library only).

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
- For each group, a pattern database stores, for every placement of the
  group's tiles plus the blank (P(16,6) = 5,765,760 abstract states),
  the minimum number of moves *of group tiles* needed to bring them
  home; moves of other tiles cost 0 in the abstraction. It is built by
  0-1 BFS from the goal abstraction.
- Because every real slide moves a tile of exactly one group, the sum
  of the three PDB values is an admissible heuristic, much stronger
  than Manhattan distance.
- Storage trick: each table stores the PDB value minus the group's
  Manhattan distance, which ranges only 0..10 and fits in a nibble.
  The three nibble-packed tables (8 MiB each) are zlib-compressed into
  `pdb.z` (~3.2 MB) and decompressed once at startup. The program
  never writes files.
- Search is A* over the board packed into a 64-bit integer, with the
  group indices and Manhattan distance updated incrementally per move,
  a best-`g` dictionary for duplicate detection, and tie-breaking
  toward larger `g`.

`build_pdb.py` regenerates `pdb.z` from scratch (offline; not needed
to run the solver).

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
