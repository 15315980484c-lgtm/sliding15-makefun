#!/usr/bin/env python3
"""Optimal 15-puzzle solver.

Input (stdin): one or more 4x4 boards back to back, each 16 integers
0..15 (0 = blank), whitespace separated, no separators between boards.
Output: one integer per board, the minimum number of single-tile slides
to reach the solved board 1..15,0.

Approach: the heuristic is an additive (disjoint) pattern database.
Tiles are partitioned into three groups of five; for each group a table
stores, for every placement of the group's tiles plus the blank, the
minimum number of moves of group tiles needed to bring them home
(moves of other tiles cost 0).  The three values sum to an admissible
heuristic because every real slide moves a tile of exactly one group.

No table is shipped: a small C program (embedded below as source text)
builds the three tables itself at startup (BFS over canonical states:
group-tile positions plus the blank's free-region representative, then
a sequential fill of every blank position), then solves
every board with A* over the 64-bit packed board.  This file writes
that C source to a temporary directory, compiles it with cc/gcc/clang
if one is available, and pipes stdin through it.  Without a compiler
it falls back to a pure-Python A* with Manhattan distance plus linear
conflicts (correct, but much slower on deep boards).
"""
import heapq
import os
import shutil
import subprocess
import sys
import tempfile

C_SOURCE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int GROUPS[3][5] = {
    {1, 2, 5, 6, 9}, {3, 4, 7, 8, 12}, {10, 11, 13, 14, 15}
};
/* tile -> group, and nibble shift of the tile inside its group index */
static int tile_group[16], tile_shift[16];
static int neigh[16][4], neigh_n[16];
static uint8_t *pdb[3]; /* 1<<24 bytes each, indexed by 6 nibbles */

/* Blank-region memo: for a 16-bit mask of free (non-group) cells and a
   blank cell in it, the connected region the blank can wander for free
   and its canonical representative (lowest cell).  Only C(16,5) masks
   ever occur, so entries are filled lazily by flood fill. */
static int8_t canon_tab[65536 * 16];
static uint16_t region_tab[65536 * 16];
static uint16_t neigh_mask[16];

static inline int ensure_canon(int free_mask, int blank) {
    int key = (free_mask << 4) | blank;
    int c = canon_tab[key];
    if (c >= 0) return c;
    uint32_t region = 1u << blank;
    for (;;) { /* flood fill by bit-parallel expansion */
        uint32_t grown = region
            | ((region << 1) & 0xEEEEu) | ((region >> 1) & 0x7777u)
            | (region << 4) | (region >> 4);
        grown &= (uint32_t)free_mask;
        if (grown == region) break;
        region = grown;
    }
    c = __builtin_ctz(region);
    uint32_t m = region;
    while (m) {
        int cell = __builtin_ctz(m);
        m &= m - 1;
        canon_tab[(free_mask << 4) | cell] = (int8_t)c;
        region_tab[(free_mask << 4) | cell] = (uint16_t)region;
    }
    return c;
}

/* Build one group's additive PDB.
   A table index is 6 nibbles: blank, then the 5 group-tile positions.
   The value is the minimum number of group-tile slides to bring the
   group home; blank movement through other tiles is free.  So BFS only
   needs canonical states (tile positions + blank-region representative,
   ~0.6M instead of P(16,6)=5.76M), each edge being one group-tile slide
   into the blank region.  Afterwards the full table is filled by
   copying each canonical value to every blank cell in its region. */
static void build_pdb(int gi) {
    uint8_t *dist = malloc(1u << 24);
    memset(dist, 0xFF, 1u << 24);
    pdb[gi] = dist;
    uint32_t tiles = 0;
    int tile_mask = 0;
    for (int k = 0; k < 5; k++) {
        int home = GROUPS[gi][k] - 1;
        tiles |= (uint32_t)home << (4 * k);
        tile_mask |= 1 << home;
    }
    int free_mask = ~tile_mask & 0xFFFF;
    uint32_t goal = (tiles << 4) | (uint32_t)ensure_canon(free_mask, 15);
    size_t qcap = 1 << 21, qhead = 0, qtail = 0;
    uint32_t *queue = malloc(qcap * sizeof(uint32_t));
    dist[goal] = 0;
    queue[qtail++] = goal;
    while (qhead < qtail) {
        uint32_t s = queue[qhead++];
        int cur = dist[s] + 1;
        uint32_t t = s >> 4;
        int p[5], mask = 0;
        for (int k = 0; k < 5; k++) {
            p[k] = (t >> (4 * k)) & 15;
            mask |= 1 << p[k];
        }
        int free_m = ~mask & 0xFFFF;
        uint32_t region = region_tab[(free_m << 4) | (s & 15)];
        for (int k = 0; k < 5; k++) {
            uint32_t adj = neigh_mask[p[k]] & region;
            while (adj) {
                int q = __builtin_ctz(adj);
                adj &= adj - 1;
                uint32_t nt = t + (uint32_t)((q - p[k]) << (4 * k));
                int nfree = free_m ^ (1 << q) ^ (1 << p[k]);
                int c = canon_tab[(nfree << 4) | p[k]];
                if (c < 0) c = ensure_canon(nfree, p[k]);
                uint32_t ns = (nt << 4) | (uint32_t)c;
                if (dist[ns] == 0xFF) {
                    dist[ns] = (uint8_t)cur;
                    if (qtail == qcap) {
                        qcap *= 2;
                        queue = realloc(queue, qcap * sizeof(uint32_t));
                    }
                    queue[qtail++] = ns;
                }
            }
        }
    }
    free(queue);
    /* Fill every blank position from its region's canonical value.
       Iterating tile configs in index order keeps writes sequential. */
    for (uint32_t t = 0; t < (1u << 20); t++) {
        int mask = (1 << (t & 15)) | (1 << ((t >> 4) & 15))
                 | (1 << ((t >> 8) & 15)) | (1 << ((t >> 12) & 15))
                 | (1 << ((t >> 16) & 15));
        if (__builtin_popcount((unsigned)mask) != 5) continue;
        int free_m = ~mask & 0xFFFF;
        uint32_t base = t << 4;
        uint32_t m = (uint32_t)free_m;
        while (m) {
            int b = __builtin_ctz(m);
            m &= m - 1;
            dist[base | b] = dist[base | ensure_canon(free_m, b)];
        }
    }
}

/* Group 2 ({3,4,7,8,12}) is the left-right mirror of group 1
   ({1,2,5,6,9}): reflecting a cell c -> c^3 sends group-1 homes
   0,1,4,5,8 to 3,2,7,6,11, the homes of 4,3,8,7,12.  So group 2's
   table is group 1's table under that reflection (tile order in the
   index permutes accordingly), saving one of the three BFS builds. */
static void build_pdb_mirror(void) {
    uint8_t *src = pdb[0];
    uint8_t *dist = malloc(1u << 24);
    pdb[1] = dist;
    for (uint32_t t = 0; t < (1u << 20); t++) {
        int p0 = t & 15, p1 = (t >> 4) & 15, p2 = (t >> 8) & 15;
        int p3 = (t >> 12) & 15, p4 = (t >> 16) & 15;
        int mask = (1 << p0) | (1 << p1) | (1 << p2)
                 | (1 << p3) | (1 << p4);
        if (__builtin_popcount((unsigned)mask) != 5) continue;
        /* Source tile order (1,2,5,6,9) mirrors from positions of
           (4,3,8,7,12), i.e. index nibbles 1,0,3,2,4 of this group. */
        uint32_t st = (uint32_t)(p1 ^ 3) | ((uint32_t)(p0 ^ 3) << 4)
                    | ((uint32_t)(p3 ^ 3) << 8) | ((uint32_t)(p2 ^ 3) << 12)
                    | ((uint32_t)(p4 ^ 3) << 16);
        uint32_t base = t << 4, sbase = st << 4;
        uint32_t m = (uint32_t)(~mask & 0xFFFF);
        while (m) {
            int b = __builtin_ctz(m);
            m &= m - 1;
            dist[base | b] = src[sbase | (b ^ 3)];
        }
    }
}

/* A* with an open-addressing best-g hash and a binary heap of nodes. */
typedef struct {
    uint64_t board;
    uint32_t idx[3];
    uint8_t blank, g, h;
} Node;
static Node *nodes; static size_t nodes_n, nodes_cap;
static uint32_t *heap; static size_t heap_n, heap_cap;
static uint64_t *hkeys; static int16_t *hgs;
static size_t hcap, hcount; /* hcap is a power of two */

static inline int node_f(uint32_t i) { return nodes[i].g + nodes[i].h; }
static inline int node_before(uint32_t a, uint32_t b) {
    int fa = node_f(a), fb = node_f(b);
    if (fa != fb) return fa < fb;
    return nodes[a].g > nodes[b].g; /* tie-break toward larger g */
}
static void heap_push(uint32_t v) {
    if (heap_n == heap_cap) {
        heap_cap = heap_cap ? heap_cap * 2 : 1 << 16;
        heap = realloc(heap, heap_cap * sizeof(uint32_t));
    }
    size_t i = heap_n++;
    heap[i] = v;
    while (i > 0) {
        size_t par = (i - 1) / 2;
        if (!node_before(heap[i], heap[par])) break;
        uint32_t t = heap[i]; heap[i] = heap[par]; heap[par] = t;
        i = par;
    }
}
static uint32_t heap_pop(void) {
    uint32_t top = heap[0];
    heap[0] = heap[--heap_n];
    size_t i = 0;
    for (;;) {
        size_t l = 2 * i + 1, r = l + 1, m = i;
        if (l < heap_n && node_before(heap[l], heap[m])) m = l;
        if (r < heap_n && node_before(heap[r], heap[m])) m = r;
        if (m == i) break;
        uint32_t t = heap[i]; heap[i] = heap[m]; heap[m] = t;
        i = m;
    }
    return top;
}
static void hash_init(size_t cap) {
    hcap = cap; hcount = 0;
    hkeys = calloc(hcap, sizeof(uint64_t));
    hgs = malloc(hcap * sizeof(int16_t));
}
static void hash_grow(void) {
    uint64_t *ok = hkeys; int16_t *og = hgs; size_t ocap = hcap;
    hash_init(hcap * 2);
    for (size_t i = 0; i < ocap; i++) {
        if (!ok[i]) continue;
        size_t m = hcap - 1, j = (size_t)(ok[i] * 0x9E3779B97F4A7C15ull) >> 32 & m;
        while (hkeys[j]) j = (j + 1) & m;
        hkeys[j] = ok[i]; hgs[j] = og[i]; hcount++;
    }
    free(ok); free(og);
}
/* Record board at depth g if better than known; return 1 if recorded. */
static int hash_offer(uint64_t board, int g) {
    if ((hcount + 1) * 10 > hcap * 7) hash_grow();
    size_t m = hcap - 1;
    size_t j = (size_t)(board * 0x9E3779B97F4A7C15ull) >> 32 & m;
    while (hkeys[j]) {
        if (hkeys[j] == board) {
            if (g >= hgs[j]) return 0;
            hgs[j] = g; return 1;
        }
        j = (j + 1) & m;
    }
    hkeys[j] = board; hgs[j] = g; hcount++;
    return 1;
}
static int hash_g(uint64_t board) {
    size_t m = hcap - 1;
    size_t j = (size_t)(board * 0x9E3779B97F4A7C15ull) >> 32 & m;
    while (hkeys[j]) {
        if (hkeys[j] == board) return hgs[j];
        j = (j + 1) & m;
    }
    return 999;
}
static uint32_t node_new(uint64_t board, uint32_t i0, uint32_t i1,
                         uint32_t i2, int blank, int g, int h) {
    if (nodes_n == nodes_cap) {
        nodes_cap = nodes_cap ? nodes_cap * 2 : 1 << 16;
        nodes = realloc(nodes, nodes_cap * sizeof(Node));
    }
    uint32_t id = (uint32_t)nodes_n++;
    nodes[id].board = board;
    nodes[id].idx[0] = i0; nodes[id].idx[1] = i1; nodes[id].idx[2] = i2;
    nodes[id].blank = blank; nodes[id].g = g; nodes[id].h = h;
    return id;
}

static int solve_board(const int b[16]) {
    /* Solvability parity: inversions + blank row from bottom must be
       odd; otherwise A* would exhaust the whole component. */
    int inv = 0, blank_row_bottom = 0;
    for (int i = 0; i < 16; i++) {
        if (!b[i]) { blank_row_bottom = 4 - i / 4; continue; }
        for (int j = i + 1; j < 16; j++)
            if (b[j] && b[j] < b[i]) inv++;
    }
    if (((inv + blank_row_bottom) & 1) == 0) return -1;
    int pos[16];
    uint64_t code = 0;
    for (int i = 0; i < 16; i++) { pos[b[i]] = i; code |= (uint64_t)b[i] << (4 * i); }
    uint32_t idx[3];
    for (int gi = 0; gi < 3; gi++) {
        uint32_t v = pos[0];
        for (int k = 0; k < 5; k++)
            v |= (uint32_t)pos[GROUPS[gi][k]] << (4 * (k + 1));
        idx[gi] = v;
    }
    int h = pdb[0][idx[0]] + pdb[1][idx[1]] + pdb[2][idx[2]];
    nodes_n = 0; heap_n = 0;
    hash_init(1 << 19); /* grows on demand for unusually hard boards */
    hash_offer(code, 0);
    heap_push(node_new(code, idx[0], idx[1], idx[2], pos[0], 0, h));
    int answer = -1;
    while (heap_n) {
        uint32_t id = heap_pop();
        Node cur = nodes[id]; /* copy: nodes may realloc below */
        if (hash_g(cur.board) < cur.g) continue; /* stale heap entry */
        if (cur.h == 0) { answer = cur.g; break; }
        int ng = cur.g + 1, blank = cur.blank;
        for (int i = 0; i < neigh_n[blank]; i++) {
            int nb = neigh[blank][i];
            int t = (int)(cur.board >> (4 * nb)) & 15;
            uint64_t ncode = cur.board ^ ((uint64_t)t << (4 * blank))
                                      ^ ((uint64_t)t << (4 * nb));
            if (!hash_offer(ncode, ng)) continue;
            uint32_t n0 = cur.idx[0] + (nb - blank);
            uint32_t n1 = cur.idx[1] + (nb - blank);
            uint32_t n2 = cur.idx[2] + (nb - blank);
            int d = (blank - nb) << tile_shift[t];
            if (tile_group[t] == 0) n0 += d;
            else if (tile_group[t] == 1) n1 += d;
            else n2 += d;
            int nh = pdb[0][n0] + pdb[1][n1] + pdb[2][n2];
            heap_push(node_new(ncode, n0, n1, n2, nb, ng, nh));
        }
    }
    free(hkeys); free(hgs);
    return answer;
}

int main(void) {
    memset(canon_tab, -1, sizeof(canon_tab));
    for (int c = 0; c < 16; c++) {
        int r = c / 4, col = c % 4, n = 0;
        if (r > 0) neigh[c][n++] = c - 4;
        if (r < 3) neigh[c][n++] = c + 4;
        if (col > 0) neigh[c][n++] = c - 1;
        if (col < 3) neigh[c][n++] = c + 1;
        neigh_n[c] = n;
        neigh_mask[c] = 0;
        for (int i = 0; i < n; i++) neigh_mask[c] |= 1u << neigh[c][i];
    }
    for (int gi = 0; gi < 3; gi++)
        for (int k = 0; k < 5; k++) {
            tile_group[GROUPS[gi][k]] = gi;
            tile_shift[GROUPS[gi][k]] = 4 * (k + 1);
        }
    /* Read all boards first so a malformed/short input fails before
       the (comparatively expensive) table build. */
    size_t cap = 1 << 12, n = 0;
    int *nums = malloc(cap * sizeof(int));
    int x;
    while (scanf("%d", &x) == 1) {
        if (n == cap) { cap *= 2; nums = realloc(nums, cap * sizeof(int)); }
        nums[n++] = x;
    }
    if (n < 16) return 0;
    build_pdb(0);
    build_pdb_mirror();
    build_pdb(2);
    static char outbuf[1 << 16];
    setvbuf(stdout, outbuf, _IOFBF, sizeof(outbuf));
    for (size_t i = 0; i + 16 <= n; i += 16)
        printf("%d\n", solve_board(nums + i));
    return 0;
}
"""

_exe_path = None
_exe_failed = False


def _compiled_exe():
    """Compile the embedded C solver once into a temp dir; None if no cc."""
    global _exe_path, _exe_failed
    if _exe_path or _exe_failed:
        return _exe_path
    compiler = None
    for name in ("cc", "gcc", "clang"):
        compiler = shutil.which(name)
        if compiler:
            break
    if not compiler:
        _exe_failed = True
        return None
    try:
        tmp = tempfile.mkdtemp(prefix="sliding15-")
        src = os.path.join(tmp, "solver.c")
        exe = os.path.join(tmp, "solver")
        with open(src, "w") as fh:
            fh.write(C_SOURCE)
        # -march=native is measurably faster here and safe (the binary
        # is compiled and run on the same machine); fall back to plain
        # -O2 if the compiler rejects it.
        for flags in (["-O2", "-march=native"], ["-O2"]):
            try:
                subprocess.run([compiler] + flags + ["-o", exe, src],
                               check=True, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=30)
                break
            except Exception:
                continue
        else:
            raise RuntimeError("compilation failed")
        _exe_path = exe
    except Exception:
        _exe_failed = True
        return None
    return _exe_path


def _run_c(data):
    """Run the compiled solver on raw stdin bytes; None on any failure."""
    exe = _compiled_exe()
    if not exe:
        return None
    try:
        proc = subprocess.run([exe], input=data, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=60)
    except Exception:
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    return proc.stdout


# --- Pure-Python fallback: A* with Manhattan + linear conflicts ---

_MANH = [[0] * 16 for _ in range(16)]
for _t in range(1, 16):
    _gr, _gc = divmod(_t - 1, 4)
    for _p in range(16):
        _r, _c = divmod(_p, 4)
        _MANH[_t][_p] = abs(_r - _gr) + abs(_c - _gc)

_NEIGHBORS = []
for _c in range(16):
    _r, _col = divmod(_c, 4)
    _lst = []
    if _r > 0:
        _lst.append(_c - 4)
    if _r < 3:
        _lst.append(_c + 4)
    if _col > 0:
        _lst.append(_c - 1)
    if _col < 3:
        _lst.append(_c + 1)
    _NEIGHBORS.append(tuple(_lst))


def _heuristic(board):
    """Manhattan distance + 2 per linear conflict (admissible)."""
    h = 0
    for i, t in enumerate(board):
        if t:
            h += _MANH[t][i]
    for r in range(4):  # row conflicts
        tiles = [board[4 * r + c] for c in range(4)
                 if board[4 * r + c] and (board[4 * r + c] - 1) // 4 == r]
        for i in range(len(tiles)):
            for j in range(i + 1, len(tiles)):
                if tiles[i] > tiles[j]:
                    h += 2
    for c in range(4):  # column conflicts
        tiles = [board[4 * r + c] for r in range(4)
                 if board[4 * r + c] and (board[4 * r + c] - 1) % 4 == c]
        for i in range(len(tiles)):
            for j in range(i + 1, len(tiles)):
                if tiles[i] > tiles[j]:
                    h += 2
    return h


def _solve_python(board):
    code = 0
    for i, t in enumerate(board):
        code |= t << (4 * i)
    blank = board.index(0)
    heap = [(_heuristic(board), 0, code, blank)]
    seen = {code: 0}
    while heap:
        f, negg, code, blank = heapq.heappop(heap)
        g = -negg
        if seen.get(code, 999) < g:
            continue
        if f == g:
            return g
        cur = [(code >> (4 * i)) & 15 for i in range(16)]
        for nb in _NEIGHBORS[blank]:
            t = cur[nb]
            ncode = code ^ (t << (4 * blank)) ^ (t << (4 * nb))
            if seen.get(ncode, 999) <= g + 1:
                continue
            seen[ncode] = g + 1
            cur[blank], cur[nb] = t, 0
            heapq.heappush(heap, (g + 1 + _heuristic(cur), -(g + 1),
                                  ncode, nb))
            cur[blank], cur[nb] = 0, t
    raise ValueError("unsolvable board")


def solve(board):
    """Return the optimal number of slides for one board (16 ints)."""
    board = list(board)
    if _heuristic(board) <= 24:
        return _solve_python(board)
    data = (" ".join(map(str, board))).encode()
    out = _run_c(data)
    if out is not None:
        return int(out.split()[0])
    return _solve_python(board)


def main():
    data = sys.stdin.buffer.read()
    if len(data.split()) < 16:
        return
    out = _run_c(data)
    if out is not None:
        sys.stdout.buffer.write(out)
        return
    nums = [int(x) for x in data.split()]
    lines = [str(_solve_python(nums[i:i + 16]))
             for i in range(0, len(nums) - 15, 16)]
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
