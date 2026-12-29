"""Run one community-card hand without a UI or agent dependency."""

from itertools import count
from threading import Lock
from typing import Protocol, Sequence

from .cards import Card, Deck
from .rules import TexasHoldem
from .rules.betting import BettingRound
from .rules.pots import payouts, uncalled_refunds
from .rules.ranking import HandValue
from .settings import SettingsError, TableSettings
from .state import (
    Action,
    ActionType,
    HandResult,
    PlayedAction,
    PlayerView,
    Seat,
    ViewerSnapshot,
)

# Process-wide so delayed responses cannot match the opening of another hand.
_decision_ids = count(1)


class CommunityRules(Protocol):
    """Variants can change the deal and how private and public cards combine."""

    hole_count: int
    streets: tuple[tuple[str, int], ...]
    max_players: int

    def evaluate(self, hole: Sequence[Card], board: Sequence[Card]) -> HandValue: ...


class Hand:
    """Seats are numbered clockwise from zero. Pass only view() to the actor."""

    def __init__(
        self,
        stacks: Sequence[int] | None = None,
        *,
        button: int = 0,
        small_blind: int | None = None,
        big_blind: int | None = None,
        settings: TableSettings | None = None,
        hand_number: int = 1,
        seed: int | None = None,
        rules: CommunityRules = TexasHoldem(),
    ):
        if settings is None:
            settings = TableSettings(
                stacks=(200, 200) if stacks is None else tuple(stacks),
                small_blind=1 if small_blind is None else small_blind,
                big_blind=2 if big_blind is None else big_blind,
            )
        elif not isinstance(settings, TableSettings):
            raise TypeError("Expected TableSettings")
        elif any(x is not None for x in (stacks, small_blind, big_blind)):
            raise ValueError("Supply settings or individual stacks and blinds")
        settings = settings.for_hand(hand_number)
        self._settings = settings
        stacks = settings.stacks
        self._deck = Deck(seed=seed)
        self._streets = tuple(rules.streets)
        hole_count = rules.hole_count
        if type(hole_count) is not int or hole_count < 1:
            raise ValueError("Expected a positive number of hole cards")
        if (
            not self._streets
            or self._streets[0][1] != 0
            or any(type(count) is not int or count < 0 for _, count in self._streets)
        ):
            raise ValueError(
                "Expected a card-free opening street and nonnegative counts"
            )

        # Reserve one burn card for every street after the opening round.
        reserved = sum(1 + count for _, count in self._streets[1:])
        capacity = min(rules.max_players, (len(self._deck) - reserved) // hole_count)
        if capacity < 2:
            raise ValueError("Deck too small for two players under these rules")
        n = len(stacks)
        if not 2 <= n <= capacity:
            raise SettingsError("stacks", f"Expected 2 to {capacity} players")
        if type(button) is not int or not 0 <= button < n:
            raise ValueError("Invalid button seat")

        self._rules = rules
        self._seats = [Seat(stack) for stack in stacks]
        self._button = button
        self._street = 0
        self._board: list[Card] = []
        self._awards: tuple[int, ...] | None = None
        self._result: HandResult | None = None
        self._actions: list[PlayedAction] = []
        self._lock = Lock()
        self._decision_id = next(_decision_ids)
        self._deck.shuffle()

        sb = button if n == 2 else (button + 1) % n
        bb = (sb + 1) % n
        for seat in self._seats:
            seat.commit(min(settings.ante, seat.stack))
            seat.bet = 0  # Antes fund the pot without reducing the price to call.
        blind_shortfall = 0
        for i, blind in ((sb, settings.small_blind), (bb, settings.big_blind)):
            seat = self._seats[i]
            seat.commit(min(blind, seat.stack))
            blind_shortfall += blind - seat.bet

        holes: list[list[Card]] = [[] for _ in stacks]
        for _ in range(hole_count):
            for offset in range(1, n + 1):
                holes[(button + offset) % n].append(self._deck.deal())
        self._holes = tuple(tuple(cards) for cards in holes)
        self._round = BettingRound(
            self._seats, bb + 1, settings, street=0, blind_shortfall=blind_shortfall
        )
        self._advance()

    @property
    def settings(self) -> TableSettings:
        return self._settings

    @property
    def stacks(self) -> tuple[int, ...]:
        return tuple(s.stack for s in self._seats)

    @property
    def board(self) -> tuple[Card, ...]:
        return tuple(self._board)

    @property
    def awards(self) -> tuple[int, ...] | None:
        """Gross chips returned to each seat, including uncalled amounts."""
        return self._awards

    @property
    def finished(self) -> bool:
        return self._awards is not None

    def view(self) -> PlayerView:
        with self._lock:
            return self._snapshot()

    def snapshot(self, viewer: int) -> ViewerSnapshot:
        with self._lock:
            if type(viewer) is not int or not 0 <= viewer < len(self._seats):
                raise ValueError("Invalid viewer seat")
            actor = self._round.actor
            return ViewerSnapshot(
                button=self._button,
                street=self._streets[self._street][0],
                actor=actor,
                hole=self._holes[viewer],
                board=self.board,
                stacks=self.stacks,
                bets=tuple(s.bet for s in self._seats),
                pot=(
                    sum(self._result.payouts)
                    if self._result
                    else sum(s.contribution for s in self._seats)
                ),
                actions=tuple(self._actions),
                decision=self._snapshot() if actor == viewer else None,
                result=self._result,
            )

    def _snapshot(self) -> PlayerView:
        i = self._round.actor
        if i is None:
            raise ValueError("Hand is over")
        return PlayerView(
            decision_id=self._decision_id,
            seat=i,
            button=self._button,
            street=self._streets[self._street][0],
            hole=self._holes[i],
            board=self.board,
            stacks=self.stacks,
            bets=tuple(s.bet for s in self._seats),
            contributions=tuple(s.contribution for s in self._seats),
            folded=tuple(s.folded for s in self._seats),
            legal=self._round.legal_actions(),
        )

    def act(self, seat: int, action: Action, *, decision_id: int) -> None:
        """Submit the ID from the view used to choose this action, exactly once."""
        with self._lock:
            if type(decision_id) is not int or decision_id != self._decision_id:
                raise ValueError("Stale decision")
            before = self.stacks
            self._round.act(seat, action)
            amount = action.amount
            if action.kind is ActionType.CALL:
                amount = before[seat] - self._seats[seat].stack
            self._actions.append(
                PlayedAction(self._streets[self._street][0], seat, action.kind, amount)
            )
            self._decision_id = next(_decision_ids)
            self._advance()

    def _advance(self) -> None:
        while self._round.actor is None:
            live = [i for i, s in enumerate(self._seats) if not s.folded]
            if len(live) == 1 or self._street == len(self._streets) - 1:
                self._settle(live)
                return
            self._street += 1
            _, count = self._streets[self._street]
            self._deck.deal()  # Burn before revealing community cards.
            self._board.extend(self._deck.deal() for _ in range(count))
            for seat in self._seats:
                seat.bet = 0
            self._round = BettingRound(
                self._seats, self._button + 1, self._settings, street=self._street
            )

    def _settle(self, live: list[int]) -> None:
        chips = tuple(s.contribution for s in self._seats)
        refunds = uncalled_refunds(chips)
        matched = tuple(c - r for c, r in zip(chips, refunds))
        scores: dict[int, HandValue] = {}
        if len(live) == 1:
            winnings = tuple(
                sum(matched) if i == live[0] else 0 for i in range(len(chips))
            )
        else:
            scores = {i: self._rules.evaluate(self._holes[i], self.board) for i in live}
            winnings = payouts(matched, scores, self._button)
        awards = tuple(w + r for w, r in zip(winnings, refunds))
        self._result = HandResult(
            reason="showdown" if scores else "fold",
            winners=tuple(i for i, amount in enumerate(winnings) if amount),
            revealed=tuple(
                hole if i in scores else None for i, hole in enumerate(self._holes)
            ),
            values=tuple(scores.get(i) for i in range(len(chips))),
            payouts=winnings,
            refunds=refunds,
            net=tuple(a - c for a, c in zip(awards, chips)),
        )
        for seat, award in zip(self._seats, awards):
            seat.stack += award
        self._awards = awards
