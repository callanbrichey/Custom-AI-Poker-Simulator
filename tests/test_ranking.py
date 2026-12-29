"""Standard high-hand comparisons and Texas Hold'em selection."""

import unittest

from poker.cards import Card, Rank, Suit
from poker.rules import TexasHoldem
from poker.rules.ranking import HandCategory, rank_five


def cards(text):
    return tuple(
        Card(
            Rank("23456789TJQKA".index(r) + 2),
            Suit(dict(c="clubs", d="diamonds", h="hearts", s="spades")[s]),
        )
        for r, s in text.split()
    )


class RankingTests(unittest.TestCase):
    def test_categories_and_kickers_in_ascending_order(self):
        examples = [
            ("Ac Qh 9s 8d 2d", (14, 12, 9, 8, 2)),
            ("4h 4d 7s Jh Ac", (4, 14, 11, 7)),
            ("Ah 2d 2h As 9c", (14, 2, 9)),
            ("4s 4h 4d Kd 5s", (4, 13, 5)),
            ("As 2h 3h 4c 5s", (5,)),
            ("Ts 7s 5s 4s 2s", (10, 7, 5, 4, 2)),
            ("3c 3s Ac 3d Ah", (3, 14)),
            ("6d 6s 6c Ac 6h", (6, 14)),
            ("Th Jh Qh Kh Ah", (14,)),
        ]
        values = []
        for category, (text, ranks) in zip(HandCategory, examples, strict=True):
            with self.subTest(hand=text):
                value = rank_five(cards(text))
                self.assertEqual(value.category, category)
                self.assertEqual(value.tiebreakers, ranks)
                values.append(value)
        self.assertEqual(values, sorted(values))

    def test_straight_boundaries_and_suit_equality(self):
        wheel = rank_five(cards("As 2s 3s 4s 5s"))
        self.assertLess(wheel, rank_five(cards("2s 3s 4s 5s 6s")))
        self.assertEqual(wheel, rank_five(cards("Ah 2h 3h 4h 5h")))
        self.assertEqual(
            rank_five(cards("Qh Kd Ac 2s 3s")).category, HandCategory.HIGH_CARD
        )

    def test_zero_one_or_two_hole_cards(self):
        for hole, board, best in [
            ("2c 3d", "Th Jh Qh Kh Ah", "Th Jh Qh Kh Ah"),
            ("Ac 3d", "As 7h 7d 7c 2s", "Ac As 7h 7d 7c"),
            ("Ac Ad", "As 7h 7d 7c 2s", "Ac Ad As 7h 7d"),
            ("Ac Ad", "As 7h 7d", "Ac Ad As 7h 7d"),
            ("Ac Ad", "Ah 7h 7d As", "Ac Ad Ah As 7h"),
        ]:
            with self.subTest(hole=hole, board=board):
                self.assertEqual(
                    TexasHoldem.evaluate(cards(hole), cards(board)),
                    rank_five(cards(best)),
                )

    def test_invalid_cards(self):
        for text in ("2h 3c 4h 5h", "2h 3c 4h 5h 2h"):
            with self.assertRaises(ValueError):
                rank_five(cards(text))
        for hole, board in (
            ("Ac", "2d 3d 4d 5d"),
            ("Ac Kd", "Ac 3d 4d"),
            ("Ac Kd", "3s 4s"),
        ):
            with self.assertRaises(ValueError):
                TexasHoldem.evaluate(cards(hole), cards(board))
