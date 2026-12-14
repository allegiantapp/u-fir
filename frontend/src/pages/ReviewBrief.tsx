import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { Icon } from "../components/Icon";
import { ErrorNote, Loading, printText } from "../components/ui";

interface Line { topic: string; text: string; check: string; kind: "count" | "forecast"; tab: string | null }
interface Brief {
  dataset: { id: string; label: string };
  scope: string; as_of: string; period: string; previous_period: string; forecast_month: string | null;
  lines: Line[]; text: string;
  ai?: { text: string; model: string; figures_not_in_counts: string[] };
}

/** A short brief to open a review meeting. Every line is a count from the register and says where to check it. */
export function ReviewBrief() {
  const q = useQuery({ queryKey: ["review-brief"], queryFn: () => api.get<Brief>("/reports/brief") });
  const sys = useQuery({ queryKey: ["system"], queryFn: () => api.get<{ llm_provider: string }>("/system") });
  const ai = useMutation({ mutationFn: () => api.post<Brief>("/reports/brief/ai") });
  const [copied, setCopied] = useState(false);
  if (q.isLoading) return <section className="card"><Loading lines={9} /></section>;
  if (q.error || !q.data) return <ErrorNote error={q.error} />;
  const d = q.data;
  const aiOff = !sys.data || sys.data.llm_provider === "offline";
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(d.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      printText("Review brief", d.text);
    }
  };

  return (
    <div className="grid g-main">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Brief for the review meeting</h2>
            <div className="small muted">{d.scope} · {d.dataset.label} · last 90 days: {d.period}</div>
          </div>
          <div className="row">
            <button className="btn sm" onClick={copy}><Icon name="doc" />{copied ? "Copied" : "Copy"}</button>
            <button className="btn sm" onClick={() => printText("Review brief", d.text)}><Icon name="download" />Print</button>
          </div>
        </div>
        <ol className="brief">
          {d.lines.map((ln, i) => (
            <li key={i}>
              <div className="row" style={{ gap: 8 }}>
                <span className="eyebrow">{ln.topic}</span>
                {ln.kind === "forecast"
                  ? <span className="stamp amber" style={{ transform: "none" }}>Forecast, not a count</span>
                  : <span className="stamp green" style={{ transform: "none" }}><Icon name="check" />Counted from the register</span>}
              </div>
              <p>{ln.text}</p>
              <div className="small muted">
                Where to check: {ln.tab ? <Link to={`/reports?tab=${ln.tab}`}>{ln.check}</Link> : ln.check}
              </div>
            </li>
          ))}
        </ol>
      </section>

      <div className="stack">
        <section className="card">
          <div className="card-head"><h2>How this was made</h2></div>
          <p className="small" style={{ marginTop: 0 }}>
            Each line is put together by fixed rules from the same counts as the tables on this screen, limited to your
            jurisdiction. No AI model writes it, so no figure can be invented. The comparison is the last 90 days of the
            register against the 90 days before ({d.previous_period}).
          </p>
          <p className="small muted" style={{ marginBottom: 0 }}>
            A rise or fall is named only when it is 5 cases or more. The forecast line is the one line that is not a
            count, and it is marked.
          </p>
        </section>
        <section className="card">
          <div className="card-head"><h2><Icon name="sparkle" size={18} />Reworded by the AI model</h2></div>
          <p className="small" style={{ marginTop: 0 }}>
            Optional. The model is given only the lines on the left and asked to turn them into one flowing brief. Any
            figure in its text that is not in those lines is listed below it.
          </p>
          {aiOff ? (
            <div className="note info">The AI model is switched off (offline mode). The brief on the left is complete without it.</div>
          ) : (
            <button className="btn" onClick={() => ai.mutate()} disabled={ai.isPending}>
              <Icon name="sparkle" />{ai.isPending ? "Writing…" : "Reword with the AI model"}
            </button>
          )}
          {ai.error !== null && <div style={{ marginTop: 10 }}><ErrorNote error={ai.error} /></div>}
          {ai.data?.ai && (
            <div style={{ marginTop: 12 }}>
              <div className="stamp amber" style={{ transform: "none" }}>AI-drafted wording · {ai.data.ai.model} · verify figures</div>
              <p style={{ whiteSpace: "pre-wrap" }}>{ai.data.ai.text}</p>
              {ai.data.ai.figures_not_in_counts.length > 0 ? (
                <div className="note warn">
                  <div className="warn-head">Check these</div>
                  These figures are in the AI text but not in the counts: {ai.data.ai.figures_not_in_counts.join(", ")}.
                </div>
              ) : (
                <div className="note ok">Every figure in the AI text was found in the counts on the left.</div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
