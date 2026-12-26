"""Tests for the optimal 15-puzzle solver in main.py.

Run with:  python3 -m pytest test_main.py   (or plain python3 test_main.py)
"""
from main import solve

SOLVED = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0]
SAMPLE = [2, 3, 7, 4,
          1, 5, 0, 8,
          9, 6, 10, 12,
          13, 14, 11, 15]
ONE_MOVE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 0, 15]
THREE_MOVES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 0, 13, 14, 11, 15]


def test_solved_board_is_zero():
    assert solve(SOLVED) == 0


def test_one_move_board():
    assert solve(ONE_MOVE) == 1


def test_three_move_board():
    assert solve(THREE_MOVES) == 3


def test_sample_board_is_nine():
    assert solve(SAMPLE) == 9


if __name__ == "__main__":
    test_solved_board_is_zero()
    test_one_move_board()
    test_three_move_board()
    test_sample_board_is_nine()
    print("all tests passed")
