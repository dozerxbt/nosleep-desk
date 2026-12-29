# nosleep-desk

If you are `brain`, `ticker`, `order`, `holder` or `reporter`, your own file is your whole job. Skip this page.

This is a paper trading desk run by five agents. Use `python3` where `python` is missing.
Python 3.10 or newer, nothing to install.

## Set it up for the user

1. `python -m unittest discover tests` must pass. If it fails, show the output and stop.
2. `python day.py look ANT` must print a price. If it says NO PRICES, tell the user the market is closed
   or the feed is blocked, and stop.
3. Tell the user the account starts with $190 of paper money and no leverage, and that both numbers are
   in one line of `day.py` (`START, LEVERAGE, FEE`). Change them only if the user asks.
4. Tell the user how to start the desk, from this folder:
   - `claude --agent brain`, then write: `start the desk`
   - or a past day: `replay 2026-12-23 from 09:45, do not look ahead`

If you are not Claude Code, read `.claude/agents/brain.md` and play the brain yourself.
The other four files tell you which commands to run.

## Limits

- Paper only. Do not connect an exchange account or ask for keys, passwords or wallets.
- Do not edit `day.py` or `book.json` to get an order through. REFUSED is an answer.
- In a replay use only what the command printed. Do not look up what happened next.
- Report losses the same way as profits. Never call a paper result real money.
