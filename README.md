# Custom AI Poker Simulator

A Python Texas Hold'em simulator for building and comparing custom poker agents. The aim is to explore how well a strategy works against different opponents.

## Current scope

The engine supports 2–8 players, no-limit, pot-limit and fixed-limit betting, configurable blinds, antes and starting stacks. Sessions can be reproduced using a random seed.

The first agent, **Minimum Bettor**, checks whenever possible and otherwise calls. Its predictable play provides a baseline for testing.

The simulator currently runs through Python code. A browser interface is planned.

## Running the tests

From the repository root, run the following with Python 3.10 or later. No third-party packages are required.

```sh
python -m unittest discover
```

[Changelog](CHANGELOG.md) · [Development roadmap](TODO.md)
