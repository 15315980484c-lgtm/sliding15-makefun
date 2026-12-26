"""Tests for the optimal 15-puzzle solver in main.py.

Run with:  python3 -m pytest test_main.py   (or plain python3 test_main.py)
"""
import shutil

from main import solve

SOLVED = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0]
SAMPLE = [2, 3, 7, 4,
          1, 5, 0, 8,
          9, 6, 10, 12,
          13, 14, 11, 15]
ONE_MOVE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 0, 15]
THREE_MOVES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 0, 13, 14, 11, 15]
# Deep board (optimal 46) exercising the compiled-C path in solve();
# skipped without a compiler, where the Python fallback would be slow.
DEEP = [3, 5, 9, 12,
        1, 2, 13, 8,
        15, 4, 0, 6,
        14, 11, 7, 10]


def test_solved_board_is_zero():
    assert solve(SOLVED) == 0


def test_one_move_board():
    assert solve(ONE_MOVE) == 1


def test_three_move_board():
    assert solve(THREE_MOVES) == 3


def test_sample_board_is_nine():
    assert solve(SAMPLE) == 9


def test_deep_board_is_46():
    if not any(shutil.which(c) for c in ("cc", "gcc", "clang")):
        return
    assert solve(DEEP) == 46


if __name__ == "__main__":
    test_solved_board_is_zero()
    test_one_move_board()
    test_three_move_board()
    test_sample_board_is_nine()
    test_deep_board_is_46()
    print("all tests passed")
