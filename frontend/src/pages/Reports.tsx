import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, download, qs } from "../api";
import { useAuth } from "../auth";
import { ColumnChart, HBars } from "../components/Charts";
import { Icon } from "../components/Icon";
import { Empty, ErrorNote, Loading, fmtDate, printText } from "../components/ui";
import { ReviewBrief } from "./ReviewBrief";
import { Seasons } from "./Seasons";

const CHART_MEASURES: { key: keyof Measures; label: string; unit: string }[] = [
  { key: "cases", label: "Cases", unit: "cases" }, { key: "litres", label: "Litres seized", unit: "litres" },
  { key: "kgs", label: "Kilograms seized", unit: "kg" }, { key: "accused", label: "Accused", unit: "accused" },
  { key: "to_be_arrested", label: "Still to be arrested", unit: "accused" }, { key: "vehicles", label: "Vehicles", unit: "vehicles" },
];

/** The report's rows as a chart: columns over time for months and years, bars largest first otherwise. */
function ReportChart({ data, groupBy }: { data: Summary; groupBy: string }) {
  const [m, setM] = useState<keyof Measures>("cases");
  const measure = CHART_MEASURES.find((x) => x.key === m)!;
  const picker = (
    <select className="input sm" value={m} onChange={(e) => setM(e.target.value as keyof Measures)} aria-label="Chart shows"
      style={{ width: "auto", padding: "3px 8px" }}>
      {CHART_MEASURES.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}
    </select>
  );
  const title = <h2 className="row" style={{ gap: 8 }}>{measure.label} by {data.group_label.toLowerCase()} {picker}</h2>;
  if (groupBy === "month" || groupBy === "year") {
    const rows = data.rows.map((r) => ({
      label: r.label, value: Number(r[m]) || 0,
      axis: groupBy === "year" ? r.label : r.label.startsWith("Jan") || r === data.rows[0] ? r.label : r.label.slice(0, 3),
    }));
    return <ColumnChart data={rows} title={title} unit={measure.unit} axis height={210} />;
  }
  const rows = [...data.rows].sort((a, b) => (Number(b[m]) || 0) - (Number(a[m]) || 0)).filter((r) => Number(r[m]) > 0);
  const shown = rows.slice(0, 12);
  return (
    <>
      <HBars title={title} data={shown.map((r) => ({ key: r.key || r.label, label: short(r.label), value: Number(r[m]) || 0 }))}
        format={(v) => (m === "litres" || m === "kgs" ? qty.format(v) : nf.format(v))} />
      {rows.length > shown.length && <div className="small muted" style={{ marginTop: 6 }}>The largest 12 of {rows.length}; every row is in the table below.</div>}
      {rows.length === 0 && <div className="small muted">No {measure.label.toLowerCase()} recorded for these filters.</div>}
    </>
  );
}

interface Options {
  groups: { id: string; label: string }[];
  stations: { id: string; name: string; district_id: string }[];
  districts: { id: string; name: string }[];
  natures: { id: string; label: string; cases: number }[];
  acts: { id: string; label: string }[];
  sections: { act_id: string; section: string; label: string; cases: number; title: string | null }[];
  charges: { id: string; cases: number }[];
  detected_by: { id: string; cases: number }[];
  mandals: { id: string; name: string; district_id: string }[];
  period: { from: string | null; to: string | null };
}
type Measures = { cases: number; accused: number; arrested: number; to_be_arrested: number; arrested_later: number; litres: number; kgs: number; vehicles: number };
interface Summary {
  group_by: string; group_label: string; rows: ({ key: string; label: string } & Measures)[]; totals: Measures; note: string | null;
  entered_in_ufir: { final: number; draft: number }; include_entered: boolean; dataset: string;
}
interface Pending {
  total: number; shown: number; as_of: string;
  items: { case_id: number; crime_no: string; station: string; date: string; days_pending: number; nature: string; accused_no: number; name: string; address: string | null; mention_id: number }[];
}
interface FollowUp {
  by_kind: { kind: string; label: string; count: number; amount: number | null }[];
  latest: { case_id: number; crime_no: string; station_id: string; date: string; kind: string; label: string; detail: string | null; amount: number | null; by: string | null }[];
}
interface Destruction {
  materials: { id: string; label: string; unit: string; cases: number }[];
  item: string | null; item_label: string | null; unit: string;
  station: { id: string; name: string } | null;
  rows: { case_id: number; crime_no: string; date: string; charge: string | null; seized: string; quantity: number; sample_ml: number | null; sample: boolean }[];
  text: string | null; total?: number; note?: string | null; sample: boolean; can_enter?: boolean;
}

/** One box of the "Sample (ml)" column: the officer types what was drawn and it is saved on leaving the box. */
function SampleBox({ value, onSave }: { value: number | null; onSave: (ml: number | null) => void }) {
  const [text, setText] = useState(value === null ? "" : String(value));
  const commit = () => {
    const ml = text.trim() === "" ? null : Number(text);
    if (ml !== null && !(ml > 0)) return setText(value === null ? "" : String(value));
    if (ml !== value) onSave(ml);
  };
  return (
    <input className="input" style={{ width: 84, textAlign: "right", padding: "4px 6px" }} inputMode="decimal" value={text} placeholder="ml"
      aria-label="Sample drawn in ml" onChange={(e) => setText(e.target.value)} onBlur={commit}
      onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
  );
}
interface F {
  station_id: string; district_id: string; nature: string; act_id: string; section: string; charge: string;
  date_from: string; date_to: string; detected_by: string; mandal_id: string; include_entered: boolean;
}
const EMPTY: F = { station_id: "", district_id: "", nature: "", act_id: "", section: "", charge: "", date_from: "", date_to: "", detected_by: "", mandal_id: "", include_entered: false };

const nf = new Intl.NumberFormat("en-IN");
const qty = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const short = (name: string) => name.replace("Prohibition & Excise Station, ", "");
const COLS: { key: keyof Measures; label: string; fmt: Intl.NumberFormat }[] = [
  { key: "cases", label: "Cases", fmt: nf },
  { key: "accused", label: "Accused", fmt: nf },
  { key: "arrested", label: "Arrested", fmt: nf },
  { key: "to_be_arrested", label: "To be arrested", fmt: nf },
  { key: "litres", label: "Litres", fmt: qty },
  { key: "kgs", label: "Kg", fmt: qty },
  { key: "vehicles", label: "Vehicles", fmt: nf },
];
const TABS = [
  { id: "counts", label: "Counts for review" },
  { id: "brief", label: "Review-meeting brief" },
  { id: "seasons", label: "Season calendar" },
  { id: "pending", label: "Accused still to be arrested" },
  { id: "followup", label: "Follow-up recorded in u-FIR" },
  { id: "destruction", label: "Destruction proposal" },
];

export default function Reports() {
  const { can } = useAuth();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some((t) => t.id === params.get("tab")) ? params.get("tab")! : "counts";
  const [groupBy, setGroupBy] = useState("station");
  const [f, setF] = useState<F>(EMPTY);
  const allowed = can("view_reports");
  const opts = useQuery({ queryKey: ["report-options"], queryFn: () => api.get<Options>("/reports/options"), enabled: allowed });
  const query = qs({ ...f, include_entered: f.include_entered || undefined });
  const sum = useQuery({
    queryKey: ["report-summary", groupBy, query],
    queryFn: () => api.get<Summary>(`/reports/summary${qs({ group_by: groupBy, ...f, include_entered: f.include_entered || undefined })}`),
    enabled: allowed && tab === "counts",
  });
  const pending = useQuery({ queryKey: ["report-pending", query], queryFn: () => api.get<Pending>(`/reports/pending-arrests${query}`), enabled: allowed && tab === "pending" });
  const qc = useQueryClient();
  const [item, setItem] = useState("");
  const setSample = useMutation({
    mutationFn: (v: { caseId: number; item: string; ml: number | null }) => api.put(`/cases/${v.caseId}/sample-drawn`, { item: v.item, sample_ml: v.ml }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["report-destruction"] }),
  });
  const [wordBusy, setWordBusy] = useState(false);
  const destQuery = qs({ station_id: f.station_id, date_from: f.date_from, date_to: f.date_to, item, include_entered: f.include_entered || undefined });
  const dest = useQuery({ queryKey: ["report-destruction", destQuery], queryFn: () => api.get<Destruction>(`/reports/destruction${destQuery}`), enabled: allowed && tab === "destruction" });
  const follow = useQuery({ queryKey: ["report-followup"], queryFn: () => api.get<FollowUp>("/reports/followup"), enabled: allowed && tab === "followup" });
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<unknown>(null);

  if (!allowed) return <div className="note">Your role cannot open the reports. Station House Officers, district officers and the Commissionerate can.</div>;
  if (opts.isLoading) return <Loading lines={8} />;
  if (opts.error || !opts.data) return <ErrorNote error={opts.error} />;
  const o = opts.data;
  const set = <K extends keyof F>(k: K, v: F[K]) => setF((p) => ({ ...p, [k]: v }));
  const active = (Object.keys(EMPTY) as (keyof F)[]).filter((k) => f[k] !== EMPTY[k]).length;
  const mandals = o.mandals.filter((m) => !f.district_id || m.district_id === f.district_id);
  const stations = o.stations.filter((s) => !f.district_id || s.district_id === f.district_id);
  const saveCsv = async () => {
    setSaving(true);
    setSaveError(null);
    try {
      await download(`/reports/summary${qs({ group_by: groupBy, format: "csv", ...f, include_entered: f.include_entered || undefined })}`, `ufir_cases_by_${groupBy}.csv`);
    } catch (e) {
      setSaveError(e);
    } finally {
      setSaving(false);
    }
  };
  const max = Math.max(1, ...(sum.data?.rows ?? []).map((r) => r.cases));

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Review meetings</div>
          <h1>Reports</h1>
          <p>
            Counts by station, Act, section, kind of crime or period, straight from the register
            {o.period.from && <> ({fmtDate(o.period.from)} to {fmtDate(o.period.to)})</>}. Change the filters and the table recounts at once.
          </p>
        </div>
      </div>

      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setParams(t.id === "counts" ? {} : { tab: t.id })}>{t.label}</button>
        ))}
      </div>

      {tab === "brief" && <ReviewBrief />}
      {tab === "seasons" && <Seasons options={o} />}

      {(tab === "counts" || tab === "pending") && (
        <section className="card" style={{ marginBottom: 16 }}>
          <div className="card-head">
            <h2>Filters</h2>
            {active > 0 && <button className="btn ghost sm" onClick={() => setF(EMPTY)}><Icon name="x" />Clear {active} filter{active > 1 ? "s" : ""}</button>}
          </div>
          <div className="form-grid">
            {o.districts.length > 1 && (
              <label className="field"><span>District</span>
                <select className="input" value={f.district_id} onChange={(e) => setF((p) => ({ ...p, district_id: e.target.value, station_id: "", mandal_id: "" }))}>
                  <option value="">All districts</option>
                  {o.districts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </label>
            )}
            {o.stations.length > 1 && (
              <label className="field"><span>Station</span>
                <select className="input" value={f.station_id} onChange={(e) => set("station_id", e.target.value)}>
                  <option value="">All stations</option>
                  {stations.map((s) => <option key={s.id} value={s.id}>{short(s.name)}</option>)}
                </select>
              </label>
            )}
            <label className="field"><span>Mandal</span>
              <select className="input" value={f.mandal_id} onChange={(e) => set("mandal_id", e.target.value)}>
                <option value="">All mandals</option>
                {mandals.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
            </label>
            <label className="field"><span>Kind of crime</span>
              <select className="input" value={f.nature} onChange={(e) => set("nature", e.target.value)}>
                <option value="">All kinds</option>
                {o.natures.map((n) => <option key={n.id} value={n.id}>{n.label} ({nf.format(n.cases)})</option>)}
              </select>
            </label>
            <label className="field"><span>Act</span>
              <select className="input" value={f.act_id} onChange={(e) => setF((p) => ({ ...p, act_id: e.target.value, section: "" }))}>
                <option value="">All Acts</option>
                {o.acts.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}
              </select>
            </label>
            <label className="field"><span>Section</span>
              <select className="input" value={f.section ? `${f.act_id}|${f.section}` : ""}
                onChange={(e) => { const [a, s] = e.target.value.split("|"); setF((p) => ({ ...p, act_id: e.target.value ? a : p.act_id, section: s ?? "" })); }}>
                <option value="">All sections</option>
                {o.sections.filter((s) => !f.act_id || s.act_id === f.act_id).map((s) => (
                  <option key={`${s.act_id}|${s.section}`} value={`${s.act_id}|${s.section}`}>{s.label} ({nf.format(s.cases)})</option>
                ))}
              </select>
            </label>
            <label className="field"><span>From</span><input className="input" type="date" value={f.date_from} min={o.period.from ?? undefined} max={o.period.to ?? undefined} onChange={(e) => set("date_from", e.target.value)} /></label>
            <label className="field"><span>To</span><input className="input" type="date" value={f.date_to} min={o.period.from ?? undefined} max={o.period.to ?? undefined} onChange={(e) => set("date_to", e.target.value)} /></label>
            <label className="field"><span>Detected by</span>
              <select className="input" value={f.detected_by} onChange={(e) => set("detected_by", e.target.value)}>
                <option value="">Anyone</option>
                {o.detected_by.map((d) => <option key={d.id} value={d.id}>{d.id} ({nf.format(d.cases)})</option>)}
              </select>
            </label>
          </div>
        </section>
      )}

      {tab === "counts" && (
        <section className="card">
          <div className="card-head">
            <div className="row">
              <h2>Cases by</h2>
              <select className="input" value={groupBy} onChange={(e) => setGroupBy(e.target.value)} aria-label="Count by">
                {o.groups.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}
              </select>
            </div>
            <button className="btn sm" onClick={saveCsv} disabled={saving || !sum.data?.rows.length}><Icon name="download" />{saving ? "Preparing…" : "Download for Excel"}</button>
          </div>
          {saveError !== null && <ErrorNote error={saveError} />}
          {sum.isLoading ? <Loading lines={8} /> : sum.error || !sum.data ? <ErrorNote error={sum.error} /> : (
            <>
              {(sum.data.entered_in_ufir.final > 0 || sum.data.entered_in_ufir.draft > 0) && (
                <label className="row small" style={{ gap: 6, marginBottom: 10 }}>
                  <input type="checkbox" checked={f.include_entered} onChange={(e) => set("include_entered", e.target.checked)} />
                  Also count the cases entered in u-FIR ({sum.data.entered_in_ufir.final} finalised, {sum.data.entered_in_ufir.draft} draft).
                  Left out by default so the totals match the register that was loaded.
                </label>
              )}
              {sum.data.note && <div className="note info" style={{ marginBottom: 10 }}>{sum.data.note}</div>}
              {sum.data.rows.length > 1 && (
                <div style={{ marginBottom: 16 }}><ReportChart data={sum.data} groupBy={groupBy} /></div>
              )}
              {sum.data.rows.length === 0 ? <Empty>No case matches these filters.</Empty> : (
                <div className="table-wrap" style={{ maxHeight: 620, overflowY: "auto" }}>
                  <table className="data">
                    <thead>
                      <tr><th>{sum.data.group_label}</th><th aria-hidden style={{ width: "16%" }} />{COLS.map((c) => <th key={c.key} className="num">{c.label}</th>)}</tr>
                    </thead>
                    <tbody>
                      {sum.data.rows.map((r) => (
                        <tr key={r.key}>
                          <td>{groupBy === "village" && r.key ? <Link to={`/villages/${r.key}`}>{r.label}</Link> : short(r.label)}</td>
                          <td aria-hidden><div className="evidence-bar" style={{ gridTemplateColumns: "1fr", margin: 0 }}><span className="track"><b style={{ width: `${(r.cases / max) * 100}%` }} /></span></div></td>
                          {COLS.map((c) => <td key={c.key} className="num">{c.fmt.format(r[c.key])}</td>)}
                        </tr>
                      ))}
                    </tbody>
                    <tfoot>
                      <tr><td>Total</td><td />{COLS.map((c) => <td key={c.key} className="num">{c.fmt.format(sum.data.totals[c.key])}</td>)}</tr>
                    </tfoot>
                  </table>
                </div>
              )}
              <p className="small muted" style={{ marginTop: 10 }}>
                "Arrested" and "To be arrested" are as written in the register.
                {sum.data.totals.arrested_later > 0 && <> Arrests recorded later in u-FIR: {nf.format(sum.data.totals.arrested_later)} (see the next tab).</>}
                {" "}Quantities are added only where the register gave a number and a unit.
              </p>
            </>
          )}
        </section>
      )}

      {tab === "pending" && (
        <section className="card">
          {pending.isLoading ? <Loading lines={8} /> : pending.error || !pending.data ? <ErrorNote error={pending.error} /> : (
            <>
              <div className="card-head">
                <h2>{nf.format(pending.data.total)} accused still to be arrested</h2>
                <span className="small muted">as on {fmtDate(pending.data.as_of)} · oldest first{pending.data.shown < pending.data.total ? ` · showing the first ${pending.data.shown}` : ""}</span>
              </div>
              {pending.data.items.length === 0 ? <Empty>Nobody is shown as "to be arrested" under these filters.</Empty> : (
                <div className="table-wrap" style={{ maxHeight: 640, overflowY: "auto" }}>
                  <table className="data">
                    <thead><tr><th>Crime no.</th><th>Station</th><th>Registered</th><th className="num">Days waiting</th><th>Kind of crime</th><th>Accused</th></tr></thead>
                    <tbody>
                      {pending.data.items.map((p) => (
                        <tr key={p.mention_id}>
                          <td><Link className="mono" to={`/cases/${p.case_id}`}>{p.crime_no}</Link></td>
                          <td>{short(p.station)}</td>
                          <td>{fmtDate(p.date)}</td>
                          <td className="num">{nf.format(p.days_pending)}</td>
                          <td>{p.nature}</td>
                          <td><span className="accno">A{p.accused_no}</span> {p.name}{p.address && <div className="small muted">{p.address}</div>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="small muted" style={{ marginTop: 10 }}>
                Open a case and use "Record follow-up" when an arrest is made: the accused leaves this list and the arrest is kept with its date and the officer who recorded it.
              </p>
            </>
          )}
        </section>
      )}

      {tab === "destruction" && (
        <>
          <section className="card" style={{ marginBottom: 16 }}>
            <div className="card-head"><h2>Which cases</h2></div>
            <div className="form-grid">
              {o.stations.length > 1 && (
                <label className="field"><span>Station</span>
                  <select className="input" value={f.station_id} onChange={(e) => set("station_id", e.target.value)}>
                    <option value="">Choose a station…</option>
                    {o.stations.map((s) => <option key={s.id} value={s.id}>{short(s.name)}</option>)}
                  </select>
                </label>
              )}
              <label className="field"><span>What was seized</span>
                <select className="input" value={item || dest.data?.item || ""} onChange={(e) => setItem(e.target.value)}>
                  {(dest.data?.materials ?? []).map((m) => <option key={m.id} value={m.id}>{m.label} ({nf.format(m.cases)} cases)</option>)}
                </select>
              </label>
              <label className="field"><span>From</span><input className="input" type="date" value={f.date_from} onChange={(e) => set("date_from", e.target.value)} /></label>
              <label className="field"><span>To</span><input className="input" type="date" value={f.date_to} onChange={(e) => set("date_to", e.target.value)} /></label>
            </div>
            <p className="small muted" style={{ marginTop: 10 }}>
              The proposal a Station House Officer sends to the Deputy Commissioner to confiscate and destroy what was seized in the cases of a
              period, in the department's format: the letter, the statement of cases, the certificate and the order.
            </p>
          </section>
          {dest.isLoading ? <Loading lines={8} /> : dest.error || !dest.data ? <ErrorNote error={dest.error} /> : !dest.data.text ? (
            <div className="note">{dest.data.note ?? "Choose a station to prepare the proposal."}</div>
          ) : (
            <div className="stack">
              <section className="card">
                <div className="card-head">
                  <h2>{nf.format(dest.data.rows.length)} case{dest.data.rows.length === 1 ? "" : "s"} · {qty.format(dest.data.total ?? 0)} {dest.data.unit === "L" ? "litres" : "kg"} of {dest.data.item_label}</h2>
                  <span className="small muted">{short(dest.data.station!.name)}</span>
                </div>
                {dest.data.rows.length === 0 ? <Empty>No case of this station in this period has this material.</Empty> : (
                  <div className="table-wrap" style={{ maxHeight: 300, overflowY: "auto" }}>
                    <table className="data">
                      <thead><tr><th>Sl.</th><th>Cr.No. and date</th><th>Section of law</th><th className="num">Seized</th><th className="num">Sample (ml)</th></tr></thead>
                      <tbody>
                        {dest.data.rows.map((r, i) => (
                          <tr key={r.case_id}>
                            <td>{i + 1}</td>
                            <td><Link className="mono" to={`/cases/${r.case_id}`}>{r.crime_no}</Link> <span className="small muted">{fmtDate(r.date)}</span>{r.sample && <span className="stamp sample" style={{ marginLeft: 6 }}>Sample</span>}</td>
                            <td className="small">{r.charge ?? "—"}</td>
                            <td className="num">{qty.format(r.quantity)}</td>
                            <td className="num">
                              {dest.data!.can_enter
                                ? <SampleBox key={`${r.case_id}-${r.sample_ml}`} value={r.sample_ml} onSave={(ml) => setSample.mutate({ caseId: r.case_id, item: dest.data!.item!, ml })} />
                                : r.sample_ml !== null ? qty.format(r.sample_ml) : "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {setSample.error && <ErrorNote error={setSample.error} />}
                {dest.data.note && <p className="small muted" style={{ marginTop: 10 }}>{dest.data.note}</p>}
              </section>
              <section className="card">
                <div className="card-head">
                  <h2>The proposal</h2>
                  <div className="row" style={{ gap: 6 }}>
                    <button className="btn sm" onClick={() => printText(`Destruction proposal - ${short(dest.data!.station!.name)}`, dest.data!.text!)}>Print</button>
                    <button className="btn sm" disabled={wordBusy} onClick={async () => {
                      setWordBusy(true);
                      try { await download(`/reports/destruction/word${destQuery}`, `Destruction_proposal_${dest.data!.station!.id}.docx`); } finally { setWordBusy(false); }
                    }}><Icon name="download" />{wordBusy ? "Preparing…" : "Word file"}</button>
                  </div>
                </div>
                <textarea className="input" rows={22} readOnly wrap="off" value={dest.data.text} aria-label="Destruction proposal text" />
                <p className="small muted" style={{ marginTop: 8 }}>
                  Follows the format supplied by the department. Blanks (____) are for the officer; nothing is estimated.
                </p>
              </section>
            </div>
          )}
        </>
      )}

      {tab === "followup" && (
        follow.isLoading ? <Loading lines={6} /> : follow.error || !follow.data ? <ErrorNote error={follow.error} /> : (
          <div className="grid g-main">
            <section className="card">
              <div className="card-head"><h2>Latest entries</h2></div>
              {follow.data.latest.length === 0 ? (
                <Empty>
                  Nothing recorded yet. The register that was loaded stops at the FIR: it has no column for later arrests, the charge sheet,
                  confiscation or auction. Officers add those here, from the case page, as they happen.
                </Empty>
              ) : (
                <div className="table-wrap">
                  <table className="data">
                    <thead><tr><th>Date</th><th>Crime no.</th><th>What happened</th><th>Details</th><th className="num">Amount (Rs.)</th><th>Recorded by</th></tr></thead>
                    <tbody>
                      {follow.data.latest.map((e, i) => (
                        <tr key={i}>
                          <td>{fmtDate(e.date)}</td>
                          <td><Link className="mono" to={`/cases/${e.case_id}`}>{e.crime_no}</Link><div className="small muted">{e.station_id}</div></td>
                          <td>{e.label}</td>
                          <td>{e.detail ?? "—"}</td>
                          <td className="num">{e.amount !== null ? qty.format(e.amount) : "—"}</td>
                          <td className="small">{e.by ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
            <section className="card">
              <div className="card-head"><h2>Totals by step</h2></div>
              <table className="data">
                <thead><tr><th>Step</th><th className="num">Entries</th><th className="num">Amount (Rs.)</th></tr></thead>
                <tbody>
                  {follow.data.by_kind.map((k) => (
                    <tr key={k.kind}><td>{k.label}</td><td className="num">{nf.format(k.count)}</td><td className="num">{k.amount ? qty.format(k.amount) : "—"}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="small muted" style={{ marginTop: 10 }}>Counts only what officers entered in u-FIR after the case was registered.</p>
            </section>
          </div>
        )
      )}
    </div>
  );
}
