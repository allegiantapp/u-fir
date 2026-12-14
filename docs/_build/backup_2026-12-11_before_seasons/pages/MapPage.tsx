import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import { api, qs } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { Icon } from "../components/Icon";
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

// --- Patrol planner: arithmetic on the forecast already shown, nothing new is predicted ---------------
type Pt = { village_id: string; name: string; lat: number; lon: number; forecast: number; cases_last_12_months: number };
const REACH = [{ km: 0, label: "the village only" }, { km: 3, label: "3 km around" }, { km: 5, label: "5 km around" }, { km: 10, label: "10 km around" }];

function km(a: Pt, b: Pt) {
  const r = Math.PI / 180, dLat = (b.lat - a.lat) * r, dLon = (b.lon - a.lon) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLon / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}
/** For each village, the villages a team standing there would cover (itself, and any within `reach` km in a straight line). */
function neighbours(pts: Pt[], reach: number): number[][] {
  return pts.map((a, i) => pts.flatMap((b, j) => (i === j || (reach > 0 && km(a, b) <= reach) ? [j] : [])));
}
/** Teams placed one at a time, each where it adds the most forecast that is not already covered. */
function bestPlaces(pts: Pt[], n: number, reach: number): string[] {
  const near = neighbours(pts, reach), got = new Set<number>(), chosen: number[] = [];
  for (let k = 0; k < n; k++) {
    let best = -1, bestGain = 0;
    near.forEach((list, i) => {
      if (chosen.includes(i)) return;
      let gain = 0;
      for (const j of list) if (!got.has(j)) gain += pts[j].forecast;
      if (gain > bestGain) { best = i; bestGain = gain; }
    });
    if (best < 0) break;
    chosen.push(best);
    near[best].forEach((j) => got.add(j));
  }
  return chosen.map((i) => pts[i].village_id);
}
function coverage(pts: Pt[], teams: string[], reach: number) {
  const at = pts.filter((p) => teams.includes(p.village_id));
  const ids = new Set<string>();
  let forecast = 0, cases = 0;
  for (const p of pts) {
    if (at.some((t) => t.village_id === p.village_id || (reach > 0 && km(t, p) <= reach))) {
      ids.add(p.village_id);
      forecast += p.forecast;
      cases += p.cases_last_12_months;
    }
  }
  return { ids, forecast, cases };
}

/** After teams are placed for the officer, bring the map in to where they stand. */
function FitTeams({ pts, reach, tick }: { pts: { lat: number; lon: number }[]; reach: number; tick: number }) {
  const map = useMap();
  useEffect(() => {
    if (!tick || !pts.length) return;
    const pad = Math.max(reach, 2) / 111 + 0.02, lats = pts.map((p) => p.lat), lons = pts.map((p) => p.lon);
    map.fitBounds([[Math.min(...lats) - pad, Math.min(...lons) - pad], [Math.max(...lats) + pad, Math.max(...lons) + pad]]);
  }, [tick]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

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
  const [teams, setTeams] = useState<string[]>([]);
  const [teamCount, setTeamCount] = useState(5);
  const [reach, setReach] = useState(5);
  const [fit, setFit] = useState(0);
  const plan = useMemo(() => coverage(fpts, teams, reach), [fq.data, teams, reach]); // eslint-disable-line react-hooks/exhaustive-deps
  const allForecast = (fq.data?.items ?? []).reduce((s, v) => s + (v.forecast ?? 0), 0);
  const allCases = (fq.data?.items ?? []).reduce((s, v) => s + v.cases_last_12_months, 0);
  const share = (part: number, whole: number) => (whole > 0 ? Math.round((part / whole) * 100) : 0);
  const toggleTeam = (id: string) => setTeams((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  const teamPts = teams.map((id) => fpts.find((v) => v.village_id === id)).filter((v): v is (typeof fpts)[number] => !!v);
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
      {mode === "forecast" && fpts.length > 0 && (
        <section className="card" style={{ marginBottom: 14 }}>
          <div className="card-head">
            <div>
              <h2>Patrol planner</h2>
              <div className="small muted">Place teams and see how much of the {fq.data?.forecast_month ?? "next month"} forecast they cover. A working sheet: nothing is saved.</div>
            </div>
            {teams.length > 0 && <button className="btn ghost sm" onClick={() => setTeams([])}><Icon name="x" />Clear teams</button>}
          </div>
          <div className="row" style={{ rowGap: 8 }}>
            <span className="small">Teams</span>
            <div className="tabs" style={{ margin: 0, border: 0 }} role="tablist" aria-label="Number of teams">
              {[3, 5, 8, 10].map((n) => <button key={n} role="tab" aria-selected={teamCount === n} onClick={() => setTeamCount(n)}>{n}</button>)}
            </div>
            <span className="small">Each covers</span>
            <div className="tabs" style={{ margin: 0, border: 0 }} role="tablist" aria-label="What one team covers">
              {REACH.map((r) => <button key={r.km} role="tab" aria-selected={reach === r.km} onClick={() => setReach(r.km)}>{r.label}</button>)}
            </div>
            <button className="btn primary" onClick={() => { setTeams(bestPlaces(fpts, teamCount, reach)); setFit((n) => n + 1); }}>
              <Icon name="pin" />Place {teamCount} teams where the forecast is highest
            </button>
          </div>
          {teams.length === 0 ? (
            <p className="small muted" style={{ marginBottom: 0 }}>Or click any village on the map and choose "Put a team here". The figures recount as you move teams.</p>
          ) : (
            <>
              <div className="planner-figures">
                <div>
                  <div className="eyebrow">Villages covered</div>
                  <div className="value num">{plan.ids.size.toLocaleString("en-IN")} <span className="small muted">of {fpts.length.toLocaleString("en-IN")} ({share(plan.ids.size, fpts.length)}%)</span></div>
                  <div className="small muted">by {teams.length} team{teams.length > 1 ? "s" : ""}</div>
                </div>
                <div>
                  <div className="eyebrow">Share of the forecast covered</div>
                  <div className="value num">{share(plan.forecast, allForecast)}%</div>
                  <div className="small muted">the forecast expects about {Math.round(allForecast)} villages with a case; about {Math.round(plan.forecast)} of them are covered</div>
                </div>
                <div>
                  <div className="eyebrow">Cases there in the last 12 months</div>
                  <div className="value num">{plan.cases.toLocaleString("en-IN")} <span className="small muted">of {allCases.toLocaleString("en-IN")} ({share(plan.cases, allCases)}%)</span></div>
                  <div className="small muted">a plain count from the register, to check the plan against what happened</div>
                </div>
              </div>
              <div className="team-chips" aria-label="Teams placed">
                {teamPts.map((v, i) => <button key={v.village_id} onClick={() => toggleTeam(v.village_id)} title="Remove this team">{i + 1}. {v.name} ×</button>)}
              </div>
              <p className="small muted" style={{ marginBottom: 0 }}>
                How it is worked out: a team covers its village{reach > 0 ? ` and every village within ${reach} km in a straight line` : ""}. The share is the covered villages' forecast chances added up, over all villages'.
                It is arithmetic on the forecast shown below, not a new prediction, and real patrol beats would replace the straight-line distance.
              </p>
            </>
          )}
        </section>
      )}
      {hs.error && <ErrorNote error={hs.error} />}
      {fq.error && <ErrorNote error={fq.error} />}
      <div className="grid g-main">
        <section className="card" style={{ padding: 8 }}>
          {(mode === "cases" ? hs.isLoading : fq.isLoading) ? <Loading /> : (
            <div className="map">
              <MapContainer key={bounds.flat().join(",")} bounds={bounds} style={{ height: "100%" }} scrollWheelZoom preferCanvas>
                <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                {mode === "forecast" && <FitTeams pts={teamPts} reach={reach} tick={fit} />}
                {mode === "forecast" && reach > 0 && teamPts.map((v) => (
                  <Circle key={`reach-${v.village_id}-${reach}`} center={[v.lat, v.lon]} radius={reach * 1000} interactive={false}
                    pathOptions={{ color: cssVar("--ink"), weight: 1.5, dashArray: "6 5", fillColor: cssVar("--ink"), fillOpacity: 0.07 }} />
                ))}
                {mode === "forecast" && [...fpts].reverse().map((v) => (
                  <CircleMarker
                    key={v.village_id}
                    center={[v.lat, v.lon]}
                    radius={4 + v.forecast * 14}
                    pathOptions={teams.includes(v.village_id)
                      ? { color: cssVar("--ink"), weight: 3.5, fillColor: cssVar(BAND_VAR[v.band]), fillOpacity: 0.95 }
                      : plan.ids.has(v.village_id)
                        ? { color: cssVar("--ink"), weight: 1.5, fillColor: cssVar(BAND_VAR[v.band]), fillOpacity: 0.9 }
                        : { color: "#fffdf8", weight: 1.5, fillColor: cssVar(BAND_VAR[v.band]), fillOpacity: teams.length ? 0.55 : 0.85 }}
                  >
                    <Tooltip>{v.name}: {Math.round(v.forecast * 100)}% · {BAND_WORD[v.band]}{teams.includes(v.village_id) ? " · team here" : plan.ids.has(v.village_id) ? " · covered" : ""}</Tooltip>
                    <Popup>
                      <b>{v.name}</b><br />
                      {v.mandal} mandal<br />
                      Chance of a case in {fq.data?.forecast_month}: <b>{Math.round(v.forecast * 100)}%</b> ({BAND_WORD[v.band]})<br />
                      {v.expected_kind && <>Kind to expect: {v.expected_kind.kind} ({Math.round(v.expected_kind.share * 100)}%)<br /></>}
                      {v.cases_last_12_months} case(s) in the last 12 months<br />
                      <Link to={`/villages/${v.village_id}`}>Village profile →</Link><br />
                      <button className="btn sm" style={{ marginTop: 6 }} onClick={() => toggleTeam(v.village_id)}>
                        {teams.includes(v.village_id) ? "Remove the team" : "Put a team here"}
                      </button>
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
              {teams.length > 0 && <span>◯ thick dark ring = team · thin dark ring = covered{reach > 0 ? ` · dashed circle = ${reach} km` : ""}</span>}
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
