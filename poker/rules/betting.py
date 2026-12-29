"""No-limit betting for community-card games with two live blinds."""

from ..state import Action, ActionType, LegalActions, Seat


class NoLimitRound:
    """Track each seat's last decision to handle cumulative short all-ins."""

    def __init__(self, seats: list[Seat], first: int, big_blind: int, *, preflop: bool):
        self.seats = seats
        self.price = big_blind if preflop else 0
        self.min_raise = big_blind
        self.acted_at: list[int | None] = [None] * len(seats)
        self.actor = self._next(first)

    def _next(self, first: int) -> int | None:
        live = [s for s in self.seats if not s.folded]
        if len(live) <= 1:
            return None
        active = [s for s in live if s.stack]
        if len(active) <= 1:
            # No side betting against all-in opponents. A short blind may
            # have posted less than the nominal preflop price.
            self.price = max(s.bet for s in live)
        for offset in range(len(self.seats)):
            i = (first + offset) % len(self.seats)
            seat = self.seats[i]
            if seat.folded or not seat.stack:
                continue
            if seat.bet < self.price or (len(active) > 1 and self.acted_at[i] is None):
                return i
        return None

    def legal_actions(self) -> LegalActions:
        i = self.actor
        if i is None:
            raise ValueError("Betting round is over")
        seat = self.seats[i]
        cost = min(self.price - seat.bet, seat.stack)
        kinds = {ActionType.FOLD, ActionType.CALL} if cost else {ActionType.CHECK}
        last = self.acted_at[i]
        reopened = last is None or self.price - last >= self.min_raise
        opponent = any(
            j != i and not s.folded and s.stack for j, s in enumerate(self.seats)
        )
        total = seat.stack + seat.bet
        low = high = None
        if reopened and opponent and total > self.price:
            kinds.add(ActionType.RAISE if self.price else ActionType.BET)
            # The only exception to a full raise is committing the entire stack.
            low = min(total, self.price + self.min_raise)
            high = total
        return LegalActions(frozenset(kinds), cost, low, high)

    def act(self, seat_id: int, action: Action) -> None:
        if not isinstance(action, Action):
            raise TypeError("Expected an Action")
        if self.actor is None or type(seat_id) is not int or seat_id != self.actor:
            raise ValueError("Out-of-turn action")
        legal = self.legal_actions()
        if action.kind not in legal.kinds:
            raise ValueError("Illegal action for this seat")
        seat = self.seats[seat_id]
        if action.kind is ActionType.FOLD:
            seat.folded = True
        elif action.kind is ActionType.CALL:
            seat.commit(legal.call_cost)
        elif action.kind in (ActionType.BET, ActionType.RAISE):
            target = action.amount
            if (
                target is None
                or legal.min_target is None
                or legal.max_target is None
                or not legal.min_target <= target <= legal.max_target
            ):
                raise ValueError("Bet or raise outside legal range")
            seat.commit(target - seat.bet)
            self.min_raise = max(self.min_raise, target - self.price)
            self.price = target
        self.acted_at[seat_id] = self.price
        self.actor = self._next(seat_id + 1)
