#!/usr/bin/env python3
"""Optimal 15-puzzle solver: A* with additive (disjoint) pattern databases.

Input (stdin): one or more 4x4 boards back to back, each 16 integers
0..15 (0 = blank), whitespace separated, no separators between boards.
Output: one integer per board, the minimum number of single-tile slides
to reach the solved board 1..15,0.

Heuristic: tiles are partitioned into three disjoint groups of five.
For each group an additive pattern database stores, for every placement
of the group's tiles plus the blank, the minimum number of moves of
group tiles needed to bring them home (moves of other tiles cost 0).
The three values sum to an admissible heuristic (each real move moves a
tile of exactly one group).  The stored table holds the PDB value minus
the group's Manhattan distance, which fits in a nibble (0..10); the
tables are nibble-packed and zlib-compressed in pdb.z next to this file
(about 3.2 MB).  Search is A* over the 64-bit packed board.
"""
import heapq
import os
import sys
import zlib

GROUPS = ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15))
_TABLE_SIZE = 1 << 23  # nibble-packed: 2**24 entries, two per byte


def _load_tables():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdb.z")
    with open(path, "rb") as fh:
        raw = zlib.decompress(fh.read())
    return (raw[:_TABLE_SIZE],
            raw[_TABLE_SIZE:2 * _TABLE_SIZE],
            raw[2 * _TABLE_SIZE:3 * _TABLE_SIZE])


T0, T1, T2 = _load_tables()

# Tile -> (group index, nibble shift of its position inside the group index)
_TILE_GROUP = [0] * 16
_TILE_SHIFT = [0] * 16
for _gi, _group in enumerate(GROUPS):
    for _i, _t in enumerate(_group):
        _TILE_GROUP[_t] = _gi
        _TILE_SHIFT[_t] = 4 * (5 - _i)

# Manhattan distance of tile t at cell p, and delta when moving frm -> to.
_MANH = [[0] * 16 for _ in range(16)]
_MDELTA = [None] * 16
for _t in range(1, 16):
    _gr, _gc = divmod(_t - 1, 4)
    for _p in range(16):
        _r, _c = divmod(_p, 4)
        _MANH[_t][_p] = abs(_r - _gr) + abs(_c - _gc)
    _MDELTA[_t] = [[_MANH[_t][_to] - _MANH[_t][_frm] for _to in range(16)]
                   for _frm in range(16)]

# Neighbour cells of each cell, as (cell, 4*cell) pairs so the search
# loop never recomputes nibble shifts.
_NEIGHBORS = []
for _c in range(16):
    _r, _col = divmod(_c, 4)
    _lst = []
    if _r > 0:
        _lst.append((_c - 4, 4 * (_c - 4)))
    if _r < 3:
        _lst.append((_c + 4, 4 * (_c + 4)))
    if _col > 0:
        _lst.append((_c - 1, 4 * (_c - 1)))
    if _col < 3:
        _lst.append((_c + 1, 4 * (_c + 1)))
    _NEIGHBORS.append(tuple(_lst))
_NEIGHBORS = tuple(_NEIGHBORS)


def solve(board):
    """Return the optimal number of slides for one board (16 ints)."""
    pos = [0] * 16
    for i, t in enumerate(board):
        pos[t] = i
    idx = [0, 0, 0]
    for gi, group in enumerate(GROUPS):
        v = 0
        for t in group:
            v = (v << 4) | pos[t]
        idx[gi] = (v << 4) | pos[0]
    code = 0
    manh = 0
    for i, t in enumerate(board):
        code |= t << (4 * i)
        if t:
            manh += _MANH[t][i]
    i0, i1, i2 = idx
    h = (manh
         + ((T0[i0 >> 1] >> (4 * (i0 & 1))) & 15)
         + ((T1[i1 >> 1] >> (4 * (i1 & 1))) & 15)
         + ((T2[i2 >> 1] >> (4 * (i2 & 1))) & 15))
    # Heap items: (f, -g, packed board, group idx0, idx1, idx2, blank, manh)
    heap = [(h, 0, code, i0, i1, i2, pos[0], manh)]
    seen = {code: 0}
    sget = seen.get
    push = heapq.heappush
    pop = heapq.heappop
    tile_group = _TILE_GROUP
    tile_shift = _TILE_SHIFT
    mdelta = _MDELTA
    neighbors = _NEIGHBORS
    t0, t1, t2 = T0, T1, T2  # local binding: avoids global lookups per child
    while heap:
        f, negg, code, i0, i1, i2, blank, manh = pop(heap)
        g = -negg
        if sget(code, 999) < g:
            continue
        if f == g:  # h == 0: goal reached with optimal g
            return g
        ng = g + 1
        shb = 4 * blank
        for nb, shnb in neighbors[blank]:
            t = (code >> shnb) & 15
            ncode = code ^ (t << shb) ^ (t << shnb)
            if sget(ncode, 999) <= ng:
                continue
            seen[ncode] = ng
            gi = tile_group[t]
            d = (blank - nb) << tile_shift[t]
            n0 = i0 - blank + nb
            n1 = i1 - blank + nb
            n2 = i2 - blank + nb
            if gi == 0:
                n0 += d
            elif gi == 1:
                n1 += d
            else:
                n2 += d
            nm = manh + mdelta[t][nb][blank]
            nh = (nm
                  + ((t0[n0 >> 1] >> (4 * (n0 & 1))) & 15)
                  + ((t1[n1 >> 1] >> (4 * (n1 & 1))) & 15)
                  + ((t2[n2 >> 1] >> (4 * (n2 & 1))) & 15))
            push(heap, (ng + nh, -ng, ncode, n0, n1, n2, nb, nm))
    raise ValueError("unsolvable board")


def main():
    data = sys.stdin.buffer.read().split()
    nums = [int(x) for x in data]
    out = []
    for i in range(0, len(nums) - 15, 16):
        out.append(str(solve(nums[i:i + 16])))
    sys.stdout.write("\n".join(out))
    if out:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
