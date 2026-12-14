import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, qs, type CaseListItem } from "../api";
import { useAuth } from "../auth";
import { Icon } from "../components/Icon";
import { useI18n } from "../i18n";
import { CATEGORY_SHORT, ErrorNote, Loading, STATUS_LABEL, fmtDate } from "../components/ui";

interface Meta { stations: { id: string; name: string }[]; categories: { id: string; label: string }[] }

export default function Cases() {
  const { t } = useI18n();
  const { user, can } = useAuth();
  const dept = user?.dataset?.id === "dept";
  const nav = useNavigate();
  const [p, setP] = useSearchParams();
  const filters = {
    origin: p.get("origin") ?? "",
    category: p.get("category") ?? "",
    station_id: p.get("station_id") ?? "",
    year: p.get("year") ?? "",
    status: p.get("status") ?? "",
    with_documents: p.get("with_documents") ?? "",
    page: Number(p.get("page") ?? 1),
  };
  const meta = useQuery({ queryKey: ["meta"], queryFn: () => api.get<Meta>("/meta") });
  const list = useQuery({
    queryKey: ["cases", filters],
    queryFn: () => api.get<{ total: number; items: CaseListItem[] }>(`/cases${qs({ ...filters, page_size: 30 })}`),
  });
  const set = (k: string, v: string) => {
    const n = new URLSearchParams(p);
    if (v) n.set(k, v);
    else n.delete(k);
    if (k !== "page") n.delete("page");
    setP(n);
  };
  const pages = list.data ? Math.ceil(list.data.total / 30) : 1;

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Case register</div>
          <h1>{t("Cases")}</h1>
          <p>
            {list.data ? `${list.data.total.toLocaleString("en-IN")} cases match.` : " "}{" "}
            {dept
              ? "Each row is one line of the department's test register, or a case entered here in u-FIR."
              : "Cases with documents have the full file: FIR, case diaries and charge sheet."}
          </p>
        </div>
        {can("register_case") && <Link to="/register" className="btn primary"><Icon name="plus" />Register a case</Link>}
      </div>
      <div className="row" style={{ marginBottom: 14 }}>
        <select className="input" value={filters.category} onChange={(e) => set("category", e.target.value)} aria-label="Offence">
          <option value="">All offences</option>
          {meta.data?.categories.map((c) => <option key={c.id} value={c.id}>{CATEGORY_SHORT[c.id] ?? c.label}</option>)}
        </select>
        <select className="input" value={filters.station_id} onChange={(e) => set("station_id", e.target.value)} aria-label="Station">
          <option value="">All stations</option>
          {meta.data?.stations.map((s) => <option key={s.id} value={s.id}>{s.name.replace("Prohibition & Excise Station, ", "")}</option>)}
        </select>
        <select className="input" value={filters.year} onChange={(e) => set("year", e.target.value)} aria-label="Year">
          <option value="">All years</option>
          {(dept ? [2026, 2025] : [2026, 2025, 2024, 2023, 2022, 2021]).map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
        <select className="input" value={filters.origin} onChange={(e) => set("origin", e.target.value)} aria-label="Where the case came from">
          <option value="">Register and u-FIR entries</option>
          <option value="register">Loaded register only</option>
          <option value="portal">Entered in u-FIR only</option>
        </select>
        {!dept && (
          <>
            <select className="input" value={filters.status} onChange={(e) => set("status", e.target.value)} aria-label="Status">
              <option value="">Any status</option>
              {Object.entries(STATUS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <label className="row small" style={{ gap: 6 }}>
              <input type="checkbox" checked={filters.with_documents === "true"} onChange={(e) => set("with_documents", e.target.checked ? "true" : "")} />
              With documents only
            </label>
          </>
        )}
      </div>
      <section className="card" style={{ padding: 0 }}>
        {list.isLoading ? <div style={{ padding: 20 }}><Loading /></div> : list.error ? <ErrorNote error={list.error} /> : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr><th>Crime no.</th><th>Registered</th><th>Kind of crime</th><th>Village</th><th className="num">Accused</th><th>{dept ? "Sections" : "Status"}</th><th>Source</th></tr>
              </thead>
              <tbody>
                {list.data!.items.map((c) => (
                  <tr key={c.case_id} className="row-link" onClick={() => nav(`/cases/${c.case_id}`)}>
                    <td><Link to={`/cases/${c.case_id}`} className="mono">{c.crime_key}</Link></td>
                    <td className="num">{fmtDate(c.date)}</td>
                    <td>{CATEGORY_SHORT[c.category] ?? c.category_label}</td>
                    <td>{c.village ?? "—"}</td>
                    <td className="num">{c.accused}</td>
                    <td className="small">{dept ? (c.charge ?? "—") : (STATUS_LABEL[c.status ?? ""] ?? c.status ?? "—")}</td>
                    <td>
                      {c.origin === "portal" ? (
                        <span className={`stamp ${c.entry_status === "draft" ? "amber" : "green"}`}>u-FIR · {c.entry_status}</span>
                      ) : c.has_documents ? <span className="stamp ink">docs</span> : <span className="small muted">register</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {pages > 1 && (
        <div className="row" style={{ marginTop: 12, justifyContent: "flex-end" }}>
          <button className="btn sm" disabled={filters.page <= 1} onClick={() => set("page", String(filters.page - 1))}>← Previous</button>
          <span className="small muted">Page {filters.page} of {pages}</span>
          <button className="btn sm" disabled={filters.page >= pages} onClick={() => set("page", String(filters.page + 1))}>Next →</button>
        </div>
      )}
    </div>
  );
}
