"""Coordinate consecutive hands at a Hold'em table."""

from dataclasses import replace

from .engine import Hand
from .randomness import make_rng
from .settings import TableSettings


class Table:
    """Keep the initial schedule and advance only after the current hand ends.

    seat_ids maps each current hand seat to its original player index.
    """

    def __init__(self, settings: TableSettings | Hand, *, seed: int | None = None):
        """Start from settings or continue an already dealt first hand."""
        self._rng = make_rng(seed)
        if isinstance(settings, Hand):
            self._hand = settings
            self._settings = settings.settings
            self._button = settings.snapshot(0).button
        else:
            self._settings = settings
            self._button = 0
            self._hand = Hand(settings=settings, seed=self._rng.getrandbits(64))
        self._hand_number = 1
        self._seat_ids = tuple(range(len(self._settings.stacks)))

    @property
    def hand(self) -> Hand:
        return self._hand

    @property
    def hand_number(self) -> int:
        return self._hand_number

    @property
    def seat_ids(self) -> tuple[int, ...]:
        return self._seat_ids

    def next_hand(self) -> Hand:
        """Carry forward chips and move the big blind to the next live player."""
        if not self.hand.finished:
            raise ValueError("Finish the current hand first")
        stacks = self.hand.stacks
        live = [i for i, chips in enumerate(stacks) if chips]
        if len(live) < 2:
            raise ValueError("Only one player remains")

        old_bb = (self._button + (1 if len(stacks) == 2 else 2)) % len(stacks)
        next_bb = next((i for i, seat in enumerate(live) if seat > old_bb), 0)
        button = (next_bb - (1 if len(live) == 2 else 2)) % len(live)
        settings = replace(self._settings, stacks=tuple(stacks[i] for i in live))
        self._hand = Hand(
            settings=settings,
            hand_number=self.hand_number + 1,
            button=button,
            seed=self._rng.getrandbits(64),
        )
        self._seat_ids = tuple(self._seat_ids[i] for i in live)
        self._button = button
        self._hand_number += 1
        return self.hand
