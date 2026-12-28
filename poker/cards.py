"""Cards and the deck shared by all Hold'em games."""

from copy import copy
from dataclasses import dataclass
from enum import Enum, IntEnum
from random import Random


class Suit(Enum):
    CLUBS = "clubs"
    DIAMONDS = "diamonds"
    HEARTS = "hearts"
    SPADES = "spades"


class Rank(IntEnum):
    TWO = 2
    THREE = 3
    FOUR = 4
    FIVE = 5
    SIX = 6
    SEVEN = 7
    EIGHT = 8
    NINE = 9
    TEN = 10
    JACK = 11
    QUEEN = 12
    KING = 13
    ACE = 14


@dataclass(frozen=True, slots=True)
class Card:
    """A single playing card with a rank and suit."""

    rank: Rank
    suit: Suit

    def __post_init__(self) -> None:
        if not isinstance(self.rank, Rank):
            raise TypeError("rank must be a Rank")
        if not isinstance(self.suit, Suit):
            raise TypeError("suit must be a Suit")


# Cards are immutable. Each deck needs its own order, but can share the cards.
_STANDARD_DECK = tuple(Card(rank, suit) for suit in Suit for rank in Rank)


class Deck:
    """A standard deck. Call shuffle() before play for a random deal."""

    def __init__(self, *, seed: int | None = None) -> None:
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise TypeError("seed must be an int or None")
        self._rng = Random(seed)
        self.reset()

    def __copy__(self) -> "Deck":
        """Branch a simulation with independent cards and random generator state."""
        clone = object.__new__(type(self))
        clone._cards = self._cards.copy()
        clone._rng = copy(self._rng)
        return clone

    def __len__(self) -> int:
        return len(self._cards)

    def reset(self) -> None:
        """Restore all 52 cards in order without rewinding the random generator."""
        self._cards = list(_STANDARD_DECK)

    def shuffle(self) -> None:
        """Randomise only the remaining cards."""
        self._rng.shuffle(self._cards)

    def deal(self) -> Card:
        """Remove and return one card, raising IndexError if none remain."""
        if not self._cards:
            raise IndexError("Cannot deal from an empty deck")
        return self._cards.pop()
