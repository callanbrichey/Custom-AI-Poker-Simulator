"""Consistent random generator setup for deals and sessions."""

from random import Random


def make_rng(seed: int | None) -> Random:
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise TypeError("seed must be an int or None")
    return Random(seed)
