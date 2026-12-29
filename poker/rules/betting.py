"""Betting for community-card games with two live blinds."""

from ..settings import BettingLimit, TableSettings
from ..state import Action, ActionType, LegalActions, Seat


class BettingRound:
    """Track each seat's last decision to handle cumulative short all-ins."""

    def __init__(
        self,
        seats: list[Seat],
        first: int,
        settings: TableSettings,
        *,
        street: int,
        blind_shortfall: int = 0,
    ):
        self.seats = seats
        self.limit = settings.limit
        self._blind_shortfall = blind_shortfall
        self.price = settings.big_blind if street == 0 else 0
        self.min_raise = settings.big_blind
        if self.limit is BettingLimit.FIXED_LIMIT and street >= 2:
            self.min_raise *= 2
        self.full_price = self.price
        self.bet_count = int(street == 0)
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
        fixed = self.limit is BettingLimit.FIXED_LIMIT
        threshold = (self.min_raise + 1) // 2 if fixed else self.min_raise
        reopened = last is None or self.price - last >= threshold
        opponent = any(
            j != i and not s.folded and s.stack for j, s in enumerate(self.seats)
        )
        total = seat.stack + seat.bet
        low = high = None
        capped = fixed and self.bet_count >= 4
        if reopened and opponent and total > self.price and not capped:
            kinds.add(ActionType.RAISE if self.price else ActionType.BET)
            # The only exception to a full raise is committing the entire stack.
            low = min(total, self.price + self.min_raise)
            high = total
            if self.limit is BettingLimit.POT_LIMIT:
                # Raise by at most the pot after calling, including dead money.
                pot = sum(s.contribution for s in self.seats)
                # Poker TDA 56B counts full blinds for preflop raises only.
                high = min(total, self.price + pot + cost + self._blind_shortfall)
            elif fixed:
                # Complete a short wager below half a bet to the next full level.
                low = high = min(total, self.full_price + self.min_raise)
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
            if self.limit is BettingLimit.FIXED_LIMIT:
                if 2 * (target - self.full_price) >= self.min_raise:
                    self.full_price = target
                    self.bet_count += 1
            else:
                self.min_raise = max(self.min_raise, target - self.price)
            self.price = target
        self.acted_at[seat_id] = self.price
        self.actor = self._next(seat_id + 1)
