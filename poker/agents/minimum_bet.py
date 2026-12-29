"""Deterministic check-or-call baseline for testing hands."""

from ..state import Action, ActionType, PlayerView


class MinimumBetAgent:
    """Stay in the hand for the lowest legal cost, regardless of the cards."""

    def choose_action(self, view: PlayerView) -> Action:
        if ActionType.CHECK in view.legal.kinds:
            return Action(ActionType.CHECK)
        if ActionType.CALL in view.legal.kinds:
            return Action(ActionType.CALL)
        raise ValueError("Expected a legal check or call")
