"""Texas Hold'em card distribution and best-five selection."""

from itertools import combinations
from typing import Sequence

from ..cards import Card
from .ranking import HandValue, rank_five


class TexasHoldem:
    """Two private cards and five community cards, with no hole-card requirement."""

    hole_count = 2
    streets: tuple[tuple[str, int], ...] = (
        ("preflop", 0),
        ("flop", 3),
        ("turn", 1),
        ("river", 1),
    )
    max_players = 8

    @staticmethod
    def evaluate(hole: Sequence[Card], board: Sequence[Card]) -> HandValue:
        """Evaluate from the flop onward, including hands that play the board."""
        cards = (*hole, *board)
        if len(hole) != 2 or not 3 <= len(board) <= 5:
            raise ValueError("Expected two hole cards and three to five board cards")
        if len(set(cards)) != len(cards):
            raise ValueError("Duplicate cards in hand or board")
        return max(rank_five(hand) for hand in combinations(cards, 5))
