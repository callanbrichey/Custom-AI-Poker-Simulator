"""One local game. The browser always occupies seat zero."""

from secrets import compare_digest, token_urlsafe
from threading import Lock

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .. import __version__
from ..agents.base import Agent
from ..agents.minimum_bet import MinimumBetAgent
from ..cards import Card
from ..engine import Hand
from ..game import Table
from ..rules import TexasHoldem
from ..settings import SettingsError, TableSettings
from ..state import Action, ActionType, ViewerSnapshot

HOST = "127.0.0.1"
HUMAN = 0
NUMERIC_SETTINGS = (
    "small_blind",
    "big_blind",
    "ante",
    "blind_interval",
    "small_blind_step",
    "big_blind_step",
    "ante_interval",
    "ante_step",
)


def _parse_settings(data: object) -> TableSettings:
    fields = {"players", "chips", "stacks", "limit", "hand_id", *NUMERIC_SETTINGS}
    if not isinstance(data, dict) or data.keys() - fields:
        raise SettingsError("setup", "Invalid table settings")
    players = data.get("players")
    if type(players) is not int or not 2 <= players <= TexasHoldem.max_players:
        raise SettingsError("players", "Choose a valid number of players")
    if ("chips" in data) == ("stacks" in data):
        raise SettingsError("chips", "Choose equal or individual starting stacks")
    stacks = data.get("stacks", [data.get("chips")] * players)
    if not isinstance(stacks, list) or len(stacks) != players:
        raise SettingsError("stacks", "Enter one stack for each player")
    for i, amount in enumerate(stacks):
        if type(amount) is not int or amount < 1:
            field = f"stack-{i}" if "stacks" in data else "chips"
            raise SettingsError(field, "Enter a positive whole number of chips")
    # The browser must represent every chip in the pot exactly.
    if sum(stacks) >= 2**53:
        raise SettingsError("stacks", "Total chips exceed the browser's integer range")
    numbers = {key: data[key] for key in NUMERIC_SETTINGS if key in data}
    for key, value in numbers.items():
        if type(value) is not int or value >= 2**53:
            raise SettingsError(key, "Enter a whole number within range")
    return TableSettings.from_inputs(
        stacks=stacks, limit=data.get("limit", "no_limit"), **numbers
    )


def _cards(cards: tuple[Card, ...]) -> list[dict]:
    return [{"rank": card.rank.value, "suit": card.suit.value} for card in cards]


def _payload(state: ViewerSnapshot, labels: list[str]) -> dict:
    # Include the latest human action and every reply, even across streets.
    start = len(state.actions)
    while start:
        start -= 1
        if state.actions[start].seat == HUMAN:
            break
    data = {
        "labels": labels,
        "street": state.street,
        "actor": state.actor,
        "button": state.button,
        "board": _cards(state.board),
        "hole": _cards(state.hole),
        "stacks": state.stacks,
        "bets": state.bets,
        "pot": state.pot,
        "actions": [
            {
                "seat": action.seat,
                "street": action.street,
                "kind": action.kind.value,
                "amount": action.amount,
            }
            for action in state.actions[start:]
        ],
    }
    if state.decision is not None:
        legal = state.decision.legal
        data["decision"] = {
            "decision_id": state.decision.decision_id,
            "kinds": sorted(kind.value for kind in legal.kinds),
            "call_cost": legal.call_cost,
            "min_target": legal.min_target,
            "max_target": legal.max_target,
        }
    if state.result is not None:
        result = state.result
        data["result"] = {
            "reason": result.reason,
            "winners": result.winners,
            "revealed": [_cards(cards) if cards else None for cards in result.revealed],
            "values": [
                (
                    {
                        "category": value.category.name.replace("_", " ").capitalize(),
                        "tiebreakers": value.tiebreakers,
                    }
                    if value
                    else None
                )
                for value in result.values
            ],
            "payouts": result.payouts,
            "refunds": result.refunds,
            "net": result.net,
        }
    return data


def _parse_action(data: object) -> tuple[int, Action]:
    if not isinstance(data, dict) or type(data.get("decision_id")) is not int:
        raise ValueError
    kind = ActionType(data.get("kind"))
    fields = {"decision_id", "kind"}
    if kind in (ActionType.BET, ActionType.RAISE):
        fields.add("amount")
    if data.keys() != fields:
        raise ValueError
    return data["decision_id"], Action(kind, data.get("amount"))


def create_app(hand: Hand | None = None, opponent: Agent | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    settings = hand.settings if hand is not None else TableSettings()
    table = Table(hand) if hand is not None else None
    hand_id = token_urlsafe(16)
    agent = opponent if opponent is not None else MinimumBetAgent()
    token = token_urlsafe(32)
    lock = Lock()

    @app.before_request
    def local_only():
        port = request.environ["SERVER_PORT"]
        host = HOST if port == "80" else f"{HOST}:{port}"
        if request.environ.get("HTTP_HOST") != host:
            abort(400)
        origin = request.headers.get("Origin")
        if origin is not None and origin != f"http://{host}":
            abort(403)
        if request.method == "POST":
            supplied = request.headers.get("X-Request-Token", "")
            if (
                not origin
                or not supplied.isascii()
                or not compare_digest(supplied, token)
            ):
                abort(403)

    @app.after_request
    def protect(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            version=__version__,
            token=token,
            defaults=TableSettings(),
            max_players=TexasHoldem.max_players,
        )

    @app.get("/static/<name>")
    def asset(name):
        if name not in ("table.css", "table.js"):
            abort(404)
        return send_from_directory("static", name)

    def advance_opponents():
        assert table is not None
        game = table.hand
        while not game.finished:
            view = game.view()
            if view.seat == HUMAN:
                break
            game.act(view.seat, agent.choose_action(view), decision_id=view.decision_id)

    def continuation():
        if table is None or not table.hand.finished:
            return None
        stacks = table.hand.stacks
        return "next_hand" if stacks[HUMAN] and any(stacks[1:]) else "play_again"

    def response():
        if table is None:
            return jsonify(screen="home")
        labels = ["You"] + [
            f"AI {i}" if len(settings.stacks) > 2 else "Minimum Bettor"
            for i in table.seat_ids[1:]
        ]
        data = _payload(table.hand.snapshot(HUMAN), labels)
        current = table.hand.settings
        data["blinds"] = [current.small_blind, current.big_blind]
        data["ante"] = current.ante
        data["limit"] = current.limit.value
        data["hand_number"] = table.hand_number
        if table.hand.finished:
            data["setup"] = {
                "stacks": settings.stacks,
                "limit": settings.limit.value,
                **{key: getattr(settings, key) for key in NUMERIC_SETTINGS},
            }
            data["hand_id"] = hand_id
            data["continuation"] = continuation()
        return jsonify(data)

    @app.get("/api/state")
    def state():
        with lock:
            return response()

    @app.post("/api/start")
    def start():
        nonlocal table, settings, hand_id
        data = request.get_json(silent=True)
        try:
            proposed = _parse_settings(data)
        except SettingsError as error:
            return jsonify(field=error.field, error=str(error).partition(": ")[2]), 400
        with lock:
            if table is None:
                allowed = "hand_id" not in data
            else:
                allowed = table.hand.finished and data.get("hand_id") == hand_id
            if not allowed:
                return jsonify(error="The table has changed."), 409
            table = Table(proposed)
            settings = proposed
            hand_id = token_urlsafe(16)
            advance_opponents()
            return response()

    @app.post("/api/action")
    def action():
        try:
            decision_id, move = _parse_action(request.get_json(silent=True))
        except (TypeError, ValueError, RecursionError):
            return jsonify(error="Invalid action format."), 400
        with lock:
            if table is None:
                return jsonify(error="Start a game first."), 409
            game = table.hand
            if game.finished or game.view().decision_id != decision_id:
                return jsonify(error="This decision has expired."), 409
            try:
                game.act(HUMAN, move, decision_id=decision_id)
            except ValueError:
                return jsonify(error="Illegal action for this decision."), 400
            advance_opponents()
            return response()

    @app.post("/api/continue")
    def deal():
        nonlocal table, hand_id
        data = request.get_json(silent=True)
        if (
            not isinstance(data, dict)
            or data.keys() != {"hand_id", "kind"}
            or not isinstance(data["hand_id"], str)
            or data["kind"] not in ("next_hand", "play_again")
        ):
            return jsonify(error="Invalid deal request."), 400
        with lock:
            if data["hand_id"] != hand_id or data["kind"] != continuation():
                return jsonify(error="This result has expired."), 409
            if data["kind"] == "play_again":
                table = Table(settings)
            else:
                table.next_hand()
            hand_id = token_urlsafe(16)
            advance_opponents()
            return response()

    # An injected hand may start with the opponent. Reads never advance play.
    if table is not None:
        with lock:
            advance_opponents()
    return app
