# Changelog

## v0.0.2-alpha.2 — Current development build · 2026-12-28

- Added a Home screen with original card and chip artwork. The version appears only on Home.
- Added browser setup for 2–8 players, equal or individual stacks, no-limit, pot-limit and fixed-limit betting, blinds, antes and independent increases by hand count.
- Added **Next hand** to carry stacks forward, rotate blinds and remove eliminated players. **Play again** restores the original settings and restarts the schedules. **Home** lets players change settings between hands.
- Made **Fold** available on every decision, including when checking is free. The action bar shows **Max** for capped wagers and a single amount when the engine allows only one target.
- Added the Windows double-click launcher and [PowerShell instructions](README.md#vs-code-on-windows-with-anaconda).
- Expanded tests for seat changes, private cards, setup validation, short stacks, rematches and scheduled increases. See [remaining alpha work](TODO.md#remaining-alpha-work).

## v0.0.2-alpha.1 — First playable browser hand

- Added a local Flask server and responsive HTML, CSS and JavaScript table. Run `python -m poker` to open the game.
- Connected legal actions and automatic Minimum Bettor turns to the engine. Added refresh recovery, decision IDs for browser submissions and checks on local requests.
- Added a fixed human perspective and hand results showing revealed hands, contested payouts, uncalled refunds and net changes.

## v0.0.1-alpha.1 — 2026-12-28

The first alpha introduced the Python Texas Hold'em engine and **Minimum Bettor**, a predictable opponent for testing. This version ran through Python.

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
