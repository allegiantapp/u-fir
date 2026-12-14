import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { AreaChart, ColumnChart, HBars, Sparkline } from "../components/Charts";
import { Icon } from "../components/Icon";
import { ROLE_SHORT, placeOf } from "../components/Layout";
import { Bottle, Calendar, DocFir, DocLines, People } from "../components/LoginIcons";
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

const nf = new Intl.NumberFormat("en-IN");
const RANGES = [
  { months: 6, label: "Last 6 months" },
  { months: 12, label: "Last 12 months" },
  { months: 24, label: "Last 24 months" },
  { months: 0, label: "All months" },
];

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function Dashboard() {
  const { user, can } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [range, setRange] = useState(12);
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<Dash>("/dashboard") });
  if (q.isLoading) return <Loading lines={8} />;
  if (q.error || !q.data || !user) return <ErrorNote error={q.error} />;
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
  const pct = k.cases_previous_90_days ? Math.round((delta / k.cases_previous_90_days) * 100) : null;
  const until = new Date(new Date(d.as_of).getTime() - 86400000);
  const entered = (k.entered_final ?? 0) + (k.entered_draft ?? 0);
  const [place, placeSub] = placeOf(user);
  const trend = range ? total.slice(-range) : total;

  return (
    <div className="rise dash">
      <div className="dash-head">
        <div>
          <h1>{greeting()}, {ROLE_SHORT[user.role]}</h1>
          <div className="dash-place">{place}{placeSub && placeSub !== "District office" && placeSub !== "Commissioner's Office" ? ", " + placeSub.replace(/ District$/, "") : ""}</div>
          <p className="dash-note">
            {d.dataset?.label}: register up to {fmtDate(until.toISOString())}. Everything below is limited to your jurisdiction
            {entered > 0 ? "; cases entered in u-FIR are counted separately." : "."}
          </p>
        </div>
        <div className="date-chip" title="Today">
          <Calendar />
          {new Date().toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" })}
        </div>
      </div>

      <div className="kpis">
        <div className="kpi2 red">
          <span className="kpi2-icon"><DocLines /></span>
          <div>
            <div className="kpi2-label">{t("Total cases")}</div>
            <div className="kpi2-value num">{nf.format(k.cases_total)}</div>
            <div className="kpi2-sub">
              {months.length} months of records{k.under_investigation > 0 && <> · {nf.format(k.under_investigation)} under investigation</>}
              {entered > 0 && <> · <Link to="/cases?origin=portal">{entered} entered in u-FIR</Link></>}
            </div>
          </div>
        </div>
        <div className="kpi2 blue">
          <span className="kpi2-icon"><DocFir /></span>
          <div>
            <div className="kpi2-label">FIRs in last 90 days</div>
            <div className="kpi2-value num">
              {nf.format(k.cases_last_90_days)}
              <span className={"kpi2-delta " + (delta > 0 ? "up" : delta < 0 ? "down" : "")}>
                {delta > 0 ? "↑" : delta < 0 ? "↓" : "="} {pct !== null ? Math.abs(pct) + "%" : Math.abs(delta)}
              </span>
            </div>
            <div className="kpi2-sub">{nf.format(k.cases_previous_90_days)} in the 90 days before</div>
          </div>
        </div>
        <div className="kpi2 peach">
          <span className="kpi2-icon"><People /></span>
          <div>
            <div className="kpi2-label">Accused</div>
            <div className="kpi2-value num">{nf.format(k.accused_entries)}</div>
            <div className="kpi2-sub">
              {dept ? (
                <>
                  {nf.format(k.accused_arrested)} arrested ·{" "}
                  {can("view_reports") ? <Link to="/reports?tab=pending">{nf.format(k.accused_to_be_arrested)} still to be arrested</Link> : <>{nf.format(k.accused_to_be_arrested)} still to be arrested</>}
                </>
              ) : (
                <>
                  {k.repeat_offenders} repeat offenders of {k.people_on_record} people · {k.networks} networks
                  {k.review_open > 0 && <> · <Link to="/review">{k.review_open} matches to review</Link></>}
                </>
              )}
            </div>
          </div>
        </div>
        <div className="kpi2 green">
          <span className="kpi2-icon"><Bottle /></span>
          <div>
            <div className="kpi2-label">Property seized</div>
            <div className="kpi2-value num">
              {nf.format(k.seized_liquor_l ?? 0)} <span className="kpi2-unit">Ltrs (liquor)</span>
            </div>
            <div className="kpi2-sub">
              {[k.seized_wash_l ? nf.format(k.seized_wash_l) + " L FJ wash" : "", k.seized_ganja_kg ? nf.format(k.seized_ganja_kg) + " kg ganja" : ""].filter(Boolean).join(" · ") || "as written in the register"}
            </div>
          </div>
        </div>
      </div>

      <div className="quick">
        {can("register_case") && <Link to="/register" className="btn accent"><Icon name="plus" />Register a new case</Link>}
        {can("edit_drafts") && <Link to="/read" className="btn"><Icon name="doc" />Read an FIR</Link>}
        {can("edit_drafts") && <Link to="/papers" className="btn"><Icon name="folder" />Case papers</Link>}
        {can("view_reports") && <Link to="/reports?tab=brief" className="btn"><Icon name="book" />Review-meeting brief</Link>}
        {can("view_reports") && <Link to="/reports" className="btn"><Icon name="table" />Reports</Link>}
        <Link to="/assistant" className="btn"><Icon name="chat" />{t("Ask a question")}</Link>
      </div>

      <div className="dash-grid">
        <section className="card">
          <ColumnChart data={total.slice(-24)} title={t("Cases per month")} fill />
        </section>

        <section className="card">
          <div className="card-head">
            <h2>{t("Hotspots")}</h2>
            <Link to="/map" className="card-link">Open map →</Link>
          </div>
          <div className="card-sub">Villages with the most cases in the last 6 months</div>
          <ul className="hot-list">
            {d.hotspots.map((h, i) => (
              <li key={h.village_id}>
                <span className="hot-rank num">{String(i + 1).padStart(2, "0")}</span>
                <span className="hot-name">
                  <b>{lang === "te" && h.name_te ? h.name_te : h.name}</b>
                  <Link to={`/villages/${h.village_id}`}>{h.mandal}{h.border_state ? ` · borders ${h.border_state}` : ""}</Link>
                </span>
                {h.emerging ? <span className="pill-emerging">Emerging</span> : <span />}
                <span className="hot-count num" title={`previous 6 months: ${h.previous}`}>
                  <b>{h.cases}</b> <span>({h.cases >= h.previous ? "+" : ""}{h.cases - h.previous})</span>
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section className="card">
          <div className="card-head">
            <h2>Trend by kind of crime <span className="card-sub-inline">last {last24.length} months</span></h2>
          </div>
          <div className="trend-grid">
            {perCat.map((c) => {
              const recent = c.values.slice(-6).reduce((a, b) => a + b, 0);
              const prior = c.values.slice(-12, -6).reduce((a, b) => a + b, 0);
              const dir = recent > prior ? "up" : recent < prior ? "down" : "same";
              return (
                <button key={c.key} className="trend-card" onClick={() => nav(`/cases?category=${encodeURIComponent(c.key)}`)}>
                  <span className="trend-label">{c.label}</span>
                  <span className="trend-body">
                    <span>
                      <span className="trend-value num">{recent}</span>
                      <span className="trend-note">
                        last 6 months <span className={"trend-dir " + dir}>{dir === "up" ? "▲" : dir === "down" ? "▼" : "="}</span>
                      </span>
                    </span>
                    <Sparkline values={c.values} width={84} height={34} />
                  </span>
                  <span className="trend-prior num">6 months before: {prior}</span>
                </button>
              );
            })}
          </div>
        </section>

        <section className="card">
          <div className="card-head">
            <h2>{t("Recent cases")}</h2>
            <Link to="/cases" className="card-link">All cases →</Link>
          </div>
          <ul className="recent-list">
            {d.recent_cases.slice(0, 6).map((c) => (
              <li key={c.case_id} className="row-link" onClick={() => nav(`/cases/${c.case_id}`)}>
                <span className="recent-main">
                  <Link to={`/cases/${c.case_id}`} className="mono">{c.crime_key}</Link>
                  <span>{c.category}</span>
                </span>
                {c.origin === "portal" ? (
                  <span className={"pill-entered" + (c.entry_status === "draft" ? " draft" : "")}>
                    Entered in u-FIR{c.entry_status === "draft" ? " · draft" : ""}
                  </span>
                ) : <span />}
                <span className="recent-date">{fmtDate(c.date)}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="card">
          <HBars
            title={t("Cases by offence")}
            data={d.by_category.map((c) => ({ key: c.category, label: CATEGORY_SHORT[c.category] ?? c.label, value: c.cases })).sort((a, b) => b.value - a.value)}
            onSelect={(key) => nav(`/cases?category=${encodeURIComponent(key)}`)}
          />
        </section>

        <section className="card">
          <AreaChart
            title="Case trend"
            data={trend}
            aside={
              <select className="range-select" value={range} onChange={(e) => setRange(Number(e.target.value))} aria-label="Period">
                {RANGES.map((r) => <option key={r.months} value={r.months}>{r.label}</option>)}
              </select>
            }
          />
        </section>
      </div>
    </div>
  );
}
