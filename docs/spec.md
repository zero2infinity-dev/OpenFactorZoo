# Spec: OpenFactorZoo

**Status:** Approved by the owner on 2026-12-13, including two later changes: the "last 15 years" figure and warning (AC-40), and the rebuild rules that came out of testing Yahoo's prices (AC-14, AC-20, AC-21, AC-23, AC-25 and AC-41). Changed again with their approval on 2026-12-14: rules for mistakes in the SEC's files (AC-42, AC-43, AC-44 and AC-45). On 2026-12-26: future dates and tiny total assets (AC-46 and AC-47). And on 2026-12-29: no old-price warning on market holidays (AC-39)  
Acceptance criteria below are the test source. Changing an approved spec needs re-approval.

## Scope
In:
- A read-only website, run locally with `make dev`, that scores 50 well-known factors. No login.
- A verdict for every factor, worked out from Chen and Zimmermann's ready-made returns (release 2026.10, data to December 2025).
- Our own rebuild of 13 of the 50 factors from free prices and SEC accounts, from January 2013, shown as a cross-check.
- A compare page that scores 2 to 5 US stocks against each other at the latest prices, using only factors that are still Alive.
- Two commands: `make refresh` updates the factors and verdicts, and `make scores` updates the stock scores.

Out of v1:
- Rebuilding the other 37 factors. All 50 were picked so that prices, trading volume and company accounts should be enough to rebuild them, so more can be added in later slices.
- Ken French's data. Chen and Zimmermann cover all 50 factors, and we found no reuse terms for French's numbers.
- Buy or sell calls, price targets, whole portfolios, and scores for funds or non-US stocks.
- Public hosting, trading costs, risk-adjusted returns and email alerts.

**Differs from the brief:** the brief asks for all 50 factors to be rebuilt. v1 rebuilds 13, to prove the method before repeating it for the other 37. The verdicts don't depend on the rebuild, but the compare page does. The compare page isn't in the brief; the owner asked for it on 2026-12-13.

## How a verdict is worked out
Each factor's return is the monthly return, in percent, from buying the stocks it favours and betting against the ones it doesn't, before trading costs.

- **Before:** January of the paper's `SampleStartYear` to December of its publication year. The source gives only the year, not the month.
- **After:** January of the following year to the latest month.
- **Kept:** the average "after" return divided by the average "before" return.
- **Likely range:** the average "after" return, plus or minus two standard errors. A standard error is the standard deviation of the monthly returns divided by the square root of the number of months.
- **Last 15 years:** the average return over the 15 years up to the latest month. It is only worked out if the paper came out at least 15 years before that month, so it never includes months from before the paper.

Check the rows in order. The first match wins, using unrounded numbers.

| Verdict | Rule | Plain meaning |
| --- | --- | --- |
| Dead | Kept is below 25% | Little or nothing left |
| Weakened | Kept is 25% or more, but below 50% | Still positive, but more than half has gone |
| Alive | Kept is 50% or more, and the average "after" return is at least two standard errors above zero | Still earning at least half of what it did |
| Unclear | Everything else | It looks alive, but luck could explain the result |

The verdict uses one source for both periods, so a change of data can't look like a factor fading.

**Faded factors:** "after" covers every year since the paper, so a factor can be Alive on the strength of its early years alone. If an Alive factor's last-15-years average is below half of its "before" average, its page shows a warning. Half is the same line that Alive uses. The warning never changes the verdict. The verdict's cut-offs were set before we saw any results, and moving them to fit what we found would make them worth less.

**How reliable the result is:** one grade per factor, plus a written note.

| Grade | Rule |
| --- | --- |
| Low | Chen and Zimmermann rate their copy of the paper below `1_good`, or our rebuild's correlation with their returns is below 0.5 |
| High | Rated `1_good`, our rebuild's correlation is 0.8 or more, and the two averages agree |
| Medium | Everything else, including good copies we haven't rebuilt yet |

Both comparisons use the months the two sets of returns share. The averages agree if the average monthly gap between them is within two standard errors of zero.

## Our rebuild
- **Stocks:** Common stocks listed today on NYSE, Nasdaq or NYSE American. Like Chen and Zimmermann's data, this includes foreign companies that list their shares directly, but not depositary receipts. Funds, units, warrants, preferred shares, notes and bonds are left out too, judging by name.
- **Prices and volume:** Yahoo Finance, through `yfinance`. It has no reliable history for delisted companies. If fewer than 90% of the stocks come back, the download counts as failed.
- **Wrong prices:** a monthly gain above 300% counts as 300%. Some of Yahoo's prices are plainly wrong, including one gain of 2,499,900% in a month. Any limit from 200% to 1,000% gave much the same correlations in the trial, so 300% is a judgement.
- **Accounts:** the SEC's bulk company facts file. A figure counts only from the day after it was filed.
- **Building the portfolios:** weighting, cut-off, holding period, start month and price filter come from that factor's row in `SignalDoc.csv`. A blank cut-off means the top and bottom 20%, which is the default in Chen and Zimmermann's code.
- **Share counts:** `RealizedVol`, `MaxRet` and `GP` weight stocks by company size, so they need share counts from the SEC's accounts. Yahoo's mostly start in late 2015.
- **Wrong share counts:** some companies filed counts 1,000 or 1,000,000 times too big. We ignore any count more than 30 times above or below the company's usual one, which is the middle one from its reports over the past 36 months. A typo smaller than that gets through.
- **Foreign companies' share counts:** we ignore the counts in 20-F and 6-K reports. Many of these companies trade here as receipts worth several shares each, so their counts don't go with Yahoo's prices.
- **Impossible company values:** we ignore a company value above 50 times its total assets, or with no total assets to check it against. The second part drops some large Canadian companies, about 3% of all market value. We also ignore any value below $1 million, which is too small for a company listed on these exchanges. It mostly means the share count is out of date after a merger or a large reverse split.
- **Future dates:** we ignore a dollar figure for a period that ends after its report was filed, because it must be a mistake. One company's report in May gave an income for the year to December.
- **Tiny total assets:** `GP`, `roaq`, `AssetGrowth` and `Accruals` divide by total assets, and we never use a total below $1 million for that. Those mostly come from shell companies and new listings, where a small profit or loss can look like thousands of percent. This applies to stock scores too. The limit is the same as for company values, and is a judgement.
- **Dates:** January 2013 to the last month of the ready-made returns. Smaller companies only began filing machine-readable accounts in 2011, and several factors need two years of them.

**What it can't show.** Companies that failed or were delisted are missing, so our average returns aren't reliable. In the trial, our 12-month momentum had a correlation of 0.92 with theirs, but averaged 0.27% a month against their 1.48%. That is why the rebuild never decides a verdict.

The signals follow Chen and Zimmermann's code. Where the wording in `SignalDoc.csv` differs, as it does for `Accruals`, the code wins. All changes are over one year unless stated.

| Factor | Signal | Buys |
| --- | --- | --- |
| `Mom12m` | Return over the past 12 months, skipping the latest month | High |
| `Mom6m` | Return over the past 6 months, skipping the latest month | High |
| `STreversal` | Last month's return | Low |
| `RealizedVol` | Standard deviation of last month's daily returns, with at least 15 trading days | Low |
| `MaxRet` | Highest daily return last month | Low |
| `Size` | Share price × shares outstanding | Low |
| `BMdec` | (Shareholders' equity + deferred taxes − preferred stock) ÷ market value at the latest December | High |
| `SP` | Yearly sales ÷ market value | High |
| `GP` | (Revenue − cost of goods sold) ÷ total assets, leaving out financial companies | High |
| `roaq` | Quarterly net income ÷ total assets one quarter earlier. Fourth-quarter income is the full year minus the first three quarters | High |
| `AssetGrowth` | One-year growth in total assets | Low |
| `Accruals` | [(Change in current assets − change in cash) − (change in current liabilities − change in short-term debt − change in taxes payable) − depreciation] ÷ average total assets | Low |
| `ShareIss1Y` | Growth in split-adjusted shares from 18 months ago to 6 months ago | Low |

## Comparing stocks
The verdicts come from ready-made portfolio returns, which say nothing about single stocks. Scoring a stock needs our own rebuild, because that works out each stock's number on each factor.

**Which factors count.** A factor is used only if its verdict is Alive, we have rebuilt it, and its reliability grade isn't Low. The list updates itself when verdicts or grades change. On the trial verdicts it would be these seven, as long as our rebuilds match well enough:

| Group | Factors | Kept | Trial share of the combined score |
| --- | --- | --- | --- |
| Value | `BMdec`, `SP` | 63%, 85% | 18% |
| Momentum | `Mom6m` | 156% | 24% |
| Reversal and season | `STreversal` | 50% | 12% |
| Quality | `GP`, `roaq` | 287%, 94% | 23% |
| Share and debt issuance | `ShareIss1Y` | 131% | 24% |

Low volatility isn't scored, because its verdict is Dead.

**Score on one factor.** The percentage of all other scored US stocks that this stock beats on that factor, from 0 to 100, with ties counting as half. "Beats" follows the "Buys" column above, so a low figure wins where the factor buys low.

**Combined score.** The weighted average of the factor scores, from 0 to 100, where 50 is a middling stock.
- A factor's weight is its "kept" figure, counted as 100% at most. Without that limit, `GP` alone would be a third of the score.
- That weight is divided by the number of factors used from the same group, so two value factors don't count twice.
- Only factors that every chosen stock has data for are used. At least three groups are needed, or no combined score is shown.

**Prices.** `make scores` prices every stock on the same day, the latest one available, then ranks them all. Pricing only the chosen stocks when the page opens would compare today's price with everyone else's older one. Run during market hours, it uses the day's price so far. It also downloads the SEC accounts again if our copy is more than 7 days old.

**Differences from the factors we tested.** `BMdec` uses the market value at the latest price, where the paper uses last December's. Momentum and reversal count back from the price date, not the end of a month. Both are needed to score stocks at today's prices.

**Old accounts.** Yearly figures count as missing if their period ended more than 18 months before the price date, and quarterly figures if it ended more than 6 months before.

## Data model
| Table | Column | Type | Notes |
| --- | --- | --- | --- |
| factors | slug | TEXT PK | Chen and Zimmermann's acronym, e.g. `Mom12m` |
| factors | name, group_name, summary | TEXT NOT NULL | plain English, from our catalogue file |
| factors | caveat | TEXT | optional extra warning |
| factors | authors, journal | TEXT NOT NULL | from `SignalDoc.csv` |
| factors | pub_year, sample_start_year | INTEGER NOT NULL | from `SignalDoc.csv` |
| factors | copy_quality | TEXT NOT NULL | `Signal Rep Quality` from `SignalDoc.csv` |
| returns | slug, source, month | TEXT, PK together | source is `ready_made` or `rebuild`; month is `YYYY-MM` |
| returns | ret_pct | REAL NOT NULL | 1.5 means 1.5% |
| results | slug | TEXT PK | one row per factor |
| results | before_avg, after_avg, after_low, after_high, kept | REAL NOT NULL | percent a month; `kept` is a fraction |
| results | before_months, after_months | INTEGER NOT NULL | |
| results | verdict, reliability | TEXT NOT NULL | lower case |
| results | rebuild_corr, missing_pct | REAL | NULL if not rebuilt; `missing_pct` is also NULL for price-only factors |
| refreshes | id, finished_at, data_release, data_through | INTEGER PK, then TEXT | one row per successful refresh, time in UTC |
| stocks | ticker | TEXT PK | one row per scored stock |
| stocks | company | TEXT NOT NULL | |
| stocks | price | REAL NOT NULL | US dollars, at the price date |
| stocks | market_value | REAL | US dollars, at the price date; NULL if the rules above leave the company without one |
| scores | ticker, slug | TEXT, PK together | |
| scores | raw_value, score | REAL NOT NULL | `score` is 0 to 100; a stock with no data has no row |
| score_runs | id, finished_at, price_date | INTEGER PK, then TEXT | one row per successful `make scores` |

Each `make scores` replaces `stocks` and `scores` completely.

The 50 factors, with names, groups, summaries and caveats, live in `backend/app/catalogue.csv`, which is checked in.

## API
| Method + path | Request | Response | Errors |
| --- | --- | --- | --- |
| GET /api/factors | | 200, `{data_through, refreshed_at, factors: [...]}`; both dates are null and the list is empty before the first refresh | |
| GET /api/factors/{slug} | | 200, the factor, its result, its verdict sentence, its last-15-years average and faded warning (null if there isn't one), its reliability note and its monthly returns by source | 404 unknown slug |
| GET /api/compare?tickers=AAPL,MSFT | 2 to 5 tickers | 200, `{price_date, stale, factors: [...], stocks: [...]}`: each factor with its weight and whether it was used; each stock with its price, raw values, scores, combined score (null if there isn't one) and `too_close` | 422 wrong number of tickers, or any we don't score, naming them; 409 no scores yet |

Each factor in the list has: `slug, name, group, pub_year, before_avg, after_avg, kept, verdict, reliability`.

Nothing on the website changes data or calls an outside service. Only `make refresh` and `make scores` do.

## UI
1. **Scoreboard (`/`).** A count for each verdict, which also works as a filter, above a table: factor, group, paper year, before, after, kept, verdict, reliability. It opens with Alive first, then Weakened, Unclear and Dead, with the highest "kept" first within each.
2. **Factor page (`/factor/<slug>`).** Name, one-line explanation and verdict sentence, with any warning or caveat directly below. Then a chart of the running total of monthly returns, where a flat line means the factor stopped earning. Then the before and after numbers, the reliability note and the paper.
3. **Method page (`/method`).** How verdicts and grades work, how the 50 were picked, and what the site can't tell you.
4. **Compare page (`/compare?tickers=AAPL,MSFT`).** A box for 2 to 5 tickers. Below it, one column per stock: company, price, combined score, then a row per factor, grouped, with the stock's figure, its score and the factor's share of the total. Under the table: the factors left out and why, and the warnings in AC-38.

The scoreboard, method and compare pages link to each other at the top of every page.

Every page has a footer with the data credit and "Research, not investment advice."

## Acceptance criteria
**Data and verdicts**
- **AC-1** The catalogue has exactly 50 factors with unique slugs, and each has a name, group and summary.
- **AC-2** Given a paper with a sample starting in 1965 and published in 1993, then "before" covers January 1965 to December 1993 and "after" starts in January 1994. Earlier months are ignored.
- **AC-3** Given a "before" average of 1.00, then: kept 0.2499 is Dead; 0.25 is Weakened; 0.4999 is Weakened; 0.50 at exactly two standard errors above zero is Alive; 0.50 at 1.99 standard errors is Unclear; a negative "after" average is Dead.
- **AC-4** Given the source files, when I run `make refresh`, then all 50 factors have returns and a verdict. Running it again leaves the same factors, returns and results, with no duplicates.
- **AC-5** Given a failed download, or a catalogue factor missing from the source, when I run `make refresh`, then it exits with an error naming the file or factor, and the previous results are unchanged.

**Scoreboard**
- **AC-6** In the browser, the scoreboard lists every factor with its group, paper year, before, after, kept, verdict and reliability, in the default order above, and shows the latest month of data.
- **AC-7** Before the first refresh, the scoreboard shows "No results yet. Run make refresh."
- **AC-8** Clicking a column heading sorts by that column, and clicking again reverses it. Clicking a verdict count shows only those factors, and clicking it again shows all.
- **AC-9** On a 375-pixel-wide screen, each factor's name and verdict are visible without scrolling sideways.

**Factor page**
- **AC-10** Clicking a factor opens `/factor/<slug>`. Reloading that address shows the same page. An unknown slug returns 404 from the API and shows "Factor not found" with a link to the scoreboard.
- **AC-11** The chart shows the running total of monthly returns, with a vertical line labelled "Published <year>" between that December and the following January.
- **AC-12** The page shows the before and after averages, the number of months in each, the likely range and "kept". "Kept" is rounded down to a whole percent, so 24.8% shows as 24%. If the "after" average is zero or less, it shows "Lost money" instead.
- **AC-13** The page shows a sentence for its verdict, with the publication year and the before and after averages filled in. Each of the four verdicts has its own wording. The paper's authors, year and journal are shown.

**Trust**
- **AC-14** Grades follow the table above: a copy rated `2_fair` is Low whatever the correlation; a `1_good` copy is Medium with no rebuild, Low at 0.49, Medium at 0.50, Medium at 0.79, High at 0.80 if the two averages agree, and Medium at 0.80 if they don't.
- **AC-15** Every factor page has a reliability note saying that returns are before trading costs, that only the publication year is known, and whether we have rebuilt the factor.
- **AC-16** Every factor in the "Low risk" group also shows this caveat: "The case for this factor is lower risk, not only higher returns. This verdict only tests returns."
- **AC-17** The method page states the verdict and grade rules, that about 1 in 50 truly dead factors could still clear the two-standard-error test by luck, how the 50 were picked, that the picks lean towards survivors, and which famous factors were left out and why.
- **AC-18** Every page's footer credits Chen and Zimmermann (2022), links to their data and the CC BY 4.0 licence, says we calculated the verdicts from their data, and shows "Research, not investment advice."
- **AC-40** A factor page shows the average return over the last 15 years. It leaves this out if the paper came out less than 15 years before the latest month. If an Alive factor's last-15-years average is below half of its "before" average, the page warns that it has faded, giving both averages. At exactly half there is no warning. No other verdict shows the warning, and the warning never changes a verdict. The method page explains this rule.

**Our rebuild**
- **AC-19** Stocks held in a month are chosen only from prices up to the end of the month before. Changing a price during the month never changes which stocks are held that month.
- **AC-20** Given a small set of made-up prices, the rebuilt monthly returns for `Mom12m`, `Mom6m` and `STreversal` match hand-worked answers to within 0.01 percentage points.
- **AC-21** A rebuilt factor's page shows our rebuild as a second, labelled line from its first month, plus its correlation with the ready-made returns, and both averages, over the months they share. It explains that failed and delisted companies are missing. Other pages say "Not rebuilt yet".
- **AC-22** Adding, changing or removing a rebuild never changes a verdict.
- **AC-23** If the price source fails, or returns fewer than 90% of the stocks, `make refresh` still saves the new ready-made results, keeps the last good rebuild, says what failed and exits with an error.
- **AC-24** An accounting figure is never used on or before the day it was filed. If a company later restates a figure, earlier months keep using the original.
- **AC-25** Given a small set of made-up accounts and prices, the rebuilt returns for `Size`, `BMdec`, `SP`, `GP`, `roaq`, `AssetGrowth`, `Accruals`, `ShareIss1Y`, `RealizedVol` and `MaxRet` match hand-worked answers to within 0.01 percentage points.
- **AC-26** The page of each rebuilt factor that uses company accounts shows the percentage of companies we have no prices for. It counts companies whose annual report gave a public float of at least $75 million in any year since 2012.
- **AC-27** If `SEC_USER_AGENT` isn't set, `make refresh` doesn't contact the SEC. It says what to set, then handles the accounting rebuild as a failed source, as in AC-23.
- **AC-41** In our rebuild, a monthly gain above 300% counts as 300%, both when choosing stocks and when adding up returns.
- **AC-42** A share count more than 30 times above or below the company's usual one is never used, and neither is any count from a 20-F or 6-K report.
- **AC-43** A company worth more than 50 times its total assets, or with no total assets to check against, has no market value that month, so anything that needs one leaves it out.
- **AC-44** Funds, bonds and depositary receipts are left out by name, while companies with similar names stay in.
- **AC-45** A company value below $1 million is never used, in our rebuild or in stock scores. A value of exactly $1 million is.
- **AC-46** A dollar figure for a period that ends after its report was filed is never used.
- **AC-47** Total assets below $1 million are never used to work out return on assets, gross profitability, asset growth or accruals. Exactly $1 million is.

**Comparing stocks**
- **AC-28** `make scores` uses only factors that are Alive, rebuilt and not graded Low. If a factor's verdict changes from Alive to Weakened, the next run leaves it out.
- **AC-29** Every score in a run uses the same price date. A stock with no price on that date isn't scored.
- **AC-30** If a download fails, or fewer than 90% of the stocks have a price on the latest date, `make scores` exits with an error saying what failed, and the previous scores are unchanged.
- **AC-31** Given five stocks with different values on a factor, their scores from best to worst are 100, 75, 50, 25 and 0. For a factor that buys low, the lowest value scores 100. If two stocks tie for best among the five, both score 87.5.
- **AC-32** Given two Value factors with kept 0.60 and 0.80, a Momentum factor with kept 1.50 and a Quality factor with kept 0.50, the weights are 0.30, 0.40, 1.00 and 0.50. A stock scoring 90, 70, 40 and 60 on them gets a combined score of 57, and one scoring 20, 30, 80 and 20 gets 49.
- **AC-33** If one chosen stock has no data for a factor, its cell shows "No data" and that factor is left out of every chosen stock's combined score. If the factors left cover fewer than three groups, the page shows "Not enough shared data for a combined score" and still shows the factor scores.
- **AC-34** If a stock's price doubles and nothing else changes, its `BMdec` and `SP` figures halve, and its `GP` and `roaq` figures stay the same.
- **AC-35** Tickers work in any case, `BRK.B` and `BRK-B` are the same stock, and repeats are ignored. Fewer than two, more than five, or any ticker we don't score gives a 422 and a message on the page naming the problem. Before the first run, the page shows "No scores yet. Run make scores."
- **AC-36** In the browser, entering two tickers shows them side by side with their prices, the price date, factor scores and combined scores. Reloading the address, or sharing it, shows the same comparison.
- **AC-37** Stocks are ordered by combined score, highest first. Any stock less than 10 points behind the highest is marked "Too close to call", using unrounded scores. The page never calls a stock a winner, a buy or a sell.
- **AC-38** The compare page always shows: "This is a tilt, not a prediction. Factors work on average across many stocks over many years, and any one stock can do the opposite. We have not tested this combined score." It also lists the two differences from the tested factors.
- **AC-39** If a trading day in New York has started since the price date, the page shows "These are not today's prices. Run make scores to update." Weekends and the New York Stock Exchange's regular holidays aren't trading days, so Friday's prices show no warning on Saturday, Sunday or a holiday Monday.

## Open questions
None block T1. Each has a default that will be built unless the owner says otherwise.

1. **12-month momentum comes out as Unclear.** It kept 81% of its return but sits 1.97 standard errors above zero, just short of 2. Default: keep the cut-off at 2, because it was set before seeing any results. Lowering it to 1.65 would turn four factors from Unclear to Alive: `Mom12m`, `LRreversal`, `DolVol` and `RoE`.
2. **The list of 50.** The picks were made by hand, with the results in view. They are 30% Alive, against 20% of all 138 factors that met the same tests. Default: keep the list and say so on the method page (AC-17).
3. **Yahoo prices.** `yfinance` is unofficial and could break. Default: fine for local use; check Yahoo's terms before the site goes public (ADR-002).
4. **SEC contact details.** The SEC asks automated tools to identify themselves with a contact email. The owner needs to choose one and set `SEC_USER_AGENT` before T5.
5. **The combined score is untested.** Each factor was tested alone, not this mix. Default: say so on the page (AC-38). A good next step after v1 is to measure, on our 2013 to 2025 rebuild, how often the higher-scoring stock of a pair went on to do better. That would flatter the score a little, because the factors were picked using the same years.
6. **"Too close to call" at 10 points.** This is a judgement, not a measured margin of error. Default: 10, until the test in question 5 gives a better number.

## Appendix: the 50 factors and trial verdicts
Trial run on 2026-12-13 with release 2026.10 and the rules above: 15 Alive, 11 Weakened, 10 Unclear, 14 Dead. Before and after are average percent a month. Use this table to check T1's output; the app must calculate its own results.

To qualify, a factor had to use only prices, trading volume or company accounts, and its "before" average had to be at least two standard errors above zero. From the 138 that passed, the list favours well-known factors and avoids near-duplicates.

Famous factors left out because their "before" return was too weak in this data: 52-week high (1.35 standard errors), CAPM beta (1.11), operating cash flow to price (0.78) and Frazzini and Pedersen's "betting against beta" (0.08).

| Group | Slug | Plain name | Paper year | Before | After | Kept | Trial verdict | v1 rebuild |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Value | `BMdec` | Book value vs price | 1992 | 0.93 | 0.59 | 63% | Alive | yes |
| Value | `EP` | Earnings vs price | 1977 | 0.47 | 0.22 | 45% | Weakened |  |
| Value | `CF` | Cash flow vs price | 1994 | 0.62 | 0.34 | 54% | Unclear |  |
| Value | `SP` | Sales vs price | 1996 | 0.95 | 0.81 | 85% | Alive | yes |
| Value | `EntMult` | Low enterprise multiple | 2011 | 0.81 | 0.24 | 29% | Weakened |  |
| Value | `EquityDuration` | Short equity duration | 2004 | 0.73 | -0.05 | lost money | Dead |  |
| Value | `PayoutYield` | Payout yield | 2007 | 0.58 | 0.26 | 44% | Weakened |  |
| Value | `NetPayoutYield` | Net payout yield | 2007 | 0.63 | 0.72 | 113% | Alive |  |
| Momentum | `Mom12m` | 12-month momentum | 1993 | 1.10 | 0.90 | 81% | Unclear | yes |
| Momentum | `Mom6m` | 6-month momentum | 1993 | 0.70 | 1.09 | 156% | Alive | yes |
| Momentum | `IndMom` | Industry momentum | 1999 | 0.36 | 0.35 | 96% | Unclear |  |
| Momentum | `ResidualMomentum` | Residual momentum | 2011 | 0.98 | 0.30 | 31% | Weakened |  |
| Momentum | `IntMom` | Intermediate momentum | 2012 | 1.26 | 0.58 | 46% | Weakened |  |
| Momentum | `TrendFactor` | Trend factor | 2016 | 1.70 | 0.42 | 24% | Dead |  |
| Reversal and season | `STreversal` | Short-term reversal | 1990 | 2.97 | 1.50 | 50% | Alive | yes |
| Reversal and season | `LRreversal` | Long-term reversal | 1985 | 0.71 | 0.46 | 63% | Unclear |  |
| Reversal and season | `MomSeasonShort` | Same month last year | 2008 | 1.10 | 0.11 | 9% | Dead |  |
| Reversal and season | `MomSeason` | Same month, years 2 to 5 | 2008 | 0.80 | -0.09 | lost money | Dead |  |
| Low risk | `RealizedVol` | Low volatility | 2006 | 0.80 | -0.07 | lost money | Dead | yes |
| Low risk | `IdioVol3F` | Low stock-specific volatility | 2006 | 0.85 | 0.24 | 28% | Weakened |  |
| Low risk | `MaxRet` | Avoiding lottery stocks | 2011 | 0.80 | 0.10 | 13% | Dead | yes |
| Low risk | `ReturnSkew` | Low skewness | 2015 | 0.42 | 0.28 | 65% | Unclear |  |
| Size and trading | `Size` | Small companies | 1981 | 0.56 | 0.05 | 8% | Dead | yes |
| Size and trading | `Illiquidity` | Hard-to-trade stocks | 2002 | 0.33 | 0.05 | 13% | Dead |  |
| Size and trading | `DolVol` | Low dollar volume | 1998 | 0.73 | 0.38 | 51% | Unclear |  |
| Size and trading | `ShareVol` | Low share turnover | 1998 | 0.63 | 0.08 | 12% | Dead |  |
| Size and trading | `zerotrade12M` | Days with no trades | 2006 | 0.58 | 0.13 | 21% | Dead |  |
| Quality | `GP` | Gross profitability | 2013 | 0.31 | 0.89 | 287% | Alive | yes |
| Quality | `OperProf` | Operating profitability | 2006 | 0.73 | 0.34 | 46% | Weakened |  |
| Quality | `CBOperProf` | Cash-based profitability | 2016 | 0.49 | 0.54 | 108% | Unclear |  |
| Quality | `RoE` | Return on equity | 1996 | 0.36 | 0.34 | 94% | Unclear |  |
| Quality | `roaq` | Return on assets | 2010 | 1.42 | 1.35 | 94% | Alive | yes |
| Quality | `PS` | Piotroski F-score | 2000 | 1.00 | 0.56 | 55% | Unclear |  |
| Quality | `MS` | Mohanram G-score | 2005 | 0.94 | 0.59 | 62% | Alive |  |
| Quality | `OScore` | Low bankruptcy risk (O-score) | 1998 | 1.10 | 0.98 | 89% | Alive |  |
| Investment | `AssetGrowth` | Low asset growth | 2008 | 1.28 | 0.49 | 38% | Weakened | yes |
| Investment | `grcapx` | Low capital spending growth | 2006 | 0.50 | 0.21 | 41% | Weakened |  |
| Investment | `ChInv` | Low inventory growth | 2002 | 0.82 | 0.20 | 24% | Dead |  |
| Investment | `InvestPPEInv` | Low plant and inventory growth | 2008 | 0.71 | 0.19 | 26% | Weakened |  |
| Investment | `NOA` | Low net operating assets | 2004 | 1.12 | 0.03 | 2% | Dead |  |
| Accruals | `Accruals` | Low accruals | 1996 | 0.67 | 0.09 | 13% | Dead | yes |
| Share and debt issuance | `ShareIss1Y` | Low share issuance | 2008 | 0.71 | 0.94 | 131% | Alive | yes |
| Share and debt issuance | `CompEquIss` | Low composite share issuance | 2006 | 0.26 | 0.31 | 118% | Alive |  |
| Share and debt issuance | `NetDebtFinance` | Low net borrowing | 2006 | 0.78 | 0.41 | 52% | Alive |  |
| Share and debt issuance | `XFIN` | Low outside financing | 2006 | 1.09 | 1.23 | 112% | Alive |  |
| Earnings news | `EarningsSurprise` | Earnings surprise | 1984 | 1.05 | 0.41 | 39% | Weakened |  |
| Earnings news | `RevenueSurprise` | Revenue surprise | 2006 | 0.72 | 0.37 | 52% | Alive |  |
| Earnings news | `AnnouncementReturn` | Earnings-day reaction | 1996 | 1.17 | 0.80 | 68% | Alive |  |
| Other | `RD` | R&D spending vs price | 2001 | 1.35 | 0.20 | 14% | Dead |  |
| Other | `Leverage` | High market leverage | 1988 | 0.50 | 0.28 | 55% | Unclear |  |
