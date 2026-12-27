import { useEffect, useState, type FormEvent } from "react";
import { getComparison, type Comparison, type ScoredFactor, type ScoredStock } from "./api";
import { dayName, figure, price } from "./format";

const split = (text: string) => text.split(/[\s,]+/).filter(Boolean);

export default function Compare() {
  const asked = new URLSearchParams(window.location.search).get("tickers");
  const [comparison, setComparison] = useState<Comparison>();
  const [problem, setProblem] = useState<string>();

  useEffect(() => {
    getComparison(asked ?? "")
      .then((answer) => {
        if (!("problem" in answer)) setComparison(answer);
        // Someone who hasn't asked for any tickers yet has done nothing wrong.
        else if (asked !== null || !answer.scored) setProblem(answer.problem);
      })
      .catch(() => setProblem("Couldn't load the comparison. Try again."));
  }, [asked]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = String(new FormData(event.currentTarget).get("tickers"));
    const tickers = split(typed.toUpperCase()).map(encodeURIComponent).join(",");
    window.location.assign(`/compare?tickers=${tickers}`);
  }

  return (
    <>
      <h1>Compare stocks</h1>
      <p>
        See how 2 to 5 US stocks score on the factors that are still Alive. A score is the
        percentage of other US stocks that a stock beats on that factor.
      </p>
      <form className="tickers" onSubmit={submit}>
        <label htmlFor="tickers">Tickers</label>
        <input
          id="tickers"
          name="tickers"
          placeholder="AAPL, MSFT"
          defaultValue={split(asked ?? "").join(", ")}
          autoCapitalize="characters"
          autoComplete="off"
          spellCheck={false}
        />
        <button>Compare</button>
      </form>
      {problem && <p role="alert">{problem}</p>}
      {comparison && <Scores comparison={comparison} />}

      <h2>What this can't tell you</h2>
      <p className="notice">
        This is a tilt, not a prediction. Factors work on average across many stocks over many
        years, and any one stock can do the opposite. We have not tested this combined score.
      </p>
      <p>Two things differ from the factors we tested, so that stocks are scored at one price:</p>
      <ul>
        <li>
          Book value vs price uses the market value at the latest price, where the paper used last
          December's.
        </li>
        <li>
          Momentum and reversal count back from the price date, where the papers counted from the
          end of a month.
        </li>
      </ul>
    </>
  );
}

function Scores({
  comparison: { price_date, stale, factors, stocks },
}: {
  comparison: Comparison;
}) {
  const scored = factors.filter((f) => stocks.some((s) => f.slug in s.scores));
  const groups = [...new Set(scored.map((f) => f.group))];
  const totalWeight = factors.reduce((sum, f) => sum + (f.weight ?? 0), 0);
  const hasCombined = stocks[0].combined !== null;
  return (
    <>
      <p>Prices from {dayName(price_date)}.</p>
      {stale && <p className="notice">These are not today's prices. Run make scores to update.</p>}
      {!hasCombined && (
        <p className="notice">
          Not enough shared data for a combined score. It needs factors from at least three groups
          that every stock here has data for.
        </p>
      )}
      <div className="table-wrap">
        <table className="compare">
          <thead>
            <tr>
              <td></td>
              {stocks.map((s) => (
                <th key={s.ticker} scope="col">
                  <strong>{s.ticker}</strong>
                  <small>{s.company}</small>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Price</th>
              {stocks.map((s) => (
                <td key={s.ticker}>{price(s.price)}</td>
              ))}
            </tr>
            {hasCombined && (
              <tr className="combined">
                <th scope="row">
                  Combined score
                  <small>Out of 100, where 50 is a middling stock</small>
                </th>
                {stocks.map((s) => (
                  <td key={s.ticker}>
                    <strong>{Math.round(s.combined!)}</strong>
                    {s.too_close && <small>Too close to call</small>}
                  </td>
                ))}
              </tr>
            )}
          </tbody>
          {groups.map((group) => (
            <tbody key={group}>
              <tr>
                <th scope="rowgroup" colSpan={stocks.length + 1} className="group">
                  {group}
                </th>
              </tr>
              {scored
                .filter((f) => f.group === group)
                .map((f) => (
                  <tr key={f.slug}>
                    <th scope="row">
                      <a href={`/factor/${f.slug}`}>{f.name}</a>
                      <small>
                        {f.figure}. {f.favours === "high" ? "High" : "Low"} figures score well.
                      </small>
                      {hasCombined && (
                        <small>
                          {f.used
                            ? `${Math.round((100 * f.weight!) / totalWeight)}% of the combined score`
                            : "Not in the combined score"}
                        </small>
                      )}
                    </th>
                    {stocks.map((s) => (
                      <Cell key={s.ticker} stock={s} factor={f} />
                    ))}
                  </tr>
                ))}
            </tbody>
          ))}
        </table>
      </div>
      {/* Missing data comes first, because it depends on the stocks chosen. */}
      <LeftOut
        factors={[...factors.filter((f) => f.figure), ...factors.filter((f) => !f.figure)]}
      />
    </>
  );
}

function Cell({ stock, factor }: { stock: ScoredStock; factor: ScoredFactor }) {
  const result = stock.scores[factor.slug];
  if (!result) return <td className="muted">No data</td>;
  return (
    <td>
      <strong>{Math.round(result.score)}</strong>
      <span className="meter">
        <span style={{ width: `${result.score}%` }} />
      </span>
      <small>{figure(result.raw_value, factor.unit)}</small>
    </td>
  );
}

function LeftOut({ factors }: { factors: ScoredFactor[] }) {
  const reasons = new Map<string, string[]>();
  for (const { left_out, name } of factors) {
    if (left_out) reasons.set(left_out, [...(reasons.get(left_out) ?? []), name]);
  }
  return (
    <>
      <h2>Factors left out</h2>
      <ul>
        {[...reasons].map(([reason, names]) => (
          <li key={reason}>
            <strong>{reason}</strong>: {names.join(", ")}.
          </li>
        ))}
      </ul>
    </>
  );
}
