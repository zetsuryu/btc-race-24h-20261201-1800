# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/zetsuryu/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/zetsuryu/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A cbBTC/USDC 1-minute trend-ride bot for make.fun's "Race a BTC trading bot live for 24 hours" bounty. It trades Coinbase Wrapped BTC against USDC minute by minute on 1-minute bars, long only, with $1,000 of paper money. It buys the full cash balance when the close is above its 270-bar EMA and the 240-bar return is above +0.2%, and sells everything when the close falls below its 300-bar EMA, 1.2% below the peak since entry, or 2.0% below the fill price. A small $25 probe trade near the end of the window guarantees the race guardrail's minimum of one trade in flat or falling windows where the trend filter never fires.

Dev window (local grade, `grade-local --driver process`): net PnL **+$34.59** (+3.46%), 2 trades, max drawdown 0.80%, fees $0.81. Net PnL at 2x fees: +$33.76.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=pcfc2pc0&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
