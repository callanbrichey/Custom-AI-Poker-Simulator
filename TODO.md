# Development tracker

| # | Task | Status | Last modified | Completed |
| --: | --- | --- | --- | --- |
| 1 | [Cards and deck](poker/cards.py) — Deal 52 distinct cards before reset. | Complete | 2026-12-28 | 2026-12-28 |
| 2 | [No-limit Texas Hold'em](poker/rules/holdem.py) — Blinds, dealing, betting, hand rankings and pot settlement. | Complete | 2026-12-28 | 2026-12-28 |
| 3 | [Minimum-bet AI](poker/agents/minimum_bet.py) — Check whenever possible and otherwise call, including matching the big blind preflop. | Complete | 2026-12-28 | 2026-12-28 |
| 4 | [Configure table settings](poker/settings.py) — Set betting limits, starting stacks, blinds, antes and hand-based increases. | Complete | 2026-12-28 | 2026-12-28 |
| 5 | Plan the browser UI — Define player controls, table states and version milestones. | In progress | 2026-12-28 | — |
| 6 | Implement the browser UI — Connect HTML, CSS and JavaScript to the Python engine. | Not started | 2026-12-28 | — |
| 7 | Protect hole cards — Verify that AI agents cannot see a player's unrevealed cards. Fix any leaks and add regression tests across turns and seat changes. | Not started | 2026-12-28 | — |

**Statuses** · Not started · In progress · Blocked · Complete

## UI milestones

| Target | Playable scope |
| --- | --- |
| v0.0.2-alpha.1 | Play one heads-up hand against the baseline AI and see the result. |
| v0.0.2-alpha.2 | Continue across hands, finish a session and play again. |
| v0.0.2-alpha.3 | Handle interrupted turns, duplicate input and unusual showdowns reliably. |

These are planned targets. Git tags identify published versions.
