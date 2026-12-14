import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, download, openFile, type CaseDetail, type Draft, type Suggestion } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { DocView, HighlightLegend } from "../components/DocView";
import { Icon } from "../components/Icon";
import { GuidancePanel, type Guidance } from "../components/Guidance";
import { ErrorNote, Loading, Reasons, RiskBadge, StatusStamp, fmtDate, printText } from "../components/ui";

const DOC_LABEL: Record<string, string> = { fir: "FIR", case_diary: "Case diary, Part I", chargesheet: "Charge sheet", scan: "Scanned paper" };

export default function CaseFile() {
  const { id } = useParams();
  const { t, lang } = useI18n();
  const q = useQuery({ queryKey: ["case", id], queryFn: () => api.get<CaseDetail>(`/cases/${id}`) });
  const [docIdx, setDocIdx] = useState(0);
  useEffect(() => setDocIdx(0), [id]);

  if (q.isLoading) return <Loading lines={10} />;
  if (q.error || !q.data) return <ErrorNote error={q.error} />;
  const d = q.data;
  const c = d.case;
  const repeat = d.accused.filter((a) => a.case_count > 1).length;
  const doc = d.documents[docIdx];
  const dept = c.dataset?.id === "dept";
  const portal = c.origin === "portal";

  return (
    <div className="rise">
      <header className="file-head">
        <div className="spread" style={{ alignItems: "flex-start" }}>
          <div>
            <div className="crime">{c.crime_key} · {c.station}</div>
            <h1 style={{ marginTop: 4 }}>{c.category_label}</h1>
            <div className="row" style={{ marginTop: 8 }}>
              {c.sample ? <span className="stamp sample">Sample · made up</span> : <span className="stamp green">Department test data</span>}
              {portal && (
                <span className={`stamp ${c.entry_status === "draft" ? "amber" : "green"}`}>
                  <Icon name={c.entry_status === "draft" ? "edit" : "lock"} />
                  Entered in u-FIR · {c.entry_status === "draft" ? "draft, not yet finalised" : `FIR finalised by ${c.finalised_by}`}
                </span>
              )}
              {c.status && c.status !== "Not recorded in the register" && <StatusStamp status={c.status} />}
              {repeat > 0 && <span className="stamp tape"><Icon name="people" />{repeat} repeat offender{repeat > 1 ? "s" : ""}</span>}
              {d.linked_cases.length > 0 && <span className="stamp ink"><Icon name="link" />Linked to {d.linked_cases.length} cases</span>}
              {d.accused.some((a) => a.network_id) && <span className="stamp tape"><Icon name="network" />Network</span>}
            </div>
          </div>
          <div className="row">
            <Link to={`/assistant?case=${c.id}`} className="btn"><Icon name="chat" />Ask about this case</Link>
          </div>
        </div>
        <dl className="facts">
          <div><dt>{t("Registered")}</dt><dd>{fmtDate(c.registered_on)}</dd></div>
          <div>
            <dt>{t("Place")}</dt>
            <dd>
              {c.village ? (
                <Link to={`/villages/${c.village.id}`}>{lang === "te" && c.village.name_te ? c.village.name_te : c.village.name}</Link>
              ) : (c.place_text ?? "—")}
              {c.village && c.place_text && dept && <div className="small muted">{c.place_text}</div>}
            </dd>
          </div>
          <div><dt>{t("Station")}</dt><dd>{c.station.replace("Prohibition & Excise Station, ", "")}, {c.district}</dd></div>
          <div><dt>{t("Seized")}</dt><dd>{d.seizures.map((s) => s.text).join("; ") || "—"}{c.vehicles_count > 0 && d.vehicles.length === 0 ? `; ${c.vehicles_count} vehicle(s)` : ""}</dd></div>
          {c.charge_text && <div><dt>Sections as charged</dt><dd>{c.charge_text}</dd></div>}
          {c.detected_by && <div><dt>Detected by</dt><dd>{c.detected_by}</dd></div>}
        </dl>
      </header>

      {portal && <EntryBar d={d} />}

      {d.gaps.length > 0 && (
        <div className="note" style={{ marginBottom: 18 }}>
          <b>{t("Needs attention")}:</b> {d.gaps.join(" · ")}
        </div>
      )}

      <div style={{ marginBottom: 18 }}>
        <CaseGuidance caseId={c.id} auto={portal} />
        <div style={{ marginTop: 18 }}><CaseFeedback caseId={c.id} /></div>
      </div>

      <div className="grid g-main">
        <div className="stack">
          <section className="card">
            <div className="card-head">
              <h2><Icon name="doc" size={18} />{t("Original documents")}</h2>
              <HighlightLegend />
            </div>
            {d.documents.length === 0 ? (
              <div>
                {c.brief && (
                  <>
                    <div className="eyebrow" style={{ marginBottom: 4 }}>{portal ? "Facts as entered" : "Description in the register"}</div>
                    <p style={{ margin: "0 0 10px", lineHeight: 1.6 }}>{c.brief}</p>
                  </>
                )}
                {c.sections_text && c.sections_text !== c.charge_text && (
                  <div className="small muted" style={{ marginBottom: 6 }}>Section of law exactly as written: <span className="mono">{c.sections_text}</span></div>
                )}
                {c.accused_note && <div className="small muted" style={{ marginBottom: 6 }}>Accused column in the register: <span className="mono">{c.accused_note}</span> (nobody is named)</div>}
                <div className="muted small">
                  {portal
                    ? "This case was entered in u-FIR. Its FIR and other documents are in the Documents panel below."
                    : dept
                      ? "The department's test data gives one register line per case and no document files. The facts on this page are that line, as given."
                      : "This case exists only in the case register (no scanned documents in the dataset). Structured facts on the right come from the register entry."}
                </div>
              </div>
            ) : (
              <>
                <div className="doc-tabs" role="tablist">
                  {d.documents.map((x, i) => (
                    <button key={x.id} role="tab" aria-selected={i === docIdx} onClick={() => setDocIdx(i)}>
                      {x.title ?? DOC_LABEL[x.doc_type] ?? x.doc_type} {!x.title && <span className="muted" style={{ fontWeight: 400 }}>{fmtDate(x.doc_date)}</span>}
                      {x.language !== "en" && <span className="tag" style={{ marginLeft: 6, padding: "0 5px" }}>{x.language === "te" ? "తెలుగు" : "EN+తె"}</span>}
                    </button>
                  ))}
                </div>
                <DocView text={doc.text} highlights={doc.highlights} />
                {doc.doc_type === "scan" ? (
                  <div className="small muted spread" style={{ marginTop: 8, alignItems: "center" }}>
                    <span>
                      Text read by machine from the scanned paper the case was entered from (offline text reader). The officer's checked
                      entry is the record; this is kept beside it, unchanged. Highlights show where each fact was found.
                    </span>
                    <div className="row" style={{ gap: 6, flexShrink: 0 }}>
                      <button className="btn sm" style={{ whiteSpace: "nowrap" }} onClick={() => openFile(`/scans/${doc.sha256}`).catch(() => alert("The original file could not be opened."))}>
                        <Icon name="doc" />Open the original
                      </button>
                      <Link className="btn sm primary" style={{ whiteSpace: "nowrap" }} to={`/papers?case=${d.case.id}`}>
                        <Icon name="sparkle" />Brief from the papers
                      </Link>
                    </div>
                  </div>
                ) : (
                  <div className="small muted" style={{ marginTop: 8 }}>
                    Stored exactly as received (never modified). Highlights show where each extracted fact came from; extracted by{" "}
                    <b>{doc.extracted_by === "llm" ? "AI model" : "rules"}</b>. Hover a highlight for details.
                  </div>
                )}
              </>
            )}
          </section>

          <SummaryPanel caseId={c.id} drafts={d.drafts.filter((x) => x.kind === "summary")} />
          <DraftsPanel d={d} />
        </div>

        <div className="stack">
          <section className="card">
            <div className="card-head"><h2><Icon name="people" size={18} />{t("Accused")}</h2></div>
            {d.accused.map((a) => (
              <div key={`${a.person_id}-${a.accused_no}`} className="person-card">
                <span className="accno">A{a.accused_no ?? "?"}</span>
                <div>
                  {a.person_id ? <Link to={`/persons/${a.person_id}`}><b>{a.display_name}</b></Link> : <b>{a.display_name}</b>}
                  <div className="small muted">
                    {a.father && <>S/o {a.father} · </>}
                    {a.age && <>{a.age} yrs · </>}
                    {a.occupation && <>{a.occupation} · </>}
                    {a.address ?? a.village}
                    {a.phone && <> · {a.phone}</>}
                  </div>
                  {a.names_in_records.length > 1 && (
                    <div className="variants" title={t("Names in records")}>
                      {a.names_in_records.slice(0, 4).map((n) => <span key={n}>{n}</span>)}
                    </div>
                  )}
                  {a.risk && <div style={{ marginTop: 6 }}><RiskBadge risk={a.risk} /></div>}
                </div>
                <div style={{ textAlign: "right" }}>
                  {a.status === "arrested" && <span className="stamp green">Arrested{a.arrested_on ? ` ${a.arrested_on}` : ""}</span>}
                  {a.status === "to_be_arrested" && <span className="stamp tape">To be arrested</span>}
                  {a.status === "notice_issued" && <span className="stamp amber">Notice s.35(3)</span>}
                  {!dept && (a.case_count > 1 ? <span className="stamp tape">{a.case_count} cases</span> : <span className="stamp ink">1st case</span>)}
                </div>
              </div>
            ))}
            {d.accused.length === 0 && <div className="muted small">No accused is named{c.accused_note ? ` (register says: ${c.accused_note})` : ""}.</div>}
            {dept && !portal && d.accused.length > 0 && (
              <div className="small muted" style={{ marginTop: 8 }}>
                Names are masked by the department, so an accused is not linked to other cases here.
              </div>
            )}
          </section>

          <SectionsPanel d={d} />
          <FollowUpPanel d={d} />

          <section className="card">
            <div className="card-head"><h2><Icon name="car" size={18} />{t("Vehicles")}</h2></div>
            {d.vehicles.length === 0 ? (
              <div className="muted small">
                {c.vehicles_count > 0 ? `${c.vehicles_count} vehicle(s) counted in the register; the registration number is not given.` : "No vehicle recorded."}
              </div>
            ) : (
              <ul className="list">
                {d.vehicles.map((v) => (
                  <li key={v.registration} className="spread">
                    <Link to={`/search?q=${v.registration}`} className="mono">{v.registration}</Link>
                    <span className="small muted">{v.cases_with_this_vehicle > 1 ? <span className="stamp tape">in {v.cases_with_this_vehicle} cases</span> : "only this case"}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="card">
            <div className="card-head"><h2>{t("Timeline")}</h2></div>
            <ul className="timeline">
              {d.timeline.map((e, i) => (
                <li key={i} className={e.kind}>
                  <div className="small muted">{fmtDate(e.date)}</div>
                  <div>{e.event}{e.detail && <span className="muted"> · {e.detail}</span>}</div>
                </li>
              ))}
            </ul>
          </section>

          <section className="card">
            <div className="card-head"><h2><Icon name="link" size={18} />{t("Linked cases")}</h2><span className="small muted">{d.linked_cases.length}</span></div>
            {d.linked_cases.length === 0 ? <div className="muted small">No other case shares these people or vehicles.</div> : (
              <ul className="list">
                {d.linked_cases.slice(0, 12).map((l) => (
                  <li key={l.case_id}>
                    <div className="spread">
                      <Link to={`/cases/${l.case_id}`} className="mono">{l.crime_key}</Link>
                      <span className="small muted">{fmtDate(l.date)}</span>
                    </div>
                    <div className="small muted">
                      via {l.via.map((v) => (v.type === "vehicle" ? `vehicle ${v.label}` : v.label)).join(", ")}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

function SectionsPanel({ d }: { d: CaseDetail }) {
  const { t } = useI18n();
  const { can } = useAuth();
  const qc = useQueryClient();
  const gen = useMutation({
    mutationFn: () => api.post<Suggestion[]>(`/cases/${d.case.id}/suggest-sections`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["case", String(d.case.id)] }),
  });
  const decide = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: string }) => api.post(`/suggestions/${id}/decision`, { decision }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["case", String(d.case.id)] }),
  });
  const sugs = d.suggestions;
  return (
    <section className="card">
      <div className="card-head">
        <h2><Icon name="book" size={18} />{t("Sections")}</h2>
      </div>
      {d.sections.length > 0 ? (
        <ul className="list" style={{ marginBottom: 10 }}>
          {d.sections.map((s) => (
            <li key={`${s.act_id}-${s.section}-${s.source}`} className="spread">
              <div>
                <b>{s.act} s.{s.section}</b>
                <div className="small muted">{s.title}</div>
              </div>
              {s.valid ? (
                <span className={`stamp ${s.source === "officer" ? "green" : "ink"}`}>
                  {s.source === "officer" ? "accepted" : s.source === "register" ? "as charged" : "from document"}
                </span>
              ) : (
                <span className="stamp tape">not verified</span>
              )}
            </li>
          ))}
        </ul>
      ) : <div className="muted small">No sections recorded.</div>}

      <div className="divider" />
      <div className="spread" style={{ marginBottom: 10 }}>
        <h3>{t("Suggested sections")}</h3>
        <button className="btn sm" onClick={() => gen.mutate()} disabled={gen.isPending}>
          <Icon name="sparkle" />{gen.isPending ? "Working…" : sugs.length ? "Refresh" : "Suggest"}
        </button>
      </div>
      {gen.error && <ErrorNote error={gen.error} />}
      {sugs.length === 0 ? (
        <div className="small muted">
          Suggestions use the verified section catalogue, what similar earlier cases were charged with, and rules such as the
          NDPS quantity tiers. You decide; every decision is recorded.
        </div>
      ) : (
        <>
          {sugs[0]?.consistency_note && <div className="note info" style={{ marginBottom: 10 }}>{sugs[0].consistency_note}</div>}
          {sugs.map((s) => (
            <div key={s.id} className={`suggestion ${s.status}`}>
              <div className="spread" style={{ alignItems: "flex-start" }}>
                <div>
                  <div className="sec-id">s.{s.section} <span className="small muted" style={{ fontFamily: "var(--font-ui)", fontWeight: 500 }}>{s.act}</span></div>
                  <div className="small">{s.title}</div>
                </div>
                {s.status === "pending" ? (
                  can("decide_suggestions") ? (
                    <div className="row" style={{ gap: 6 }}>
                      <button className="btn sm good" onClick={() => decide.mutate({ id: s.id, decision: "accept" })}><Icon name="check" />{t("Accept")}</button>
                      <button className="btn sm bad" onClick={() => decide.mutate({ id: s.id, decision: "reject" })}><Icon name="x" />{t("Reject")}</button>
                    </div>
                  ) : <span className="small muted">for the SHO to decide</span>
                ) : (
                  <span className={`stamp pop ${s.status === "accepted" ? "green" : "ink"}`}>{s.status} · {s.decided_by}</span>
                )}
              </div>
              <div className="small" style={{ marginTop: 6, color: "var(--ink-2)" }}>{s.rationale}</div>
              {s.evidence && (
                <div style={{ marginTop: 6 }}>
                  {s.evidence.station_share !== null && (
                    <div className="evidence-bar"><span>This station</span><span className="track"><b style={{ width: `${(s.evidence.station_share ?? 0) * 100}%` }} /></span><span className="num">{Math.round((s.evidence.station_share ?? 0) * 100)}%</span></div>
                  )}
                  {s.evidence.state_share !== null && (
                    <div className="evidence-bar"><span>All stations</span><span className="track"><b style={{ width: `${(s.evidence.state_share ?? 0) * 100}%` }} /></span><span className="num">{Math.round((s.evidence.state_share ?? 0) * 100)}%</span></div>
                  )}
                </div>
              )}
              <details style={{ marginTop: 6 }}>
                <summary className="small" style={{ cursor: "pointer", color: "var(--navy)" }}>Section text &amp; penalty</summary>
                <div className="small" style={{ marginTop: 6 }}>{s.summary}</div>
                {s.penalty && <div className="small" style={{ marginTop: 4 }}><b>Penalty:</b> {s.penalty}</div>}
                {s.source_url && (
                  <a className="small" href={s.source_url} target="_blank" rel="noreferrer">Official source <Icon name="external" size={12} /></a>
                )}
              </details>
            </div>
          ))}
          <div className="small muted" style={{ marginTop: 8 }}>Generated by {sugs[0].generated_by}. Suggestions support, never replace, the officer's legal judgement.</div>
        </>
      )}
    </section>
  );
}

/** Summary, questions and next steps. Its own request, so the case file opens even if this cannot be worked
 *  out. The AI model's version is asked for by itself on cases entered in u-FIR; on register cases a button
 *  asks, so that browsing the register does not call the model on every case opened. */
function CaseGuidance({ caseId, auto }: { caseId: number; auto: boolean }) {
  const q = useQuery({ queryKey: ["case", String(caseId), "guidance"], queryFn: () => api.get<Guidance>(`/cases/${caseId}/guidance`), retry: false });
  if (q.isError) return null;
  return <GuidancePanel rules={q.data} ask={{ kind: "case", case_id: caseId }} auto={auto}
    todo={{ kind: "case", caseId, list: q.data?.todo }} />;
}

type FeedbackEntry = { id: number; by: string; by_name: string; at: string; text: string };

/** Officers' comments on the case, as a thread. Each post is added under the officer's name; earlier ones
 *  stay as they were, and each is recorded in the audit trail. */
function CaseFeedback({ caseId }: { caseId: number }) {
  const qc = useQueryClient();
  const { user } = useAuth();
  const key = ["case", String(caseId), "feedback"];
  const [text, setText] = useState("");
  const q = useQuery({ queryKey: key, queryFn: () => api.get<FeedbackEntry[]>(`/cases/${caseId}/feedback`), retry: false });
  const save = useMutation({
    mutationFn: () => api.post<FeedbackEntry[]>(`/cases/${caseId}/feedback`, { text }),
    onSuccess: (rows) => { qc.setQueryData(key, rows); setText(""); },
  });
  if (q.isError) return null;
  const rows = q.data ?? [];  // oldest first, as a conversation reads
  const post = () => { if (text.trim() && !save.isPending) save.mutate(); };
  return (
    <section className="card comments">
      <div className="card-head">
        <h2><Icon name="chat" size={18} />Comments{rows.length ? ` (${rows.length})` : ""}</h2>
        <span className="small muted">Officers' feedback on this case</span>
      </div>
      {rows.length === 0 ? (
        <div className="small muted" style={{ marginBottom: 12 }}>No comments yet. Be the first to add feedback on this case.</div>
      ) : (
        <ul className="comment-list">
          {rows.map((r) => (
            <li key={r.id} className={r.by === user?.username ? "mine" : ""}>
              <span className="comment-avatar" aria-hidden>{initials(r.by_name)}</span>
              <div className="comment-body">
                <div className="comment-head">
                  <b>{r.by_name}</b>
                  <span title={new Date(r.at).toLocaleString("en-IN")}>{ago(r.at)}</span>
                </div>
                <div className="comment-text">{r.text}</div>
              </div>
            </li>
          ))}
        </ul>
      )}
      <div className="comment-compose">
        <span className="comment-avatar" aria-hidden>{initials(user?.full_name || user?.username || "")}</span>
        <div style={{ flex: 1 }}>
          <textarea className="input" rows={2} value={text} maxLength={2000} onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); post(); } }}
            placeholder="Write a comment: what was found, what the suggestions missed, what to follow up…" aria-label="Write a comment" />
          <div className="spread" style={{ marginTop: 6, alignItems: "center" }}>
            <span className="small muted">Posted under your name with the time, kept with the case and recorded in the audit trail. Ctrl+Enter to post.</span>
            <button className="btn sm primary" disabled={!text.trim() || save.isPending} onClick={post}>
              {save.isPending ? "Posting…" : "Post comment"}
            </button>
          </div>
          {save.error && <ErrorNote error={save.error} />}
        </div>
      </div>
    </section>
  );
}

/** "SK" for "SHO, Korukonda"; "PO" for "Palasa Officer". */
function initials(name: string): string {
  const words = name.replace(/[^A-Za-z\s]/g, " ").split(/\s+/).filter(Boolean);
  return ((words[0]?.[0] ?? "") + (words[1]?.[0] ?? "")).toUpperCase() || "?";
}

/** "just now", "5 min ago", "3 h ago", then the date. */
function ago(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  if (mins < 24 * 60) return `${Math.round(mins / 60)} h ago`;
  return new Date(iso).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

function SummaryPanel({ caseId, drafts }: { caseId: number; drafts: Draft[] }) {
  const { t } = useI18n();
  const qc = useQueryClient();
  const gen = useMutation({
    mutationFn: () => api.post<Draft>(`/cases/${caseId}/summary`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["case", String(caseId)] }),
  });
  const latest = drafts[0];
  return (
    <section className="card">
      <div className="card-head">
        <h2><Icon name="sparkle" size={18} />{t("Summary")}</h2>
        <button className="btn sm" onClick={() => gen.mutate()} disabled={gen.isPending}>
          {gen.isPending ? "Working…" : latest ? "Regenerate" : t("Generate")}
        </button>
      </div>
      {gen.error && <ErrorNote error={gen.error} />}
      {latest ? (
        <>
          <p style={{ margin: 0, lineHeight: 1.65 }}>{latest.text}</p>
          <div className="small muted" style={{ marginTop: 8 }}>Generated by {latest.generated_by} · {fmtDate(latest.created_at)} · recorded in the audit trail</div>
        </>
      ) : (
        <div className="small muted">One paragraph covering the accused and their history, what was seized, the sections, status and what needs attention.</div>
      )}
    </section>
  );
}

interface DraftKindInfo { id: string; label: string; per_accused: boolean; own_layout: boolean; ai: boolean }

/** The entry of a case registered in u-FIR: edit it, finalise the FIR, or drop the draft. */
function EntryBar({ d }: { d: CaseDetail }) {
  const c = d.case;
  const qc = useQueryClient();
  const nav = useNavigate();
  const refresh = () => qc.invalidateQueries({ queryKey: ["case", String(c.id)] });
  const finalise = useMutation({ mutationFn: () => api.post(`/cases/${c.id}/finalise`), onSuccess: refresh });
  const remove = useMutation({ mutationFn: () => api.del(`/cases/${c.id}`), onSuccess: () => { qc.invalidateQueries(); nav("/cases?origin=portal"); } });
  if (c.entry_status !== "draft") {
    return (
      <div className="note ok" style={{ marginBottom: 18 }}>
        <b>FIR finalised</b> by {c.finalised_by} on {fmtDate(c.finalised_at)}. The entry and the FIR are locked; the lock is recorded in the
        audit trail with a fingerprint of the FIR text. Later steps are recorded under "After registration".
      </div>
    );
  }
  return (
    <div className="note info" style={{ marginBottom: 18 }}>
      <div className="spread" style={{ flexWrap: "wrap" }}>
        <div><b>Draft entry.</b> Check the details and the FIR below. You can change anything until you finalise.</div>
        {c.can_edit_entry && (
          <div className="row" style={{ gap: 6 }}>
            <Link to={`/cases/${c.id}/edit`} className="btn sm"><Icon name="edit" />Edit the entry</Link>
            <button className="btn sm good" disabled={finalise.isPending} onClick={() => { if (confirm("Finalise this FIR? After this the entry and the FIR cannot be changed.")) finalise.mutate(); }}>
              <Icon name="lock" />{finalise.isPending ? "Finalising…" : "Finalise the FIR"}
            </button>
            <button className="btn sm bad" disabled={remove.isPending} onClick={() => { if (confirm("Delete this draft entry?")) remove.mutate(); }}>Delete draft</button>
          </div>
        )}
      </div>
      {finalise.error && <div style={{ marginTop: 8 }}><ErrorNote error={finalise.error} /></div>}
      {remove.error && <div style={{ marginTop: 8 }}><ErrorNote error={remove.error} /></div>}
    </div>
  );
}

/** What happened after registration: arrests, lab report, charge sheet, confiscation, auction. */
function FollowUpPanel({ d }: { d: CaseDetail }) {
  const c = d.case;
  const { can } = useAuth();
  const qc = useQueryClient();
  const opts = useQuery({ queryKey: ["register-options"], queryFn: () => api.get<{ event_kinds: { id: string; label: string }[] }>("/register/options"), enabled: can("register_case") });
  const [kind, setKind] = useState("arrest");
  const [date, setDate] = useState("");
  const [accusedNo, setAccusedNo] = useState<number | "">("");
  const [detail, setDetail] = useState("");
  const [amount, setAmount] = useState("");
  const add = useMutation({
    mutationFn: () => api.post(`/cases/${c.id}/events`, { kind, event_date: date || null, accused_no: accusedNo === "" ? null : accusedNo, detail: detail || null, amount: amount ? Number(amount) : null }),
    onSuccess: () => { setDetail(""); setAmount(""); qc.invalidateQueries({ queryKey: ["case", String(c.id)] }); },
  });
  const needsAccused = ["arrest", "notice_served", "remand", "bail"].includes(kind);
  const open = c.origin === "register" || c.entry_status === "final";
  return (
    <section className="card">
      <div className="card-head"><h2><Icon name="review" size={18} />After registration</h2><span className="small muted">{d.events.length}</span></div>
      {d.events.length === 0 ? (
        <div className="muted small">
          Nothing recorded yet. {c.dataset?.id === "dept" && c.origin === "register" ? "The department's test data has no follow-up columns (charge sheet, confiscation, auction); they are recorded here from now on." : ""}
        </div>
      ) : (
        <ul className="list">
          {d.events.map((e) => (
            <li key={e.id}>
              <div className="spread"><b>{e.label}{e.accused_no ? ` · A${e.accused_no}` : ""}</b><span className="small muted">{fmtDate(e.date)}</span></div>
              <div className="small muted">{[e.detail, e.amount ? `Rs. ${e.amount.toLocaleString("en-IN")}` : null, `recorded by ${e.by}`].filter(Boolean).join(" · ")}</div>
            </li>
          ))}
        </ul>
      )}
      {can("register_case") && open && (
        <>
          <div className="divider" />
          <div className="form-grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
            <label className="field"><span>What happened</span>
              <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>
                {(opts.data?.event_kinds ?? [{ id: "arrest", label: "Accused arrested" }]).map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}
              </select>
            </label>
            <label className="field"><span>Date <i>(today if blank)</i></span><input className="input" type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
            {needsAccused && (
              <label className="field"><span>Accused</span>
                <select className="input" value={accusedNo} onChange={(e) => setAccusedNo(e.target.value ? Number(e.target.value) : "")}>
                  <option value="">Choose…</option>
                  {d.accused.filter((a) => a.accused_no !== null).map((a) => <option key={a.accused_no} value={a.accused_no!}>A{a.accused_no} {a.display_name}{a.status_label ? ` (${a.status_label})` : ""}</option>)}
                </select>
              </label>
            )}
            {kind === "auction" && <label className="field"><span>Amount realised (Rs.)</span><input className="input" inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>}
            <label className="field wide"><span>Details <i>(optional)</i></span><input className="input" value={detail} onChange={(e) => setDetail(e.target.value)} placeholder={kind === "arrest" ? "Place of arrest" : kind === "charge_sheet" ? "Charge sheet number, court" : ""} /></label>
          </div>
          {add.error && <div style={{ marginTop: 8 }}><ErrorNote error={add.error} /></div>}
          <div className="spread" style={{ marginTop: 10 }}>
            <span className="small muted">Recorded in the audit trail. Register counts stay as loaded; changes are shown beside them.</span>
            <button className="btn sm primary" disabled={add.isPending} onClick={() => add.mutate()}>{add.isPending ? "Saving…" : "Record"}</button>
          </div>
        </>
      )}
      {can("register_case") && !open && <div className="small muted" style={{ marginTop: 8 }}>Finalise the FIR to start recording what happens next.</div>}
    </section>
  );
}

function DraftsPanel({ d }: { d: CaseDetail }) {
  const { t } = useI18n();
  const { can } = useAuth();
  const qc = useQueryClient();
  const c = d.case;
  const caseId = c.id;
  const drafts = d.drafts.filter((x) => x.kind !== "summary");
  const meta = useQuery({ queryKey: ["meta"], queryFn: () => api.get<{ draft_kinds: DraftKindInfo[] }>("/meta") });
  const kinds = meta.data?.draft_kinds ?? [];
  const label = (k: string) => kinds.find((x) => x.id === k)?.label ?? k;
  const numbered = d.accused.filter((a) => a.accused_no !== null);
  const [kind, setKind] = useState<string>("fir");
  const [accusedNo, setAccusedNo] = useState<number | null>(numbered[0]?.accused_no ?? null);
  const spec = kinds.find((k) => k.id === kind);
  const forAccused = spec?.per_accused ? accusedNo : null;
  const current = drafts.find((x) => x.kind === kind && (!spec?.per_accused || x.accused_no === forAccused));
  const [text, setText] = useState(current?.text ?? "");
  useEffect(() => setText(current?.text ?? ""), [current?.id, current?.text]);
  const refresh = () => qc.invalidateQueries({ queryKey: ["case", String(caseId)] });
  const gen = useMutation({
    mutationFn: (ai: boolean) => api.post<Draft>(`/cases/${caseId}/drafts`, { kind, accused_no: forAccused, ai }),
    onSuccess: refresh,
  });
  const sys = useQuery({ queryKey: ["system"], queryFn: () => api.get<{ llm_provider: string; model_reasoning: string | null }>("/system") });
  const aiOn = (sys.data?.llm_provider ?? "offline") !== "offline";
  const word = useMutation({
    mutationFn: () => download(`/drafts/${current!.id}/word`, `${label(kind)} ${c.crime_key}`.replace(/[^A-Za-z0-9.-]+/g, "_") + ".docx"),
  });
  /** Redrafting starts again from the entry, so an officer's corrections would not be in the new version. Ask first. */
  const redraft = (ai: boolean) => {
    const edited = !!current && (current.edited || text !== current.text);
    if (edited && !confirm("This document has been corrected by an officer. Redrafting writes it again from the entry, "
      + "and those corrections will not be in the new version (the corrected version stays in the record). Redraft?")) return;
    gen.mutate(ai);
  };
  const pack = useMutation({
    mutationFn: () => api.post<{ created: { label: string; why: string }[]; kept: { label: string; reason: string }[] }>(`/cases/${caseId}/pack`),
    onSuccess: refresh,
  });
  const save = useMutation({ mutationFn: () => api.put<Draft>(`/drafts/${current!.id}`, { text }), onSuccess: refresh });
  if (!can("edit_drafts")) return null;
  const locked = kind === "fir" && c.origin === "portal" && c.entry_status === "final";
  return (
    <section className="card">
      <div className="card-head">
        <h2><Icon name="doc" size={18} />Documents</h2>
        <button className="btn primary sm" onClick={() => pack.mutate()} disabled={pack.isPending}>
          <Icon name="sparkle" />{pack.isPending ? "Preparing…" : "Generate FIR and all documents"}
        </button>
      </div>
      {pack.error && <ErrorNote error={pack.error} />}
      {pack.data && (
        <div className="note ok" style={{ marginBottom: 10 }}>
          <b>{pack.data.created.length} document(s) prepared:</b> {pack.data.created.map((x) => x.label).join("; ")}.
          {pack.data.kept.length > 0 && <> Kept as they are: {pack.data.kept.map((x) => `${x.label} (${x.reason})`).join("; ")}.</>}
        </div>
      )}
      <div className="small muted" style={{ marginBottom: 10 }}>
        One click prepares what this case needs: the FIR; grounds of arrest and intimation for each arrested accused; a notice for an
        accused given notice; the special report; an arrest card for each arrested accused; the remand report; the letter of advice to the
        Chemical Examiner; the vehicle confiscation proposal when a vehicle was seized; and the first case diary. The charge sheet is made when the investigation is complete. Each can also be made on its own:
      </div>
      <div className="row" style={{ gap: 6, marginBottom: 10 }}>
        <select className="input" value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Document">
          {kinds.map((k) => {
            const n = drafts.filter((x) => x.kind === k.id).length;
            return <option key={k.id} value={k.id}>{t(k.label)}{n ? ` (${n} ready)` : ""}</option>;
          })}
        </select>
        {spec?.per_accused && numbered.length > 0 && (
          <select className="input" value={accusedNo ?? ""} onChange={(e) => setAccusedNo(Number(e.target.value))} aria-label="Accused the document is for">
            {numbered.map((a) => <option key={a.accused_no} value={a.accused_no!}>A{a.accused_no} {a.display_name}</option>)}
          </select>
        )}
        {!locked && <button className="btn sm" onClick={() => redraft(false)} disabled={gen.isPending}>{gen.isPending ? "Drafting…" : current ? "Redraft" : t("Generate")}</button>}
        {spec?.ai && (
          <button className="btn sm" onClick={() => redraft(true)} disabled={gen.isPending || !aiOn}
            title={aiOn ? "The AI model writes the account of the case from the entry; the rest stays the department's format" : "The AI model is switched off"}>
            <Icon name="sparkle" />Draft the account with AI
          </button>
        )}
      </div>
      {gen.error && <ErrorNote error={gen.error} />}
      {spec?.ai && (
        <div className="small muted" style={{ marginBottom: 8 }}>
          {aiOn
            ? `AI drafting uses ${sys.data?.model_reasoning ?? "the configured model"}. It is given only this case's entry, writes one paragraph, and u-FIR lists any figure in it that is not in the entry. The officer checks and edits it.`
            : "AI drafting of the account is built but switched off: no AI model is running, so nothing leaves this computer. The document below is the department's format filled from the entry."}
        </div>
      )}
      {spec?.own_layout ? (
        <div className="note warn" role="note" style={{ marginBottom: 8 }}>
          <div className="warn-head">Layout not yet the department's</div>
          This is u-FIR's own layout. The department's remand report names this document, but its format has not been
          received. The details come from the case; the layout will be replaced with the department's when it arrives.
          The Word file carries the same warning in a box at the top.
        </div>
      ) : spec && (
        <div className="small muted" style={{ marginBottom: 8 }}>
          Follows the format supplied by the department. Blanks (____) are details the records do not hold, for the officer to fill.
          Text in [square brackets] is a note to the officer, to be removed before the document is signed.
        </div>
      )}
      {current ? (
        <>
          <textarea className="input" rows={18} value={text} onChange={(e) => setText(e.target.value)} aria-label={`${label(kind)} text`} readOnly={locked} />
          <div className="spread" style={{ marginTop: 8 }}>
            <span className="small muted">
              {locked ? "Finalised: this FIR can no longer be changed. " : ""}
              Drafted by {current.generated_by}{current.edited ? ` · edited by ${current.updated_by}` : ""}. Every edit is saved to the audit trail as a diff.
            </span>
            <div className="row" style={{ gap: 6 }}>
              <button className="btn sm" onClick={() => printText(`${label(kind)} - ${c.crime_key}`, text)}>Print</button>
              <button className="btn sm" onClick={() => word.mutate()} disabled={word.isPending || text !== current.text}
                title={text !== current.text ? "Save your edits first" : "On the department's paper size and font, with the form laid out as tables"}>
                <Icon name="download" />{word.isPending ? "Preparing…" : "Word file"}
              </button>
              {!locked && (
                <button className="btn primary sm" disabled={text === current.text || save.isPending} onClick={() => save.mutate()}>
                  {save.isPending ? "Saving…" : t("Save edits")}
                </button>
              )}
            </div>
          </div>
          {save.error && <ErrorNote error={save.error} />}
          {word.error && <ErrorNote error={word.error} />}
        </>
      ) : (
        <div className="small muted">Not prepared yet for this case. Use the button above, or "Generate" for this document alone.</div>
      )}
    </section>
  );
}
