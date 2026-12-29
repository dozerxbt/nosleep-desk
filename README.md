# nosleep-desk

**Five AI agents that run a paper trading desk around the clock. One thinks, four click.**

ANT, NVDA, SPCX, TSLA, gold, silver, oil and natural gas.
Real one-minute prices, paper money, no API keys, nothing to install except Python.

## Install in one message

Send this to Claude Code:

```text
Clone https://github.com/dozerxbt/nosleep-desk, read AGENTS.md and set up the desk for me.
```

Then start it from the folder:

```text
claude --agent brain
> start the desk
```

## The five agents

| | Agent | Model | The whole job |
|---|---|---|---|
| 01 | [brain](.claude/agents/brain.md) | Opus | draws the line, sets the stop and the target, checks itself, says no |
| 02 | [ticker](.claude/agents/ticker.md) | Sonnet | opens one market and brings back its turning points |
| 03 | [order](.claude/agents/order.md) | Sonnet | places the order with the exact numbers it was given |
| 04 | [holder](.claude/agents/holder.md) | Sonnet | holds the trade until the stop or the target |
| 05 | [reporter](.claude/agents/reporter.md) | Sonnet | writes the report, losing trades first |

```text
 ticker ──► brain ──► order ──► holder ──► reporter
 prices     decides    clicks    waits      losses first
              │
              └── NO TRADE is a normal answer
```

The brain never clicks. The other four never have an opinion.

## The four rules

1. A line counts after two touches. Enter when price comes back to it, only if the candle closes on the right side.
2. The stop goes just past the line, in the same order.
3. The target is at least 2x the stop.
4. One position at a time. Out at the stop or the target, nothing in between.

[day.py](day.py) checks every order against them and answers `REFUSED` when one is broken, so an agent
cannot talk its way into a trade.

## It does not sleep

Prices come from Binance futures, where these markets trade day and night. Every look shows the session:
overnight, pre market, regular, after market. Where Binance is not available, the US for example, the desk
switches to Yahoo Finance by itself and works while the markets are open.

## Replay any day

```text
claude --agent brain
> replay 2026-12-23 from 09:45, do not look ahead
```

Each command gets a time, and every candle after it stays hidden.

## Good to know

- Paper only. There is no exchange connection and no real order can be sent.
- The account starts at $190 with no leverage. Both are in one line of [day.py](day.py).
- When a candle hits the stop and the target in the same minute, it counts as a stop.
- The rules alone are not a proven edge. Replay your own days before you believe any number, ours included.
- Run it on your own Claude plan: five agents working all night use tokens.

Not financial advice. MIT license.
