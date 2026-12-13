import { useEffect, useState } from "react";
import { getFactor, type FactorDetail, type MonthlyReturn } from "./api";
import { kept, monthName, percent, total } from "./format";
import RunningTotal from "./RunningTotal";
import { rebuildTotal, runningTotal, type MonthTotal } from "./totals";

export default function FactorPage({ slug }: { slug: string }) {
  const [factor, setFactor] = useState<FactorDetail | null>(); // null when there is no such factor
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getFactor(slug)
      .then(setFactor)
      .catch(() => setFailed(true));
  }, [slug]);

  if (failed) return <p role="alert">Couldn't load this factor. Try again.</p>;
  if (factor === undefined) return <p>Loading…</p>;
  if (factor === null) return <h1>Factor not found</h1>;
  return <Factor factor={factor} />;
}

function Factor({ factor: f }: { factor: FactorDetail }) {
  const returns = f.returns.ready_made;
  const before = returns.slice(0, f.before_months);
  const after = returns.slice(f.before_months);
  const months = runningTotal(returns);
  const rebuild = f.returns.rebuild && rebuildTotal(f.returns.rebuild, months);
  return (
    <>
      <h1>{f.name}</h1>
      <p>{f.summary}</p>
      <p className={`verdict ${f.verdict}`}>{f.verdict_sentence}</p>
      {f.faded_warning && <p className="notice">{f.faded_warning}</p>}
      {f.caveat && <p className="notice">{f.caveat}</p>}

      <h2>Running total of monthly returns</h2>
      <p className="muted">
        Every month's return since {monthName(returns[0].month)}, added up. A rising line means the
        factor was earning. A flat line means it had stopped.
      </p>
      <RunningTotal months={months} rebuild={rebuild} pubYear={f.pub_year} />
      <details>
        <summary>Show the numbers</summary>
        <div className="table-wrap">
          <YearlyNumbers months={months} rebuild={rebuild} />
        </div>
      </details>

      <h2>Before and after the paper</h2>
      <div className="table-wrap">
        <table className="numbers">
          <thead>
            <tr>
              <td></td>
              <th className="number">Before</th>
              <th className="number">After</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Period</th>
              <td className="number">{period(before)}</td>
              <td className="number">{period(after)}</td>
            </tr>
            <tr>
              <th scope="row">Average a month</th>
              <td className="number">{percent(f.before_avg)}</td>
              <td className="number">{percent(f.after_avg)}</td>
            </tr>
            {f.recent_avg !== null && (
              <tr>
                <th scope="row">Last 15 years</th>
                <td></td>
                <td className="number">{percent(f.recent_avg)}</td>
              </tr>
            )}
            <tr>
              <th scope="row">Months</th>
              <td className="number">{f.before_months}</td>
              <td className="number">{f.after_months}</td>
            </tr>
            <tr>
              <th scope="row">Likely range</th>
              <td></td>
              <td className="number">
                {percent(f.after_low)} to {percent(f.after_high)}
              </td>
            </tr>
            <tr>
              <th scope="row">Kept</th>
              <td></td>
              <td className="number">{kept(f.kept)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="muted">
        The likely range is the after average, plus or minus two standard errors. If it includes
        zero, luck could explain the whole result. Kept is the after average as a share of the
        before average.
      </p>

      <h2>How reliable this is</h2>
      <p>{f.reliability_note}</p>

      <h2>The paper</h2>
      <p>
        {f.authors}, {f.pub_year}. {f.journal}.
      </p>
    </>
  );
}

const period = (returns: MonthlyReturn[]) =>
  `${monthName(returns[0].month)} to ${monthName(returns[returns.length - 1].month)}`;

function YearlyNumbers({ months, rebuild }: { months: MonthTotal[]; rebuild?: MonthTotal[] }) {
  const added = new Map<string, number>();
  for (const { month, ret_pct } of months) {
    const year = month.slice(0, 4);
    added.set(year, (added.get(year) ?? 0) + ret_pct);
  }
  const yearEnds = (all: MonthTotal[]) => new Map(all.map((m) => [m.month.slice(0, 4), m.total]));
  const theirs = yearEnds(months);
  const ours = rebuild && yearEnds(rebuild);
  return (
    <table className="numbers">
      <thead>
        <tr>
          <th>Year</th>
          <th className="number">Added that year</th>
          <th className="number">Running total</th>
          {ours && <th className="number">Our rebuild's total</th>}
        </tr>
      </thead>
      <tbody>
        {[...added].map(([year, sum]) => (
          <tr key={year}>
            <td>{year}</td>
            <td className="number">{total(sum)}</td>
            <td className="number">{total(theirs.get(year)!)}</td>
            {ours && <td className="number">{ours.has(year) ? total(ours.get(year)!) : ""}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
