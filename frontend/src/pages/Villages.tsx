import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, qs } from "../api";
import { useAuth } from "../auth";
import { Empty, ErrorNote, Loading } from "../components/ui";

interface VillageRow {
  village_id: string; name: string; mandal: string; lat: number | null; lon: number | null;
  cases: number; cases_last_12_months: number; forecast: number | null; band: "high" | "medium" | "low" | null;
  expected_kind: { kind: string; share: number } | null;
}
interface VillageList { total: number; items: VillageRow[]; forecast_month: string | null; model: string | null }
interface Mandals { mandals: { id: string; name: string; district_id: string }[] }

const SORTS = [
  { id: "forecast", label: "Most likely next month" },
  { id: "cases", label: "Most cases so far" },
  { id: "name", label: "Name" },
];
const BAND_LABEL = { high: "High", medium: "Medium", low: "Low" } as const;

/** The chance as a small bar and a number; the band is said in words too, never by colour alone. */
export function Chance({ score, band }: { score: number | null; band: VillageRow["band"] }) {
  if (score === null || !band) return <span className="muted">—</span>;
  return (
    <span className={`risk ${band}`} title="Chance of at least one case in the village next month">
      <i aria-hidden />
      {BAND_LABEL[band]}
      <span className="bar" aria-hidden><b style={{ width: `${Math.round(score * 100)}%` }} /></span>
      <span className="num muted">{Math.round(score * 100)}%</span>
    </span>
  );
}

export default function Villages() {
  const { user, can } = useAuth();
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [mandal, setMandal] = useState("");
  const [sort, setSort] = useState("forecast");
  const list = useQuery({
    queryKey: ["villages", q, mandal, sort],
    queryFn: () => api.get<VillageList>(`/villages${qs({ q: q.trim(), mandal_id: mandal, sort, limit: 200 })}`),
    placeholderData: (prev) => prev,
  });
  const opts = useQuery({ queryKey: ["report-options"], queryFn: () => api.get<Mandals>("/reports/options"), enabled: can("view_reports") });
  const dept = user?.dataset.id === "dept";
  const d = list.data;

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Intelligence</div>
          <h1>Villages &amp; forecast</h1>
          <p>
            Every village in the register, with its case history and
            {d?.forecast_month ? <> the chance of at least one excise case in <b>{d.forecast_month}</b>.</> : " its forecast."}
            {" "}Open a village for its full profile.
          </p>
        </div>
      </div>

      {d?.forecast_month && (
        <div className="note info" style={{ marginBottom: 14 }}>
          <b>How to read the forecast.</b> It is worked out only from {dept ? "the department's register" : "the sample register"}: how often
          and how recently each village had cases. It ranks where to look first; it does not say a crime will happen.
          "High" is the top 10% of villages, "Medium" the next 20%.{" "}
          {dept && <Link to="/evaluation">How well it did when tested on four months it had not seen →</Link>}
        </div>
      )}

      <div className="row" style={{ marginBottom: 12 }}>
        <input className="input" style={{ minWidth: 240 }} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a village by name" aria-label="Find a village" />
        {opts.data && (
          <select className="input" value={mandal} onChange={(e) => setMandal(e.target.value)} aria-label="Mandal">
            <option value="">All mandals</option>
            {opts.data.mandals.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        )}
        <div className="tabs" style={{ margin: 0, border: 0 }} role="tablist" aria-label="Order">
          {SORTS.map((s) => <button key={s.id} role="tab" aria-selected={sort === s.id} onClick={() => setSort(s.id)}>{s.label}</button>)}
        </div>
      </div>

      <section className="card">
        {list.isLoading ? <Loading lines={10} /> : list.error || !d ? <ErrorNote error={list.error} /> : d.items.length === 0 ? (
          <Empty>No village matches.</Empty>
        ) : (
          <>
            <div className="card-head">
              <h2>{d.total.toLocaleString("en-IN")} villages</h2>
              <span className="small muted">{d.items.length < d.total ? `showing the first ${d.items.length}` : ""}</span>
            </div>
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th className="num" style={{ width: 44 }}>#</th><th>Village</th><th>Mandal</th>
                    <th className="num">Cases so far</th><th className="num">Last 12 months</th>
                    <th>{d.forecast_month ? `Chance of a case in ${d.forecast_month}` : "Forecast"}</th>
                    {dept && <th title="If a case happens, the kind it most likely is, from the village's own past cases">Kind to expect</th>}
                  </tr>
                </thead>
                <tbody>
                  {d.items.map((v, i) => (
                    <tr key={v.village_id} className="row-link" onClick={() => nav(`/villages/${v.village_id}`)}>
                      <td className="num muted">{i + 1}</td>
                      <td><Link to={`/villages/${v.village_id}`} onClick={(e) => e.stopPropagation()}><b>{v.name}</b></Link></td>
                      <td>{v.mandal}</td>
                      <td className="num">{v.cases}</td>
                      <td className="num">{v.cases_last_12_months}</td>
                      <td><Chance score={v.forecast} band={v.band} /></td>
                      {dept && <td className="small">{v.expected_kind ? <>{v.expected_kind.kind} <span className="muted num">({Math.round(v.expected_kind.share * 100)}%)</span></> : <span className="muted">—</span>}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
