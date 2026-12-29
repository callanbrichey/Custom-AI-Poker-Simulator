"""Coordinate consecutive hands at a Hold'em table."""

from dataclasses import replace
from random import Random

from .engine import Hand
from .settings import TableSettings


class Table:
    """Keep the initial schedule and advance only after the current hand ends.

    seat_ids maps each current hand seat to its original player index.
    """

    def __init__(self, settings: TableSettings, *, seed: int | None = None):
        self._settings = settings
        self._rng = Random(seed)
        self.hand_number = 1
        self.seat_ids = tuple(range(len(settings.stacks)))
        self._button = 0
        self.hand = Hand(settings=settings, seed=self._rng.getrandbits(64))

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
        self.hand = Hand(
            settings=settings,
            hand_number=self.hand_number + 1,
            button=button,
            seed=self._rng.getrandbits(64),
        )
        self.seat_ids = tuple(self.seat_ids[i] for i in live)
        self._button = button
        self.hand_number += 1
        return self.hand
