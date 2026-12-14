import { Link } from "react-router-dom";
import type { RiskInfo } from "../api";
import { Icon } from "./Icon";

export const CATEGORY_SHORT: Record<string, string> = {
  illicit_distillation: "Illicit distillation",
  id_liquor_transport: "ID liquor possession / transport",
  fermented_wash: "Fermented wash",
  ndpl_transport: "Non-duty-paid liquor",
  belt_shop: "Belt shop (unlicensed sale)",
  ganja: "Ganja",
};

export const STATUS_LABEL: Record<string, string> = {
  under_investigation: "Under investigation",
  charge_sheeted: "Charge sheet filed",
  closed: "Closed",
};

export function fmtDate(d?: string | null) {
  if (!d) return "—";
  const x = new Date(d);
  return x.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function StatusStamp({ status }: { status: string }) {
  const key = status.toLowerCase();
  if (key.includes("charge")) return <span className="stamp green"><Icon name="check" />Charge sheet filed</span>;
  if (key.includes("closed")) return <span className="stamp ink">Closed</span>;
  return <span className="stamp amber">Under investigation</span>;
}

export function RiskBadge({ risk, compact }: { risk: RiskInfo | null | undefined; compact?: boolean }) {
  if (!risk) return null;
  const label = { high: "High", medium: "Medium", low: "Low" }[risk.band];
  return (
    <span className={`risk ${risk.band}`} title={`${Math.round(risk.score * 100)}% likelihood of a new case within 12 months`}>
      <i aria-hidden />
      {label} risk
      {!compact && (
        <>
          <span className="bar" aria-hidden>
            <b style={{ width: `${Math.round(risk.score * 100)}%` }} />
          </span>
          <span className="num muted">{Math.round(risk.score * 100)}%</span>
        </>
      )}
    </span>
  );
}

export function Reasons({ risk }: { risk: RiskInfo | null | undefined }) {
  if (!risk?.reasons?.length) return null;
  return (
    <ul className="reasons">
      {risk.reasons.filter((r) => r.text).map((r) => (
        <li key={r.feature}>{r.text}</li>
      ))}
    </ul>
  );
}

export function CaseLink({ id, label }: { id: number; label: string }) {
  return (
    <Link to={`/cases/${id}`} className="mono">
      {label}
    </Link>
  );
}

export function Loading({ lines = 4 }: { lines?: number }) {
  return (
    <div className="stack" style={{ gap: 10 }} aria-busy="true" aria-label="Loading">
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="skeleton" style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  return <div className="note">{error instanceof Error ? error.message : "Something went wrong"}</div>;
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="muted" style={{ padding: "18px 0" }}>{children}</div>;
}

/** Open the draft in a print window (plain text, as an officer would print it). */
export function printText(title: string, text: string) {
  const w = window.open("", "_blank", "width=820,height=900");
  if (!w) return;
  const pre = w.document.createElement("pre");
  pre.textContent = text;
  pre.style.cssText = "font: 13px/1.6 'Courier New', monospace; white-space: pre-wrap; margin: 28px;";
  w.document.title = title;
  w.document.body.appendChild(pre);
  w.focus();
  w.print();
}
