# Development tracker

**Current version · v0.0.2-alpha.2** · [Run the game](README.md#play-in-your-browser) · [Changelog](CHANGELOG.md)

| # | Task | Status | Last modified | Completed |
| --: | --- | --- | --- | --- |
| 1 | [Cards and deck](poker/cards.py) — Deal 52 distinct cards before reset. | Complete | 2026-12-28 | 2026-12-28 |
| 2 | [No-limit Texas Hold'em](poker/rules/holdem.py) — Blinds, dealing, betting, hand rankings and pot settlement. | Complete | 2026-12-28 | 2026-12-28 |
| 3 | [Minimum-bet AI](poker/agents/minimum_bet.py) — Check whenever possible and otherwise call, including matching the big blind preflop. | Complete | 2026-12-28 | 2026-12-28 |
| 4 | [Configure table settings](poker/settings.py) — Set betting limits, starting stacks, blinds, antes and hand-based increases. | Complete | 2026-12-28 | 2026-12-28 |
| 5 | Plan the v0.0.2-alpha browser UI — Define player controls, table states and version milestones. | Complete | 2026-12-28 | 2026-12-28 |
| 6 | [Implement the browser UI](poker/web/) — Home, table setup and multi-hand play are available. Continue with recovery and showdown checks. | In progress | 2026-12-28 | — |
| 7 | Protect hole cards — Verify that AI agents cannot see a player's unrevealed cards. Fix any leaks and add regression tests across turns and seat changes. | In progress | 2026-12-28 | — |

**Statuses** · Not started · In progress · Blocked · Complete

## UI milestones

| Version | Scope and progress |
| --- | --- |
| v0.0.2-alpha.1 | First playable browser hand with legal actions, automatic AI turns, fold and showdown results. |
| **v0.0.2-alpha.2** | **Current build.** Home, all table settings from task 4, 2–8 seats, rotating blinds, eliminations and rematches. |
| v0.0.2-alpha.3 | **Next.** Extend recovery, privacy and settlement tests across hands and seat changes. |

## Remaining alpha work

- **Task 6 · Recovery.** Refresh, stale decisions and duplicate submissions have initial coverage. Exercise lost responses and competing tabs during setup, betting, next-hand deals and rematches. Check that each request changes the game at most once.
- **Task 6 · Showdowns.** Use scripted opponents to test bets, raises and folds that Minimum Bettor never makes. Check side pots, ties, odd chips and refunds against the amounts shown in the browser.
- **Task 7 · Hole cards.** [Viewer tests](tests/test_viewer.py) and [web tests](tests/test_web.py) cover both perspectives, hidden cards and folded hands. Extend checks across eliminations, seat renumbering, rematches and error responses.
- **Before release.** Verify setup and launch from a clean checkout, record known issues and tag the tested commit.
