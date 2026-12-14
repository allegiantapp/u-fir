import { useMemo } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CircleMarker, MapContainer, TileLayer, Tooltip } from "react-leaflet";
import { api } from "../api";
import { useAuth } from "../auth";
import { ColumnChart, HBars } from "../components/Charts";
import { Empty, ErrorNote, Loading, fmtDate } from "../components/ui";
import { Chance } from "./Villages";

interface Profile {
  village_id: string; name: string; other_spellings: string[]; mandal: string; district: string; lat: number | null; lon: number | null;
  totals: { cases: number; accused: number; arrested: number; to_be_arrested: number; arrested_later: number; litres: number; kgs: number; vehicles: number };
  by_nature: { nature: string; label: string; cases: number }[];
  monthly: { month: string; cases: number }[];
  by_month_of_year: { month: number; cases: number }[];
  months_of_data: number; season_note: string | null;
  charges: { charge: string; cases: number }[];
  detected_by: { name: string; cases: number }[];
  forecast: { score: number; band: "high" | "medium" | "low"; reasons: { feature: string; text: string }[]; month: string; model: string } | null;
  recent_cases: { case_id: number; crime_no: string; date: string; nature: string; station_id: string; place: string | null }[];
  expected_kinds: {
    kinds: { kind: string; share: number; cases: number }[]; based_on_cases: number; based_on: string;
    month: string; tested_first_choice_right: number | null;
  } | null;
  points: { lat: number; lon: number; case_id: number }[];
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const nf = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });
const monthLabel = (key: string) => `${MONTHS[Number(key.slice(5)) - 1]} ${key.slice(2, 4)}`;

function Fact({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="card kpi">
      <div className="eyebrow">{label}</div>
      <div className="value num">{value}</div>
      {sub && <div className="delta">{sub}</div>}
    </div>
  );
}

export default function VillageProfile() {
  const { id } = useParams();
  const { user } = useAuth();
  const q = useQuery({ queryKey: ["village", id], queryFn: () => api.get<Profile>(`/villages/${id}`) });
  const v = q.data;
  const bounds = useMemo<[[number, number], [number, number]] | null>(() => {
    const pts = v?.points ?? [];
    if (!pts.length) return null;
    const lats = pts.map((p) => p.lat), lons = pts.map((p) => p.lon);
    return [[Math.min(...lats) - 0.01, Math.min(...lons) - 0.01], [Math.max(...lats) + 0.01, Math.max(...lons) + 0.01]];
  }, [v]);

  if (q.isLoading) return <Loading lines={10} />;
  if (q.error || !v) return <ErrorNote error={q.error} />;
  const dept = user?.dataset.id === "dept";
  const t = v.totals;

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow"><Link to="/villages">Villages</Link> · {v.mandal} mandal · {v.district}</div>
          <h1>{v.name}</h1>
          <p>
            Everything the register holds about this village.
            {v.other_spellings.length > 0 && <> Also written in the register as: {v.other_spellings.join(", ")}.</>}
          </p>
        </div>
        <Link className="btn" to={`/reports`}>All reports</Link>
      </div>

      <div className="grid g-4" style={{ marginBottom: 18 }}>
        <Fact label="Cases" value={nf.format(t.cases)} sub={`over ${v.months_of_data} months`} />
        <Fact label="Accused" value={nf.format(t.accused)} sub={`${nf.format(t.arrested)} arrested · ${nf.format(t.to_be_arrested)} to be arrested`} />
        <Fact label="Seized" value={`${nf.format(t.litres)} L`} sub={`${t.kgs ? `${nf.format(t.kgs)} kg · ` : ""}${nf.format(t.vehicles)} vehicle(s)`} />
        <div className="card kpi">
          <div className="eyebrow">{v.forecast ? `Chance of a case in ${v.forecast.month}` : "Forecast"}</div>
          {v.forecast ? (
            <>
              <div className="value num">{Math.round(v.forecast.score * 100)}%</div>
              <div className="delta"><Chance score={v.forecast.score} band={v.forecast.band} /></div>
            </>
          ) : <div className="delta">No forecast for this village.</div>}
        </div>
      </div>

      <div className="grid g-main">
        <div className="stack">
          <section className="card">
            <ColumnChart title="Cases month by month" axis data={v.monthly.map((m, i) => ({ label: monthLabel(m.month), value: m.cases, axis: m.month.endsWith("-01") || i === 0 ? monthLabel(m.month) : m.month.endsWith("-07") ? "Jul" : undefined }))} />
          </section>

          <section className="card">
            <ColumnChart title="Which months of the year" height={150} axis data={v.by_month_of_year.map((m) => ({ label: MONTHS[m.month - 1], value: m.cases, axis: MONTHS[m.month - 1] }))} />
            {v.season_note && <div className="note" style={{ marginTop: 10 }}>{v.season_note}</div>}
            <p className="small muted" style={{ margin: "8px 0 0" }}>
              One village has few cases a month. For the months that repeat across a station or mandal, see the <Link to="/reports?tab=seasons">season calendar</Link>.
            </p>
          </section>

          <section className="card">
            <div className="card-head"><h2>Latest cases</h2><span className="small muted">{v.recent_cases.length} of {t.cases}</span></div>
            {v.recent_cases.length === 0 ? <Empty>No case registered in this village.</Empty> : (
              <div className="table-wrap">
                <table className="data">
                  <thead><tr><th>Crime no.</th><th>Date</th><th>Kind of crime</th><th>Place</th></tr></thead>
                  <tbody>
                    {v.recent_cases.map((c) => (
                      <tr key={c.case_id}>
                        <td><Link className="mono" to={`/cases/${c.case_id}`}>{c.crime_no}</Link><div className="small muted">{c.station_id}</div></td>
                        <td>{fmtDate(c.date)}</td>
                        <td>{c.nature}</td>
                        <td className="small">{c.place ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>

        <div className="stack">
          {v.expected_kinds && (
            <section className="card">
              <HBars title={`Kind of crime to expect in ${v.expected_kinds.month}`} format={(n) => `${n}%`}
                data={v.expected_kinds.kinds.map((k) => ({ key: k.kind, label: `${k.kind} (${k.cases} case${k.cases === 1 ? "" : "s"})`, value: Math.round(k.share * 100) }))} />
              <p className="small muted" style={{ marginTop: 8 }}>If a case happens here, what kind it is likely to be.</p>
              <p className="small muted" style={{ marginTop: 10 }}>
                Based on {v.expected_kinds.based_on_cases} case{v.expected_kinds.based_on_cases === 1 ? "" : "s"}: {v.expected_kinds.based_on}.
                {v.expected_kinds.tested_first_choice_right !== null && <> When tested on four past months, the first choice was right in {Math.round(v.expected_kinds.tested_first_choice_right * 1000) / 10}% of cases.</>}
                {" "}A guide for planning, not proof.
              </p>
            </section>
          )}
          {v.forecast && (
            <section className="card">
              <div className="card-head"><h2>Why this forecast</h2></div>
              <ul className="reasons" style={{ marginTop: 0 }}>
                {v.forecast.reasons.filter((r) => r.text).map((r) => <li key={r.feature}>{r.text}</li>)}
              </ul>
              <p className="small muted" style={{ marginTop: 10 }}>
                Worked out only from {dept ? "the department's register" : "the sample register"}. It helps decide where to look first;
                it is not proof that anything will happen. Model {v.forecast.model}.
              </p>
            </section>
          )}

          {v.by_nature.length > 0 && (
            <section className="card">
              <HBars title="Kinds of crime" data={v.by_nature.slice(0, 8).map((n) => ({ key: n.nature, label: n.label, value: n.cases }))} />
            </section>
          )}

          {v.charges.length > 0 && (
            <section className="card">
              <HBars title="Sections charged" data={v.charges.map((c) => ({ key: c.charge, label: c.charge, value: c.cases }))} />
            </section>
          )}

          {v.detected_by.length > 0 && (
            <section className="card">
              <HBars title="Detected by" data={v.detected_by.map((c) => ({ key: c.name, label: c.name, value: c.cases }))} />
            </section>
          )}

          <section className="card" style={{ padding: 8 }}>
            {bounds ? (
              <>
                <div className="map" style={{ height: 300 }}>
                  <MapContainer key={v.village_id} bounds={bounds} maxZoom={15} style={{ height: "100%" }} scrollWheelZoom={false}>
                    <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="/api/tiles/{z}/{x}/{y}.png" />
                    {v.points.map((p) => (
                      <CircleMarker key={p.case_id} center={[p.lat, p.lon]} radius={6} pathOptions={{ color: "#fffdf8", weight: 1.5, fillColor: "#b3541e", fillOpacity: 0.85 }}>
                        <Tooltip>Case recorded here</Tooltip>
                      </CircleMarker>
                    ))}
                  </MapContainer>
                </div>
                <div className="small muted" style={{ padding: "8px 6px 2px" }}>
                  {v.points.length} case location(s) as given in the register. The map background is kept on this computer.
                </div>
              </>
            ) : <div className="muted small" style={{ padding: 10 }}>The register gives no usable map location for the cases of this village.</div>}
          </section>
        </div>
      </div>
    </div>
  );
}
