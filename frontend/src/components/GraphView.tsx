import { useEffect, useRef } from "react";
import cytoscape from "cytoscape";
import type { GraphElements } from "../api";

function cssVar(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** Colours for the separate groups in a "taken out" view; the first is the largest group. */
export const PIECE_COLOURS = ["#2d6aa8", "#c4502f", "#2c6a4c", "#8a5a00", "#6b4fa0", "#0f7f86", "#a23b72", "#5a6472"];

/** People as nodes (size = number of cases); links show co-accused, shared vehicles and shared phones. */
export function GraphView({ data, onPerson, height = 520, legend = true }: { data: GraphElements; onPerson?: (id: number) => void; height?: number; legend?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const ink = cssVar("--ink"), ink3 = cssVar("--ink-3"), s1 = cssVar("--series-1"), tape = cssVar("--tape"), card = cssVar("--card");
    const cy = cytoscape({
      container: ref.current,
      elements: data.elements as cytoscape.ElementDefinition[],
      wheelSensitivity: 0.25,
      style: [
        {
          selector: "node",
          style: {
            "background-color": (n: cytoscape.NodeSingular) =>
              n.data("piece") ? PIECE_COLOURS[(n.data("piece") - 1) % PIECE_COLOURS.length] : n.data("focus") ? tape : n.data("network") ? s1 : ink3,
            width: (n: cytoscape.NodeSingular) => 14 + Math.min(26, (n.data("cases") ?? 1) * 2.2),
            height: (n: cytoscape.NodeSingular) => 14 + Math.min(26, (n.data("cases") ?? 1) * 2.2),
            label: "data(label)",
            "font-family": "Public Sans, sans-serif",
            "font-size": 10,
            color: ink,
            "text-valign": "bottom",
            "text-margin-y": 4,
            "text-background-color": card,
            "text-background-opacity": 0.85,
            "text-background-padding": "2px",
            "border-width": 2,
            "border-color": card,
          },
        },
        {
          selector: "edge",
          style: {
            width: (e: cytoscape.EdgeSingular) => Math.min(6, 1 + (e.data("weight") ?? 1)),
            "line-color": ink3,
            "curve-style": "bezier",
            opacity: 0.75,
          },
        },
        { selector: "edge[kinds *= 'shared_vehicle']", style: { "line-style": "dashed", "line-color": s1 } },
        { selector: "edge[kinds *= 'shared_phone']", style: { "line-style": "dotted", "line-color": tape } },
        { selector: "edge[co_accused > 0]", style: { "line-style": "solid", "line-color": ink3 } },
        { selector: "node:selected", style: { "border-color": ink, "border-width": 3 } },
      ],
      layout: { name: "cose", animate: false, nodeRepulsion: () => 9000, idealEdgeLength: () => 70, randomize: false, padding: 24 } as cytoscape.LayoutOptions,
    });
    // `kinds` is an array; expose a joined string for the selectors above.
    cy.edges().forEach((e) => {
      const k = e.data("kinds");
      if (Array.isArray(k)) e.data("kinds", k.join(","));
    });
    cy.style().update();
    cy.on("tap", "node", (evt) => {
      const id = String(evt.target.id()).replace(/^P/, "");
      onPerson?.(Number(id));
    });
    return () => cy.destroy();
  }, [data, onPerson]);
  return (
    <>
      <div ref={ref} className="graph" style={{ height }} role="img" aria-label="Network graph of linked people" />
      {legend && <div className="graph-legend">
        <span><i style={{ borderTopColor: "var(--ink-3)" }} />Booked together</span>
        <span><i style={{ borderTopColor: "var(--series-1)", borderTopStyle: "dashed" }} />Same vehicle</span>
        <span><i style={{ borderTopColor: "var(--tape)", borderTopStyle: "dotted" }} />Same phone</span>
        <span>● size = number of cases · <span style={{ color: "var(--series-1)" }}>●</span> network member · <span style={{ color: "var(--tape)" }}>●</span> selected person</span>
      </div>}
    </>
  );
}
