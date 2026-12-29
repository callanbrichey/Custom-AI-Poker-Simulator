"""Standard high poker. Higher values win, with ranks compared left to right."""

from collections import Counter
from dataclasses import dataclass
from enum import IntEnum
from typing import Sequence

from ..cards import Card


class HandCategory(IntEnum):
    HIGH_CARD = 1
    ONE_PAIR = 2
    TWO_PAIR = 3
    THREE_OF_A_KIND = 4
    STRAIGHT = 5
    FLUSH = 6
    FULL_HOUSE = 7
    FOUR_OF_A_KIND = 8
    STRAIGHT_FLUSH = 9


@dataclass(frozen=True, order=True, slots=True)
class HandValue:
    category: HandCategory
    tiebreakers: tuple[int, ...]


def rank_five(cards: Sequence[Card]) -> HandValue:
    """Score exactly five distinct cards. A royal flush is an ace-high straight flush."""
    if len(cards) != 5 or len(set(cards)) != 5:
        raise ValueError("Expected five distinct cards")

    counts = Counter(card.rank.value for card in cards)
    # Put the most frequent ranks first, then break equal counts by rank.
    groups = sorted(((count, rank) for rank, count in counts.items()), reverse=True)
    pattern, ranks = zip(*groups)
    if len(ranks) == 5:
        flush = len({card.suit for card in cards}) == 1
        wheel = ranks == (14, 5, 4, 3, 2)
        if wheel or ranks[0] - ranks[-1] == 4:
            category = HandCategory.STRAIGHT_FLUSH if flush else HandCategory.STRAIGHT
            return HandValue(category, (5 if wheel else ranks[0],))
        return HandValue(HandCategory.FLUSH if flush else HandCategory.HIGH_CARD, ranks)

    return HandValue(_GROUP_CATEGORIES[pattern], ranks)


_GROUP_CATEGORIES = {
    (4, 1): HandCategory.FOUR_OF_A_KIND,
    (3, 2): HandCategory.FULL_HOUSE,
    (3, 1, 1): HandCategory.THREE_OF_A_KIND,
    (2, 2, 1): HandCategory.TWO_PAIR,
    (2, 1, 1, 1): HandCategory.ONE_PAIR,
}
