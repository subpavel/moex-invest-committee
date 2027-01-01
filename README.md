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

## Two committees

| Long-term asset allocation | Swing research |
| --- | --- |
| Graham — margin of safety, credit and rates | Livermore — trends and invalidation |
| Buffett — quality, cash flows, opportunity cost | Wyckoff — price and volume |
| Dalio — scenario diversification | Soros — catalysts and reflexivity |

Each analyst sees the same input independently. An arbiter compares their reports; it is not a vote that mechanically guarantees correctness. Reference for the Graham/Buffett school: [Berkshire's 1992 letter](https://www.berkshirehathaway.com/letters/1992.html). Other roles are high-level analytical interpretations, not historical quotations.

### Portfolio

Only asset classes: fixed-rate and floating-rate OFZ, inflation-linked OFZ, fixed and floating corporate bonds rated A or above (including A− on the relevant scale), separate high-yield bonds (ВДО) with fixed and floating coupons, gold, first-tier equity, cash/money market, foreign-currency bonds. Enter allocation percentages totaling 100; concentration is computed deterministically. Provide bond rating distributions, durations, yields/spreads, inflation, forecasts, fiscal assumptions and dated source links in the context. High-yield (ВДО) is a separate user-defined allocation bucket, not an automatic rating cutoff; state the rating agency, date, spread, and classification rule and avoid double counting. No individual stock picks. The MVP **does not automatically fetch macro forecasts**; it asks reviewers to flag absent inputs. Sources to consult: [Bank of Russia](https://cbr.ru/), [Ministry of Finance](https://minfin.gov.ru/), [Rosstat](https://rosstat.gov.ru/).

### Swing

Synthetic sample by default. Optional MOEX ISS adapter fetches daily TQBR stock candles, uses a temporary MicexPassportCert cookie provided in the web form when available, and calculates recent price change and volume ratio. The certificate is not saved, logged, or passed to the LLM; no redistribution of raw data or derived analytics. It is not a verified live market feed: check timing and entitlements. Futures, other boards and real-time orderbooks are future adapters.

Read [MOEX ISS documentation](https://docshub.moex.com/docs/protocols/ISS/developer_guide/getting_started), [authentication](https://docshub.moex.com/docs/protocols/ISS/developer_guide/authentication) and the [market data policy](https://www.moex.com/en/datapolicy/). Non-display use can require additional permission. Only enable live ISS requests if your agreement allows this analysis and local processing. Do not publish licensed data, credentials or private portfolios in GitHub.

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

MVP limitations: only a local single-user server, text reports, no live subscription validation in CI, no market forecasts retrieved automatically, no P&L forecasts or backtest yet. Future: versioned evidence, paper-trading journal, dated snapshots, scenario stress tests, walk-forward evaluation, source adapters for macroeconomic data, ratings and news. This is research software, not investment advice.
