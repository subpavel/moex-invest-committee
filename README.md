# MOEX Invest Committee

A local, research-only investment and trading committee inspired by historical investment schools. Two separate horizons, independent opinions, then a synthesis. No order placement, no broker credentials, no impersonation or claims about how the real people would act.

![Architecture illustration: two committees and arbiter](docs/architecture.svg)

## Start

Requires Python 3.10+ and no external Python dependencies.

```bash
python server.py
# open http://127.0.0.1:8765
```

Without a model configured, the UI runs a clearly labeled deterministic demonstration; it does not produce real AI analysis. To use your own OpenAI-compatible endpoint, for example PocketPal on another phone, set these locally:

```bash
export LLM_BASE_URL=http://192.168.1.42:8080/v1
export LLM_MODEL=your-loaded-model-id
export LLM_API_KEY=your-local-api-key
python server.py
```

These are placeholders. Use a trusted network; plain HTTP doesn't encrypt prompts or the key. The website binds only to localhost; run it on the device used to access it (or use an authenticated encrypted tunnel). It is not a public web service. Model responses may take minutes. For the arbiter, use an adequately sized model context (start around 8K–16K if memory allows); long context and reports may otherwise be truncated or rejected.

## Android

A standalone Android application embeds the same Python backend and web UI in an app-private process through Chaquopy. No separate web server is required. See [Android README](android/README.md).

GitHub Actions builds a debug-signed APK on pull requests and attaches it as a workflow artifact. When changes are merged to main, a successful build publishes a pre-release APK in GitHub Releases. Debug builds may use different signing keys on different runners; later updates may require uninstalling unless a stable signing configuration is added. No Google Play distribution or production signing is claimed.

## Two committees

| Long-term asset allocation | Swing research |
| --- | --- |
| Graham — margin of safety, credit and rates | Livermore — trends and invalidation |
| Buffett — quality, cash flows, opportunity cost | Wyckoff — price and volume |
| Dalio — scenario diversification | Soros — catalysts and reflexivity |
| Marks — credit cycles and liquidity | Darvas — range breakout |
| Templeton — global contrarian allocation | Raschke — short-term reversals and mean reversion |
| Keynes — monetary and fiscal conditions | O'Neil — fundamental growth and relative strength |
| Raschke — timing discipline and risk | Seykota — systematic trend and risk |

Each analyst sees the same input independently. An arbiter compares their reports; it is not a vote that mechanically guarantees correctness. Reference for the Graham/Buffett school: [Berkshire's 1992 letter](https://www.berkshirehathaway.com/letters/1992.html). Other roles are high-level analytical interpretations, not historical quotations or validated strategies. Reading: Darvas, *How I Made $2 Million in the Stock Market*; Raschke and Connors, *Street Smarts*; O'Neil, *How to Make Money in Stocks*; [Seykota's Trading Tribe FAQ](https://www.seykota.com/tt/Aggregation/Seykota_FAQ-1.html).

### Portfolio

Only asset classes: fixed-rate and floating-rate OFZ, inflation-linked OFZ, fixed and floating corporate bonds rated A or above (including A− on the relevant scale), separate high-yield bonds (ВДО) with fixed and floating coupons, gold, first-tier equity, cash/money market, foreign-currency bonds. Enter allocation percentages totaling 100; concentration is computed deterministically. Provide bond rating distributions, durations, yields/spreads, inflation, forecasts, fiscal assumptions and dated source links in the context. High-yield (ВДО) is a separate user-defined allocation bucket, not an automatic rating cutoff; state the rating agency, date, spread, and classification rule and avoid double counting. No individual stock picks. On demand, the app automatically retrieves public Bank of Russia evidence: the [latest policy decision](https://www.cbr.ru/press/keypr/), [zero-coupon OFZ curve](https://www.cbr.ru/hd_base/zcyc_params/), [official FX rates](https://www.cbr.ru/development/SXML), [analyst macro survey](https://www.cbr.ru/statistics/ddkp/mo_br) (current and previous medians by year), [inflation-expectations reports](https://www.cbr.ru/analytics/dkp/inflationary_expectations/) and [press-release RSS](https://www.cbr.ru/development/RSS/). The macro preview exposes the source URLs and observation dates; each source can fail independently without inventing values. The user can disable network access. The current policy decision includes select excerpts and next meeting information when available; the committee interprets tone, not an unexplained sentiment score. The analysts' survey forecast covers rates, GDP, inflation, consolidated budget balance, average USD/RUB and tax oil price. It is not the central bank's own baseline nor the actual federal budget. Official forecast ranges, actual fiscal execution, actual inflation, market sentiment, ratings and credit spreads have separate manual evidence fields until reliable structured adapters exist. Distinguish the CBR forecast from its [analyst survey](https://www.cbr.ru/statistics/ddkp/mo_br). Sources to consult: [Bank of Russia](https://cbr.ru/), [Ministry of Finance](https://minfin.gov.ru/), [Rosstat](https://rosstat.gov.ru/).

### Swing

T-Bank Invest API is the default selection in the web interface; explicitly select synthetic demo to test without credentials. Optional MOEX ISS adapter fetches daily TQBR stock candles, uses a temporary MicexPassportCert cookie provided in the web form when available, and calculates recent price change and volume ratio. The daily scan excludes the current Moscow calendar day and considers only completed candles. It screens three explicit candidate strategies: (1) close above the prior 20-day high with volume ≥1.2× the prior-20-day average; (2) close re-crosses SMA20 upward with SMA20 above SMA50; (3) Wilder RSI14 crosses upward from below 30. Each strategy separately reports no signal, insufficient history, invalid data or a long-only research candidate. Each candidate gets independent reports from all seven swing roles plus the arbiter; the close is a reference, never an executable fill. Synthetic demo uses deliberately fabricated candles. There is no validated profitability claim or backtest yet. The certificate is not saved, logged, or passed to the LLM; no redistribution of raw data or derived analytics. It is not a verified live market feed: check timing and entitlements. T-Bank supports instrument search and completed exchange D1 candles by UID. Select the research group manually: first/second-tier shares, illiquid shares, nearest quarterly or perpetual futures, Neoassets, ETFs. The app does not automatically verify listing tier, liquidity, nearest expiry or contract type, nor scan the whole exchange. MOEX ISS remains TQBR shares only; no automatic source mixing. Futures sizing requires explicit confirmation of RUB tick value and initial margin; position size uses point-to-tick conversion and a margin reserve, not share lot maths. Neoasset sizing is blocked until funding/contract rules are verified. No live token was used in tests. Real-time orderbooks are a future adapter.

Read [MOEX ISS documentation](https://docshub.moex.com/docs/protocols/ISS/developer_guide/getting_started), [authentication](https://docshub.moex.com/docs/protocols/ISS/developer_guide/authentication) and the [market data policy](https://www.moex.com/en/datapolicy/). Non-display use can require additional permission. Only enable live ISS requests if your agreement allows this analysis and local processing. Do not publish licensed data, credentials or private portfolios in GitHub.

## Read-only brokerage and decision workflow

The T-Invest panel uses explicit user-triggered read-only calls: GetAccounts / GetPortfolio (real) or GetSandboxAccounts / GetSandboxPortfolio (sandbox). Use a sandbox token for sandbox, a **read-only token** for real. The token exists only in the local form/current request, is forwarded only to the selected official bank host, and is not included in LLM prompts, logs, or stored records. See [T-Invest token scopes](https://developer.tbank.ru/invest/intro/intro/token) and [REST endpoints](https://developer.tbank.ru/invest/intro/developer/protocols/). The imported total portfolio value can prefill capital; actual holdings are displayed locally, not automatically passed to the LLM. Account value is NOT cash available for a trade: input a separate cash/position limit. No actual token or live account was tested here.

For a swing signal, the app calculates a hypothetical position size with default **0.5% risk of capital**. The formula floors the minimum of the risk-limited and cash-limited lot count; uses an entry reference, invalidation/stop reference, lot size (ISS metadata where available, otherwise manual), and a configurable cost/slippage buffer. Target 2R is an illustrative scenario, not a forecast. Accept is disabled if the calculation is missing or size is zero. Gaps may exceed estimated losses; recheck current price and feasibility manually. **Accept / Reject** writes only a local idea decision to ignored `data/decisions.sqlite3`, never an order. No automatic trading, broker margin simulation, or real fill simulation.

## Local notifications

Enable notifications in the UI when using a supported secure browser context (localhost). A browser service worker displays a system notification when an active swing evaluation finishes with candidates, including the number with a calculated risk plan. Demo notifications are explicitly labeled. No tickers, account balances, tokens or personal details are revealed on the lock screen. No background scheduling while the page is closed, no external email/Telegram and no cloud push service.

## Interface previews

Illustrative mockups based on the implemented web interface (not live screenshots):

### Portfolio allocation

![Portfolio UI mockup](docs/portfolio-mockup.svg)

### Swing committee

![Swing UI mockup](docs/swing-mockup.svg)

## Screenshots

The diagram above is an architecture illustration. To capture the two actual demo screens locally, install the optional Playwright tooling and run:

```bash
python -m pip install playwright
python -m playwright install chromium
python scripts/capture_screenshots.py
```

This runs the app in synthetic demo mode and writes screenshots in `docs/`. It requires an installed browser; no live data or API keys are used.

## Checks

```bash
python -m unittest discover -s tests -v
```

MVP limitations: only a local single-user server, text reports, no live subscription validation in CI, official decision, curve, FX, analyst forecast table and headlines on demand (actual federal budget and official baseline forecast ranges still manual), no P&L forecasts or backtest yet. Future: versioned evidence, paper-trading journal, dated snapshots, scenario stress tests, walk-forward evaluation, source adapters for macroeconomic data, ratings and news. This is research software, not investment advice.

Floating-coupon classes include RUONIA- and key-rate-linked coupons; inflation-linked principal (OFZ-IN) stays separate. VDO floaters remain a distinct high-credit-risk class.

### Swing watchlist

The watchlist includes IMOEX; CNY/RUB and USD/RUB; gold and silver; RGBI; Brent, natural gas and coffee; Bitcoin and Ethereum; NASDAQ, SPY, DJI, SOX; Hang Seng, Alibaba, Baidu, Xiaomi; Anthropic, Nvidia, Nebius; Korea and Brazil. These are underlying research topics, not a promise of availability or exact broker symbols. Use the broker search and explicit instrument selection for any actual analysis; unavailable underlying instruments cannot be scanned. Three dated illustrative hypotheses (2027-01-01) are included for CNY/RUB, SOX and RGBI; no live trade signals or instructions are implied.
