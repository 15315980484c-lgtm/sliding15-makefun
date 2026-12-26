#!/usr/bin/env python3
"""Regenerate pdb.z (additive pattern-database tables) from scratch.

Offline build step only; main.py just loads the resulting pdb.z.
Pure Python 0-1 BFS over each group's abstract state space
(placements of the group's 5 tiles plus the blank), so this takes a
few minutes.  The shipped pdb.z was produced by the same algorithm.

Table layout: abstract state index is six nibbles
(pos[tile0], pos[tile1], ..., pos[tile4], pos[blank]), giving 2**24
slots of which P(16,6) are valid.  The stored value is
PDB(state) - Manhattan_group(state), in 0..10, nibble-packed two
entries per byte (low nibble = even index).  The three packed tables
are concatenated and zlib-compressed.
"""
import os
import zlib
from collections import deque

GROUPS = ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15))

NEIGHBORS = []
for c in range(16):
    r, col = divmod(c, 4)
    lst = []
    if r > 0:
        lst.append(c - 4)
    if r < 3:
        lst.append(c + 4)
    if col > 0:
        lst.append(c - 1)
    if col < 3:
        lst.append(c + 1)
    NEIGHBORS.append(tuple(lst))


def build_group(group):
    """Return the nibble-packed correction table for one tile group."""
    dist = bytearray(b"\xff" * (1 << 24))
    dq = deque()
    goal = [t - 1 for t in group]
    for blank in range(16):
        if blank in goal:
            continue
        idx = 0
        for p in goal:
            idx = (idx << 4) | p
        idx = (idx << 4) | blank
        dist[idx] = 0
        dq.append(idx)
    while dq:
        idx = dq.popleft()
        d = dist[idx]
        pos = [(idx >> (4 * (5 - i))) & 15 for i in range(6)]
        blank = pos[5]
        for cell in NEIGHBORS[blank]:
            if cell in pos[:5]:
                ti = pos.index(cell)
                nidx = idx & ~(15 << (4 * (5 - ti)))
                nidx |= blank << (4 * (5 - ti))
                nidx = (nidx & ~15) | cell
                nd = d + 1
                if nd < dist[nidx]:
                    dist[nidx] = nd
                    dq.append(nidx)
            else:
                nidx = (idx & ~15) | cell
                if d < dist[nidx]:
                    dist[nidx] = d
                    dq.appendleft(nidx)
    # Subtract group Manhattan distance and nibble-pack.
    manh_tile = []
    for t in group:
        gr, gc = divmod(t - 1, 4)
        manh_tile.append([abs(p // 4 - gr) + abs(p % 4 - gc)
                          for p in range(16)])
    packed = bytearray(1 << 23)
    for idx in range(1 << 24):
        v = dist[idx]
        if v == 255:
            corr = 0
        else:
            m = 0
            for i in range(5):
                m += manh_tile[i][(idx >> (4 * (5 - i))) & 15]
            corr = v - m
            assert 0 <= corr <= 15, (group, idx, v, m)
        if idx & 1:
            packed[idx >> 1] |= corr << 4
        else:
            packed[idx >> 1] |= corr
    return bytes(packed)


def main():
    raw = b"".join(build_group(g) for g in GROUPS)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdb.z")
    with open(out, "wb") as fh:
        fh.write(zlib.compress(raw, 9))
    print("wrote", out)


if __name__ == "__main__":
    main()
