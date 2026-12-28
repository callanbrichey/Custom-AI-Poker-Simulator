# Development checklist

## First playable hand

- [ ] Create cards and a standard 52-card deck in `poker/cards.py`. Test that dealing never repeats a card before the deck is reset.
- [ ] Define Texas Hold'em rules in `poker/rules.py`. Cover blinds, betting order, legal actions, hand rankings and split pots.
- [ ] Add a minimum-bet AI in `poker/agents/` as the first baseline. Have it make the smallest legal opening bet and specify how it responds when another player has already bet.
