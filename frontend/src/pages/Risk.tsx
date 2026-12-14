import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useI18n } from "../i18n";
import { ErrorNote, Loading, RiskBadge, fmtDate } from "../components/ui";

type Tab = "persons" | "outlets" | "villages";
interface Row {
  person_id?: number; outlet_id?: string; village_id?: string; name: string; name_te?: string | null; cases?: number;
  network_id?: number | null; kind?: string; score: number; band: "high" | "medium" | "low"; reasons: { feature: string; text: string; impact: number }[];
  last_check?: { date: string; result: string; violation: string | null } | null;
}
interface RiskEval { [k: string]: { question: string; auc: number; precision_top5pct: number; lift_vs_random: number; base_rate: number; accuracy: number; accuracy_if_always_no: number } }

const INTRO: Record<Tab, { title: string; text: string; evalKey: string }> = {
  persons: { title: "People likely to be booked again", text: "Likelihood of a new case within 12 months. Use it to prioritise verification visits and history-sheet reviews.", evalKey: "person" },
  outlets: { title: "Outlets likely to fail a decoy check", text: "Send limited decoy teams where violations are most likely, instead of choosing at random.", evalKey: "outlet" },
  villages: { title: "Villages likely to see an offence next month", text: "For planning raids and patrols. Combines recent counts, seasonality and neighbouring activity.", evalKey: "place" },
};

export default function RiskPage() {
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [tab, setTab] = useState<Tab>("persons");
  const rows = useQuery({ queryKey: ["risk", tab], queryFn: () => api.get<Row[]>(`/risk/${tab}?limit=60`) });
  const ev = useQuery({ queryKey: ["eval"], queryFn: () => api.get<{ risk: RiskEval }>("/eval") });
  const m = ev.data?.risk?.[INTRO[tab].evalKey];

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Intelligence</div>
          <h1>{t("Risk")}</h1>
          <p>Each score shows its reasons. Scores direct attention; they are never evidence. Caste, religion and similar attributes are not inputs.</p>
        </div>
      </div>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === "persons"} onClick={() => setTab("persons")}>People</button>
        <button role="tab" aria-selected={tab === "outlets"} onClick={() => setTab("outlets")}>Licensed outlets</button>
        <button role="tab" aria-selected={tab === "villages"} onClick={() => setTab("villages")}>Villages</button>
      </div>
      <div className="grid g-main">
        <section className="card" style={{ padding: 0 }}>
          <div style={{ padding: "16px 20px 6px" }}>
            <h2>{INTRO[tab].title}</h2>
            <p className="small muted" style={{ margin: "4px 0 0" }}>{INTRO[tab].text}</p>
          </div>
          {rows.isLoading ? <div style={{ padding: 20 }}><Loading /></div> : rows.error ? <ErrorNote error={rows.error} /> : (
            <div className="table-wrap">
              <table className="data">
                <thead><tr><th>#</th><th>{tab === "persons" ? "Person" : tab === "outlets" ? "Outlet" : "Village"}</th><th>Risk</th><th>{t("Why this score")}</th></tr></thead>
                <tbody>
                  {rows.data!.map((r, i) => (
                    <tr key={r.person_id ?? r.outlet_id ?? r.village_id} className={r.person_id ? "row-link" : undefined} onClick={r.person_id ? () => nav(`/persons/${r.person_id}`) : undefined}>
                      <td className="num muted">{i + 1}</td>
                      <td>
                        {r.person_id ? <Link to={`/persons/${r.person_id}`}><b>{r.name}</b></Link> : <b>{lang === "te" && r.name_te ? r.name_te : r.name}</b>}
                        <div className="small muted">
                          {r.cases !== undefined && `${r.cases} cases`}{r.network_id ? ` · network ${r.network_id}` : ""}
                          {r.kind && (r.kind === "bar" ? "Bar" : "Retail shop")}
                          {r.last_check && ` · last check ${fmtDate(r.last_check.date)}: ${r.last_check.result}${r.last_check.violation ? ` (${r.last_check.violation})` : ""}`}
                        </div>
                      </td>
                      <td style={{ whiteSpace: "nowrap" }}><RiskBadge risk={r} /></td>
                      <td className="small">{r.reasons.filter((x) => x.text).map((x) => x.text).join(" · ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        <section className="card">
          <div className="card-head"><h2>How reliable is this?</h2></div>
          {m ? (
            <>
              <p className="small" style={{ marginTop: 0 }}>
                Backtest: trained on years 1–4, tested on the unseen year 5 ({m.question.toLowerCase()}).
              </p>
              <div className="grid g-2" style={{ gap: 12 }}>
                <div><div className="eyebrow">Top 5% list correct</div><div className="kpi"><div className="value num">{Math.round(m.precision_top5pct * 100)}%</div></div></div>
                <div><div className="eyebrow">Better than random</div><div className="kpi"><div className="value num">{m.lift_vs_random}×</div></div></div>
                <div><div className="eyebrow">AUC</div><div className="kpi"><div className="value num">{m.auc}</div></div></div>
                <div><div className="eyebrow">Accuracy</div><div className="kpi"><div className="value num">{Math.round(m.accuracy * 100)}%</div></div><div className="small muted">a model that always says “no” scores {Math.round(m.accuracy_if_always_no * 100)}%</div></div>
              </div>
              <div className="note info small" style={{ marginTop: 14 }}>
                Accuracy alone flatters any model when most people never re-offend (base rate {Math.round(m.base_rate * 100)}%). The
                hit rate of the top list and the gain over random selection are what an officer can act on.
              </div>
              <div className="small muted" style={{ marginTop: 8 }}>Synthetic data. The pilot repeats this backtest on real records first.</div>
            </>
          ) : <Loading />}
        </section>
      </div>
    </div>
  );
}
