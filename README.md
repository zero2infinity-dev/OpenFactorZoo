# OpenFactorZoo

Do famous stock-picking factors still work after their papers were published?

A factor is a rule for picking stocks, such as buying cheap companies or recent winners. This web app takes 50 well-known ones, compares what each earned before and after its paper came out, and gives a verdict in plain English.

| Verdict | Factors | Meaning | Examples |
| --- | --- | --- | --- |
| Alive | 15 | Still earning at least half of what it did | 6-month momentum, return on assets, book value vs price |
| Weakened | 11 | Still positive, but more than half has gone | Earnings vs price, low asset growth |
| Unclear | 10 | It looks alive, but luck could explain the result | 12-month momentum, return on equity |
| Dead | 14 | Little or nothing left | Small companies, low volatility, low accruals |

These use data to December 2025, before trading costs.

![The scoreboard: each factor with its returns before and after its paper, and a verdict](docs/images/scoreboard.png)

![The page for 6-month momentum: a chart of its returns since 1964, with the year its paper came out marked](docs/images/factor-page.png)

## What's in it

- **Scoreboard:** every factor with its verdict, which you can sort and filter.
- **Factor pages:** a chart with the publication date marked, the numbers before and after, and a note on how far to trust the result.
- **Compare:** 2 to 5 US stocks side by side, scored on the Alive factors we have rebuilt. The combined score hasn't been tested, so treat it as a tilt, not a prediction.
- **Method:** how the verdicts are worked out, and what they can't tell you.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node.js 22.

```bash
make setup
```

The SEC asks anyone who downloads its data for a name and contact email. Set yours in your shell:

```bash
export SEC_USER_AGENT="OpenFactorZoo you@example.com"
```

Then fetch the data:

```bash
make refresh
```

```bash
make scores
```

```bash
make dev
```

Open http://localhost:5173.

| Command | What it does | Time |
| --- | --- | --- |
| `make refresh` | Updates the factors and verdicts, and our own rebuild of 13 of them | About 5 minutes |
| `make scores` | Scores every stock at the latest prices, for the compare page | About 5 minutes |
| `make verify` | Runs every check: formatting, tests and browser tests | Under a minute |

Either data command takes about 3 minutes longer when it downloads the SEC's files (1.6 GB), at most once a week. Leave a couple of minutes between the two, or Yahoo may limit the downloads. The first `make verify` also needs a browser: `cd frontend && npx playwright install chromium`.

## Where the data comes from

- **Verdicts:** monthly returns from Chen and Zimmermann (2022), [Open Source Cross Sectional Asset Pricing](https://huggingface.co/datasets/OpenSourceAP/CrossSection), shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We calculated the verdicts from their data.
- **Our rebuild and the stock scores:** prices from Yahoo Finance, through the unofficial `yfinance`, and company accounts from the SEC. The rebuild checks the ready-made returns. It never decides a verdict.

**Known gaps:**
- Free prices leave out companies that failed or were delisted. We have none for about 55% of the larger companies since 2012, so trust the rebuild's ups and downs more than its average.
- Nearly a quarter of stocks have no market value, including Visa, Berkshire Hathaway and most foreign companies. Their value scores show "No data".
- Before the site goes public, check Yahoo's terms and whether publishing stock scores brings any financial-advice rules.

## How it's built

React (Vite, TypeScript), FastAPI and SQLite. The website only reads the database, and only the two data commands use the internet.

| Folder | What's there |
| --- | --- |
| `backend/app/` | The API, the verdict and scoring rules, and the data commands |
| `frontend/src/` | The pages |
| `docs/` | The [brief](docs/brief.md), the [spec](docs/spec.md) with every rule, and the [decisions](docs/adr/) behind it |
| `deploy/` | Scripts for hosting it, not used yet |

## License

The code is under the [MIT license](LICENSE). The data comes from others, under the terms above.

Research, not investment advice.
