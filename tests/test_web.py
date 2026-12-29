import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from poker import __version__
from poker.agents.minimum_bet import MinimumBetAgent
from poker.engine import Hand
from poker.web.server import create_app

ORIGIN = "http://127.0.0.1:5123"


class WebTests(unittest.TestCase):
    def setUp(self):
        self.start(Hand(seed=0))

    def start(self, hand, agent=None):
        self.hand = hand
        self.app = create_app(hand, agent)
        self.app.testing = True
        self.client = self.app.test_client()
        self.page = self.client.get("/", base_url=ORIGIN)
        token = re.search(r'name="request-token" content="([^"]+)"', self.page.text)[1]
        self.headers = {"Origin": ORIGIN, "X-Request-Token": token}
        self.opening = self.read()
        if hand is not None:
            self.decision_id = self.opening["decision"]["decision_id"]

    def configure(self, **options):
        return self.client.post(
            "/api/start", base_url=ORIGIN, headers=self.headers, json=options
        )

    def test_home_and_invalid_setup_never_deal(self):
        self.start(None)
        self.assertEqual(self.opening, {"screen": "home"})
        self.assertEqual(self.post({"decision_id": 1, "kind": "fold"}).status_code, 409)
        for players, chips in (
            (1, 200),
            (9, 200),
            (2.5, 200),
            (True, 200),
            (2, 0),
            (2, -1),
            (2, 1.5),
            (2, True),
            (8, 2**50),
        ):
            self.assertEqual(
                self.configure(players=players, chips=chips).status_code, 400
            )
        self.assertEqual(self.configure(players=2, chips=100, seed=4).status_code, 400)
        self.assertEqual(self.read(), self.opening)

    def test_table_settings_reject_invalid_combinations_before_dealing(self):
        self.start(None)
        base = {"players": 2, "chips": 200}
        for changes in (
            {"limit": "spread_limit"},
            {"limit": []},
            {"stacks": [40, 80]},
            {"small_blind": 2},
            {"big_blind": 0},
            {"ante": -1},
            {"blind_interval": -1},
            {"small_blind_step": 3, "big_blind_step": 2},
            {"ante_step": 0},
            {"ante_interval": True},
            {"small_blind": 1.5},
        ):
            with self.subTest(changes=changes):
                response = self.configure(**(base | changes))
                self.assertEqual(response.status_code, 400)
                self.assertIn("field", response.json)
        for stacks in ([1], [1, 2, 3], [10, 0], [False, 10], [10, 2.5], "10"):
            self.assertEqual(self.configure(players=2, stacks=stacks).status_code, 400)
        self.assertEqual(self.read(), self.opening)

    def test_custom_stacks_and_pot_limit(self):
        self.start(None)
        opening = self.configure(
            players=2,
            stacks=[50, 80],
            limit="pot_limit",
            small_blind=2,
            big_blind=5,
            ante=1,
        ).json
        self.assertEqual(opening["limit"], "pot_limit")
        self.assertEqual(opening["stacks"], [47, 74])
        self.assertEqual(opening["pot"], 9)
        self.assertEqual(opening["decision"]["max_target"], 17)
        decision_id = opening["decision"]["decision_id"]
        response = self.post(
            {"kind": "raise", "amount": 18, "decision_id": decision_id}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.read(), opening)
        self.assertEqual(self.play("raise", amount=17)["pot"], 36)

    def test_fixed_limit_targets_change_on_turn(self):
        self.start(None)
        state = self.configure(
            players=2, chips=80, limit="fixed_limit", big_blind=5
        ).json
        for target in (10, 5, 10, 10):
            decision = state["decision"]
            self.assertEqual(decision["min_target"], target)
            self.assertEqual(decision["max_target"], target)
            state = self.play("call" if "call" in decision["kinds"] else "check")
        self.assertEqual(state["result"]["reason"], "showdown")

    def test_independent_increases_and_automatic_runout(self):
        self.start(None)
        state = self.configure(
            players=2,
            stacks=[100, 200],
            small_blind=2,
            big_blind=4,
            ante=1,
            blind_interval=1,
            small_blind_step=2,
            big_blind_step=3,
            ante_interval=2,
            ante_step=150,
            limit="pot_limit",
        ).json
        self.assertEqual(state["pot"], 8)
        second = self.deal(self.play("fold"), "next_hand")
        self.assertEqual(second["blinds"], [4, 7])
        self.assertEqual(second["ante"], 1)
        third = self.deal(self.play("fold"), "next_hand")
        self.assertEqual(third["blinds"], [6, 10])
        self.assertEqual(third["ante"], 151)
        self.assertEqual(third["setup"]["stacks"], [100, 200])
        self.assertEqual(self.read(), third)
        self.assertEqual(sum(third["stacks"]), 300)
        self.assertIn("result", third)

    def test_table_sizes_and_start_conflicts(self):
        for players in range(2, 9):
            with self.subTest(players=players):
                self.start(None)
                opening = self.configure(players=players, chips=57).json
                self.assertEqual(opening, self.read())
                self.assertEqual(opening["actor"], 0)
                self.assertEqual(len(set(opening["labels"])), players)
                self.assertEqual(opening["decision"]["max_target"], 57)
                self.assertEqual(sum(opening["stacks"]) + opening["pot"], players * 57)
                self.assertEqual(len(opening["hole"]), 2)
                self.assertNotIn("result", opening)
                self.assertEqual(self.configure(players=2, chips=9).status_code, 409)
                self.assertEqual(self.read(), opening)
                end = self.play("fold")
                self.assertIsNone(end["result"]["revealed"][0])
                self.assertEqual(self.configure(players=2, chips=9).status_code, 409)
                new = self.configure(players=2, chips=9, hand_id=end["hand_id"])
                self.assertEqual(new.json["stacks"], [8, 7])
                self.assertEqual(new.json["hand_number"], 1)

    def test_elimination_keeps_remaining_seat_names_and_human_position(self):
        self.start(Hand((100, 5, 100), seed=2))
        self.play("raise", amount=10)
        for _ in range(3):
            end = self.play("check")
        self.assertEqual(end["stacks"], [115, 0, 90])
        self.assertEqual(end["continuation"], "next_hand")
        next_state = self.deal(end, "next_hand")
        self.assertEqual(next_state["labels"], ["You", "AI 2"])
        self.assertEqual(next_state["actor"], 0)
        self.assertEqual(sum(next_state["stacks"]) + next_state["pot"], 205)

    def test_custom_rematch_restores_original_stacks(self):
        self.start(Hand((5, 100, 100), seed=0))
        end = self.play("raise", amount=5)
        self.assertEqual(end["stacks"][0], 0)
        self.assertTrue(all(end["stacks"][1:]))
        new = self.deal(end, "play_again")
        self.assertEqual(new["stacks"], [5, 99, 98])
        self.assertEqual(new["labels"], ["You", "AI 1", "AI 2"])

    def test_eight_player_decisions_keep_each_hand_private(self):
        hand = Hand((60,) * 8, seed=11)
        views = []

        class RecordingAgent(MinimumBetAgent):
            def choose_action(self, view):
                views.append(view)
                return super().choose_action(view)

        self.start(hand, RecordingAgent())
        flop = self.play("call")
        self.assertEqual(flop["pot"], 16)
        self.assertEqual(
            [v.seat for v in views if v.street == "flop"], list(range(1, 8))
        )
        for view in views:
            self.assertEqual(view.hole, hand.snapshot(view.seat).hole)
            self.assertTrue(set(view.hole).isdisjoint(hand.snapshot(0).hole))
        self.assertNotIn("result", flop)
        self.assertEqual(flop["hole"], self.opening["hole"])
        for _ in range(3):
            end = self.play("check")
        self.assertTrue(all(end["result"]["revealed"]))
        self.assertEqual(sum(end["stacks"]), 480)

    def read(self):
        response = self.client.get("/api/state", base_url=ORIGIN)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cache_control.no_store)
        return response.get_json()

    def post(self, data, headers=None):
        return self.client.post(
            "/api/action",
            base_url=ORIGIN,
            json=data,
            headers=self.headers if headers is None else headers,
        )

    def play(self, kind, **fields):
        decision = self.read()["decision"]
        response = self.post(
            {"decision_id": decision["decision_id"], "kind": kind, **fields}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cache_control.no_store)
        self.assertEqual(response.json, self.read())
        return response.json

    def assert_private(self, data):
        """Inspect all nested fields in the response, including errors."""
        hidden = self.hand.snapshot(1).hole

        def check(value):
            if isinstance(value, dict):
                self.assertFalse({"deck", "seed", "revealed_holes"} & value.keys())
                for card in hidden:
                    self.assertNotEqual(
                        (value.get("rank"), value.get("suit")),
                        (card.rank.value, card.suit.value),
                    )
                for item in value.values():
                    check(item)
            elif isinstance(value, list):
                for item in value:
                    check(item)

        check(data)

    def test_page_and_asset_boundary(self):
        self.assertIn(__version__, self.page.text)
        self.assertTrue(self.page.cache_control.no_store)
        self.assertNotIn('"hole"', self.page.text)
        for path in ("/static/table.js", "/static/table.css"):
            with self.client.get(path, base_url=ORIGIN) as response:
                self.assertEqual(response.status_code, 200)
        for path in (
            "/static/server.py",
            "/static/../server.py",
            "/templates/index.html",
        ):
            self.assertEqual(self.client.get(path, base_url=ORIGIN).status_code, 404)
        self.assertEqual(self.read(), self.opening)
        self.assertEqual(self.opening["stacks"], [199, 198])
        self.assertEqual(self.opening["bets"], [1, 2])
        self.assertEqual(self.opening["pot"], 3)
        self.assertEqual(
            self.opening["decision"],
            {
                "decision_id": self.decision_id,
                "kinds": ["call", "fold", "raise"],
                "call_cost": 1,
                "min_target": 4,
                "max_target": 200,
            },
        )
        self.assert_private(self.opening)

    def test_call_check_through_and_refresh(self):
        flop = self.play("call")
        self.assertEqual(flop["pot"], 4)
        self.assertEqual(flop["actor"], 0)
        self.assertEqual(flop["decision"]["kinds"], ["bet", "check", "fold"])
        self.assertEqual(flop["decision"]["min_target"], 2)
        self.assertEqual(
            flop["actions"],
            [
                {"seat": 0, "street": "preflop", "kind": "call", "amount": 1},
                {"seat": 1, "street": "preflop", "kind": "check", "amount": None},
                {"seat": 1, "street": "flop", "kind": "check", "amount": None},
            ],
        )
        state = flop
        for count in (3, 4, 5):
            self.assertEqual(len(state["board"]), count)
            self.assertEqual(state["hole"], self.opening["hole"])
            self.assert_private(state)
            state = self.play("check")
        self.assertNotIn("decision", state)
        self.assertEqual(state["result"]["reason"], "showdown")
        self.assertEqual(state["result"]["revealed"][0], state["hole"])
        self.assertEqual(len(state["result"]["revealed"][1]), 2)
        self.assertTrue(all(state["result"]["values"]))
        self.assertEqual(sum(state["stacks"]), 400)

    def test_fold_and_finished_conflict(self):
        end = self.play("fold")
        self.assert_private(end)
        self.assertEqual(end["stacks"], [199, 201])
        self.assertEqual(end["hole"], self.opening["hole"])
        self.assertEqual(end["result"]["reason"], "fold")
        self.assertEqual(end["result"]["revealed"], [None, None])
        self.assertEqual(end["result"]["net"], [-1, 1])
        self.assertEqual(end["result"]["refunds"], [0, 1])
        self.assertNotIn("decision", end)
        conflict = self.post({"decision_id": self.decision_id, "kind": "call"})
        self.assertEqual(conflict.status_code, 409)
        self.assert_private(conflict.json)
        self.assertEqual(self.read(), end)

    def test_raise_and_postflop_bet(self):
        flop = self.play("raise", amount=4)
        self.assertEqual(flop["pot"], 8)
        self.assertEqual(flop["stacks"], [196, 196])
        self.assertEqual(flop["actions"][1]["amount"], 2)
        self.assertEqual(flop["bets"], [0, 0])
        self.assert_private(flop)
        turn = self.play("bet", amount=8)
        self.assertEqual(turn["pot"], 24)
        self.assertEqual(turn["street"], "turn")
        self.assert_private(turn)

    def test_all_in_split_and_refund(self):
        for seed, stacks, target, payouts, refunds, net in (
            (0, (200, 200), 200, [0, 400], [0, 0], [-200, 200]),
            (12, (200, 200), 200, [200, 200], [0, 0], [0, 0]),
            (0, (393, 7), 100, [0, 14], [93, 0], [-7, 7]),
        ):
            self.start(Hand(stacks, seed=seed))
            end = self.play("raise", amount=target)
            self.assertEqual(len(end["board"]), 5)
            self.assertEqual(end["pot"], sum(payouts))
            self.assertEqual(sum(end["stacks"]), 400)
            self.assertNotIn("decision", end)
            self.assertEqual(end["result"]["payouts"], payouts)
            self.assertEqual(end["result"]["refunds"], refunds)
            self.assertEqual(end["result"]["net"], net)

    def test_bad_submissions_never_change_state(self):
        call = {"decision_id": self.decision_id, "kind": "call"}
        invalid = [
            [],
            {},
            "call",
            {"kind": "fold"},
            dict(call, decision_id=True),
            dict(call, kind=[]),
            dict(call, kind="check"),
            dict(call, kind="raise"),
            dict(call, amount=None),
            dict(call, kind="unknown"),
        ]
        invalid.extend(
            {**call, field: 0} for field in ("seat", "deck", "stack", "payout")
        )
        invalid.extend(
            dict(call, kind="raise", amount=n)
            for n in (3, 201, 4.5, 4.0, True, "4", -2, None)
        )
        for data in invalid:
            with self.subTest(data=data):
                response = self.post(data)
                self.assertEqual(response.status_code, 400)
                self.assert_private(response.json)
                self.assertEqual(self.read(), self.opening)
        response = self.client.post(
            "/api/action",
            base_url=ORIGIN,
            headers=self.headers,
            data="{",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assert_private(response.json)
        self.assertEqual(self.read(), self.opening)

    def test_only_local_token_and_origin(self):
        call = {"decision_id": self.decision_id, "kind": "call"}
        for headers in (
            {"Origin": ORIGIN},
            {"X-Request-Token": self.headers["X-Request-Token"]},
            {**self.headers, "Origin": "http://example.com"},
            {**self.headers, "Origin": "http://127.0.0.1:5124"},
            {**self.headers, "X-Request-Token": "invalid"},
        ):
            self.assertEqual(self.post(call, headers).status_code, 403)
        self.assertEqual(
            self.client.get("/", base_url="http://example.com").status_code, 400
        )
        self.assertEqual(
            self.post(call, {**self.headers, "Host": "example.com"}).status_code, 400
        )
        self.assertEqual(self.read(), self.opening)

    def test_concurrent_duplicate_charges_once(self):
        barrier = Barrier(2)

        def submit():
            with self.app.test_client() as client:
                barrier.wait(timeout=5)
                return client.post(
                    "/api/action",
                    base_url=ORIGIN,
                    headers=self.headers,
                    json={"decision_id": self.decision_id, "kind": "call"},
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: submit(), range(2)))
        self.assertCountEqual([r.status_code for r in responses], [200, 409])
        for response in responses:
            self.assert_private(response.json)
        self.assertEqual(self.read()["pot"], 4)
        self.assertEqual(self.read()["street"], "flop")

    def deal(self, result, kind, status=200):
        response = self.client.post(
            "/api/continue",
            base_url=ORIGIN,
            headers=self.headers,
            json={"hand_id": result["hand_id"], "kind": kind},
        )
        self.assertEqual(response.status_code, status)
        if status == 200:
            self.assertEqual(response.json, self.read())
        return response.json

    def test_next_hand_rotates_blinds_and_rejects_old_results(self):
        first = self.play("fold")
        self.assertEqual(first["continuation"], "next_hand")
        self.deal(first, "play_again", 409)
        second = self.deal(first, "next_hand")
        self.assertEqual(second["hand_number"], 2)
        self.assertEqual(second["button"], 1)
        self.assertEqual(second["stacks"], [197, 199])
        self.assertEqual(second["bets"], [2, 2])
        self.assertEqual(second["actor"], 0)
        self.assertEqual(second["actions"][0]["kind"], "call")
        self.assertNotIn("result", second)
        self.deal(first, "next_hand", 409)
        self.assertEqual(self.read(), second)
        for _ in range(4):
            end = self.play("check")
        self.deal(first, "next_hand", 409)
        self.assertEqual(self.read(), end)
        third = self.deal(end, "next_hand")
        self.assertEqual(third["button"], 0)
        self.assertEqual(third["hand_number"], 3)
        self.assertEqual(third["pot"], 3)
        self.assertEqual(third["actions"], [])

    def test_fold_when_checking_is_free_on_every_street(self):
        for checks, street in enumerate(("preflop", "flop", "turn", "river")):
            with self.subTest(street=street):
                self.start(Hand(seed=0))
                state = self.deal(self.play("fold"), "next_hand")
                for _ in range(checks):
                    state = self.play("check")
                self.assertEqual(state["street"], street)
                self.assertIn("check", state["decision"]["kinds"])
                self.assertIn("fold", state["decision"]["kinds"])
                end = self.play("fold")
                self.assertEqual(end["board"], state["board"])
                self.assertEqual(end["stacks"], [197, 203])
                self.assertEqual(end["result"]["net"], [-2, 2])
                self.assertEqual(end["result"]["revealed"], [None, None])
                self.assertEqual(end["continuation"], "next_hand")

    def test_play_again_after_either_player_busts(self):
        for seed, stacks in ((0, [0, 400]), (3, [400, 0])):
            self.start(Hand(seed=seed))
            end = self.play("raise", amount=200)
            self.assertEqual(end["stacks"], stacks)
            self.assertEqual(end["continuation"], "play_again")
            self.deal(end, "next_hand", 409)
            opening = self.deal(end, "play_again")
            self.assertEqual(opening["hand_number"], 1)
            self.assertEqual(opening["button"], 0)
            self.assertEqual(opening["stacks"], [199, 198])
            self.assertEqual(opening["board"], [])
            self.assertNotIn("result", opening)
            self.deal(end, "play_again", 409)
            self.assertEqual(self.read(), opening)

    def test_tie_and_short_stack_keep_playing(self):
        self.start(Hand(seed=12))
        tie = self.play("raise", amount=200)
        self.assertEqual(tie["continuation"], "next_hand")
        self.assertEqual(self.deal(tie, "next_hand")["hand_number"], 2)
        self.start(Hand((2, 398), seed=1))
        short = self.play("fold")
        self.assertEqual(short["stacks"], [1, 399])
        runout = self.deal(short, "next_hand")
        self.assertEqual(len(runout["board"]), 5)
        self.assertIn("result", runout)
        self.assertEqual(sum(runout["stacks"]), 400)

    def test_injected_opponent_only_sees_own_view(self):
        views = []

        class RecordingAgent(MinimumBetAgent):
            def choose_action(self, view):
                views.append(view)
                return super().choose_action(view)

        self.start(Hand(seed=4, button=1), RecordingAgent())
        self.assertEqual(self.opening["actor"], 0)
        self.play("check")
        self.play("check")
        self.assertEqual([v.street for v in views], ["preflop", "flop"])
        for view in views:
            self.assertEqual(view.seat, 1)
            self.assertEqual(view.hole, self.hand.snapshot(1).hole)
            self.assertTrue(set(view.hole).isdisjoint(self.hand.snapshot(0).hole))
