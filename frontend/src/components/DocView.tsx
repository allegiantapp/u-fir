import { Fragment } from "react";
import type { Highlight } from "../api";

const KIND_LABEL: Record<Highlight["kind"], string> = {
  person: "Person",
  seizure: "Seizure",
  vehicle: "Vehicle",
  section: "Section",
};

/** Original document text with extracted values highlighted at their exact source position. */
export function DocView({ text, highlights }: { text: string; highlights: Highlight[] }) {
  const parts: React.ReactNode[] = [];
  let pos = 0;
  const sorted = [...highlights].sort((a, b) => a.start - b.start);
  sorted.forEach((h, i) => {
    if (h.start < pos || h.end <= h.start) return; // skip overlaps
    if (h.start > pos) parts.push(<Fragment key={`t${i}`}>{text.slice(pos, h.start)}</Fragment>);
    const conf = h.confidence !== undefined ? ` · confidence ${Math.round(h.confidence * 100)}%` : "";
    const invalid = h.kind === "section" && h.valid === false ? " · NOT in verified catalogue" : "";
    parts.push(
      <mark key={`h${i}`} className={h.kind} title={`${KIND_LABEL[h.kind]}: ${h.label}${conf}${invalid}`}>
        {text.slice(h.start, h.end)}
      </mark>,
    );
    pos = h.end;
  });
  if (pos < text.length) parts.push(<Fragment key="end">{text.slice(pos)}</Fragment>);
  return <div className="doc" tabIndex={0} aria-label="Original document">{parts}</div>;
}

export function HighlightLegend() {
  return (
    <div className="legend-hl" aria-label="Highlight legend">
      <span><i style={{ background: "var(--hl-person)" }} />Person</span>
      <span><i style={{ background: "var(--hl-seizure)" }} />Seizure</span>
      <span><i style={{ background: "var(--hl-vehicle)" }} />Vehicle</span>
      <span><i style={{ background: "var(--hl-section)", borderBottom: "2px solid var(--tape)" }} />Legal section</span>
    </div>
  );
}
