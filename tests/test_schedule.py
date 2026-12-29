import unittest
from typing import Any

from poker.engine import Hand
from poker.game import Table
from poker.settings import BettingLimit, SettingsError, TableSettings
from poker.state import Action, ActionType


class ScheduleTests(unittest.TestCase):
    def test_independent_intervals_and_repeated_increases(self):
        settings = TableSettings.from_inputs(
            blind_interval="2",
            small_blind_step="2",
            big_blind_step=4,
            ante_interval=3,
            ante_step="2",
        )
        table = Table(settings, seed=1)
        expected = [
            (1, 2, 0),
            (1, 2, 0),
            (3, 6, 0),
            (3, 6, 2),
            (5, 10, 2),
            (5, 10, 2),
            (7, 14, 4),
        ]
        for number, (sb, bb, ante) in enumerate(expected, 1):
            hand = table.hand if number == 1 else table.next_hand()
            view = hand.view()
            self.assertEqual(table.hand_number, number)
            self.assertEqual(view.button, (number - 1) % 2)
            self.assertEqual(view.pot, sb + bb + 2 * ante)
            self.assertEqual(view.bets[view.button], sb)
            self.assertEqual(view.legal.min_target, 2 * bb)
            with self.assertRaises(ValueError):
                table.next_hand()
            hand.act(view.seat, Action(ActionType.FOLD), decision_id=view.decision_id)
            self.assertEqual(sum(hand.stacks), 400)
        self.assertEqual(settings.ante, 0)

    def test_optional_schedules_and_limits(self):
        for mode in BettingLimit:
            settings = TableSettings(blind_interval=1, limit=mode)
            hand = Hand(settings=settings, hand_number=2)
            self.assertEqual(hand.view().pot, 6)
            self.assertEqual(hand.view().legal.min_target, 8)
            self.assertEqual(hand.settings.for_hand(2), hand.settings)
        ante_only = TableSettings(ante_interval=2)
        self.assertEqual(Hand(settings=ante_only, hand_number=3).view().pot, 5)
        self.assertEqual(TableSettings().for_hand(999), TableSettings())

    def test_invalid_inputs(self):
        for name in (
            "blind_interval",
            "ante_interval",
            "ante_step",
            "small_blind_step",
            "big_blind_step",
        ):
            with self.assertRaises(SettingsError) as error:
                invalid: dict[str, Any] = {name: "-1"}
                TableSettings.from_inputs(**invalid)
            self.assertEqual(error.exception.field, name)
        with self.assertRaises(SettingsError):
            TableSettings(small_blind_step=3, big_blind_step=2)
        for number in (0, -1, True):
            with self.assertRaises(SettingsError):
                Hand(hand_number=number)

    def test_elimination_and_automatic_runout(self):
        table = Table(
            TableSettings(stacks=(1, 20, 20), ante_interval=1, ante_step=100), seed=1
        )
        table.hand.act(
            0, Action(ActionType.FOLD), decision_id=table.hand.view().decision_id
        )
        table.hand.act(
            1, Action(ActionType.FOLD), decision_id=table.hand.view().decision_id
        )
        self.assertEqual(table.next_hand().settings.stacks, (1, 19, 21))
        self.assertTrue(table.hand.finished)
        self.assertEqual(sum(table.hand.stacks), 41)
