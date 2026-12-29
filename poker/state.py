"""Decisions, public snapshots and private seat state for a single hand."""

from dataclasses import dataclass
from enum import Enum

from .cards import Card


class ActionType(Enum):
    FOLD = "fold"
    CHECK = "check"
    CALL = "call"
    BET = "bet"
    RAISE = "raise"


@dataclass(frozen=True, slots=True)
class Action:
    """For bets and raises, amount is the new total committed this street."""

    kind: ActionType
    amount: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ActionType):
            raise TypeError("Expected an ActionType")
        if self.kind in (ActionType.BET, ActionType.RAISE):
            if type(self.amount) is not int or self.amount <= 0:
                raise ValueError("A bet or raise needs a positive integer target")
        elif self.amount is not None:
            raise ValueError("Only bets and raises take an amount")


@dataclass(frozen=True, slots=True)
class LegalActions:
    kinds: frozenset[ActionType]
    call_cost: int
    min_target: int | None
    max_target: int | None


@dataclass(frozen=True, slots=True)
class PlayerView:
    """Only information available to the acting seat, in clockwise seat order."""

    decision_id: int
    seat: int
    button: int
    street: str
    hole: tuple[Card, ...]
    board: tuple[Card, ...]
    stacks: tuple[int, ...]
    bets: tuple[int, ...]
    contributions: tuple[int, ...]
    folded: tuple[bool, ...]
    legal: LegalActions

    @property
    def pot(self) -> int:
        return sum(self.contributions)


@dataclass(slots=True)
class Seat:
    """Internal chip accounting. Contributions include all streets."""

    stack: int
    bet: int = 0
    contribution: int = 0
    folded: bool = False

    def commit(self, chips: int) -> None:
        if type(chips) is not int:
            raise TypeError("Chip commitments must be integers")
        if not 0 <= chips <= self.stack:
            raise ValueError("Invalid chip commitment")
        self.stack -= chips
        self.bet += chips
        self.contribution += chips
