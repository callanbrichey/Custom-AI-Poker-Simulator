"""Split main and side pots for high-only poker games."""

from .ranking import HandValue


def uncalled_refunds(contributions: tuple[int, ...]) -> tuple[int, ...]:
    """Only the portion above the second-largest contribution is unmatched."""
    cap = sorted(contributions)[-2]
    return tuple(max(0, chips - cap) for chips in contributions)


def payouts(
    contributions: tuple[int, ...], scores: dict[int, HandValue], button: int
) -> tuple[int, ...]:
    """Return chips awarded per seat. Folded players have no score.

    Merge layers with identical eligibility before distributing odd chips.
    A layer funded by only one seat returns its uncalled excess.
    """
    n = len(contributions)
    awards = [0] * n
    pots: dict[tuple[int, ...], int] = {}
    previous = 0
    for cap in sorted(set(contributions) - {0}):
        paid = [i for i, chips in enumerate(contributions) if chips >= cap]
        amount = (cap - previous) * len(paid)
        previous = cap
        if len(paid) == 1:
            awards[paid[0]] += amount
            continue
        eligible = tuple(i for i in paid if i in scores)
        pots[eligible] = pots.get(eligible, 0) + amount

    for eligible, amount in pots.items():
        best = max(scores[i] for i in eligible)
        winners = [i for i in eligible if scores[i] == best]
        winners.sort(key=lambda i: (i - button - 1) % n)
        share, odd = divmod(amount, len(winners))
        for position, i in enumerate(winners):
            awards[i] += share + (position < odd)
    return tuple(awards)
