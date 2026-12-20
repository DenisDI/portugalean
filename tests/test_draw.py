from __future__ import annotations

import contextlib
import io
import unittest

from ptlaw import cli, draw

AS_OF = "2026-12-10"


class Draw(unittest.TestCase):
    def test_the_rank_hashes_the_id_without_its_prefix(self):
        self.assertEqual(draw.rank("F-3bf4a039d5"), "058c2d5c8c0ea83476733df9985d3283013adc8106f6ad98781af15df8bea241")

    def test_the_seventh_sample_split_comes_from_the_board(self):
        counts = {"nonexistent_target": 777, "repealed_target": 1156, "repealed_act": 688}
        self.assertEqual(draw.shares(counts, 50), {"nonexistent_target": 15, "repealed_target": 22, "repealed_act": 13})

    def test_each_kind_gives_its_unread_candidates_in_rank_order(self):
        board = [{"id": f"F-000000000{i}", "rule": "repealed_target" if i <= 4 else "repealed_act"} for i in range(1, 9)]
        drawn = [c["id"] for c in draw.draw(board, {"F-0000000002", "F-0000000005"}, 4)]
        self.assertEqual(drawn, ["F-0000000003", "F-0000000001", "F-0000000008", "F-0000000006"])

    def test_exhausted_kinds_give_their_places_to_the_remaining_kinds(self):
        board = [{"id": str(i), "rule": rule} for i, rule in enumerate("aaaaaabbbcc")]
        skip = set("0123456")
        for n in range(1, 13):
            drawn = draw.draw(board, skip, n)
            ids = {c["id"] for c in drawn}
            self.assertEqual(len(ids), min(n, 4))
            self.assertEqual(len(ids), len(drawn))
            self.assertFalse(ids & skip)
        self.assertEqual(draw.draw(board, {c["id"] for c in board}, 50), [])
        self.assertEqual(draw.draw([], set(), 50), [])

    def test_repeated_rounds_reach_every_unread_id(self):
        board = [{"id": f"F-{i:010x}", "rule": rule}
                 for i, rule in enumerate(["common"] * 30 + ["rare"] * 3 + ["new"] * 2)]
        initial = {c["id"] for c in board[:29]}
        expected = {c["id"] for c in board} - initial
        # A request larger than any float must be bounded before computing shares.
        for size in (1, 2, 5, 50, 10**400):
            skip = initial.copy()
            for _ in range(len(expected)):
                batch = draw.draw(board, skip, size)
                ids = {c["id"] for c in batch}
                self.assertEqual(len(batch), min(size, len(board) - len(skip)))
                self.assertEqual(len(ids), len(batch))
                self.assertTrue(ids.isdisjoint(skip))
                skip.update(ids)
            self.assertEqual(skip - initial, expected)
            self.assertEqual(draw.draw(board, skip, size), [])
        self.assertEqual(draw.draw(board, initial, 0), [])

    def test_redistribution_preserves_board_weights_and_rank(self):
        board = [{"id": str(i), "rule": rule} for i, rule in enumerate("a" * 12 + "b" * 8 + "c" * 4)]
        # The six places start as 3:2:1. The first kind has no unread
        # candidates, so its places split 2:1 between the remaining kinds.
        skip = {c["id"] for c in board[:12]}
        first = sorted(board[12:20], key=lambda c: draw.rank(c["id"]))[:4]
        second = sorted(board[20:], key=lambda c: draw.rank(c["id"]))[:2]
        self.assertEqual(draw.draw(board, skip, 1), first[:1])
        self.assertEqual(draw.draw(board, skip, 6), first + second)

    def test_rounding_does_not_award_the_same_remainder_twice(self):
        board = [{"id": str(i), "rule": rule} for i, rule in enumerate("a" * 10 + "b" * 10 + "c" * 10)]
        skip = {c["id"] for c in board[:8]}
        self.assertEqual([c["rule"] for c in draw.draw(board, skip, 8)], list("aabbbccc"))
        skip.update(c["id"] for c in board[8:10])
        self.assertEqual([c["rule"] for c in draw.draw(board, skip, 2)], list("bc"))

    def test_negative_sample_size_is_rejected(self):
        with self.assertRaises(ValueError):
            draw.draw([], set(), -1)
        with contextlib.redirect_stderr(io.StringIO()) as stderr, contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                cli.main(["next", "--offline", "--n", "-1"])
        self.assertEqual(error.exception.code, 2)
        self.assertIn("next: error: argument --n", stderr.getvalue())

    def test_readings_in_a_pull_request_are_skipped(self):
        files = [
            {"filename": f"datasets/reviews/contributed/{AS_OF}/F-3bf4a039d5.someone.json", "status": "added"},
            {"filename": f"datasets/reviews/contributed/{AS_OF}/F-1052728494.someone.json", "status": "removed"},
            {"filename": "datasets/reviews/contributed/2027-01-01/F-aaaaaaaaaa.someone.json", "status": "added"},
            {"filename": "README.md", "status": "modified"},
        ]
        self.assertEqual(draw.findings_in(files, AS_OF), {"F-3bf4a039d5"})


if __name__ == "__main__":
    unittest.main()
