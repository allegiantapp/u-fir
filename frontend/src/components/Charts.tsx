// Hand-built SVG charts following the dataviz method: single-hue marks, rounded bars anchored to the baseline,
// recessive grid, hover tooltips, and a table view for every chart (Chart / Table switch in the card head).
import { useEffect, useMemo, useRef, useState } from "react";

const nf = new Intl.NumberFormat("en-IN");
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const isMonth = (s: string) => /^\d{4}-\d{2}$/.test(s);
/** "2026-01" -> ["Jan", "2026"] */
const monthParts = (s: string) => [MON[Number(s.slice(5, 7)) - 1], s.slice(0, 4)];
export const monthName = (s: string) => (isMonth(s) ? monthParts(s).join(" ") : s);

function niceMax(v: number): number {
  if (v <= 0) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  const n = v / p;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p;
}

/** Whole-number axis steps (1, 2, 5, 10, 20, 25, 50…) with at most five steps above zero: 0, 5, 10, 15, 20, 25. */
function niceTicks(v: number): { max: number; ticks: number[] } {
  const top = Math.max(v, 1);
  const steps: number[] = [];
  for (let p = 1; p <= 1e9; p *= 10) steps.push(p, 2 * p, ...(p >= 10 ? [2.5 * p] : []), 5 * p);
  const step = steps.find((s) => Math.ceil(top / s) <= 5) ?? top;
  const n = Math.max(1, Math.ceil(top / step));
  return { max: n * step, ticks: Array.from({ length: n + 1 }, (_, i) => i * step) };
}

/** Size of a box that fills its card, so a chart can use the room it has. */
function useBoxSize(on: boolean) {
  const ref = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  useEffect(() => {
    if (!on || !ref.current) return;
    const el = ref.current;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, [on]);
  return [ref, size] as const;
}

function TableView({ rows, cols }: { rows: (string | number)[][]; cols: string[] }) {
  return (
    <div className="table-wrap" style={{ maxHeight: 280, overflowY: "auto" }}>
      <table className="data">
        <thead>
          <tr>{cols.map((c, i) => <th key={c} className={i ? "num" : ""}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{r.map((v, j) => <td key={j} className={j ? "num" : ""}>{typeof v === "number" ? nf.format(v) : v}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const ICON_CHART = "M4 20V10M10 20V4M16 20v-7M22 20H2";
const ICON_TABLE = "M3 5h18v14H3zM3 10h18M9 5v14";

/** Chart card body: heading, optional controls, and a Chart / Table switch on one row. */
export function ChartFrame({ title, aside, children, table, toggle = true }: { title: React.ReactNode; aside?: React.ReactNode; children: React.ReactNode; table: React.ReactNode; toggle?: boolean }) {
  const [asTable, setAsTable] = useState(false);
  const seg = (on: boolean, label: string, d: string, set: boolean) => (
    <button type="button" className={on ? "on" : ""} aria-pressed={on} onClick={() => setAsTable(set)}>
      <svg viewBox="0 0 24 24" width={14} height={14} fill="none" stroke="currentColor" strokeWidth={1.9} aria-hidden>
        <path d={d} />
      </svg>
      {label}
    </button>
  );
  return (
    <div className="chart-frame">
      <div className="card-head">
        {typeof title === "string" ? <h2>{title}</h2> : title}
        <div className="row" style={{ gap: 8 }}>
          {aside}
          {toggle && (
            <div className="seg" role="group" aria-label="Show as">
              {seg(!asTable, "Chart", ICON_CHART, false)}
              {seg(asTable, "Table", ICON_TABLE, true)}
            </div>
          )}
        </div>
      </div>
      {asTable && toggle ? table : children}
    </div>
  );
}

/** Single-series columns over time (e.g. cases per month).
 *  Month labels ("2026-01") up to 26 bars: every bar gets "Jan" with the year under it; more bars: the year at each January.
 *  With `axis` every bar shows its own `axis` text instead. */
export function ColumnChart({ data, title, height = 200, unit = "cases", axis, aside, fill }: { data: { label: string; value: number; axis?: string }[]; title: React.ReactNode; height?: number; unit?: string; axis?: boolean; aside?: React.ReactNode; fill?: boolean }) {
  const ref = useRef<SVGSVGElement>(null);
  const [box, size] = useBoxSize(!!fill);
  const [hover, setHover] = useState<number | null>(null);
  const monthly = !axis && data.length > 0 && data.every((d) => isMonth(d.label));
  const perBar = monthly && data.length <= 26;
  const W = fill && size ? Math.max(320, size.w) : 720;
  const H = fill && size ? Math.max(180, size.h) : height;
  const padL = 36, padR = 6, padT = 10, padB = perBar ? 38 : 24;
  const { max, ticks } = niceTicks(Math.max(...data.map((d) => d.value), 1));
  const step = (W - padL - padR) / Math.max(1, data.length);
  const bw = data.length <= 40 ? Math.max(3, step * 0.62) : Math.max(2, step - 2);
  const y = (v: number) => padT + (H - padT - padB) * (1 - v / max);
  const onMove = (e: React.PointerEvent) => {
    const r = ref.current!.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * W;
    const i = Math.floor((x - padL) / step);
    setHover(i >= 0 && i < data.length ? i : null);
  };
  return (
    <ChartFrame
      title={title}
      aside={aside}
      table={<TableView cols={[monthly ? "Month" : "", unit[0].toUpperCase() + unit.slice(1)]} rows={data.map((d) => [monthly ? monthName(d.label) : d.label, d.value])} />}
    >
      <div className={"chart" + (fill ? " chart-fill" : "")} ref={box} onPointerLeave={() => setHover(null)}>
        <svg ref={ref} viewBox={`0 0 ${W} ${H}`} onPointerMove={onMove} role="img" aria-label={`Column chart of ${unit}`}
          style={fill ? { position: "absolute", inset: 0, width: "100%", height: "100%" } : undefined}>
          {ticks.map((t) => (
            <g key={t} className="axis">
              <line className="gridline" x1={padL} x2={W - padR} y1={y(t)} y2={y(t)} />
              <text x={padL - 8} y={y(t) + 4} textAnchor="end">{nf.format(t)}</text>
            </g>
          ))}
          {data.map((d, i) => {
            const x = padL + i * step + (step - bw) / 2;
            const h = H - padB - y(d.value);
            const r = Math.min(3, bw / 2, h);
            return (
              <path
                key={d.label + i}
                d={`M${x},${H - padB} v${-(h - r)} q0,${-r} ${r},${-r} h${bw - 2 * r} q${r},0 ${r},${r} v${h - r} z`}
                fill="var(--series-1)"
                opacity={hover === null || hover === i ? 1 : 0.5}
              />
            );
          })}
          <line className="baseline" x1={padL} x2={W - padR} y1={H - padB} y2={H - padB} />
          {data.map((d, i) => {
            const cx = padL + i * step + step / 2;
            if (axis) return d.axis ? <text key={i} className="label" x={cx} y={H - 6} textAnchor="middle">{d.axis}</text> : null;
            if (perBar) {
              const [m, yr] = monthParts(d.label);
              const showYear = i === 0 || m === "Jan" || data.length <= 13;
              return (
                <text key={i} className="label" x={cx} y={H - 22} textAnchor="middle">
                  <tspan x={cx}>{m}</tspan>
                  {showYear && <tspan x={cx} dy={13} className="label-year">{yr}</tspan>}
                </text>
              );
            }
            return d.label.endsWith("-01") || i === 0 ? (
              <text key={i} className="label" x={cx} y={H - 6} textAnchor="middle">{monthly ? d.label.slice(0, 4) : d.label}</text>
            ) : null;
          })}
        </svg>
        {hover !== null && (
          <div className="tooltip" style={{ left: `${((padL + hover * step + step / 2) / W) * 100}%`, top: `${(y(data[hover].value) / H) * 100}%` }}>
            {monthly ? monthName(data[hover].label) : data[hover].label}: <b>{nf.format(data[hover].value)}</b> {unit}
          </div>
        )}
      </div>
    </ChartFrame>
  );
}

/** Line with a soft area under it, for a trend over months. */
export function AreaChart({ data, title, height = 230, unit = "cases", aside }: { data: { label: string; value: number }[]; title: React.ReactNode; height?: number; unit?: string; aside?: React.ReactNode }) {
  const ref = useRef<SVGSVGElement>(null);
  const [box, size] = useBoxSize(true);
  const [hover, setHover] = useState<number | null>(null);
  const W = size ? Math.max(300, size.w) : 520;
  const H = size ? Math.max(200, size.h) : height;
  const padL = 36, padR = 14, padT = 12, padB = 38;
  const n = data.length;
  const { max, ticks } = niceTicks(Math.max(...data.map((d) => d.value), 1));
  const x = (i: number) => padL + (n <= 1 ? (W - padL - padR) / 2 : (i / (n - 1)) * (W - padL - padR));
  const y = (v: number) => padT + (H - padT - padB) * (1 - v / max);
  const line = data.map((d, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(d.value).toFixed(1)}`).join(" ");
  const area = n ? `${line} L${x(n - 1).toFixed(1)},${H - padB} L${x(0).toFixed(1)},${H - padB} Z` : "";
  const every = n <= 13 ? 1 : n <= 26 ? 2 : Math.ceil(n / 12);
  const onMove = (e: React.PointerEvent) => {
    const r = ref.current!.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    const i = n <= 1 ? 0 : Math.round(((px - padL) / (W - padL - padR)) * (n - 1));
    setHover(i >= 0 && i < n ? i : null);
  };
  return (
    <ChartFrame
      title={title}
      aside={aside}
      toggle={false}
      table={<TableView cols={["Month", unit[0].toUpperCase() + unit.slice(1)]} rows={data.map((d) => [monthName(d.label), d.value])} />}
    >
      <div className="chart chart-fill" ref={box} onPointerLeave={() => setHover(null)}>
        <svg ref={ref} viewBox={`0 0 ${W} ${H}`} onPointerMove={onMove} role="img" aria-label={`Trend of ${unit} by month`}
          style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}>
          <defs>
            <linearGradient id="area-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--trend)" stopOpacity={0.28} />
              <stop offset="100%" stopColor="var(--trend)" stopOpacity={0.03} />
            </linearGradient>
          </defs>
          {ticks.map((t) => (
            <g key={t} className="axis">
              <line className="gridline" x1={padL} x2={W - padR} y1={y(t)} y2={y(t)} />
              <text x={padL - 8} y={y(t) + 4} textAnchor="end">{nf.format(t)}</text>
            </g>
          ))}
          <path d={area} fill="url(#area-fill)" />
          <path d={line} fill="none" stroke="var(--trend)" strokeWidth={2.2} strokeLinejoin="round" strokeLinecap="round" />
          {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={padT} y2={H - padB} stroke="var(--axis)" strokeDasharray="3 3" />}
          {data.map((d, i) => (
            <circle key={i} cx={x(i)} cy={y(d.value)} r={hover === i ? 5 : n > 26 ? 0 : 3.4} fill="var(--card)" stroke="var(--trend)" strokeWidth={2} />
          ))}
          <line className="baseline" x1={padL} x2={W - padR} y1={H - padB} y2={H - padB} />
          {data.map((d, i) => {
            if ((n - 1 - i) % every) return null;
            const [m, yr] = isMonth(d.label) ? monthParts(d.label) : [d.label, ""];
            return (
              <text key={i} className="label" x={x(i)} y={H - 22} textAnchor="middle">
                <tspan x={x(i)}>{m}</tspan>
                <tspan x={x(i)} dy={13}>{yr}</tspan>
              </text>
            );
          })}
        </svg>
        {hover !== null && data[hover] && (
          <div className="tooltip" style={{ left: `${(x(hover) / W) * 100}%`, top: `${(y(data[hover].value) / H) * 100}%` }}>
            {monthName(data[hover].label)}: <b>{nf.format(data[hover].value)}</b> {unit}
          </div>
        )}
      </div>
    </ChartFrame>
  );
}

/** Horizontal bars, one hue (magnitude), on a light track, value at the end. */
export function HBars({ data, title, onSelect, format = (v: number) => nf.format(v), aside }: {
  title: React.ReactNode;
  data: { key: string; label: string; value: number }[];
  onSelect?: (key: string) => void;
  format?: (v: number) => string;
  aside?: React.ReactNode;
}) {
  const max = Math.max(...data.map((d) => d.value), 1);
  return (
    <ChartFrame title={title} aside={aside} table={<TableView cols={["Category", "Value"]} rows={data.map((d) => [d.label, d.value])} />}>
      <div className="hbars">
        {data.map((d) => (
          <button
            key={d.key}
            type="button"
            onClick={() => onSelect?.(d.key)}
            className={"hbar" + (onSelect ? " link" : "")}
            title={`${d.label}: ${format(d.value)}`}
          >
            <span className="hbar-label">{d.label}</span>
            <span className="hbar-track">
              <span style={{ width: `${Math.max(0.6, (d.value / max) * 100)}%` }} />
            </span>
            <span className="hbar-value num">{format(d.value)}</span>
          </button>
        ))}
      </div>
    </ChartFrame>
  );
}

/** Tiny trend line; the card title names the series, so no legend. */
export function Sparkline({ values, width = 140, height = 34 }: { values: number[]; width?: number; height?: number }) {
  const path = useMemo(() => {
    const max = Math.max(...values, 1);
    const sx = (i: number) => (i / Math.max(1, values.length - 1)) * (width - 4) + 2;
    const sy = (v: number) => height - 3 - (v / max) * (height - 8);
    return values.map((v, i) => `${i ? "L" : "M"}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join(" ");
  }, [values, width, height]);
  const last = values[values.length - 1] ?? 0;
  const max = Math.max(...values, 1);
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden>
      <path d={path} fill="none" stroke="var(--series-1)" strokeWidth={1.8} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={width - 2} cy={height - 3 - (last / max) * (height - 8)} r={2.6} fill="var(--series-1)" stroke="var(--card)" strokeWidth={1.5} />
    </svg>
  );
}

/** How much better than random: model's hit rate in its top list vs the base rate (dashed reference). */
export function LiftBars({ rows, title }: { title: React.ReactNode; rows: { label: string; model: number; baseline: number; note: string }[] }) {
  return (
    <ChartFrame
      title={title}
      table={<TableView cols={["Model", "Top-list hit rate %", "Random %"]} rows={rows.map((r) => [r.label, Math.round(r.model * 100), Math.round(r.baseline * 100)])} />}
    >
      <div className="stack" style={{ gap: 16 }}>
        {rows.map((r) => (
          <div key={r.label}>
            <div className="spread small">
              <b>{r.label}</b>
              <span className="num">
                <b>{Math.round(r.model * 100)}%</b> <span className="muted">vs {Math.round(r.baseline * 100)}% random · {r.note}</span>
              </span>
            </div>
            <div
              title={`${Math.round(r.model * 100)}% hit rate vs ${Math.round(r.baseline * 100)}% random`}
              style={{ position: "relative", height: 12, background: "var(--grid)", borderRadius: 6, marginTop: 5 }}
            >
              <div style={{ position: "absolute", inset: 0, width: `${r.model * 100}%`, background: "var(--series-1)", borderRadius: 6 }} />
              <div style={{ position: "absolute", top: -4, bottom: -4, left: `${r.baseline * 100}%`, borderLeft: "2px dashed var(--ink)", boxShadow: "-2px 0 0 var(--card)" }} />
            </div>
          </div>
        ))}
        <div className="graph-legend">
          <span><i style={{ borderTopColor: "var(--series-1)", borderTopWidth: 8 }} />Hit rate of the model's top list</span>
          <span><i style={{ borderTopStyle: "dashed", borderTopColor: "var(--ink)" }} />Random selection (base rate)</span>
        </div>
      </div>
    </ChartFrame>
  );
}
