# Strategy

Score is final BTC times one minus the worst drawdown, so this bot is
built to protect the 1 BTC it starts with first and to earn second.
Cash (BTC) never draws down; every round trip pays 0.3% each way on at
least 20% of holdings, so trading often is a guaranteed slow loss.

## Entry

- One position at a time, in ETH, SOL or RAY quoted against BTC.
- Only a confirmed uptrend: the 8-step EMA must sit at least 0.55%
  above the 32-step EMA, price must be up at least 0.9% over the last
  16 steps and above the slow EMA, and 15-minute return volatility
  must be at most 1.0% (no entries into a storm).
- If another asset's trend is clearly stronger, wait for its line
  instead of buying the weaker one.
- Size scales with signal strength, from the 20% ledger minimum to
  40% of holdings. Never all-in: a 40% position that falls 2% costs
  0.8% of equity, which the drawdown term can forgive.

## Exit

Whichever comes first: hard stop at -1.8% on the position, trailing
stop 1.4% below the post-entry peak while in profit, take-profit at
+3.5% against BTC, trend break (fast EMA 0.15% under slow EMA), a
64-step (16-hour) time stop, or the flatten step near the end of the
window so the bot sells on its own terms instead of the forced sale.
Selling asks for 100% of holdings, which the ledger resolves to the
whole position.

## Discipline

- 24-step warmup before any entry; 24-step cooldown after any exit.
- At most 3 round trips in the 288-step window.
- Eligibility fallback: a bot with no filled trade ranks below every
  bot that traded, so if no trend ever qualifies, one minimum-size
  position is taken late (step 236) in the least-bad asset under the
  same exit rules.
- Deterministic, standard library only, one JSON decision per candle
  line, no randomness and no network.
