"""Separate the engine's complete hand state from each player's observations."""


class Action:
    """A player's betting decision, including an amount when applicable."""


class HandState:
    """The full hand, including the deck and every player's private cards."""


class PlayerView:
    """Public table information, the acting player's hole cards and legal actions."""
