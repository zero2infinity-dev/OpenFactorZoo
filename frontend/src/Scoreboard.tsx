import { useEffect, useState, type ReactNode } from "react";
import { getFactors, type Factor, type FactorList, type Verdict } from "./api";
import { capitalise, kept, monthName, percent } from "./format";

// Worst to best, so that sorting from highest to lowest puts the best first.
const VERDICTS: Verdict[] = ["dead", "unclear", "weakened", "alive"];
const GRADES: Factor["reliability"][] = ["low", "medium", "high"];

type Column = {
  name: string;
  value: (f: Factor) => string | number; // what the column sorts by
  show: (f: Factor) => ReactNode;
  className?: string; // "wide" columns are hidden on phones
};

const COLUMNS: Column[] = [
  {
    name: "Factor",
    value: (f) => f.name,
    show: (f) => <a href={`/factor/${f.slug}`}>{f.name}</a>,
    className: "name",
  },
  { name: "Group", value: (f) => f.group, show: (f) => f.group, className: "wide" },
  {
    name: "Paper year",
    value: (f) => f.pub_year,
    show: (f) => f.pub_year,
    className: "number wide",
  },
  {
    name: "Before",
    value: (f) => f.before_avg,
    show: (f) => percent(f.before_avg),
    className: "number wide",
  },
  {
    name: "After",
    value: (f) => f.after_avg,
    show: (f) => percent(f.after_avg),
    className: "number wide",
  },
  { name: "Kept", value: (f) => f.kept, show: (f) => kept(f.kept), className: "number" },
  {
    name: "Verdict",
    value: (f) => VERDICTS.indexOf(f.verdict),
    show: (f) => <span className={`verdict ${f.verdict}`}>{capitalise(f.verdict)}</span>,
  },
  {
    name: "Reliability",
    value: (f) => GRADES.indexOf(f.reliability),
    show: (f) => capitalise(f.reliability),
    className: "wide",
  },
];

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
  const [only, setOnly] = useState<Verdict>();
  // The API already sends them in this order, with the highest "kept" first within each verdict.
  const [sort, setSort] = useState({ column: "Verdict", descending: true });

  function sortBy(column: Column) {
    const reverse = sort.column === column.name;
    // Numbers start with the highest, names with A.
    const descending = reverse ? !sort.descending : typeof column.value(factors[0]) === "number";
    setSort({ column: column.name, descending });
  }

  const { value } = COLUMNS.find((c) => c.name === sort.column)!;
  const compare = (a: string | number, b: string | number) =>
    typeof a === "string" ? a.localeCompare(String(b)) : a - Number(b);
  const rows = factors
    .filter((f) => !only || f.verdict === only)
    .sort((a, b) => compare(value(a), value(b)) * (sort.descending ? -1 : 1));

  return (
    <>
      <p className="muted">
        Before and after are average returns, in percent a month, either side of the paper's
        publication and before trading costs. Kept is how much of the return was left afterwards.{" "}
        <span>Data to {monthName(dataThrough)}</span>.
      </p>
      <div className="filters">
        {[...VERDICTS].reverse().map((v) => (
          <button
            key={v}
            className={`verdict ${v}`}
            aria-pressed={only === v}
            onClick={() => setOnly(only === v ? undefined : v)}
          >
            {factors.filter((f) => f.verdict === v).length} {capitalise(v)}
          </button>
        ))}
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              {COLUMNS.map((c) => (
                <th
                  key={c.name}
                  className={c.className}
                  aria-sort={
                    sort.column !== c.name
                      ? undefined
                      : sort.descending
                        ? "descending"
                        : "ascending"
                  }
                >
                  <button onClick={() => sortBy(c)}>{c.name}</button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((f) => (
              <tr key={f.slug}>
                {COLUMNS.map((c) => (
                  <td key={c.name} className={c.className}>
                    {c.show(f)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
