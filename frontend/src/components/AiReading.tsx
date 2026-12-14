import { useQuery } from "@tanstack/react-query";
import { api, type AiReading } from "../api";

type SystemInfo = { llm_provider: string; ai_stopped?: boolean | null; ai_stop_reason?: "limit" | "not_approved" | null;
  ai_spent_usd?: number | null; ai_limit_usd?: number | null };

const usd = (n: number | null | undefined) => "$" + (n ?? 0).toFixed(2);

/** Whether the AI model can read a picture now, and if not, why, in plain words. */
export function useAiReady(): { ready: boolean; why: string | null } {
  const sys = useQuery({ queryKey: ["system"], queryFn: () => api.get<SystemInfo>("/system"), refetchInterval: 20_000 });
  const s = sys.data;
  if (!s) return { ready: true, why: null };
  if (s.llm_provider === "offline") return { ready: false, why: "The AI model is switched off (offline mode)." };
  if (s.ai_stopped && s.ai_stop_reason === "limit")
    return { ready: false, why: `The AI spending limit has been reached (${usd(s.ai_spent_usd)} of ${usd(s.ai_limit_usd)}).` };
  if (s.ai_stopped) return { ready: false, why: "Paid AI calls are not approved at the moment." };
  return { ready: true, why: null };
}

/** What the AI model read on a handwritten or Telugu page, with every doubt shown for the officer to check. */
export function AiReadingPanel({ ai, compact = false }: { ai: AiReading; compact?: boolean }) {
  const doubts = ai.unsure.reduce((n, u) => n + u.words.length, 0) + ai.unreadable;
  const missing = ai.figures_not_on_paper;
  return (
    <div className="stack" style={{ gap: 8 }}>
      <div className={`note ${missing.length ? "" : "info"}`}>
        <b>Read by the AI model ({ai.model}).</b> AI-drafted: check every line against the paper before using it.{" "}
        {ai.handwritten ? "Handwritten" : "Printed or typed"}, {ai.language || "language not stated"}.
        {missing.length > 0 ? (
          <div style={{ marginTop: 6 }}>
            <b>Figures in the English version that are not in the writing on the paper:</b>{" "}
            <span className="mono">{missing.join(", ")}</span>. Correct or remove them.
          </div>
        ) : (
          <div style={{ marginTop: 6 }}>Every figure in the English version (dates, times, quantities, ages, numbers) is also in the writing as read.</div>
        )}
      </div>
      {ai.struck_out.length > 0 && (
        <div className="note">
          <b>Struck out on the paper:</b>
          <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{ai.struck_out.map((x, i) => <li key={i}>{x}</li>)}</ul>
        </div>
      )}
      {doubts > 0 ? (
        <div className="note">
          <b>The model was unsure of {doubts} word{doubts > 1 ? "s" : ""} (marked "check" in the text read):</b>
          <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
            {ai.unsure.map((u, i) => <li key={i}><b>{u.words.join(", ")}</b> <span className="muted small">in "{u.line}"</span></li>)}
            {ai.unreadable > 0 && <li>{ai.unreadable} place{ai.unreadable > 1 ? "s" : ""} could not be read at all, marked [unreadable]</li>}
          </ul>
        </div>
      ) : (
        <div className="small muted">The model marked no word as unsure. That is its own judgement, not a guarantee: still compare with the paper.</div>
      )}
      {ai.note && <div className="small"><b>The model's note:</b> {ai.note}</div>}
      {!compact && (
        <details>
          <summary className="small" style={{ cursor: "pointer" }}>The page in English, line by line ({ai.english_lines.length} lines)</summary>
          <div className="transcript" style={{ marginTop: 6 }}>{ai.english_lines.map((l, i) => <div key={i} className="tl">{l}</div>)}</div>
        </details>
      )}
    </div>
  );
}
