import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { Icon } from "../components/Icon";
import { ErrorNote } from "../components/ui";

interface Msg {
  role: "user" | "assistant"; content: string; tools?: { tool: string; args: unknown }[]; mode?: string;
  steps?: string[]; answeredBy?: string; note?: string | null;
}
interface Reply { answer: string; tool_calls: { tool: string; args: unknown }[]; mode: string; steps: string[]; answered_by: string; note: string | null }

/** Questions that work on the department's test data (all answered from the records). */
const DEPT_EXAMPLES = [
  "How many cases under section 7-B in 2026?",
  "Tell me about case 3374/2025",
  "What is the punishment under section 8-B of the Prohibition Act?",
  "Which villages had the most cases in 2026?",
  "How many litres of illicit liquor were seized this year?",
  "Compare October 2026 with October 2025",
  "Accused waiting more than 180 days for arrest",
  "Tell me about Gadarada village",
  "Cases by month in 2026",
  "Which villages are likely to have cases next month?",
];
const HEAD_OFFICE_EXAMPLES = ["Which station has the most cases?", "How many cases in Eluru district in 2025?"];

/** Turns [case:12 KEY] and [person:5 Name] citations into links. */
function Rich({ text }: { text: string }) {
  const parts = text.split(/(\[(?:case|person):\d+[^\]]*\])/g);
  return (
    <>
      {parts.map((p, i) => {
        const m = p.match(/^\[(case|person):(\d+)\s*([^\]]*)\]$/);
        if (!m) return <span key={i}>{p}</span>;
        const [, kind, id, label] = m;
        return (
          <Link key={i} to={`/${kind === "case" ? "cases" : "persons"}/${id}`} className={kind === "case" ? "mono" : ""}>
            {label || `${kind} ${id}`}
          </Link>
        );
      })}
    </>
  );
}

export default function AssistantPage() {
  const { t } = useI18n();
  const { user, can } = useAuth();
  const [params] = useSearchParams();
  const [input, setInput] = useState(params.get("case") ? `Summarise case ${params.get("case")} and the history of its accused` : "");
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const end = useRef<HTMLDivElement>(null);
  const sys = useQuery({
    queryKey: ["system"],
    queryFn: () => api.get<{
      llm_provider: string; model_reasoning: string | null; model_chat?: string | null; dataset: { id: string };
      ai_spent_usd?: number | null; ai_limit_usd?: number | null; ai_stopped?: boolean | null; ai_stop_reason?: string | null;
    }>("/system"),
  });
  const qc = useQueryClient();
  const ask = useMutation({
    mutationFn: (history: Msg[]) =>
      api.post<Reply>("/assistant", { messages: history.map((m) => ({ role: m.role, content: m.content })) }),
    onSuccess: (r) => {
      setMsgs((m) => [...m, {
        role: "assistant", content: r.answer, tools: r.tool_calls, mode: r.mode, steps: r.steps, answeredBy: r.answered_by, note: r.note,
      }]);
      qc.invalidateQueries({ queryKey: ["system"] });  // the spend shown in the header moves at once
    },
  });
  useEffect(() => {
    // Braces matter: newer browsers return a Promise from scrollIntoView.
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs.length, ask.isPending]);

  const send = (text: string) => {
    if (!text.trim() || ask.isPending) return;
    const next = [...msgs, { role: "user" as const, content: text.trim() }];
    setMsgs(next);
    setInput("");
    ask.mutate(next);
  };
  const offline = sys.data?.llm_provider === "offline";
  const stopped = !offline && !!sys.data?.ai_stopped;
  const money = (v?: number | null) => "$" + (v ?? 0).toFixed(2);
  const dept = sys.data?.dataset?.id === "dept";
  const examples = dept
    ? [...DEPT_EXAMPLES, ...(user?.role === "station_officer" ? [] : HEAD_OFFICE_EXAMPLES)]
    : [
      "Who are the repeat offenders?",
      "Which villages are hotspots?",
      "Show the networks",
      ...(can("view_risk") ? ["Who is at high risk?"] : []),
      "How many ganja cases in 2025?",
      "Tell me about case 89/2026",
      "AP39 AB 1234",
    ];

  return (
    <div className="rise" style={{ maxWidth: 980 }}>
      <div className="page-head">
        <div>
          <div className="eyebrow">{user?.role_label}</div>
          <h1>{t("Assistant")}</h1>
          <p>
            Ask about any case, section, station, village or period. Answers come only from records you are allowed to see, use
            the same counting rule as the Reports screen, and say how they were worked out. Every question is recorded in the
            audit trail.
          </p>
          <div className={`note ${offline ? "info" : stopped ? "" : "ok"}`} style={{ marginTop: 8 }}>
            {stopped
              ? (sys.data?.ai_stop_reason === "limit"
                ? <><b>AI model: stopped, spending limit reached.</b> {money(sys.data?.ai_spent_usd)} used of the {money(sys.data?.ai_limit_usd)} limit
                  set in <code>.env</code>. No further call is made to the AI model; the fixed rules answer instead, and each answer
                  says so. To continue, raise <code>UFIR_SPEND_LIMIT_USD</code> in <code>.env</code>.</>
                : <><b>AI model: paused.</b> Paid calls are not approved in <code>.env</code>, so the fixed rules answer.</>)
              : offline
              ? <><b>AI model: off.</b> Questions are read by fixed rules (no AI, nothing leaves this computer). They cover the
                question types shown below; free questions and Telugu need the AI model.</>
              : <><b>AI model: on ({sys.data?.model_chat ?? sys.data?.model_reasoning}).</b> The model reads the question, chooses the look-ups and
                writes the reply; every figure still comes from the records.
                {sys.data?.ai_limit_usd != null && <> Spent so far: {money(sys.data?.ai_spent_usd)} of the {money(sys.data?.ai_limit_usd)} limit.</>}</>}
          </div>
        </div>
      </div>
      <div className="chat">
        {msgs.length === 0 && (
          <div className="suggest-chips">
            {examples.map((e) => <button key={e} onClick={() => send(e)}>{e}</button>)}
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.role === "assistant" ? <Rich text={m.content} /> : m.content}
            {m.role === "assistant" && (
              <div className="tools">
                <span className="small muted">Answered by {m.answeredBy ?? (m.mode === "offline" ? "fixed rules (no AI)" : m.mode)}</span>
                {(m.steps ?? []).map((st, j) => (
                  <span key={j} className="tag" title={JSON.stringify(m.tools?.[j]?.args ?? {})}>{st}</span>
                ))}
              </div>
            )}
            {m.note && <div className="small" style={{ marginTop: 6, color: "var(--tape)" }}>{m.note}</div>}
          </div>
        ))}
        {ask.isPending && <div className="msg"><span className="skeleton" style={{ display: "block", width: 220 }} /></div>}
        {ask.error && <ErrorNote error={ask.error} />}
        <div ref={end} />
        <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(input); }}>
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder={t("Ask a question")} aria-label={t("Ask a question")} />
          <button className="btn primary" disabled={!input.trim() || ask.isPending}><Icon name="chat" />{t("Send")}</button>
        </form>
      </div>
    </div>
  );
}
