# makefun-btc-ledger-whyisthat

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Finocchiow/makefun-btc-ledger-whyisthat/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Finocchiow/makefun-btc-ledger-whyisthat/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A drawdown-guarded trend follower for the BTC Ledger bounty: it trades
ETH, SOL and RAY against BTC on 15-minute candles, one position at a
time, only in a confirmed uptrend, sized 20-40% of holdings with hard,
trailing, take-profit, trend-break and time stops. Flat in BTC is the
default, because the score punishes drawdown as hard as it rewards
final balance. See STRATEGY.md for the full reasoning.

## Run it

```sh
python3 main.py < candles.jsonl
```

Reads one JSON candle per line on stdin (`asset`, `t`, `open`, `high`,
`low`, `close`, `volume`, prices in pBTC per whole unit) and answers
each line with one JSON decision: `{"action": "hold"}`,
`{"action": "buy", "pct": N}` or `{"action": "sell", "pct": N}`.

---

<sub>Entered on [make.fun](https://make.fun/?ref=h2ywy2tz&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
