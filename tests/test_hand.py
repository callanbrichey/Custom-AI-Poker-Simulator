import unittest
from types import SimpleNamespace
from typing import Any

from poker.cards import Deck
from poker.engine import Hand
from poker.rules import TexasHoldem
from poker.rules.pots import payouts
from poker.rules.ranking import HandCategory, HandValue
from poker.state import Action, ActionType, Seat

CALL = Action(ActionType.CALL)
CHECK = Action(ActionType.CHECK)
FOLD = Action(ActionType.FOLD)


class HandTests(unittest.TestCase):
    def test_impostor_action_cannot_create_chips(self):
        hand = Hand(seed=3)
        before = hand.view()
        invalid: Any = SimpleNamespace(kind=ActionType.RAISE, amount=4.25)
        with self.assertRaises(TypeError):
            hand.act(0, invalid, decision_id=hand.view().decision_id)
        self.assertEqual(hand.view(), before)
        hand.act(0, Action(ActionType.RAISE, 4), decision_id=hand.view().decision_id)
        hand.act(1, CALL, decision_id=hand.view().decision_id)
        while not hand.finished:
            view = hand.view()
            hand.act(view.seat, CHECK, decision_id=view.decision_id)
        self.assertEqual(sum(hand.stacks), 400)
        self.assertTrue(all(type(stack) is int for stack in hand.stacks))

    def test_commit_rejects_non_integer_chips_before_mutation(self):
        seat = Seat(100)
        invalid_chips: tuple[Any, ...] = (True, 4.25, 4.0)
        for chips in invalid_chips:
            with self.subTest(chips=chips), self.assertRaises(TypeError):
                seat.commit(chips)
            self.assertEqual(seat, Seat(100))

    def test_holdem_table_limit(self):
        hand = Hand((1,) * 8)
        for _ in range(6):
            view = hand.view()
            hand.act(view.seat, CALL, decision_id=view.decision_id)
        self.assertTrue(hand.finished)
        with self.assertRaisesRegex(ValueError, "2 to 8"):
            Hand((1,) * 9)

    def test_variant_capacity_includes_burn_cards(self):
        class WideTable(TexasHoldem):
            max_players = 12
            hole_count = 5

            @staticmethod
            def evaluate(hole, board):
                return TexasHoldem.evaluate(hole[:2], board)

        rules = WideTable()
        for n in (9, 10):
            with self.assertRaisesRegex(ValueError, "2 to 8"):
                Hand((100,) * n, rules=rules)
        rules.hole_count = 4
        hand = Hand((1,) * 11, rules=rules)
        for _ in range(9):
            view = hand.view()
            hand.act(view.seat, CALL, decision_id=view.decision_id)
        self.assertTrue(hand.finished)
        self.assertEqual(len(hand.board), 5)
        self.assertEqual(sum(hand.stacks), 11)
        with self.assertRaisesRegex(ValueError, "2 to 11"):
            Hand((1,) * 12, rules=rules)

    def test_variant_controls_private_cards_and_showdown(self):
        class OneCardGame:
            hole_count = 1
            max_players = 2
            streets: tuple[tuple[str, int], ...] = (("opening", 0), ("board", 4))

            def evaluate(self, hole, board):
                from poker.rules.ranking import rank_five

                return rank_five((*hole, *board))

        hand = Hand(rules=OneCardGame(), seed=3)
        self.assertEqual(len(hand.view().hole), 1)
        hand.act(0, CALL, decision_id=hand.view().decision_id)
        hand.act(1, CHECK, decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().street, "board")
        hand.act(1, CHECK, decision_id=hand.view().decision_id)
        hand.act(0, CHECK, decision_id=hand.view().decision_id)
        self.assertTrue(hand.finished)
        self.assertEqual(len(hand.board), 4)

    def test_heads_up_deal_streets_and_showdown(self):
        hand = Hand(button=1, seed=17)
        deck = Deck(seed=17)
        deck.shuffle()
        cards = [deck.deal() for _ in range(12)]
        holes = ((cards[0], cards[2]), (cards[1], cards[3]))
        opening = hand.view()
        self.assertEqual(opening.seat, 1)
        self.assertEqual(opening.bets, (2, 1))
        self.assertEqual(opening.hole, holes[1])
        self.assertEqual(opening.pot, 3)
        hand.act(1, CALL, decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().hole, holes[0])
        self.assertEqual(hand.view().legal.min_target, 4)
        hand.act(0, CHECK, decision_id=hand.view().decision_id)
        board = (*cards[5:8], cards[9], cards[11])
        for name, count in (("flop", 3), ("turn", 4), ("river", 5)):
            for seat in (0, 1):
                view = hand.view()
                self.assertEqual((view.street, view.seat), (name, seat))
                self.assertEqual(view.board, board[:count])
                self.assertEqual(view.bets, (0, 0))
                self.assertEqual(
                    view.legal.kinds, {ActionType.FOLD, ActionType.CHECK, ActionType.BET}
                )
                hand.act(seat, CHECK, decision_id=hand.view().decision_id)
        self.assertTrue(hand.finished)
        self.assertEqual(opening.board, ())
        scores = [TexasHoldem.evaluate(h, board) for h in holes]
        winners = scores.count(max(scores))
        self.assertEqual(
            hand.stacks,
            tuple(
                198 + (4 // winners if score == max(scores) else 0) for score in scores
            ),
        )
        with self.assertRaises(ValueError):
            hand.view()
        with self.assertRaises(ValueError):
            hand.act(0, CHECK, decision_id=view.decision_id)

    def test_multiway_raises_and_postflop_bet(self):
        hand = Hand((100, 100, 100, 100), button=2)
        self.assertEqual(hand.view().bets, (2, 0, 0, 1))
        hand.act(1, Action(ActionType.RAISE, 7), decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().legal.min_target, 12)
        hand.act(2, FOLD, decision_id=hand.view().decision_id)
        hand.act(3, CALL, decision_id=hand.view().decision_id)
        hand.act(0, CALL, decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().pot, 21)
        hand.act(3, Action(ActionType.BET, 10), decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().legal.min_target, 20)
        hand.act(0, FOLD, decision_id=hand.view().decision_id)
        hand.act(1, FOLD, decision_id=hand.view().decision_id)
        self.assertEqual(hand.stacks, (93, 93, 100, 114))
        self.assertEqual(len(hand.board), 3)

    def test_invalid_actions_leave_hand_unchanged(self):
        hand = Hand()
        before = hand.view()
        for seat, action in [
            (1, CALL),
            (0, CHECK),
            (0, Action(ActionType.RAISE, 3)),
            (0, Action(ActionType.RAISE, 201)),
            (0, Action(ActionType.BET, 5)),
        ]:
            with self.assertRaises(ValueError):
                hand.act(seat, action, decision_id=hand.view().decision_id)
            self.assertEqual(hand.view(), before)
        invalid_actions: list[tuple[ActionType, Any]] = [
            (ActionType.CALL, 2),
            (ActionType.RAISE, None),
            (ActionType.BET, True),
            (ActionType.BET, -1),
            (ActionType.BET, 3.5),
        ]
        for kind, amount in invalid_actions:
            with self.assertRaises(ValueError):
                Action(kind, amount)
        hand.act(0, FOLD, decision_id=hand.view().decision_id)
        self.assertEqual(hand.stacks, (199, 201))
        self.assertEqual(hand.board, ())

    def test_short_blinds_and_auto_runout(self):
        for stacks in [(1, 100), (100, 1), (1, 1)]:
            hand = Hand(stacks, seed=3)
            self.assertTrue(hand.finished)
            self.assertEqual(len(hand.board), 5)
            self.assertEqual(sum(hand.stacks), sum(stacks))
            self.assertLessEqual(abs(hand.stacks[0] - stacks[0]), 1)
        hand = Hand((100, 2))
        self.assertEqual(hand.view().legal.kinds, {ActionType.CALL, ActionType.FOLD})
        hand.act(0, CALL, decision_id=hand.view().decision_id)
        self.assertTrue(hand.finished)

    def test_short_all_in_call_returns_uncalled_excess(self):
        hand = Hand((100, 13), seed=2)
        hand.act(0, Action(ActionType.RAISE, 100), decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().legal.call_cost, 11)
        hand.act(1, CALL, decision_id=hand.view().decision_id)
        self.assertGreaterEqual(hand.stacks[0], 87)
        self.assertEqual(sum(hand.stacks), 113)

    def test_short_raises_reopen_only_when_cumulative_increase_is_full(self):
        for target, reopened in ((17, False), (18, True)):
            hand = Hand((13, target, 100, 100))
            hand.act(
                3, Action(ActionType.RAISE, 10), decision_id=hand.view().decision_id
            )
            self.assertEqual(hand.view().legal.min_target, 13)
            hand.act(
                0, Action(ActionType.RAISE, 13), decision_id=hand.view().decision_id
            )
            hand.act(
                1, Action(ActionType.RAISE, target), decision_id=hand.view().decision_id
            )
            hand.act(2, CALL, decision_id=hand.view().decision_id)
            self.assertEqual(ActionType.RAISE in hand.view().legal.kinds, reopened)
            if reopened:
                self.assertEqual(hand.view().legal.min_target, 26)

    def test_invalid_setup(self):
        invalid_options: tuple[dict[str, Any], ...] = (
            dict(stacks=(2,)),
            dict(stacks=(10,) * 11),
            dict(stacks=(0, 10)),
            dict(stacks=(True, 10)),
            dict(button=2),
            dict(small_blind=2),
            dict(big_blind=-1),
        )
        for options in invalid_options:
            with self.assertRaises(ValueError):
                Hand(**options)


class PotTests(unittest.TestCase):
    def test_multiple_side_pots_and_uncalled_excess(self):
        scores = {i: HandValue(HandCategory.ONE_PAIR, (14 - i,)) for i in range(4)}
        self.assertEqual(payouts((10, 20, 30, 40), scores, 0), (40, 30, 20, 10))

    def test_folded_money_and_odd_chip_left_of_button(self):
        tie = HandValue(HandCategory.STRAIGHT, (10,))
        for button, expected in [(0, (7, 8, 0)), (1, (8, 7, 0))]:
            self.assertEqual(payouts((5, 5, 5), {0: tie, 1: tie}, button), expected)
