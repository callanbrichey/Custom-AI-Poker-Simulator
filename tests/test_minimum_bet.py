import unittest

from poker.agents.base import Agent
from poker.agents.minimum_bet import MinimumBetAgent
from poker.engine import Hand
from poker.state import Action, ActionType


class MinimumBetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.agent: Agent = MinimumBetAgent()

    def play(self, hand: Hand, expected: ActionType) -> None:
        view = hand.view()
        action = self.agent.choose_action(view)
        self.assertEqual(action, Action(expected))
        hand.act(view.seat, action, decision_id=view.decision_id)

    def test_matches_big_blind_then_checks_to_showdown(self) -> None:
        hand = Hand((100, 100, 100), small_blind=3, big_blind=6, seed=1)
        self.play(hand, ActionType.CALL)
        self.play(hand, ActionType.CALL)
        self.assertEqual(hand.view().bets, (6, 6, 6))
        self.play(hand, ActionType.CHECK)
        for street in ("flop", "turn", "river"):
            for _ in range(3):
                self.assertEqual(hand.view().street, street)
                self.assertEqual(hand.view().pot, 18)
                self.play(hand, ActionType.CHECK)
        self.assertTrue(hand.finished)

    def test_calls_preflop_raise_and_postflop_bet(self) -> None:
        hand = Hand(seed=2)
        hand.act(0, Action(ActionType.RAISE, 10), decision_id=hand.view().decision_id)
        self.play(hand, ActionType.CALL)
        self.play(hand, ActionType.CHECK)
        hand.act(0, Action(ActionType.BET, 15), decision_id=hand.view().decision_id)
        self.play(hand, ActionType.CALL)
        self.assertEqual(hand.view().contributions, (25, 25))

    def test_calls_all_in_with_short_stack(self) -> None:
        hand = Hand((100, 7), seed=3)
        hand.act(0, Action(ActionType.RAISE, 100), decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().legal.call_cost, 5)
        self.play(hand, ActionType.CALL)
        self.assertTrue(hand.finished)
        self.assertEqual(sum(hand.stacks), 107)
