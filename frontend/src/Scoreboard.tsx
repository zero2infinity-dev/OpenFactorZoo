import { useEffect, useState } from "react";
import { getFactors, type FactorList } from "./api";
import { capitalise, kept, monthName, percent } from "./format";

export default function Scoreboard() {
  const [list, setList] = useState<FactorList>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getFactors()
      .then(setList)
      .catch(() => setFailed(true));
  }, []);

  if (failed) return <p role="alert">Couldn't load the results. Try again.</p>;
  if (!list) return <p>Loading…</p>;
  if (!list.data_through) return <p>No results yet. Run make refresh.</p>;

  return (
    <>
      <p className="muted">
        Before and after are average returns, in percent a month, either side of the paper's
        publication and before trading costs. Kept is how much of the return was left afterwards.{" "}
        <span>Data to {monthName(list.data_through)}</span>.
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
            {list.factors.map((f) => (
              <tr key={f.slug}>
                <td>{f.name}</td>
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
