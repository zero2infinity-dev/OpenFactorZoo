import { useEffect, useRef, useState, type PointerEvent } from "react";
import { monthName, percent, total } from "./format";
import type { MonthTotal } from "./totals";

const HEIGHT = 320;
const MARGIN = { top: 28, right: 64, bottom: 28, left: 56 };

/** Counts months, so equal stretches of time are equally wide on the chart. */
const monthNumber = (month: string) => {
  const [year, m] = month.split("-").map(Number);
  return year * 12 + m - 1;
};

/** Multiples of step from low to high. */
function every(step: number, low: number, high: number): number[] {
  const first = Math.ceil(low / step);
  const last = Math.floor(high / step);
  return Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step);
}

/** A round step that splits the range into about four. */
function roundStep(range: number): number {
  const power = 10 ** Math.floor(Math.log10(range / 4));
  return [1, 2, 5].map((n) => n * power).find((step) => step >= range / 4) ?? 10 * power;
}

const path = (points: { x: number; y: number }[]) =>
  `M${points.map((p) => `${p.x.toFixed(2)},${p.y.toFixed(2)}`).join("L")}`;

type Props = { months: MonthTotal[]; rebuild?: MonthTotal[]; pubYear: number };

export default function RunningTotal({ months, rebuild = [], pubYear }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [hovered, setHovered] = useState<number>();

  // Drawn at its real width, so the text stays readable on a phone.
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(box.current!);
    return () => observer.disconnect();
  }, []);

  const totals = [...months, ...rebuild].map((m) => m.total);
  const low = Math.min(0, ...totals);
  const high = Math.max(0, ...totals);
  const start = monthNumber(months[0].month);
  const end = monthNumber(months[months.length - 1].month) + 1;

  const right = width - MARGIN.right;
  const bottom = HEIGHT - MARGIN.bottom;
  const x = (n: number) => MARGIN.left + ((n - start) / (end - start)) * (right - MARGIN.left);
  const y = (t: number) => bottom - ((t - low) / (high - low)) * (bottom - MARGIN.top);

  // Each month is drawn at its middle, so the line for the end of December falls between months.
  const place = (m: MonthTotal) => ({ ...m, x: x(monthNumber(m.month) + 0.5), y: y(m.total) });
  const points = months.map(place);
  const last = points[points.length - 1];
  const ours = rebuild.map(place);
  const ourLast = ours.at(-1);
  // Keep the two end labels apart when the lines finish close together.
  const push = ourLast ? Math.max(0, (18 - Math.abs(last.y - ourLast.y)) / 2) : 0;
  const up = ourLast && last.y <= ourLast.y ? -push : push;
  const published = x((pubYear + 1) * 12);
  const shown = hovered === undefined ? undefined : points[hovered];
  const ourShown = shown && ours.find((p) => p.month === shown.month);

  // Leave each year label at least 56 pixels.
  const roomFor = (right - MARGIN.left) / 56;
  const yearStep = [5, 10, 20].find((step) => (end - start) / 12 / step < roomFor) ?? 50;

  function point(e: PointerEvent<SVGSVGElement>) {
    const at = e.clientX - e.currentTarget.getBoundingClientRect().left;
    let nearest = 0;
    points.forEach((p, i) => {
      if (Math.abs(p.x - at) < Math.abs(points[nearest].x - at)) nearest = i;
    });
    setHovered(nearest);
  }

  return (
    <>
      {rebuild.length > 0 && (
        <ul className="plain legend" aria-label="Lines on the chart">
          <li>Chen and Zimmermann's returns</li>
          <li className="rebuild">
            Our rebuild, starting level with theirs in {monthName(rebuild[0].month)}
          </li>
        </ul>
      )}
      <div className="chart" ref={box}>
        {width > 0 && (
          <svg
            role="img"
            aria-label={
              `Running total of monthly returns from ${monthName(months[0].month)} to ` +
              `${monthName(last.month)}, ending at ${total(last.total)}` +
              (ourLast ? `. Our rebuild ends at ${total(ourLast.total)}` : "")
            }
            width={width}
            height={HEIGHT}
            onPointerMove={point}
            onPointerDown={point}
            onPointerLeave={() => setHovered(undefined)}
          >
            {every(roundStep(high - low), low, high).map((t) => (
              <g key={t}>
                <line className="grid" x1={MARGIN.left} x2={right} y1={y(t)} y2={y(t)} />
                <text x={MARGIN.left - 8} y={y(t)} textAnchor="end" dominantBaseline="middle">
                  {t.toLocaleString("en-GB")}%
                </text>
              </g>
            ))}
            {every(yearStep, start / 12, end / 12).map((year) => (
              <text key={year} x={x(year * 12)} y={HEIGHT - 8} textAnchor="middle">
                {year}
              </text>
            ))}
            <line
              className="published"
              x1={published}
              x2={published}
              y1={MARGIN.top - 6}
              y2={bottom}
            />
            <text x={published} y={14} textAnchor={published > width / 2 ? "end" : "start"}>
              Published {pubYear}
            </text>
            <path className="series" d={path(points)} />
            {ourLast && (
              <>
                <path className="rebuild" d={path(ours)} />
                <circle className="rebuild" cx={ourLast.x} cy={ourLast.y} r={5} />
                <text
                  className="end"
                  x={ourLast.x + 9}
                  y={ourLast.y - up}
                  dominantBaseline="middle"
                >
                  {Math.round(ourLast.total).toLocaleString("en-GB")}%
                </text>
              </>
            )}
            <circle cx={last.x} cy={last.y} r={5} />
            <text className="end" x={last.x + 9} y={last.y + up} dominantBaseline="middle">
              {Math.round(last.total).toLocaleString("en-GB")}%
            </text>
            {shown && (
              <>
                <line className="crosshair" x1={shown.x} x2={shown.x} y1={MARGIN.top} y2={bottom} />
                <circle cx={shown.x} cy={shown.y} r={5} />
                {ourShown && <circle className="rebuild" cx={ourShown.x} cy={ourShown.y} r={5} />}
              </>
            )}
          </svg>
        )}
        {shown && (
          <div
            role="tooltip"
            className="tooltip"
            style={{
              top: MARGIN.top,
              left: shown.x,
              transform: `translateX(${shown.x > width / 2 ? "calc(-100% - 12px)" : "12px"})`,
            }}
          >
            <strong>{total(shown.total)}</strong>
            {monthName(shown.month)}
            <br />
            {percent(shown.ret_pct)} that month
            {ourShown && (
              <>
                <br />
                Our rebuild: {total(ourShown.total)}
              </>
            )}
          </div>
        )}
      </div>
    </>
  );
}
