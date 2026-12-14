import { useEffect, useMemo, useRef, useState } from "react";
import type { LayoutLine, LayoutPage } from "../api";

/** The paper on screen while it is read, then a replay of the reading: line by line, in the order and at
 *  the places the reader found them. The reader itself finishes a page in a second or two and returns all
 *  of it at once; the replay is paced so that people watching can follow it. Lines read with low
 *  confidence are marked amber. */

const UNSURE = 0.8;

export function reducedMotion() {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

type Flat = LayoutLine & { page: number; index: number; g: number };

export function LiveScan({
  pictures, layout, duration = 3000, onProgress, onDone, maxHeight = 640, placeholder = "Reading…", caption,
}: {
  /** One picture per page; null where the paper has no picture (a Word, Excel or text file). */
  pictures: (string | null)[] | null;
  /** What the reader found; null while it is still working. */
  layout: LayoutPage[] | null;
  /** How long the replay takes (ms); 0 shows everything at once. */
  duration?: number;
  onProgress?: (shown: number, total: number) => void;
  onDone?: () => void;
  maxHeight?: number;
  placeholder?: string;
  caption?: string;
}) {
  const flat: Flat[] = useMemo(
    () => {
      let g = 0;
      return (layout ?? []).flatMap((p, page) => p.lines.map((l, index) => ({ ...l, page, index, g: g++ })));
    },
    [layout],
  );
  const total = flat.length;
  const [shown, setShown] = useState(0);
  const cb = useRef({ onProgress, onDone });
  cb.current = { onProgress, onDone };

  useEffect(() => {
    if (!layout) { setShown(0); return; }
    if (duration <= 0 || reducedMotion() || total === 0) {
      setShown(total);
      cb.current.onProgress?.(total, total);
      cb.current.onDone?.();
      return;
    }
    let n = 0;
    setShown(0);
    const step = Math.max(25, duration / total);
    const t = window.setInterval(() => {
      n += 1;
      setShown(n);
      cb.current.onProgress?.(n, total);
      if (n >= total) {
        window.clearInterval(t);
        window.setTimeout(() => cb.current.onDone?.(), 250);
      }
    }, step);
    return () => window.clearInterval(t);
  }, [layout, duration, total]);

  const waiting = !layout;
  const replaying = !!layout && shown < total;
  const now = replaying && shown > 0 ? flat[shown - 1] : null;
  const page = now ? now.page : 0;
  const picture = pictures?.[page] ?? null;
  const pageLines = flat.filter((l) => l.page === page);
  const pageCount = layout?.length ?? pictures?.length ?? 1;

  if (picture) {
    const bar = now?.box ? (now.box[1] + now.box[3]) / 2 : null;
    return (
      <figure className="live-scan-wrap">
        <div className="live-scan">
          <img src={picture} alt={caption ?? "The paper being read"} style={{ maxHeight }} draggable={false} />
          {pageLines.filter((l) => l.box && !waiting && l.g < shown).map((l) => {
            const [x0, y0, x1, y1] = l.box!;
            const isNow = now && l.g === shown - 1;
            return (
              <span key={`${l.page}-${l.index}`} className={`ocr-box ${l.score < UNSURE ? "unsure" : ""} ${isNow ? "now" : ""}`}
                title={l.score < UNSURE ? `Read with low confidence: ${l.text}` : l.text}
                style={{ left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%` }} />
            );
          })}
          {(waiting || replaying) && (
            <div className={`scan-bar ${waiting || bar === null ? "loop" : ""}`} style={!waiting && bar !== null ? { top: `${bar * 100}%` } : undefined} />
          )}
        </div>
        <figcaption className="small muted">
          {waiting ? placeholder : replaying ? `Reading line ${shown} of ${total}` : `${total} lines read`}
          {pageCount > 1 ? ` · page ${page + 1} of ${pageCount}` : ""}
          {caption ? ` · ${caption}` : ""}
        </figcaption>
      </figure>
    );
  }

  // No picture: a Word, Excel or text file, shown as a page of its text.
  const lines = waiting ? [] : pageLines;
  return (
    <figure className="live-scan-wrap">
      <div className="text-paper" style={{ maxHeight }}>
        {waiting && Array.from({ length: 9 }, (_, i) => <div key={i} className="tl-skel" style={{ width: `${55 + ((i * 37) % 40)}%` }} />)}
        {lines.map((l) => {
          const i = l.g;
          return <div key={`${l.page}-${l.index}`} className={`tl ${i < shown ? "read" : ""} ${now && i === shown - 1 ? "now" : ""}`}>{l.text}</div>;
        })}
        {waiting && <div className="scan-bar loop" />}
      </div>
      <figcaption className="small muted">
        {waiting ? placeholder : replaying ? `Reading line ${shown} of ${total}` : `${total} lines read`}
        {caption ? ` · ${caption}` : ""}
      </figcaption>
    </figure>
  );
}

/** The lines read so far, as text, newest last. */
export function Transcript({ layout, shown }: { layout: LayoutPage[] | null; shown: number }) {
  const flat = useMemo(() => (layout ?? []).flatMap((p) => p.lines), [layout]);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [shown]);
  if (!layout) return <div className="transcript muted small">The text will appear here as it is read.</div>;
  return (
    <div className="transcript">
      {flat.slice(0, shown).map((l, i) => (
        <div key={i} className={`tl ${i === shown - 1 && shown < flat.length ? "now" : ""} ${l.score < UNSURE ? "unsure" : ""}`}>
          {l.text}{l.score < UNSURE && <span className="unsure-tag" title="Read with low confidence: check against the paper">check</span>}
        </div>
      ))}
      <div ref={end} />
    </div>
  );
}
