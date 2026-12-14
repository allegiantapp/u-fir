import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useI18n } from "../i18n";
import { Icon } from "../components/Icon";
import { ErrorNote, Loading } from "../components/ui";

interface Entry { id: number; ts: string; actor: string; action: string; entity: string | null; entity_id: string | null; model: string | null; payload: unknown; hash: string }

export default function AuditPage() {
  const { t } = useI18n();
  const log = useQuery({ queryKey: ["audit"], queryFn: () => api.get<Entry[]>("/audit?limit=200") });
  const verify = useQuery({ queryKey: ["audit-verify"], queryFn: () => api.get<{ ok: boolean; entries_checked: number; broken_at_id: number | null }>("/audit/verify") });
  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Governance</div>
          <h1>{t("Audit trail")}</h1>
          <p>
            Every AI output (extraction, suggestions, summaries, drafts, assistant answers) and every officer decision is recorded with
            who, when and which model. Each entry carries a fingerprint of the previous one, so any edit or deletion is detectable.
          </p>
        </div>
        {verify.data && (
          verify.data.ok ? (
            <span className="stamp green pop" style={{ fontSize: 12 }}><Icon name="shield" />Chain intact · {verify.data.entries_checked} entries</span>
          ) : (
            <span className="stamp tape pop" style={{ fontSize: 12 }}><Icon name="alert" />Tampering detected at #{verify.data.broken_at_id}</span>
          )
        )}
      </div>
      <section className="card" style={{ padding: 0 }}>
        {log.isLoading ? <div style={{ padding: 20 }}><Loading /></div> : log.error ? <ErrorNote error={log.error} /> : (
          <div className="table-wrap">
            <table className="data">
              <thead><tr><th>#</th><th>Time (UTC)</th><th>Who</th><th>Action</th><th>Record</th><th>Model</th><th>Details</th><th>Fingerprint</th></tr></thead>
              <tbody>
                {log.data!.map((e) => (
                  <tr key={e.id}>
                    <td className="num muted">{e.id}</td>
                    <td className="num small" style={{ whiteSpace: "nowrap" }}>{e.ts.replace("T", " ")}</td>
                    <td className="mono small">{e.actor}</td>
                    <td><span className="tag">{e.action.replace(/_/g, " ")}</span></td>
                    <td className="small">{e.entity ? `${e.entity} ${e.entity_id ?? ""}` : "—"}</td>
                    <td className="small muted">{e.model ?? "—"}</td>
                    <td className="mono small" style={{ maxWidth: 360, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={JSON.stringify(e.payload)}>
                      {e.payload ? JSON.stringify(e.payload) : ""}
                    </td>
                    <td className="mono small muted">{e.hash}…</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
