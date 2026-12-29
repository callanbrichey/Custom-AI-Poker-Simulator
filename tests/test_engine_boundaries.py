"""Regression tests for betting, decision submission and session boundaries."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

from poker.engine import Hand
from poker.game import Table
from poker.settings import BettingLimit, TableSettings
from poker.state import Action, ActionType

CALL = Action(ActionType.CALL)
CHECK = Action(ActionType.CHECK)


class PotLimitTests(unittest.TestCase):
    def test_tda_56b_short_big_blind_and_reraise(self) -> None:
        settings = TableSettings(
            stacks=(5000, 5000, 100),
            small_blind=100,
            big_blind=200,
            limit=BettingLimit.POT_LIMIT,
        )
        hand = Hand(settings=settings, seed=1)
        opening = hand.view()
        self.assertEqual(opening.pot, 200)
        self.assertEqual(opening.legal.max_target, 700)
        with self.assertRaises(ValueError):
            hand.act(0, Action(ActionType.RAISE, 701), decision_id=opening.decision_id)
        self.assertEqual(hand.view(), opening)
        hand.act(0, Action(ActionType.RAISE, 700), decision_id=opening.decision_id)
        response = hand.view()
        self.assertEqual(response.legal.max_target, 2300)
        hand.act(1, CALL, decision_id=response.decision_id)
        flop = hand.view()
        self.assertEqual(flop.street, "flop")
        self.assertEqual(flop.pot, 1500)
        self.assertEqual(flop.legal.max_target, 1500)
        while not hand.finished:
            v = hand.view()
            hand.act(v.seat, CHECK, decision_id=v.decision_id)
        self.assertEqual(sum(hand.stacks), 10100)
        self.assertLessEqual(hand.stacks[2], 300)

    def test_short_small_blind_preserves_antes_and_stack_cap(self) -> None:
        for stack, ceiling in ((2000, 740), (510, 500)):
            settings = TableSettings(
                stacks=(2000, 60, 2000, stack),
                ante=10,
                small_blind=100,
                big_blind=200,
                limit=BettingLimit.POT_LIMIT,
            )
            v = Hand(settings=settings).view()
            self.assertEqual(v.pot, 290)
            self.assertEqual(v.legal.max_target, ceiling)


class DecisionTests(unittest.TestCase):
    def test_repeated_check_cannot_cross_streets(self) -> None:
        h = Hand()
        h.act(0, CALL, decision_id=h.view().decision_id)
        before = h.view()
        h.act(1, CHECK, decision_id=before.decision_id)
        flop = h.view()
        self.assertEqual((flop.seat, flop.street), (1, "flop"))
        self.assertGreater(flop.decision_id, before.decision_id)
        with self.assertRaisesRegex(ValueError, "Stale"):
            h.act(1, CHECK, decision_id=before.decision_id)
        self.assertEqual(h.view(), flop)
        h.act(1, CHECK, decision_id=flop.decision_id)

    def test_reject_another_hands_id_even_with_same_seed(self) -> None:
        h = Hand(seed=4)
        before = h.view()
        with self.assertRaisesRegex(ValueError, "Stale"):
            h.act(0, CALL, decision_id=Hand(seed=4).view().decision_id)
        self.assertEqual(before, h.view())

    def test_simultaneous_duplicate_is_applied_once(self) -> None:
        h = Hand()
        h.act(0, CALL, decision_id=h.view().decision_id)
        view = h.view()
        barrier = Barrier(2)

        def check() -> str:
            barrier.wait(timeout=5)
            try:
                h.act(view.seat, CHECK, decision_id=view.decision_id)
            except ValueError as error:
                return str(error)
            return "accepted"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(check) for _ in range(2)]
            self.assertCountEqual(
                [f.result() for f in futures], ["accepted", "Stale decision"]
            )
        self.assertEqual(h.view().seat, 1)


class SessionTests(unittest.TestCase):
    def test_public_state_is_read_only(self) -> None:
        t = Table(TableSettings())
        before = t.hand.view()
        for obj, name, value in (
            (t.hand, "awards", (0, 0)),
            (t, "hand", Hand()),
            (t, "hand_number", 10),
            (t, "seat_ids", (1, 0)),
        ):
            with self.subTest(name=name), self.assertRaises(AttributeError):
                setattr(obj, name, value)
        with self.assertRaises(ValueError):
            t.next_hand()
        self.assertEqual(t.hand.view(), before)
        t.hand.act(0, Action(ActionType.FOLD), decision_id=before.decision_id)
        self.assertEqual(t.hand.awards, (0, 3))
        self.assertEqual(sum(t.next_hand().settings.stacks), 400)

    def test_consistent_seed_validation(self) -> None:
        invalid: tuple[Any, ...] = (True, False, 2.5, "abc", b"abc", [])
        for seed in invalid:
            with self.subTest(seed=seed), self.assertRaises(TypeError):
                Table(TableSettings(), seed=seed)
            with self.assertRaises(TypeError):
                Hand(seed=seed)
        for seed in (0, -1, 2**128):
            a, b = (Table(TableSettings(), seed=seed) for _ in range(2))
            for _ in range(3):
                self.assertEqual(a.hand.view().hole, b.hand.view().hole)
                for table in (a, b):
                    v = table.hand.view()
                    table.hand.act(
                        v.seat, Action(ActionType.FOLD), decision_id=v.decision_id
                    )
                    table.next_hand()
