import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, qs } from "../api";
import { Icon } from "../components/Icon";
import { ErrorNote, Loading } from "../components/ui";

interface Cell {
  month: number; by_year: Record<string, number>; levels: Record<string, "above" | "below" | "usual">; index: number | null;
  pattern: "above_every_year" | "below_every_year" | "above_some_years" | "below_some_years" | "mixed" | "usual" | "one_year" | "no_data";
}
interface Row {
  key: string; label: string; total: number; monthly_average: Record<string, number>; cells: Cell[];
  above_every_year: number[]; below_every_year: number[]; text: string;
}
interface Calendar {
  rows_by: string; rows_label: string;
  period: { from: string | null; to: string | null; months: number };
  years: number[];
  months: { month: number; label: string; name: string; years: number[] }[];
  all: Row | null; rows: Row[];
  left_out: { rows: number; cases: number; reason: string } | null;
  coming: {
    month: number; name: string; year: number;
    years: { year: number; cases: number; kinds: { label: string; cases: number }[]; stations: { station_id: string; name: string; cases: number }[]; villages: { village_id: string; name: string; cases: number }[] }[];
  };
  rule: string; caution: string | null;
}
interface Options {
  stations: { id: string; name: string; district_id: string }[];
  districts: { id: string; name: string }[];
  natures: { id: string; label: string; cases: number }[];
}

const nf = new Intl.NumberFormat("en-IN");
const short = (name: string) => name.replace("Prohibition & Excise Station, ", "");
const ROWS = [{ id: "nature", label: "Kind of crime" }, { id: "station", label: "Station" }, { id: "mandal", label: "Mandal" }];
const PATTERN: Record<Cell["pattern"], string> = {
  above_every_year: "Above usual in every year of the register.",
  below_every_year: "Below usual in every year of the register.",
  above_some_years: "Above usual in one year, not in every year.",
  below_some_years: "Below usual in one year, not in every year.",
  mixed: "Above usual in one year and below in another.",
  usual: "About the usual level.",
  one_year: "Seen in one year only, so it cannot be compared.",
  no_data: "No whole month in the register.",
};

/** Shade from the comparison with the row's own monthly average: warm above, cool below; strong only when every
 *  year agrees, none when the years disagree. */
function shade(c: Cell): string {
  if (c.pattern === "above_every_year") return "a2";
  if (c.pattern === "below_every_year") return "b2";
  if (c.pattern === "above_some_years") return "a1";
  if (c.pattern === "below_some_years") return "b1";
  if (c.pattern === "one_year") {
    const lv = Object.values(c.levels)[0];
    return lv === "above" ? "a1" : lv === "below" ? "b1" : "";
  }
  return "";
}

/** Which month of the year, which kind of crime, which area: the register counted by calendar month, year beside year. */
export function Seasons({ options }: { options: Options }) {
  const [rows, setRows] = useState("nature");
  const [district, setDistrict] = useState("");
  const [station, setStation] = useState("");
  const [nature, setNature] = useState("");
  const [at, setAt] = useState<{ row: Row; cell: Cell } | null>(null);
  const query = qs({ rows, district_id: district, station_id: rows === "station" ? "" : station, nature: rows === "nature" ? "" : nature });
  const q = useQuery({ queryKey: ["report-seasons", query], queryFn: () => api.get<Calendar>(`/reports/seasons${query}`) });
  const stations = options.stations.filter((s) => !district || s.district_id === district);

  const controls = (
    <div className="row" style={{ gap: 12, marginBottom: 12, alignItems: "flex-end" }}>
      <div className="field" style={{ minWidth: 0 }}>
        <span>One row for each</span>
        <div className="tabs" role="tablist" style={{ margin: 0, border: 0 }}>
          {ROWS.filter((r) => r.id !== "station" || options.stations.length > 1).map((r) => (
            <button key={r.id} role="tab" aria-selected={rows === r.id} onClick={() => { setRows(r.id); setAt(null); }}>{r.label}</button>
          ))}
        </div>
      </div>
      {options.districts.length > 1 && (
        <label className="field" style={{ width: 190 }}><span>District</span>
          <select className="input" value={district} onChange={(e) => { setDistrict(e.target.value); setStation(""); setAt(null); }}>
            <option value="">All districts</option>
            {options.districts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
      )}
      {options.stations.length > 1 && rows !== "station" && (
        <label className="field" style={{ width: 220 }}><span>Station</span>
          <select className="input" value={station} onChange={(e) => { setStation(e.target.value); setAt(null); }}>
            <option value="">All stations</option>
            {stations.map((s) => <option key={s.id} value={s.id}>{short(s.name)}</option>)}
          </select>
        </label>
      )}
      {rows !== "nature" && (
        <label className="field" style={{ width: 250 }}><span>Kind of crime</span>
          <select className="input" value={nature} onChange={(e) => { setNature(e.target.value); setAt(null); }}>
            <option value="">All kinds</option>
            {options.natures.map((n) => <option key={n.id} value={n.id}>{n.label} ({nf.format(n.cases)})</option>)}
          </select>
        </label>
      )}
    </div>
  );

  if (q.isLoading) return <section className="card">{controls}<Loading lines={9} /></section>;
  if (q.error || !q.data) return <section className="card">{controls}<ErrorNote error={q.error} /></section>;
  const d = q.data;
  if (!d.all) return <section className="card">{controls}<div className="note info">No whole month of cases matches this choice.</div></section>;
  const few = d.years.length <= 3;
  const all = [d.all, ...d.rows];
  const repeats = all.filter((r) => r.above_every_year.length > 0);
  const every = d.years.length === 2 ? "both years" : `all ${d.years.length} years`;
  const value = (c: Cell) => {
    const v = d.years.filter((y) => String(y) in c.by_year).map((y) => c.by_year[String(y)]);
    if (!v.length) return "–";
    if (few) return d.years.filter((y) => d.months[c.month - 1].years.includes(y)).map((y) => nf.format(c.by_year[String(y)] ?? 0)).join(" · ");
    return nf.format(Math.round(v.reduce((a, b) => a + b, 0) / v.length));
  };
  const say = (row: Row, c: Cell) => {
    const m = d.months[c.month - 1];
    const parts = d.years.filter((y) => String(y) in c.by_year)
      .map((y) => `${nf.format(c.by_year[String(y)])} in ${y} (usual for that year: ${row.monthly_average[String(y)]} a month)`);
    return `${m.name}, ${short(row.label)}: ${parts.join("; ") || "no whole month in the register"}. ${PATTERN[c.pattern]}`;
  };

  return (
    <>
      <section className="card" style={{ marginBottom: 16 }}>
        <div className="card-head">
          <div>
            <h2>Season calendar: cases by month of the year</h2>
            <div className="small muted">
              Counted from the register, {d.period.months} whole months
              {few ? <>. Each box shows {d.years.join(" · ")}, in that order.</> : <>. Each box shows the average for that month over {d.years[0]} to {d.years[d.years.length - 1]}.</>}
            </div>
          </div>
          <span className="stamp green" style={{ transform: "none" }}><Icon name="check" />Counted from the register</span>
        </div>
        {controls}
        <div className="table-wrap">
          <table className="data season">
            <thead>
              <tr>
                <th>{d.rows_label}</th>
                {d.months.map((m) => (
                  <th key={m.month} className={`num${m.month === d.coming.month ? " next" : ""}`} title={m.name}>
                    {m.label}
                    {m.month === d.coming.month && <div className="tag">coming</div>}
                    {m.years.length < d.years.length && m.years.length > 0 && few && <div className="tag plain">{m.years.join(", ")} only</div>}
                  </th>
                ))}
                <th className="num">Cases</th>
              </tr>
            </thead>
            <tbody>
              {all.map((r, i) => (
                <tr key={r.key || "all"} className={i === 0 ? "all" : ""}>
                  <td>{short(r.label)}</td>
                  {r.cells.map((c) => {
                    const rep = c.pattern === "above_every_year" ? "rep" : "";
                    return (
                      <td key={c.month} className={`sc ${shade(c)} ${rep}${c.month === d.coming.month ? " next" : ""}`}
                        tabIndex={0} aria-label={say(r, c)} onMouseEnter={() => setAt({ row: r, cell: c })} onFocus={() => setAt({ row: r, cell: c })}>
                        {c.pattern === "above_every_year" && <span aria-hidden>▲ </span>}
                        {c.pattern === "below_every_year" && <span aria-hidden>▼ </span>}
                        {value(c)}
                      </td>
                    );
                  })}
                  <td className="num">{nf.format(r.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="season-read" aria-live="polite">
          {at ? say(at.row, at.cell) : "Point at a box to read it in words."}
        </div>
        <div className="legend-hl" style={{ marginTop: 10 }}>
          <span><i className="sc b2" />▼ Below usual in {every}</span>
          <span><i className="sc b1" />Below usual in one year</span>
          <span><i className="sc" style={{ border: "1px solid var(--rule-2)" }} />About usual, or the years disagree</span>
          <span><i className="sc a1" />Above usual in one year</span>
          <span><i className="sc a2" style={{ boxShadow: "inset 0 0 0 2px var(--ink)" }} />▲ Above usual in {every}</span>
        </div>
        {d.left_out && (
          <p className="small muted" style={{ marginTop: 8 }}>
            Not shown as rows: {d.left_out.rows} with {nf.format(d.left_out.cases)} cases in all ({d.left_out.reason}). They are counted in "All cases".
          </p>
        )}
      </section>

      <div className="grid g-main">
        <section className="card">
          <div className="card-head"><h2>What repeated</h2></div>
          {repeats.length === 0 ? (
            <p style={{ margin: 0 }}>No row had a month above its usual level in {every}.</p>
          ) : (
            <ul className="season-list">
              {repeats.map((r) => (
                <li key={r.key || "all"}>
                  <b>{short(r.label)}</b>
                  {r.above_every_year.map((m) => {
                    const c = r.cells[m - 1];
                    return (
                      <div key={m}>
                        {d.months[m - 1].name}: {d.years.filter((y) => String(y) in c.by_year).map((y) => `${nf.format(c.by_year[String(y)])} in ${y}`).join(", ")}
                        <span className="muted"> (usual: {d.years.map((y) => r.monthly_average[String(y)]).join(" and ")} a month)</span>
                      </div>
                    );
                  })}
                </li>
              ))}
            </ul>
          )}
          <p className="small muted" style={{ marginTop: 10 }}>
            {all.length - repeats.length} of the {all.length} rows had no month above usual in {every}. That is also an answer: for those, the register does not yet show a season.
          </p>
          <div className="note info" style={{ marginTop: 10 }}>
            <b>How this is worked out.</b> {d.rule}
            {d.caution && <> {d.caution}</>}
          </div>
        </section>

        <section className="card">
          <div className="card-head"><h2>The coming month: {d.coming.name} {d.coming.year}</h2></div>
          {d.coming.years.length === 0 ? (
            <p style={{ margin: 0 }}>The register has no earlier {d.coming.name} to look at.</p>
          ) : d.coming.years.slice(-2).map((y) => (
            <div key={y.year} style={{ marginBottom: 12 }}>
              <div className="eyebrow">{d.coming.name} {y.year}, as registered</div>
              <p style={{ margin: "4px 0 6px" }}><b>{nf.format(y.cases)}</b> cases.</p>
              {y.kinds.length > 0 && <div className="small">Kinds: {y.kinds.map((k) => `${k.label} ${nf.format(k.cases)}`).join(", ")}.</div>}
              {y.stations.length > 0 && <div className="small">Stations with most: {y.stations.map((s) => `${s.name} ${nf.format(s.cases)}`).join(", ")}.</div>}
              {y.villages.length > 0 && (
                <div className="small">Villages with most: {y.villages.map((v, i) => (
                  <span key={v.village_id}>{i > 0 && ", "}<Link to={`/villages/${v.village_id}`}>{v.name}</Link> {v.cases}</span>
                ))}.</div>
              )}
            </div>
          ))}
          <p className="small muted">
            This is what was registered then, not a forecast.
            {d.coming.years.length === 1 && <> Only one earlier {d.coming.name} is in the register.</>}
          </p>
          <div className="row">
            <Link to="/villages" className="btn sm"><Icon name="pin" />Village forecast for next month</Link>
            <Link to="/map" className="btn sm"><Icon name="map" />Hotspot map</Link>
          </div>
        </section>
      </div>
    </>
  );
}
