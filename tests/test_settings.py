import unittest
from dataclasses import replace
from typing import Any

from poker.engine import Hand
from poker.settings import BettingLimit, SettingsError, TableSettings
from poker.state import Action, ActionType


CALL = Action(ActionType.CALL)
CHECK = Action(ActionType.CHECK)


class SettingsTests(unittest.TestCase):
    def test_ui_conversion_and_snapshot(self) -> None:
        values = [" 50 ", "80"]
        settings = TableSettings.from_inputs(
            stacks=values, small_blind="2", big_blind=5, ante="1", limit="pot_limit"
        )
        values[0] = "1"
        hand = Hand(settings=settings)
        self.assertEqual(hand.settings.stacks, (50, 80))
        self.assertEqual(hand.view().stacks, (47, 74))
        self.assertEqual(hand.view().bets, (2, 5))
        self.assertEqual(hand.view().pot, 9)
        self.assertEqual(hand.view().legal.call_cost, 3)
        self.assertEqual(hand.view().legal.max_target, 17)
        with self.assertRaises(ValueError):
            Hand(settings=settings, big_blind=2)

    def test_field_errors(self) -> None:
        invalid: list[tuple[str, Any, str]] = [
            ("ante", -1, "ante"),
            ("ante", True, "ante"),
            ("ante", "1.5", "ante"),
            ("stacks", "123", "stacks"),
            ("stacks", range(100, 102), "stacks"),
            ("stacks", [1], "stacks"),
            ("stacks", [10, ""], "stacks[1]"),
            ("small_blind", 0, "small_blind"),
            ("big_blind", 1, "big_blind"),
            ("big_blind", 3.0, "big_blind"),
            ("limit", "mystery", "limit"),
        ]
        for key, value, field in invalid:
            with self.subTest(value=value), self.assertRaises(SettingsError) as error:
                TableSettings.from_inputs(**{key: value})
            self.assertEqual(error.exception.field, field)

    def test_default_matches_legacy(self) -> None:
        legacy = Hand(seed=3).view()
        configured = Hand(settings=TableSettings(), seed=3).view()
        self.assertEqual(legacy, replace(configured, decision_id=legacy.decision_id))

    def test_partial_antes_and_side_pots(self) -> None:
        for mode in BettingLimit:
            hand = Hand(
                settings=TableSettings(stacks=(1, 20, 20), ante=3, limit=mode), seed=42
            )
            self.assertEqual(hand.view().contributions, (1, 4, 5))
            self.assertEqual(hand.view().legal.call_cost, 1)
            hand.act(1, CALL, decision_id=hand.view().decision_id)
            while not hand.finished:
                view = hand.view()
                hand.act(view.seat, CHECK, decision_id=view.decision_id)
            self.assertLessEqual(hand.stacks[0], 3)
            self.assertEqual(sum(hand.stacks), 41)
            short = Hand(settings=TableSettings(stacks=(1, 2), ante=5, limit=mode))
            self.assertTrue(short.finished)
            self.assertEqual(sum(short.stacks), 3)

    def test_pot_limit_after_raise_and_on_flop(self) -> None:
        hand = Hand(settings=TableSettings(limit=BettingLimit.POT_LIMIT))
        before = hand.view()
        self.assertEqual(before.legal.max_target, 6)
        with self.assertRaises(ValueError):
            hand.act(
                0, Action(ActionType.RAISE, 7), decision_id=hand.view().decision_id
            )
        self.assertEqual(hand.view(), before)
        hand.act(0, Action(ActionType.RAISE, 6), decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().legal.max_target, 18)
        hand.act(1, CALL, decision_id=hand.view().decision_id)
        self.assertEqual(hand.view().legal.max_target, 12)

    def test_fixed_sizes_cap_and_street_reset(self) -> None:
        hand = Hand(settings=TableSettings(limit=BettingLimit.FIXED_LIMIT))
        for target in (4, 6, 8):
            v = hand.view()
            self.assertEqual((v.legal.min_target, v.legal.max_target), (target, target))
            hand.act(
                v.seat, Action(ActionType.RAISE, target), decision_id=v.decision_id
            )
        self.assertNotIn(ActionType.RAISE, hand.view().legal.kinds)
        hand.act(1, CALL, decision_id=hand.view().decision_id)
        for size in (2, 4, 4):
            self.assertEqual(hand.view().legal.max_target, size)
            hand.act(
                1, Action(ActionType.BET, size), decision_id=hand.view().decision_id
            )
            hand.act(0, CALL, decision_id=hand.view().decision_id)
        self.assertTrue(hand.finished)

    def test_fixed_short_raise_threshold(self) -> None:
        for stack, target in ((5, 8), (6, 10)):
            hand = Hand(
                settings=TableSettings(
                    stacks=(stack, 100, 100),
                    big_blind=4,
                    limit=BettingLimit.FIXED_LIMIT,
                )
            )
            hand.act(
                0, Action(ActionType.RAISE, stack), decision_id=hand.view().decision_id
            )
            self.assertEqual(hand.view().legal.min_target, target)
