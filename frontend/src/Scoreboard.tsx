import { useEffect, useState } from "react";
import { getFactors, type Factor, type FactorList } from "./api";
import { capitalise, kept, monthName, percent } from "./format";

export default function Scoreboard() {
  const [list, setList] = useState<FactorList>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getFactors()
      .then(setList)
      .catch(() => setFailed(true));
  }, []);

  return (
    <>
      <h1>OpenFactorZoo</h1>
      <p>Do famous stock-picking factors still work after their papers were published?</p>
      {failed ? (
        <p role="alert">Couldn't load the results. Try again.</p>
      ) : !list ? (
        <p>Loading…</p>
      ) : !list.data_through ? (
        <p>No results yet. Run make refresh.</p>
      ) : (
        <Table factors={list.factors} dataThrough={list.data_through} />
      )}
    </>
  );
}

function Table({ factors, dataThrough }: { factors: Factor[]; dataThrough: string }) {
  return (
    <>
      <p className="muted">
        Before and after are average returns, in percent a month, either side of the paper's
        publication and before trading costs. Kept is how much of the return was left afterwards.{" "}
        <span>Data to {monthName(dataThrough)}</span>.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Factor</th>
              <th>Group</th>
              <th className="number">Paper year</th>
              <th className="number">Before</th>
              <th className="number">After</th>
              <th className="number">Kept</th>
              <th>Verdict</th>
              <th>Reliability</th>
            </tr>
          </thead>
          <tbody>
            {factors.map((f) => (
              <tr key={f.slug}>
                <td>
                  <a href={`/factor/${f.slug}`}>{f.name}</a>
                </td>
                <td>{f.group}</td>
                <td className="number">{f.pub_year}</td>
                <td className="number">{percent(f.before_avg)}</td>
                <td className="number">{percent(f.after_avg)}</td>
                <td className="number">{kept(f.kept)}</td>
                <td className={`verdict ${f.verdict}`}>{capitalise(f.verdict)}</td>
                <td>{capitalise(f.reliability)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
