import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { Icon } from "../components/Icon";
import { Empty, ErrorNote, Loading, fmtDate } from "../components/ui";

interface Side { mention_id: number; name: string; father: string | null; age: number | null; village: string | null; phone: string | null; case_id: number; crime_key: string; date: string; person_id: number | null; person_cases: number | null }
interface Item { id: number; reason: string; score: number; payload: { evidence: Record<string, number> }; sides: Side[] }

const EVIDENCE_LABEL: Record<string, string> = { prior: "Starting point", name: "Name", father: "Father's name", age: "Age / birth year", residence: "Village", phone: "Phone", alias: "Alias" };

export default function ReviewPage() {
  const { t } = useI18n();
  const { can } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["review", "match"], queryFn: () => api.get<Item[]>("/review?kind=match&limit=25"), enabled: can("review_matches") });
  const decide = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: string }) => api.post(`/review/${id}`, { decision }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["review"] }),
  });
  if (!can("review_matches")) {
    return <div className="note info">Identity reviews are handled by district officers. Your station's extraction issues appear on each case file.</div>;
  }
  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Governance · human in the loop</div>
          <h1>{t("Review")}: possibly the same person</h1>
          <p>
            The system links records automatically only when it is very sure. These pairs are uncertain, so an officer decides.
            Decisions apply immediately, are honoured in every future run, and are recorded in the audit trail.
          </p>
        </div>
      </div>
      {q.isLoading && <Loading lines={6} />}
      {q.error && <ErrorNote error={q.error} />}
      {q.data?.length === 0 && <Empty>Nothing to review. Well done.</Empty>}
      <div className="stack">
        {q.data?.map((it) => (
          <section key={it.id} className="card">
            <div className="spread" style={{ marginBottom: 12 }}>
              <div className="row">
                <span className="stamp amber">{Math.round(it.score * 100)}% likely same</span>
                <span className="small muted">{it.reason}</span>
              </div>
              <div className="row" style={{ gap: 6 }}>
                <button className="btn sm good" onClick={() => decide.mutate({ id: it.id, decision: "merge" })}><Icon name="check" />{t("Merge")}</button>
                <button className="btn sm bad" onClick={() => decide.mutate({ id: it.id, decision: "split" })}><Icon name="x" />{t("Keep separate")}</button>
                <button className="btn sm ghost" onClick={() => decide.mutate({ id: it.id, decision: "skip" })}>{t("Skip")}</button>
              </div>
            </div>
            <div className="grid g-2" style={{ gap: 12 }}>
              {it.sides.map((s) => (
                <div key={s.mention_id} style={{ border: "1px solid var(--rule)", borderRadius: 6, padding: 12, background: "var(--card-2)" }}>
                  <div className="mono" style={{ fontSize: 15, fontWeight: 600 }}>{s.name}</div>
                  <dl className="facts" style={{ gridTemplateColumns: "repeat(2, minmax(0,1fr))", marginTop: 8 }}>
                    <div><dt>Father</dt><dd>{s.father ?? "—"}</dd></div>
                    <div><dt>Age</dt><dd>{s.age ?? "—"} <span className="small muted">on {fmtDate(s.date)}</span></dd></div>
                    <div><dt>Village</dt><dd>{s.village ?? "—"}</dd></div>
                    <div><dt>Phone</dt><dd className="mono">{s.phone ?? "—"}</dd></div>
                  </dl>
                  <div className="small" style={{ marginTop: 8 }}>
                    <Link to={`/cases/${s.case_id}`} className="mono">{s.crime_key}</Link>
                    {s.person_id && <> · currently <Link to={`/persons/${s.person_id}`}>person #{s.person_id}</Link> ({s.person_cases} cases)</>}
                  </div>
                </div>
              ))}
            </div>
            <div className="row small" style={{ marginTop: 10, gap: 14 }}>
              <span className="muted">Evidence (log-odds):</span>
              {Object.entries(it.payload.evidence).filter(([k]) => k !== "prior").map(([k, v]) => (
                <span key={k} style={{ color: v > 0 ? "var(--verified)" : "var(--tape-ink)" }}>
                  {v > 0 ? "▲" : "▼"} {EVIDENCE_LABEL[k] ?? k} {v > 0 ? "+" : ""}{v}
                </span>
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
