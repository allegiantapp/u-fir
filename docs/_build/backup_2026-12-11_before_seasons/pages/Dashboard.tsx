import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { ColumnChart, HBars, Sparkline } from "../components/Charts";
import { Icon } from "../components/Icon";
import { CATEGORY_SHORT, ErrorNote, Loading, fmtDate } from "../components/ui";

interface Dash {
  dataset: { id: "dept" | "sample"; label: string };
  as_of: string;
  kpis: Record<string, number>;
  by_category: { category: string; label: string; cases: number }[];
  monthly: { month: string; category: string; cases: number }[];
  hotspots: { village_id: string; name: string; name_te: string | null; mandal: string; cases: number; previous: number; emerging: boolean; border_state: string | null }[];
  recent_cases: { case_id: number; crime_key: string; date: string; category: string; status: string | null; origin: string; entry_status: string | null }[];
}

export default function Dashboard() {
  const { user, can } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<Dash>("/dashboard") });
  if (q.isLoading) return <Loading lines={8} />;
  if (q.error || !q.data) return <ErrorNote error={q.error} />;
  const d = q.data;
  const k = d.kpis;

  const months = [...new Set(d.monthly.map((m) => m.month))].sort();
  const total = months.map((m) => ({ label: m, value: d.monthly.filter((x) => x.month === m).reduce((s, x) => s + x.cases, 0) }));
  const last24 = months.slice(-24);
  const dept = d.dataset?.id === "dept";
  // The six commonest kinds of crime in this data set (the sample data has exactly six).
  const topCats = [...d.by_category].sort((a, b) => b.cases - a.cases).slice(0, 6);
  const catLabel = (c: { category: string; label: string }) => CATEGORY_SHORT[c.category] ?? c.label;
  const perCat = topCats.map((c) => ({
    key: c.category,
    label: catLabel(c),
    values: last24.map((m) => d.monthly.find((x) => x.month === m && x.category === c.category)?.cases ?? 0),
  }));
  const delta = k.cases_last_90_days - k.cases_previous_90_days;
  const scope = user?.station ?? (user?.district_id ? `District ${user.district_id}` : dept ? "East Godavari and Eluru districts" : "All three sample districts");
  const until = new Date(new Date(d.as_of).getTime() - 86400000);
  const entered = (k.entered_final ?? 0) + (k.entered_draft ?? 0);

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">{scope}</div>
          <h1>{t("Dashboard")}</h1>
          <p>
            {d.dataset?.label}: register up to {fmtDate(until.toISOString())}. Everything below is limited to your jurisdiction
            {entered > 0 ? " and counts the loaded register only; cases entered in u-FIR are shown separately." : "."}
          </p>
        </div>
        <div className="row">
          {can("register_case") && <Link to="/register" className="btn primary"><Icon name="plus" />Register a case</Link>}
          {can("view_reports") && <Link to="/reports?tab=brief" className="btn"><Icon name="doc" />Review-meeting brief</Link>}
          {can("view_reports") && <Link to="/reports" className="btn"><Icon name="table" />Reports</Link>}
          <Link to="/assistant" className="btn"><Icon name="chat" />{t("Ask a question")}</Link>
        </div>
      </div>

      <div className="grid g-4" style={{ marginBottom: 18 }}>
        <div className="card kpi">
          <div className="eyebrow">{t("Cases (all time)")}</div>
          <div className="value num">{k.cases_total.toLocaleString("en-IN")}</div>
          <div className="delta">
            {months.length} months of records
            {entered > 0 && <> · <Link to="/cases?origin=portal">{entered} entered in u-FIR</Link></>}
          </div>
        </div>
        <div className={`card kpi ${delta > 0 ? "attention" : ""}`}>
          <div className="eyebrow">{t("Last 90 days")}</div>
          <div className="value num">{k.cases_last_90_days}</div>
          <div className={`delta ${delta > 0 ? "up" : "down"}`}>
            {delta >= 0 ? "▲" : "▼"} {Math.abs(delta)} vs previous 90 days
          </div>
        </div>
        {dept ? (
          <>
            <div className="card kpi">
              <div className="eyebrow">Accused in these cases</div>
              <div className="value num">{k.accused_entries.toLocaleString("en-IN")}</div>
              <div className="delta">{k.accused_arrested.toLocaleString("en-IN")} arrested · names masked by the department</div>
            </div>
            <div className={`card kpi ${k.accused_to_be_arrested ? "attention" : ""}`}>
              <div className="eyebrow">Still to be arrested</div>
              <div className="value num">{k.accused_to_be_arrested.toLocaleString("en-IN")}</div>
              <div className="delta">
                {can("view_reports") ? <Link to="/reports?tab=pending">See the list</Link> : "as shown in the register"}
              </div>
            </div>
          </>
        ) : (
          <>
            <div className="card kpi">
              <div className="eyebrow">{t("Repeat offenders")}</div>
              <div className="value num">{k.repeat_offenders}</div>
              <div className="delta">of {k.people_on_record} people · {k.networks} networks</div>
            </div>
            <div className={`card kpi ${k.review_open ? "attention" : ""}`}>
              <div className="eyebrow">{t("Under investigation")}</div>
              <div className="value num">{k.under_investigation}</div>
              <div className="delta">
                {k.review_open ? <Link to="/review">{k.review_open} identity matches to review</Link> : "No open reviews"}
              </div>
            </div>
          </>
        )}
      </div>

      <div className="grid g-main">
        <div className="stack">
          <section className="card">
            <ColumnChart data={total} title={t("Cases per month")} />
          </section>

          <section className="card">
            <div className="card-head">
              <h2>Trend by kind of crime <span className="small muted" style={{ fontFamily: "var(--font-ui)", fontWeight: 400 }}>last {last24.length} months</span></h2>
            </div>
            <div className="grid g-3" style={{ gap: 14 }}>
              {perCat.map((c) => {
                const recent = c.values.slice(-6).reduce((a, b) => a + b, 0);
                const prior = c.values.slice(-12, -6).reduce((a, b) => a + b, 0);
                return (
                  <button
                    key={c.key}
                    onClick={() => nav(`/cases?category=${encodeURIComponent(c.key)}`)}
                    style={{ all: "unset", cursor: "pointer", padding: "10px 12px", border: "1px solid var(--rule)", borderRadius: 6, background: "var(--card-2)" }}
                  >
                    <div className="small" style={{ fontWeight: 600 }}>{c.label}</div>
                    <div className="spread" style={{ alignItems: "flex-end" }}>
                      <div>
                        <div className="num" style={{ fontSize: 20, fontFamily: "var(--font-display)", fontWeight: 600 }}>{recent}</div>
                        <div className="small muted">last 6 months {recent > prior ? "▲" : recent < prior ? "▼" : "="} {prior}</div>
                      </div>
                      <Sparkline values={c.values} width={110} />
                    </div>
                  </button>
                );
              })}
            </div>
          </section>

          <section className="card">
            <HBars
              title={t("Cases by offence")}
              data={d.by_category.map((c) => ({ key: c.category, label: CATEGORY_SHORT[c.category] ?? c.label, value: c.cases })).sort((a, b) => b.value - a.value)}
              onSelect={(key) => nav(`/cases?category=${encodeURIComponent(key)}`)}
            />
          </section>
        </div>

        <div className="stack">
          <section className="card">
            <div className="card-head">
              <h2>{t("Hotspots")}</h2>
              <Link to="/map" className="small">Open map →</Link>
            </div>
            <div className="small muted" style={{ marginTop: -6, marginBottom: 6 }}>Villages with the most cases in the last 6 months</div>
            <ul className="list">
              {d.hotspots.map((h, i) => (
                <li key={h.village_id} className="spread">
                  <div>
                    <span className="mono muted" style={{ marginRight: 8 }}>{String(i + 1).padStart(2, "0")}</span>
                    <b>{lang === "te" && h.name_te ? h.name_te : h.name}</b>{" "}
                    <Link to={`/villages/${h.village_id}`} className="small muted">{h.mandal}{h.border_state ? ` · borders ${h.border_state}` : ""} →</Link>
                  </div>
                  <div className="row" style={{ gap: 8 }}>
                    {h.emerging && <span className="stamp tape">Emerging</span>}
                    <span className="num" title={`previous 6 months: ${h.previous}`}>
                      <b>{h.cases}</b> <span className="small muted">({h.cases >= h.previous ? "+" : ""}{h.cases - h.previous})</span>
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </section>

          <section className="card">
            <div className="card-head">
              <h2>{t("Recent cases")}</h2>
              <Link to="/cases" className="small">All cases →</Link>
            </div>
            <ul className="list">
              {d.recent_cases.map((c) => (
                <li key={c.case_id} className="row-link" onClick={() => nav(`/cases/${c.case_id}`)}>
                  <div className="spread">
                    <Link to={`/cases/${c.case_id}`} className="mono">{c.crime_key}</Link>
                    <span className="small muted">{fmtDate(c.date)}</span>
                  </div>
                  <div className="small" style={{ color: "var(--ink-2)" }}>
                    {c.category}
                    {c.origin === "portal" && <span className="stamp ink" style={{ marginLeft: 6 }}>entered in u-FIR{c.entry_status === "draft" ? " · draft" : ""}</span>}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
