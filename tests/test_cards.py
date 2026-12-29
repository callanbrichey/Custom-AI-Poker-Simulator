import unittest
from copy import copy
from dataclasses import FrozenInstanceError
from typing import Any

from poker.cards import Card, Deck, Rank, Suit


def drain(deck):
    return [deck.deal() for _ in range(len(deck))]


class CardTests(unittest.TestCase):
    def test_standard_ranks_and_suits(self):
        names = "TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN JACK QUEEN KING ACE"
        self.assertEqual(
            {rank.name: rank.value for rank in Rank},
            dict(zip(names.split(), range(2, 15))),
        )
        self.assertEqual(
            {suit.value for suit in Suit}, {"clubs", "diamonds", "hearts", "spades"}
        )

    def test_cards_are_immutable_hashable_values(self):
        ace = Card(Rank.ACE, Suit.HEARTS)
        self.assertIn(Card(Rank.ACE, Suit.HEARTS), {ace})
        self.assertNotEqual(ace, Card(Rank.ACE, Suit.CLUBS))
        with self.assertRaises(FrozenInstanceError):
            setattr(ace, "rank", Rank.TWO)
        with self.assertRaises(FrozenInstanceError):
            setattr(ace, "suit", Suit.CLUBS)

    def test_invalid_ranks(self):
        invalid: tuple[Any, ...] = (None, 1, 14, 15, 14.0, True, "ACE", Suit.CLUBS, [])
        for rank in invalid:
            with self.subTest(rank=rank), self.assertRaisesRegex(TypeError, "rank"):
                Card(rank, Suit.HEARTS)

    def test_invalid_suits(self):
        invalid: tuple[Any, ...] = (None, "hearts", "stars", Rank.ACE, 1, {})
        for suit in invalid:
            with self.subTest(suit=suit), self.assertRaisesRegex(TypeError, "suit"):
                Card(Rank.ACE, suit)


class DeckTests(unittest.TestCase):
    def test_deals_each_standard_card_once(self):
        deck = Deck()
        self.assertEqual(len(deck), 52)
        cards = drain(deck)
        for card in cards:
            self.assertIsInstance(card.rank, Rank)
            self.assertIsInstance(card.suit, Suit)
        self.assertEqual(set(cards), {Card(r, s) for s in Suit for r in Rank})
        self.assertEqual(len(deck), 0)

    def test_shuffling_at_every_depth_preserves_remaining_cards(self):
        expected = set(drain(Deck()))
        for depth in range(53):
            with self.subTest(depth=depth):
                deck = Deck(seed=depth)
                deck.shuffle()
                dealt = [deck.deal() for _ in range(depth)]
                deck.shuffle()
                deck.shuffle()
                self.assertEqual(len(deck), 52 - depth)
                self.assertEqual(set(dealt + drain(deck)), expected)

    def test_empty_deals_fail_without_preventing_reuse(self):
        deck = Deck()
        drain(deck)
        for _ in range(2):
            with self.assertRaisesRegex(IndexError, "empty"):
                deck.deal()
            self.assertEqual(len(deck), 0)
        deck.reset()
        self.assertEqual(drain(deck), drain(Deck()))

    def test_reset_restores_order_at_every_depth(self):
        original = drain(Deck())
        deck = Deck(seed=42)
        for depth in range(53):
            with self.subTest(depth=depth):
                deck.reset()
                deck.shuffle()
                for _ in range(depth):
                    deck.deal()
                deck.reset()
                self.assertEqual(drain(deck), original)

    def test_seeded_sessions_repeat_without_replaying_the_same_hand(self):
        for seed in (0, -1, 42, 2**128):
            with self.subTest(seed=seed):
                first, second = Deck(seed=seed), Deck(seed=seed)
                hands = []
                for _ in range(3):
                    first.reset()
                    second.reset()
                    first.shuffle()
                    second.shuffle()
                    hands.append(drain(first))
                    self.assertEqual(hands[-1], drain(second))
                self.assertNotEqual(hands[0], drain(Deck()))
                self.assertNotEqual(hands[0], hands[1])

    def test_invalid_seeds(self):
        invalid: tuple[Any, ...] = (True, False, 1.0, float("nan"), "42", b"42", [])
        for seed in invalid:
            with self.subTest(seed=seed), self.assertRaisesRegex(TypeError, "seed"):
                Deck(seed=seed)

    def test_copy_preserves_position_but_advances_independently(self):
        deck = Deck(seed=42)
        deck.shuffle()
        deck.deal()
        branch = copy(deck)
        card = branch.deal()
        self.assertEqual(len(deck), 51)
        self.assertEqual(deck.deal(), card)
        branch.shuffle()
        deck.shuffle()
        self.assertEqual(drain(branch), drain(deck))
