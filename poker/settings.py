"""Immutable table configuration and a control-independent input adapter."""

from dataclasses import dataclass, replace
from enum import Enum

# Lists are invariant, so include homogeneous lists as well as mixed inputs.
_StackInputs = list[str] | list[int] | list[str | int] | tuple[str | int, ...]


class BettingLimit(Enum):
    NO_LIMIT = "no_limit"
    POT_LIMIT = "pot_limit"
    FIXED_LIMIT = "fixed_limit"


class SettingsError(ValueError):
    """The field identifies which control should display the error."""

    def __init__(self, field: str, message: str):
        self.field = field
        super().__init__(f"{field}: {message}")


def _chips(field: str, value: object, minimum: int = 1) -> int:
    if type(value) is not int or value < minimum:
        raise SettingsError(field, f"Expected a whole number of at least {minimum}")
    return value


def _parse(field: str, value: object) -> int:
    if isinstance(value, str):
        text = value.strip()
        if text.isascii() and text.isdecimal():
            try:
                return int(text)
            except ValueError:
                raise SettingsError(field, "Number too long") from None
    if type(value) is not int:
        raise SettingsError(field, "Enter a whole number of chips")
    return value


@dataclass(frozen=True, slots=True, kw_only=True)
class TableSettings:
    """One stack per seat. The variant determines the maximum seat count."""

    stacks: tuple[int, ...] = (200, 200)
    small_blind: int = 1
    big_blind: int = 2
    ante: int = 0
    limit: BettingLimit = BettingLimit.NO_LIMIT
    blind_interval: int = 0
    small_blind_step: int = 1
    big_blind_step: int = 2
    ante_interval: int = 0
    ante_step: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.stacks, tuple) or len(self.stacks) < 2:
            raise SettingsError("stacks", "Expected a tuple of at least two stacks")
        for i, stack in enumerate(self.stacks):
            _chips(f"stacks[{i}]", stack)
        _chips("small_blind", self.small_blind)
        _chips("big_blind", self.big_blind)
        _chips("ante", self.ante, 0)
        _chips("blind_interval", self.blind_interval, 0)
        _chips("ante_interval", self.ante_interval, 0)
        _chips("small_blind_step", self.small_blind_step)
        _chips("big_blind_step", self.big_blind_step)
        _chips("ante_step", self.ante_step)
        if self.big_blind_step < self.small_blind_step:
            raise SettingsError(
                "big_blind_step", "Must be at least the small blind step"
            )
        if self.big_blind <= self.small_blind:
            raise SettingsError("big_blind", "Must exceed the small blind")
        if not isinstance(self.limit, BettingLimit):
            raise SettingsError("limit", "Unknown betting limit")

    def for_hand(self, hand_number: int) -> "TableSettings":
        """Resolve a one-based hand number from the original table settings.

        Intervals count completed hands. Zero disables that schedule. The
        returned snapshot has no active schedule, preventing double increases.
        """
        _chips("hand_number", hand_number)
        completed = hand_number - 1
        blinds = completed // self.blind_interval if self.blind_interval else 0
        antes = completed // self.ante_interval if self.ante_interval else 0
        return replace(
            self,
            small_blind=self.small_blind + blinds * self.small_blind_step,
            big_blind=self.big_blind + blinds * self.big_blind_step,
            ante=self.ante + antes * self.ante_step,
            blind_interval=0,
            ante_interval=0,
        )

    @classmethod
    def from_inputs(
        cls,
        *,
        stacks: _StackInputs = (200, 200),
        small_blind: str | int = 1,
        big_blind: str | int = 2,
        ante: str | int = 0,
        limit: str | BettingLimit = BettingLimit.NO_LIMIT,
        blind_interval: str | int = 0,
        small_blind_step: str | int = 1,
        big_blind_step: str | int = 2,
        ante_interval: str | int = 0,
        ante_step: str | int = 1,
    ) -> "TableSettings":
        """Accept text or integer controls and a limit enum or its string value."""
        if not isinstance(stacks, (tuple, list)):
            raise SettingsError("stacks", "Supply one value per seat")
        try:
            mode = BettingLimit(limit)
        except (ValueError, TypeError):
            raise SettingsError("limit", "Unknown betting limit") from None
        return cls(
            stacks=tuple(_parse(f"stacks[{i}]", s) for i, s in enumerate(stacks)),
            small_blind=_parse("small_blind", small_blind),
            big_blind=_parse("big_blind", big_blind),
            ante=_parse("ante", ante),
            limit=mode,
            blind_interval=_parse("blind_interval", blind_interval),
            small_blind_step=_parse("small_blind_step", small_blind_step),
            big_blind_step=_parse("big_blind_step", big_blind_step),
            ante_interval=_parse("ante_interval", ante_interval),
            ante_step=_parse("ante_step", ante_step),
        )
