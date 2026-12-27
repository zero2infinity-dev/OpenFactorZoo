export default function Method() {
  return (
    <>
      <h1>Method</h1>
      <p>
        A factor is a rule for picking stocks, such as buying cheap companies or recent winners.
        Each one here was made famous by a published paper. We compare how much it earned before and
        after that paper came out.
      </p>

      <h2>How a verdict is worked out</h2>
      <p>
        A factor's return is what you'd earn each month from buying the stocks it favours and
        betting against the ones it doesn't, before trading costs.
      </p>
      <ul>
        <li>
          <strong>Before</strong> runs from the first year the paper studied to the end of the year
          it came out.
        </li>
        <li>
          <strong>After</strong> runs from the following January to the latest month.
        </li>
        <li>
          <strong>Kept</strong> is the average after return divided by the average before return.
        </li>
      </ul>
      <p>The first rule that fits decides the verdict:</p>
      <ul className="plain">
        <li className="verdict dead">
          <strong>Dead</strong>: kept is below 25%. Little or nothing is left.
        </li>
        <li className="verdict weakened">
          <strong>Weakened</strong>: kept is 25% or more, but below 50%. It still earns something,
          but more than half has gone.
        </li>
        <li className="verdict alive">
          <strong>Alive</strong>: kept is 50% or more, and the average after return is at least two
          standard errors above zero, so luck is an unlikely explanation.
        </li>
        <li className="verdict unclear">
          <strong>Unclear</strong>: everything else. It looks alive, but luck could explain the
          result.
        </li>
      </ul>
      <p>
        A standard error measures how far an average could be off by chance. Even so, about 1 in 50
        truly dead factors could still clear the two-standard-error test by luck.
      </p>

      <h2>Factors that have faded</h2>
      <p>
        The after return counts every year since the paper, so a factor can be Alive because of its
        early years alone. We also average the last 15 years, for papers that are at least that old.
        If that average is below half of the before return, the factor's page warns that it has
        faded. The warning never changes the verdict.
      </p>

      <h2>How reliable each result is</h2>
      <p>
        We use returns that Andrew Chen and Tom Zimmermann rebuilt from the original papers. We are
        also rebuilding some factors ourselves from free data, to check them. Both the correlation
        and the averages below use the months the two sets of returns share.
      </p>
      <ul>
        <li>
          <strong>Low</strong>: they rate their copy of the paper below good, or the correlation
          between our rebuild and their returns is below 0.5.
        </li>
        <li>
          <strong>High</strong>: they rate their copy good, the correlation with our rebuild is 0.8
          or more, and the two averages are close enough that the gap could be chance.
        </li>
        <li>
          <strong>Medium</strong>: everything else, including good copies we haven't rebuilt yet.
        </li>
      </ul>

      <h2>What our rebuild can't show</h2>
      <p>
        It covers stocks listed today, from January 2013, with prices from Yahoo Finance and
        accounts from SEC filings. Companies that failed or were delisted are missing, so our
        average returns aren't reliable. That is why the rebuild never decides a verdict.
      </p>
      <p>
        For factors that use accounts, the factor's page says how many companies are missing. It
        counts those whose annual report gave at least $75 million of shares in public hands in any
        year since 2012. A figure from the accounts counts only from the day after it was filed.
      </p>
      <p>
        Some of Yahoo's prices are plainly wrong, so we count any monthly gain above 300% as 300%.
        That figure is a judgement. It barely affects the correlations, but it does change our
        averages.
      </p>
      <p>
        Some SEC filings are wrong too, such as share counts 1,000 times too big. We ignore a count
        more than 30 times above or below what the company usually reports. We also ignore any
        company value above 50 times its total assets, or with no total assets to check it against,
        and any below $1 million. Factors that divide by total assets leave out companies with less
        than $1 million of them. Those limits are judgements as well. Dollar figures for a period
        that ended after the report was filed don't count either.
      </p>

      <h2>How the 50 were picked</h2>
      <p>
        Chen and Zimmermann cover 212 factors. We kept the 138 that need only prices, trading volume
        or company accounts, and whose before return was at least two standard errors above zero.
        From those we picked 50 by hand, favouring well-known factors and avoiding near-duplicates.
      </p>
      <p>
        We could see the results while picking, and the list leans towards survivors. When we picked
        them, 30% of the 50 were Alive, against 20% of the 138.
      </p>

      <h2>Famous factors left out</h2>
      <p>
        Four well-known factors had a before return too weak to test in this data. Each needed to be
        at least two standard errors above zero.
      </p>
      <table className="numbers">
        <thead>
          <tr>
            <th>Factor</th>
            <th className="number">Standard errors above zero</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>52-week high</td>
            <td className="number">1.35</td>
          </tr>
          <tr>
            <td>CAPM beta</td>
            <td className="number">1.11</td>
          </tr>
          <tr>
            <td>Operating cash flow vs price</td>
            <td className="number">0.78</td>
          </tr>
          <tr>
            <td>Betting against beta (Frazzini and Pedersen)</td>
            <td className="number">0.08</td>
          </tr>
        </tbody>
      </table>

      <h2>What this site can't tell you</h2>
      <ul>
        <li>
          What you would really have earned. Trading costs aren't included, and factors that trade
          often, or trade small companies, lose more to them.
        </li>
        <li>
          The exact month a paper came out. We only know the year, and many papers circulated as
          drafts before that.
        </li>
        <li>Whether a factor will work in future, or what any single stock will do.</li>
      </ul>
    </>
  );
}
