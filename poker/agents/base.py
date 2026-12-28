"""Define the information and decisions exchanged at a player's turn."""

from typing import Protocol

from ..state import Action, PlayerView


class Agent(Protocol):
    """A decision maker that can occupy a seat at the table."""

    def choose_action(self, view: PlayerView) -> Action:
        """Select an action using only the information available to this player."""
        ...
