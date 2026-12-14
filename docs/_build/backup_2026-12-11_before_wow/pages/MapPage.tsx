import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip } from "react-leaflet";
import { api, qs } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { ErrorNote, Loading } from "../components/ui";

interface Hotspot {
  village_id: string; name: string; name_te: string | null; lat: number; lon: number; mandal: string;
  border_state: string | null; cases: number; previous: number; change: number; emerging: boolean; risk_next_month: number | null;
}
interface VillageForecast {
  village_id: string; name: string; mandal: string; lat: number | null; lon: number | null; cases_last_12_months: number;
  forecast: number | null; band: "high" | "medium" | "low" | null; expected_kind: { kind: string; share: number } | null;
}
const BAND_VAR = { high: "--ramp-5", medium: "--ramp-3", low: "--ramp-1" } as const;
const BAND_WORD = { high: "High", medium: "Medium", low: "Low" } as const;
interface OutletRisk { outlet_id: string; name: string; kind: string; lat: number; lon: number; score: number; band: string; reasons: { text: string }[]; last_check: { date: string; result: string; violation: string | null } | null }

const RAMP_VARS = ["--ramp-1", "--ramp-2", "--ramp-3", "--ramp-4", "--ramp-5"];
const RAMP = RAMP_VARS.map((v) => `var(${v})`);
const cssVar = (v: string) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

export default function MapPage() {
  const { t, lang } = useI18n();
  const { can } = useAuth();
  const [months, setMonths] = useState(6);
  const [category, setCategory] = useState("");
  const [showOutlets, setShowOutlets] = useState(false);
  const [mode, setMode] = useState<"cases" | "forecast">("cases");
  const { user } = useAuth();
  const dept = user?.dataset?.id === "dept";
  const meta = useQuery({ queryKey: ["meta"], queryFn: () => api.get<{ categories: { id: string; label: string }[] }>("/meta") });
  const hs = useQuery({ queryKey: ["hotspots", months, category], queryFn: () => api.get<Hotspot[]>(`/hotspots${qs({ months, category })}`) });
  const outlets = useQuery({ queryKey: ["risk", "outlets"], queryFn: () => api.get<OutletRisk[]>("/risk/outlets?limit=400"), enabled: showOutlets && can("view_risk") });
  const fq = useQuery({
    queryKey: ["villages", "map-forecast"],
    queryFn: () => api.get<{ items: VillageForecast[]; forecast_month: string | null }>("/villages?sort=forecast&limit=3000"),
    enabled: mode === "forecast",
  });
  const fpts = (fq.data?.items ?? []).filter((v): v is VillageForecast & { lat: number; lon: number; forecast: number; band: "high" | "medium" | "low" } =>
    v.lat !== null && v.lon !== null && v.forecast !== null && v.band !== null);
  const pts = (hs.data ?? []).filter((h) => h.cases > 0 && h.lat);
  const shown: { lat: number; lon: number }[] = mode === "forecast" ? fpts : pts;
  const max = Math.max(1, ...pts.map((h) => h.cases));
  // Fit the view to the villages in this jurisdiction (falls back to Andhra Pradesh).
  const bounds = useMemo<[[number, number], [number, number]]>(() => {
    if (!shown.length) return [[13.2, 77.5], [19.2, 84.8]];
    const lats = shown.map((h) => h.lat), lons = shown.map((h) => h.lon);
    return [[Math.min(...lats) - 0.05, Math.min(...lons) - 0.05], [Math.max(...lats) + 0.05, Math.max(...lons) + 0.05]];
  }, [shown.length, mode]); // eslint-disable-line react-hooks/exhaustive-deps
  const step = (n: number) => Math.min(4, Math.floor((n / max) * 4.999));

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Intelligence</div>
          <h1>{t("Hotspot map")}</h1>
          {mode === "cases" ? (
            <p>Circle size and colour show excise cases per village. <span className="stamp tape" style={{ transform: "none" }}>Emerging</span> villages have a sharp rise compared with the previous period.</p>
          ) : (
            <p>Each village coloured by its chance of at least one excise case in <b>{fq.data?.forecast_month ?? "next month"}</b>, with the kind of crime to expect if one happens.</p>
          )}
        </div>
      </div>
      <div className="row" style={{ marginBottom: 12 }}>
        <div className="tabs" style={{ margin: 0, border: 0 }} role="tablist" aria-label="What the map shows">
          <button role="tab" aria-selected={mode === "cases"} onClick={() => setMode("cases")}>Cases so far</button>
          <button role="tab" aria-selected={mode === "forecast"} onClick={() => setMode("forecast")}>Next month's forecast</button>
        </div>
      </div>
      {mode === "cases" && <div className="row" style={{ marginBottom: 12 }}>
        <div className="tabs" style={{ margin: 0, border: 0 }} role="tablist" aria-label="Period">
          {[3, 6, 12, 24].map((m) => <button key={m} role="tab" aria-selected={months === m} onClick={() => setMonths(m)}>Last {m} months</button>)}
        </div>
        <select className="input" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Offence">
          <option value="">All offences</option>
          {(meta.data?.categories ?? []).map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
        </select>
        {!dept && can("view_risk") && (
          <label className="row small" style={{ gap: 6 }}>
            <input type="checkbox" checked={showOutlets} onChange={(e) => setShowOutlets(e.target.checked)} />
            Show licensed outlets by decoy risk
          </label>
        )}
      </div>}
      {mode === "forecast" && (
        <div className="note info" style={{ marginBottom: 12 }}>
          <b>How to read it.</b> Worked out only from {dept ? "the department's register" : "the sample register"}: how often and how recently each village had cases.
          It ranks where to look first; it is a prompt, not proof that anything will happen. "High" is the top 10% of villages, "Medium" the next 20%.
          {dept && <> The kind to expect comes from each village's own past cases. <Link to="/evaluation">How both were tested →</Link></>}
        </div>
      )}
      {hs.error && <ErrorNote error={hs.error} />}
      {fq.error && <ErrorNote error={fq.error} />}
      <div className="grid g-main">
        <section className="card" style={{ padding: 8 }}>
          {(mode === "cases" ? hs.isLoading : fq.isLoading) ? <Loading /> : (
            <div className="map">
              <MapContainer key={bounds.flat().join(",")} bounds={bounds} style={{ height: "100%" }} scrollWheelZoom preferCanvas>
                <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                {mode === "forecast" && [...fpts].reverse().map((v) => (
                  <CircleMarker
                    key={v.village_id}
                    center={[v.lat, v.lon]}
                    radius={4 + v.forecast * 14}
                    pathOptions={{ color: "#fffdf8", weight: 1.5, fillColor: cssVar(BAND_VAR[v.band]), fillOpacity: 0.85 }}
                  >
                    <Tooltip>{v.name}: {Math.round(v.forecast * 100)}% · {BAND_WORD[v.band]}</Tooltip>
                    <Popup>
                      <b>{v.name}</b><br />
                      {v.mandal} mandal<br />
                      Chance of a case in {fq.data?.forecast_month}: <b>{Math.round(v.forecast * 100)}%</b> ({BAND_WORD[v.band]})<br />
                      {v.expected_kind && <>Kind to expect: {v.expected_kind.kind} ({Math.round(v.expected_kind.share * 100)}%)<br /></>}
                      {v.cases_last_12_months} case(s) in the last 12 months<br />
                      <Link to={`/villages/${v.village_id}`}>Village profile →</Link>
                    </Popup>
                  </CircleMarker>
                ))}
                {mode === "cases" && pts.map((h) => (
                  <CircleMarker
                    key={h.village_id}
                    center={[h.lat, h.lon]}
                    radius={5 + Math.sqrt(h.cases / max) * 18}
                    pathOptions={{ color: h.emerging ? "#1d2a3a" : "#fffdf8", weight: h.emerging ? 2.5 : 1.5, fillColor: cssVar(RAMP_VARS[step(h.cases)]), fillOpacity: 0.85 }}
                  >
                    <Tooltip>{lang === "te" && h.name_te ? h.name_te : h.name}: {h.cases} cases</Tooltip>
                    <Popup>
                      <b>{h.name}</b> {h.name_te && <span>({h.name_te})</span>}<br />
                      {h.mandal} mandal{h.border_state ? `, borders ${h.border_state}` : ""}<br />
                      {h.cases} cases (previous period {h.previous}){h.emerging ? " · emerging" : ""}<br />
                      {h.risk_next_month !== null && <>Chance of a case next month: {Math.round(h.risk_next_month * 100)}%<br /></>}
                      <Link to={`/villages/${h.village_id}`}>Village profile →</Link>
                    </Popup>
                  </CircleMarker>
                ))}
                {showOutlets && outlets.data?.map((o) => (
                  <CircleMarker key={o.outlet_id} center={[o.lat, o.lon]} radius={5}
                    pathOptions={{ color: "#1d2a3a", weight: 1, fillColor: o.band === "high" ? "#d03b3b" : o.band === "medium" ? "#ec835a" : "#0ca30c", fillOpacity: 0.9 }}>
                    <Tooltip>{o.name} · {o.band} decoy risk ({Math.round(o.score * 100)}%)</Tooltip>
                  </CircleMarker>
                ))}
              </MapContainer>
            </div>
          )}
          {mode === "forecast" ? (
            <div className="graph-legend" style={{ padding: "8px 6px 2px" }}>
              <span>Chance of a case next month:</span>
              {(["high", "medium", "low"] as const).map((b) => <span key={b}><i style={{ borderTopColor: `var(${BAND_VAR[b]})`, borderTopWidth: 10, width: 14 }} />{BAND_WORD[b]}</span>)}
              <span>bigger circle = higher chance</span>
            </div>
          ) : (
          <div className="graph-legend" style={{ padding: "8px 6px 2px" }}>
            <span>Cases per village:</span>
            {RAMP.map((c, i) => <span key={i}><i style={{ borderTopColor: c, borderTopWidth: 10, width: 14 }} />{i === 0 ? "few" : i === 4 ? "most" : ""}</span>)}
            <span>◯ dark ring = emerging</span>
            {showOutlets && <span>small dots: outlets (red high / orange medium / green low decoy risk)</span>}
          </div>
          )}
        </section>
        {mode === "forecast" ? (
        <section className="card" style={{ maxHeight: 640, overflowY: "auto" }}>
          <div className="card-head"><h2>Most likely next month</h2><span className="small muted">{fpts.length} villages</span></div>
          <table className="data">
            <thead><tr><th>Village</th><th className="num">Chance</th>{dept && <th>Kind to expect</th>}</tr></thead>
            <tbody>
              {fpts.slice(0, 40).map((v) => (
                <tr key={v.village_id}>
                  <td><Link to={`/villages/${v.village_id}`}><b>{v.name}</b></Link><div className="small muted">{v.mandal}</div></td>
                  <td className="num">{Math.round(v.forecast * 100)}%<div className="small muted">{BAND_WORD[v.band]}</div></td>
                  {dept && <td className="small">{v.expected_kind ? `${v.expected_kind.kind} (${Math.round(v.expected_kind.share * 100)}%)` : "—"}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        ) : (
        <section className="card" style={{ maxHeight: 640, overflowY: "auto" }}>
          <div className="card-head"><h2>{t("Hotspots")}</h2><span className="small muted">{pts.length} villages</span></div>
          <table className="data">
            <thead><tr><th>Village</th><th className="num">Cases</th><th className="num">Change</th></tr></thead>
            <tbody>
              {pts.slice(0, 40).map((h) => (
                <tr key={h.village_id}>
                  <td>
                    <Link to={`/villages/${h.village_id}`}><b>{lang === "te" && h.name_te ? h.name_te : h.name}</b></Link> {h.emerging && <span className="stamp tape" style={{ marginLeft: 4 }}>emerging</span>}
                    <div className="small muted">{h.mandal}{h.border_state ? ` · ${h.border_state} border` : ""}</div>
                  </td>
                  <td className="num">{h.cases}</td>
                  <td className="num" style={{ color: h.change > 0 ? "var(--tape-ink)" : "var(--verified)" }}>{h.change > 0 ? "+" : ""}{h.change}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        )}
      </div>
    </div>
  );
}
