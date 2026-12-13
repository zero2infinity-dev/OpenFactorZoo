# Brief: OpenFactorZoo

- **Problem:** Investors still lean on famous stock-picking signals ("factors" such as value, momentum and low volatility) without knowing which ones still work, even though McLean and Pontiff (2016) found that returns on 97 of them fell by about half after the research was published.
- **User:** Everyday and technical investors who have heard of a factor and want to know, in plain English, whether it still holds up.
- **Core user stories:**
  1. As an investor, I can see every factor and its verdict on one scoreboard so that I know at a glance which still work.
  2. As an investor, I can open a factor's page and see its returns over time with the publication date marked so that I can compare before and after for myself.
  3. As an investor, I can read a plain-English verdict (alive, weakened or dead) so that I don't have to read the paper.
  4. As an investor, I can read how reliable each result is so that I know how far to trust it.
  5. As the owner, I can rebuild all the results from free data with one command so that they can be checked and kept up to date.
- **Done means:**
  - The home page lists about 50 well-known factors, each with its verdict.
  - Each factor page shows a returns chart with the publication date marked, average returns before and after that date, the verdict, the source paper and a reliability note. The chart labels which years are ready-made returns and which are our own rebuild.
  - One command rebuilds every factor and updates the site's numbers.
- **Non-negotiables:**
  - Free data only, with no paid academic databases (CRSP, Compustat). Free ready-made returns that others built from those databases are allowed.
  - Ready-made returns cover the years our own rebuild can't, mainly the period before publication. The SEC's free bulk company accounts only start in 2009, and 158 of Chen and Zimmermann's 212 factors were published before then.
  - Hosted locally for now. The aim is still a public site, so nothing should block that later.
  - Every result carries an honest reliability note, covering gaps such as missing delisted stocks.
  - Verdicts are written for everyday investors, not academics.
- **Optional (existing data to use):**
  - **Chen and Zimmermann's Open Source Asset Pricing (main source):** free monthly returns for 212 factors, through December 2025. Its `SignalDoc.csv` file lists each factor's paper, publication year and original test period. The licence is CC BY 4.0, so we can republish the numbers if we credit the authors and cite the paper. What sets this site apart is our own rebuild from free data and the plain-English verdicts.
  - **Ken French Data Library (second source):** free returns for common factors, some going back to 1926. The site carries a copyright notice and no reuse terms that we could find, so get permission or leave these numbers out before the site goes public.
- **Open questions for the spec:**
  1. **Verdict rule.** How big a fall in returns counts as weakened, and how big as dead? The same rule should apply to every factor.
  2. **Switching sources mid-chart.** Our rebuild won't exactly match the ready-made returns, so a switch between them could look like a factor fading. Suggested answer: base the verdict on one source for both periods, and compare the two sources over the years they share as part of the reliability note.
