# Custom AI Poker Simulator

**Current version · v0.0.2-alpha.2** · [What's changed](CHANGELOG.md) · [What's next](TODO.md#ui-milestones)

A Python Texas Hold'em simulator for building and comparing custom poker agents. The aim is to explore how well a strategy works against different opponents.

## Current scope

Play a local browser match against one to seven AI opponents. Configure the table, play successive hands and start a fresh match without restarting the server. The version appears on the Home screen.

The first agent, **Minimum Bettor**, checks whenever possible and otherwise calls. Its predictable play provides a baseline for testing.

Browser UI planning is complete. Implementation and hole-card privacy checks are in progress. The next milestone focuses on interrupted turns, duplicate submissions and unusual showdowns. Custom strategies and seeded matches are available through Python. The browser currently uses Minimum Bettor for every opponent.

## Play in your browser

The game requires Python 3.10 or later and [Flask](requirements.txt). If you already have both, you can launch immediately.

### Windows quick start

1. Open the `Custom-AI-Poker-Simulator` folder in File Explorer.
2. Double-click **Play Poker.cmd**. Windows may hide the `.cmd` extension.
3. Leave the terminal open while playing. If the browser doesn't open, copy the address starting with `http://127.0.0.1:` from the terminal into your browser.

The launcher looks for Python in the project's `.venv`, an active Conda environment, your home folder's `anaconda3` installation, then your system path. It doesn't install anything or change Windows settings.

### VS Code on Windows with Anaconda

Open the project folder in VS Code. Select **Terminal > New Terminal**. In PowerShell, paste this line and press **Enter**.

```powershell
& "$HOME\anaconda3\python.exe" -m poker
```

Keep the leading `&`. This command uses Anaconda directly, even if typing `python` opens a Microsoft Store prompt. You can leave the Windows app execution aliases alone.

If you see `No module named 'flask'`, run this once, then repeat the launch command.

```powershell
& "$HOME\anaconda3\python.exe" -m pip install -r requirements.txt
```

### Other Python installations

Use Python 3.10 or later. From the project folder, run the first line once to install dependencies. Run the second line each time you want to play. Use `python3` if that's your Python command.

```sh
python -m pip install -r requirements.txt
python -m poker
```

### Playing and stopping

On the home screen, select **Start Game**. Select **Deal cards** to play with the defaults or customise the table first.

- **Players** includes you and up to seven Minimum Bettor opponents. You start on the button.
- **Chips per player** sets a common starting stack. Tick **Set starting chips by seat** to give each player a different amount.
- **Betting limit** offers no limit, pot limit or fixed limit.
- **Small blind**, **Big blind** and **Ante per player** set the opening stakes. The big blind must exceed the small blind. An ante of 0 turns it off.
- **Blind and ante increases** lets you set separate intervals for blinds and antes. For example, with blinds of 1 and 2, an interval of 3 and increases of 1 and 2, hand 4 starts at 2 and 4. Hand 7 starts at 3 and 6. Set either interval to 0 to disable that schedule.

The defaults are two players, 200 chips each, no limit, blinds of 1 and 2, no ante and no increases.

**Fold** gives up the hand and any chips you've already committed. You can fold on every turn, even when you can **Check** for free.

**Call** shows the additional chips you pay. **Bet** and **Raise to** set your total for the current street. **Min** and **All-in** fill the amount. **Max** appears when the pot limits the wager. If only one amount is legal, the button shows that amount directly.

- **Next hand** carries stacks forward, removes players without chips and rotates the blinds.
- **Play again** starts a fresh match with the same settings when you or all your opponents run out of chips.
- **Home** appears after each hand. Choose **Start Game** to change settings or **Back to result** to keep the current match.
- **Refresh** restores the current hand or result. All tabs share one match. If the connection drops, select **Refresh state** to check whether the last action went through before acting again.
- **Quit** by closing the launcher window or pressing **Ctrl+C** in the terminal. Then close the browser tab.

### Reading the result

The board stays visible. At showdown, only players still in the hand reveal their cards. If you fold with multiple opponents left, they play out the hand automatically.

**Payout** shows chips won from contested pots. **Refund** shows unmatched chips returned. The signed number beside your final stack is your net change for that hand. For example, if you wager 100 against a player with 7 and lose, you get 93 back. Your opponent collects 14 and your net change is −7.

## Running the tests

After installing the dependencies, run the engine and web tests from the repository root.

```sh
python -m unittest discover
```

With Anaconda in Windows PowerShell, use the same interpreter as the launcher.

```powershell
& "$HOME\anaconda3\python.exe" -m unittest discover
```
