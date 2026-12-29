# Changelog

## v0.0.1-alpha.1 — 2026-12-28

The first alpha introduces the Python Texas Hold'em engine and **Minimum Bettor**, a predictable opponent for testing. Games run through Python. The browser interface is [planned for v0.0.2-alpha.1](TODO.md#ui-milestones).

### Game engine

- Play heads-up or with up to eight players using virtual chips. Choose no-limit, pot-limit or fixed-limit betting.
- Configure starting stacks, blinds and per-player antes. Increase blinds and antes independently after a set number of hands.
- Deal from a standard 52-card deck. Use a seed to reproduce a deal or session.
- Enforce betting order, legal actions and raise limits. Reject stale or duplicate decisions.
- Evaluate the best five-card hand at showdown, split tied pots, settle side pots and return uncalled chips.
- Carry stacks forward across hands, rotate the button and remove eliminated players.

### AI players

- **Minimum Bettor** (`MinimumBetAgent`) checks whenever possible and otherwise calls, even when the call costs its entire stack. It never folds, bets or raises.
- Custom agents receive the acting player's hole cards, public table information and legal actions through `PlayerView`.

### Testing

Run `python -m unittest discover` from the repository root to check dealing, betting, hand rankings, payouts, table settings, session progression and agent decisions.
