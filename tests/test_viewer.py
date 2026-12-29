import unittest
from dataclasses import FrozenInstanceError, asdict

from poker.agents.minimum_bet import MinimumBetAgent
from poker.engine import Hand
from poker.state import Action, ActionType


def play(hand, kind, amount=None):
    view = hand.view()
    hand.act(view.seat, Action(kind, amount), decision_id=view.decision_id)


class ViewerTests(unittest.TestCase):
    def test_each_seat_keeps_only_its_own_cards_until_showdown(self):
        for button in (0, 1):
            hand = Hand(seed=17, button=button)
            opening = [hand.snapshot(i) for i in range(2)]
            self.assertTrue(set(opening[0].hole).isdisjoint(opening[1].hole))
            with self.assertRaises(FrozenInstanceError):
                opening[0].actor = 1
            while not hand.finished:
                view = hand.view()
                for i in (0, 1):
                    snapshot = hand.snapshot(i)
                    self.assertEqual(snapshot.hole, opening[i].hole)
                    self.assertEqual(snapshot.actor, view.seat)
                    self.assertIsNone(snapshot.result)
                    self.assertEqual(
                        snapshot.decision, view if i == view.seat else None
                    )
                    for card in opening[1 - i].hole:
                        self.assertNotIn(str(asdict(card)), str(asdict(snapshot)))
                self.assertEqual(view.hole, opening[view.seat].hole)
                action = MinimumBetAgent().choose_action(view)
                hand.act(view.seat, action, decision_id=view.decision_id)
            self.assertEqual(opening[0].board, ())
            self.assertEqual(opening[0].actions, ())
            for i in (0, 1):
                snapshot = hand.snapshot(i)
                self.assertIsNone(snapshot.actor)
                self.assertIsNone(snapshot.decision)
                self.assertEqual(
                    snapshot.result.revealed, tuple(s.hole for s in opening)
                )
                self.assertTrue(all(snapshot.result.values))

    def test_invalid_viewer(self):
        hand = Hand(seed=0)
        for seat in (True, -1, 2, 0.0):
            with self.assertRaises(ValueError):
                hand.snapshot(seat)

    def test_fold_only_shows_own_cards(self):
        hand = Hand(seed=4)
        play(hand, ActionType.FOLD)
        for seat in (0, 1):
            state = hand.snapshot(seat)
            self.assertEqual(state.result.revealed, (None, None))
            self.assertEqual(state.result.values, (None, None))
            self.assertEqual(state.result.winners, (1,))
            self.assertEqual(state.result.payouts, (0, 2))
            self.assertEqual(state.result.refunds, (0, 1))
            self.assertEqual(state.result.net, (-1, 1))
            self.assertEqual(state.pot, 2)
        self.assertEqual(hand.awards, (0, 3))

    def test_folded_hand_stays_hidden_at_multiway_showdown(self):
        hand = Hand((200, 200, 200), seed=0)
        play(hand, ActionType.FOLD)
        play(hand, ActionType.RAISE, 200)
        play(hand, ActionType.CALL)
        result = hand.snapshot(1).result
        self.assertIsNone(result.revealed[0])
        self.assertIsNone(result.values[0])
        self.assertTrue(all(result.revealed[1:]))

    def test_short_call_refund_is_not_a_win(self):
        hand = Hand((393, 7), seed=0)
        play(hand, ActionType.RAISE, 100)
        play(hand, ActionType.CALL)
        state = hand.snapshot(0)
        self.assertEqual(state.pot, 14)
        self.assertEqual(state.result.winners, (1,))
        self.assertEqual(state.result.net, (-7, 7))
        self.assertEqual(state.result.payouts, (0, 14))
        self.assertEqual(state.result.refunds, (93, 0))
        self.assertEqual(hand.awards, (93, 14))
        self.assertEqual(hand.stacks, (386, 14))

    def test_split_showdown(self):
        hand = Hand(seed=12)
        play(hand, ActionType.RAISE, 200)
        play(hand, ActionType.CALL)
        result = hand.snapshot(1).result
        self.assertEqual(result.winners, (0, 1))
        self.assertEqual(result.net, (0, 0))
        self.assertEqual(result.payouts, (200, 200))
        self.assertEqual(result.refunds, (0, 0))
        self.assertEqual(result.values[0], result.values[1])
