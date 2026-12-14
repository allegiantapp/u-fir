import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, fetchObjectUrl, openFile, upload, type AiReading, type LayoutPage, type Prefill } from "../api";
import { AiReadingPanel, useAiReady } from "../components/AiReading";
import { useAuth } from "../auth";
import { Icon } from "../components/Icon";
import { GuidancePanel, type Guidance } from "../components/Guidance";
import { LiveScan } from "../components/LiveScan";
import { ErrorNote, Loading } from "../components/ui";

interface PaperRead {
  scan_id: string; filename: string; kind: string; kind_label: string; how: string; pages: number;
  confidence: number | null; unsure_lines: string[]; telugu_characters: number; layout: LayoutPage[]; ai?: AiReading | null;
}
interface Person { name: string; role: string; label: string | null; status: string | null; father: string | null; age: number | null; village: string | null; rank?: string | null; papers: number[] }
interface Brief {
  answered_by: string; sample: boolean; summary: string; case_id?: number; crime_key?: string;
  papers: { ref: number; name: string; kind: string; kind_label: string; how: string | null; confidence: number | null; scan_id?: string }[];
  facts: { label: string; value: string; papers: number[] }[];
  people: Person[];
  seizures: { item: string; quantity: number; unit: string; agreed: boolean; by_paper: { paper: number; quantity: number }[] }[];
  vehicles: { registration: string; papers: number[] }[];
  lab: { sample: string; what: string; alcohol: string | null; opinion: string | null; supports_case: boolean | null; papers: number[] }[];
  timeline: { date: string; time: string | null; event: string; papers: number[] }[];
  checks: { level: "differs" | "missing" | "pending"; text: string; papers: number[] }[];
  needed_papers: { paper: string; present: boolean; papers: number[]; why: string | null }[];
  next_steps: string[];
  not_recognised: number[];
  ai?: { text: string; model: string; figures_not_in_papers: string[] };
  guidance?: Guidance | null;
}
type Item = {
  key: string; file: File; status: "waiting" | "reading" | "replaying" | "done" | "error"; res?: PaperRead; error?: string;
  /** Read by the AI model (handwriting, Telugu) rather than the offline reader. */
  ai: boolean;
  /** One picture per page: the file itself for a scan or photo, pages drawn by the server for a PDF; none for Word, Excel, text. */
  pictures: (string | null)[] | null;
};

const OK_TYPES = /\.(jpe?g|png|tiff?|bmp|webp|pdf|docx|xlsx|txt)$/i;
const IMAGE = /\.(jpe?g|png|bmp|webp)$/i; // pictures the browser can show itself (TIFF it cannot)
const EXT_LABEL = (name: string) => (name.match(/\.(\w+)$/)?.[1] ?? "").toUpperCase();
const SCAN = /\.(jpe?g|png|tiff?|bmp|webp|pdf)$/i; // papers that are pictures, which the AI model can read
const HOW: Record<string, string> = { ai_vision: "Handwriting or Telugu, read by the AI model", ocr: "Scan, read by the offline text reader", pdf_text: "PDF text", docx: "Word file", xlsx: "Excel sheet", txt: "Text file" };
const ROLE: Record<string, string> = { accused: "Accused", complainant: "Complainant", mediator: "Mediator", witness: "Witness" };
const LEVEL = {
  differs: { label: "Papers disagree", cls: "stamp tape" },
  missing: { label: "Missing", cls: "stamp amber" },
  pending: { label: "Pending", cls: "stamp ink" },
} as const;

function Refs({ refs, brief, open }: { refs: number[]; brief: Brief; open?: (ref: number) => void }) {
  if (!refs.length) return null;
  return (
    <span className="refs">
      {refs.map((r) => {
        const p = brief.papers.find((x) => x.ref === r);
        const title = p ? `${p.kind_label}: ${p.name}${open ? " (click to see the paper)" : ""}` : undefined;
        return open
          ? <button key={r} type="button" className="ref click" title={title} onClick={() => open(r)}>{r}</button>
          : <span key={r} className="ref" title={title}>{r}</span>;
      })}
    </span>
  );
}

/** A small picture of a paper for the row of papers. */
function Thumb({ x, n, active, onOpen }: { x: Item; n: number; active: boolean; onOpen: () => void }) {
  const pic = x.pictures?.[0];
  const lines = x.res?.layout?.[0]?.lines.slice(0, 30).map((l) => l.text).join("\n");
  return (
    <button type="button" className={`thumb ${x.status} ${active ? "active" : ""}`} disabled={x.status !== "done"} onClick={onOpen}
      title={x.status === "done" ? `${x.file.name}: click to see it full size` : x.file.name}>
      <span className="ref num">{n}</span>
      <div className="pic">
        {pic ? <img src={pic} alt="" /> : lines ? <div className="mini">{lines}</div> : <div className="ftype">{EXT_LABEL(x.file.name)}</div>}
      </div>
      <div className="lbl">
        {x.status === "waiting" && <span className="muted">waiting</span>}
        {(x.status === "reading" || x.status === "replaying") && <span style={{ color: "var(--series-1)" }}>reading…</span>}
        {x.status === "error" && <span style={{ color: "var(--tape-ink)" }}>could not be read</span>}
        {x.status === "done" && x.res && <><Icon name="check" size={11} /> {x.res.kind_label}</>}
      </div>
    </button>
  );
}

/** One paper full size, with the lines the reader found marked on it. */
function Lightbox({ x, n, onClose }: { x: Item; n: number; onClose: () => void }) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);
  if (!x.res) return null;
  const pages = x.pictures && x.pictures.some(Boolean) ? x.pictures : [null];
  return createPortal(
    <div className="lightbox" onClick={onClose} role="dialog" aria-modal="true" aria-label={x.file.name}>
      <div className="lightbox-card" onClick={(e) => e.stopPropagation()}>
        <div className="spread" style={{ marginBottom: 10, alignItems: "center" }}>
          <div>
            <span className="ref" style={{ marginRight: 6 }}>{n}</span>
            <b>{x.res.kind_label}</b> <span className="small muted">· {x.file.name} · {HOW[x.res.how] ?? x.res.how}
              {x.res.how === "ocr" ? ` · ${Math.round((x.res.confidence ?? 0) * 100)}% sure` : ""}</span>
          </div>
          <div className="row" style={{ gap: 6 }}>
            <button className="btn sm" onClick={() => openFile(`/scans/${x.res!.scan_id}`).catch(() => alert("The file could not be opened."))}>Open the original file</button>
            <button className="btn sm primary" onClick={onClose}>Close</button>
          </div>
        </div>
        <div className="lightbox-pages">
          {pages.map((pic, i) => (
            <LiveScan key={i} pictures={[pic]} layout={x.res!.layout[i] ? [x.res!.layout[i]] : []} duration={0} maxHeight={4000}
              caption={pages.length > 1 ? `page ${i + 1} of ${pages.length}` : undefined} />
          ))}
        </div>
        {x.res.ai ? (
          <div className="grid" style={{ gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr)", gap: 14, marginTop: 10 }}>
            <div>
              <div className="small muted" style={{ marginBottom: 4 }}>The writing as on the paper, read by the AI model</div>
              <div className="transcript">{x.res.ai.original_text.split("\n").map((l, i) => <div key={i} className="tl">{l}</div>)}</div>
            </div>
            <AiReadingPanel ai={x.res.ai} />
          </div>
        ) : (
          <div className="small muted" style={{ marginTop: 8 }}>
            {pages[0] ? "The boxes mark the lines the reader found; amber means it was less sure." : "A Word, Excel or text file, shown as the text read from it."}
          </div>
        )}
      </div>
    </div>,
    document.body,
  );
}

/** The brief as it builds up, while the rest of the papers are still being read. */
function LiveBrief({ b, read, total }: { b: Brief | null; read: number; total: number }) {
  if (!b) {
    return (
      <div className="live-brief">
        <h3>Brief so far</h3>
        <div className="small muted">The brief starts when the first paper is read, and grows with each paper.</div>
      </div>
    );
  }
  const problems = b.checks.filter((c) => c.level !== "missing");
  return (
    <div className="live-brief">
      <h3>Brief so far · from {read} of {total} papers</h3>
      {/* The count of missing papers means something only when every paper is in. */}
      <p className="brief-summary">{b.summary.replace(/\s*\d+ papers? read;[^.]*\./, "")}</p>
      {problems.length > 0 && (
        <>
          <h3>Needs attention</h3>
          <ul className="found-list">
            {problems.map((c) => (
              <li key={c.text}><span className={LEVEL[c.level].cls} style={{ transform: "none" }}>{LEVEL[c.level].label}</span><span>{c.text}</span></li>
            ))}
          </ul>
        </>
      )}
      {b.people.length > 0 && (
        <>
          <h3>Who is who</h3>
          <ul className="found-list">
            {b.people.map((p) => (
              <li key={p.name}>
                <span className="k">{p.label ?? ROLE[p.role] ?? p.role}</span>
                <span><b>{p.name}</b>{p.status ? ` · ${p.status}` : ""}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {b.seizures.length > 0 && (
        <>
          <h3>Property seized</h3>
          <ul className="found-list">
            {b.seizures.map((x) => (
              <li key={x.item}>
                <span className="k">{x.agreed ? "Seized" : "Differs"}</span>
                <span>{x.quantity} {x.unit} of {x.item} <span className="small muted">· papers {x.by_paper.map((y) => `${y.paper}: ${y.quantity}`).join(", ")}</span></span>
              </li>
            ))}
          </ul>
        </>
      )}
      {b.facts.length > 0 && (
        <>
          <h3>Facts</h3>
          <ul className="found-list">
            {b.facts.slice(0, 8).map((f) => <li key={f.label}><span className="k">{f.label}</span><span>{f.value}</span></li>)}
          </ul>
        </>
      )}
      <div className="small muted" style={{ marginTop: 10 }}>
        {b.timeline.length} events in the timeline so far. What is missing is worked out when every paper is in.
      </div>
    </div>
  );
}

export default function CasePapers() {
  const { can } = useAuth();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const caseId = params.get("case");
  const [items, setItems] = useState<Item[]>([]);
  const [drag, setDrag] = useState(false);
  const [fast, setFast] = useState(false);
  const [current, setCurrent] = useState<string | null>(null);
  const [opened, setOpened] = useState<string | null>(null);
  const [live, setLive] = useState<Brief | null>(null);
  const active = useRef<string | null>(null);
  const liveSeq = useRef(0);
  const sys = useQuery({ queryKey: ["system"], queryFn: () => api.get<{ llm_provider: string }>("/system") });
  const aiOn = (sys.data?.llm_provider ?? "offline") !== "offline";
  const aiReady = useAiReady();
  const [useAi, setUseAi] = useState(false);
  const qc = useQueryClient();

  /** `ai` says which papers the AI model reads; by default the scans and photos, when the box is ticked. */
  const add = (files: File[], ai: (f: File) => boolean = (f) => useAi && SCAN.test(f.name)) => {
    const keep = files.filter((f) => OK_TYPES.test(f.name) && !f.name.startsWith(".") && !f.name.startsWith("~$"));
    keep.sort((a, b) => ((a as any).webkitRelativePath || a.name).localeCompare((b as any).webkitRelativePath || b.name, undefined, { numeric: true }));
    setItems((cur) => [...cur, ...keep.map((file, i) => ({
      key: `${Date.now()}-${i}-${file.name}`, file, status: "waiting" as const, ai: ai(file),
      pictures: IMAGE.test(file.name) ? [URL.createObjectURL(file)] : null,
    }))]);
    brief.reset();
  };
  const clear = () => {
    setItems([]); setLive(null); setCurrent(null); setFast(false); brief.reset();
    active.current = null; liveSeq.current += 1;
  };
  const update = (key: string, patch: Partial<Item>) => setItems((cur) => cur.map((x) => (x.key === key ? { ...x, ...patch } : x)));
  const useSample = async () => {
    const list = (await (await fetch("/sample-case/index.json")).json()) as { file: string; ai?: boolean }[];
    const files = await Promise.all(list.map(async ({ file }) => new File([await (await fetch(`/sample-case/${encodeURIComponent(file)}`)).blob()], file)));
    clear();
    // The handwritten Telugu statement goes to the AI model when it is on; otherwise the offline reader tries.
    const byAi = new Set(list.filter((x) => x.ai).map((x) => x.file));
    add(files, (f) => byAi.has(f.name) && aiReady.ready);
  };

  // Read the papers one at a time. Each is shown while the reader works on it, then the reading is replayed
  // on screen; when the replay ends the brief so far is brought up to date and the next paper starts.
  useEffect(() => {
    const next = items.find((x) => x.status === "waiting");
    if (!next || active.current) return;
    active.current = next.key;
    setCurrent(next.key);
    update(next.key, { status: "reading" });
    upload<PaperRead>(`/papers/read${next.ai ? "?ai=true" : ""}`, next.file, next.file.name)
      .then(async (res) => {
        if (res.ai) qc.invalidateQueries({ queryKey: ["system"] });
        const pictures = /\.pdf$/i.test(next.file.name)
          ? await Promise.all(Array.from({ length: Math.min(res.pages, 10) }, (_, i) =>
              fetchObjectUrl(`/scans/${res.scan_id}/page/${i + 1}`).catch(() => null)))
          : next.pictures;
        if (active.current === next.key) update(next.key, { status: "replaying", res, pictures });
      })
      .catch((e: Error) => {
        if (active.current !== next.key) return;
        active.current = null;
        update(next.key, { status: "error", error: e.message });
      });
  }, [items]); // eslint-disable-line react-hooks/exhaustive-deps

  const done = items.filter((x) => x.status === "done" && x.res);
  const allRead = items.length > 0 && items.every((x) => x.status === "done" || x.status === "error");
  const ids = done.map((x) => x.res!.scan_id);
  const reading = items.find((x) => x.key === current);

  const replayed = (key: string) => {
    if (active.current !== key) return;
    active.current = null;
    const now = items.map((x) => (x.key === key ? { ...x, status: "done" as const } : x));
    setItems(now);
    const sofar = now.filter((x) => x.status === "done" && x.res).map((x) => x.res!.scan_id);
    const left = now.some((x) => x.status === "waiting");
    if (left && sofar.length) {
      const seq = ++liveSeq.current;
      api.post<Brief>("/papers/brief", { scan_ids: sofar, partial: true })
        .then((b) => { if (seq === liveSeq.current) setLive(b); })
        .catch(() => undefined);
    }
  };

  const brief = useMutation({ mutationFn: (ai: boolean) => api.post<Brief>("/papers/brief", { scan_ids: ids, ai }) });
  useEffect(() => {
    if (allRead && ids.length && !brief.data && !brief.isPending && !brief.error) brief.mutate(false);
  }, [allRead, ids.length]); // eslint-disable-line react-hooks/exhaustive-deps

  const saved = useQuery({ queryKey: ["papers-brief", caseId], queryFn: () => api.get<Brief>(`/cases/${caseId}/papers-brief`), enabled: !!caseId });
  const b = caseId ? saved.data : brief.data;
  // The papers the brief was made from: kept with the case, or just read here.
  const briefIds = caseId ? (b?.papers.map((p) => p.scan_id).filter((x): x is string => !!x) ?? []) : ids;
  const startCase = useMutation({
    mutationFn: () => api.post<Prefill>("/papers/prefill", { scan_ids: ids }),
    onSuccess: (p) => nav("/register", { state: { prefill: p, scanName: `${ids.length} papers of the case` } }),
  });
  const hasFir = done.some((x) => x.res!.kind === "fir");
  // A paper number in the brief -> that paper, full size (papers are numbered in the order they were read).
  const openRef = caseId ? undefined : (ref: number) => {
    const sid = [...new Set(ids)][ref - 1];
    const it = done.find((x) => x.res!.scan_id === sid);
    if (it) setOpened(it.key);
  };
  const openedItem = items.find((x) => x.key === opened);

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Case work</div>
          <h1>Case papers → brief</h1>
          <p>
            Put in all the papers of one case: FIR, seizure mahazar, arrest memo, statements, the chemical examiner's report,
            property sheets. Scans, photos, PDFs, Word and Excel files. Each is read on this computer and recognised;
            then they are read together into a brief: the facts, who is who, a timeline, where the papers disagree and what is missing.
          </p>
        </div>
      </div>

      {caseId ? (
        <div className="row" style={{ marginBottom: 14 }}>
          <Link className="btn sm" to={`/cases/${caseId}`}>← Back to the case</Link>
          {saved.data && <span className="small muted">Papers kept with case <span className="mono">{saved.data.crime_key}</span></span>}
        </div>
      ) : (
        <section className="card" style={{ marginBottom: 16 }}>
          <div className="card-head"><h2>1 · The papers</h2>{items.length > 0 && <button className="btn sm ghost" onClick={clear}>Clear</button>}</div>
          <div
            className={`paper-drop ${drag ? "over" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); add(Array.from(e.dataTransfer.files)); }}
          >
            <div className="row" style={{ justifyContent: "center", gap: 10 }}>
              <button className="btn primary" onClick={useSample} disabled={items.some((x) => x.status === "reading")}>
                <Icon name="folder" />Use the sample case folder (8 made-up papers)
              </button>
              <label className="btn" style={{ cursor: "pointer" }}>
                <Icon name="folder" />Choose a folder
                <input type="file" multiple style={{ display: "none" }} {...({ webkitdirectory: "", directory: "" } as Record<string, string>)}
                  onChange={(e) => { add(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
              </label>
              <label className="btn" style={{ cursor: "pointer" }}>
                <Icon name="doc" />Choose files
                <input type="file" multiple accept="image/*,.pdf,.docx,.xlsx,.txt" style={{ display: "none" }}
                  onChange={(e) => { add(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
              </label>
            </div>
            <div className="small muted" style={{ textAlign: "center", marginTop: 8 }}>
              or drop files here · up to 25 papers · printed English is read on this computer
            </div>
            <label className="row small" style={{ gap: 8, justifyContent: "center", marginTop: 8, cursor: "pointer" }}>
              <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} />
              <span><b>Handwritten or Telugu papers:</b> read the scans and photos with the AI model (about half a minute and 10 cents a page;
                the picture is sent to the AI model)</span>
            </label>
            {!aiReady.ready && (
              <div className="small muted" style={{ textAlign: "center", marginTop: 4 }}>
                {aiReady.why} Handwritten and Telugu papers are tried by the offline reader, which reads them poorly or not at all.
              </div>
            )}
          </div>

          {items.length > 0 && (
            <>
              <div className="spread" style={{ marginTop: 14, marginBottom: 6, alignItems: "center" }}>
                <div className="small"><b>{done.length} of {items.length} papers read</b>
                  {items.some((x) => x.status === "error") && <span className="muted"> · {items.filter((x) => x.status === "error").length} could not be read</span>}
                </div>
                {!allRead && <button className="btn sm ghost" onClick={() => setFast(true)} disabled={fast}>Skip the animation</button>}
              </div>
              <div className="progress" style={{ marginBottom: 10 }}><div style={{ width: `${(items.filter((x) => x.status === "done" || x.status === "error").length / items.length) * 100}%` }} /></div>
              <div className="thumbs">
                {items.map((x, i) => <Thumb key={x.key} x={x} n={i + 1} active={x.key === current && !allRead} onOpen={() => setOpened(x.key)} />)}
              </div>
              {items.filter((x) => x.status === "error").map((x) => (
                <div key={x.key} className="small" style={{ color: "var(--tape-ink)" }}>{x.file.name}: {x.error}</div>
              ))}
              {allRead && items.filter((x) => x.status === "done" && x.res && !x.res.ai && x.res.how === "ocr"
                && (x.res.telugu_characters > 0 || (x.res.confidence ?? 1) < 0.85)).map((x) => (
                <div key={`ai-${x.key}`} className="note info" style={{ marginTop: 8 }}>
                  <b>Paper {items.indexOf(x) + 1} ({x.file.name}) {x.res!.telugu_characters > 0 ? "has Telugu writing" : "was read with low confidence"}.</b>{" "}
                  If it is handwritten or in Telugu, the offline reader cannot read it properly.{" "}
                  <button className="btn sm primary" disabled={!aiReady.ready}
                    onClick={() => { brief.reset(); setLive(null); update(x.key, { status: "waiting", ai: true, res: undefined }); }}>
                    Read it again with the AI model
                  </button>{" "}
                  <span className="small muted">{aiReady.ready ? "About half a minute and 10 cents." : aiReady.why}</span>
                </div>
              ))}
              {!allRead && reading && (
                <div className="desk">
                  <div>
                    <div className="desk-paper-head">
                      <div><span className="ref" style={{ marginRight: 6 }}>{items.indexOf(reading) + 1}</span>
                        <b>{reading.res ? reading.res.kind_label : "Reading…"}</b> <span className="small muted">· {reading.file.name}</span></div>
                      <span className="small muted">{reading.res ? HOW[reading.res.how] ?? reading.res.how : ""}</span>
                    </div>
                    <LiveScan key={reading.key} pictures={reading.pictures} layout={reading.status === "replaying" && reading.res ? reading.res.layout : null}
                      duration={fast ? 0 : Math.min(2600, Math.max(1300, (reading.res?.layout[0]?.lines.length ?? 20) * 70))}
                      onDone={() => replayed(reading.key)} maxHeight={560}
                      placeholder={reading.ai ? "Sent to the AI model, which is reading the handwriting (about half a minute)…"
                        : /\.pdf$/i.test(reading.file.name) ? "Opening the PDF and reading it on this computer…"
                        : IMAGE.test(reading.file.name) ? "Reading the scan on this computer…" : "Opening the file…"} />
                  </div>
                  <LiveBrief b={live} read={done.length} total={items.length} />
                </div>
              )}
            </>
          )}
        </section>
      )}

      {(brief.isPending || saved.isLoading) && <section className="card"><div className="small muted" style={{ marginBottom: 8 }}>Putting the brief together from all the papers…</div><Loading lines={6} /></section>}
      {brief.error && !brief.data && <ErrorNote error={brief.error} />}
      {saved.error && <ErrorNote error={saved.error} />}

      {b && (
        <>
          <section className="card brief" style={{ marginBottom: 16 }}>
            <div className="card-head">
              <h2>{caseId ? "Brief from the papers" : "2 · Brief of the case"}</h2>
              <div className="row" style={{ gap: 8 }}>
                {b.sample && <span className="stamp amber">Sample · made up</span>}
                {!caseId && (
                  <button className="btn sm" onClick={() => brief.mutate(true)} disabled={!aiOn || brief.isPending}
                    title={aiOn ? "The AI model writes the brief from the same papers" : "The AI model is switched off. The brief below is put together by fixed rules."}>
                    <Icon name="sparkle" />Write it with AI
                  </button>
                )}
              </div>
            </div>
            <p className="brief-summary">{b.summary}</p>
            <div className="small muted">
              {b.answered_by}, from {b.papers.length} papers. Each fact shows the numbers of the papers it comes from.
              {!aiOn && " The AI model is switched off; when it is on, it can also write the brief in its own words from the same papers, and every figure it writes is checked against them."}
            </div>
            {b.ai && (
              <div className="note info" style={{ marginTop: 12 }}>
                <div style={{ fontWeight: 600, marginBottom: 6 }}>Written by AI model {b.ai.model} from the papers. Check every fact before using it.</div>
                <div style={{ whiteSpace: "pre-wrap" }}>{b.ai.text}</div>
                {b.ai.figures_not_in_papers.length > 0 && (
                  <div style={{ marginTop: 8, color: "var(--tape-ink)" }}>Figures in the AI text that are not in any paper: {b.ai.figures_not_in_papers.join(", ")}. Correct or ignore them.</div>
                )}
              </div>
            )}
          </section>

          <div style={{ marginBottom: 16 }}>
            <GuidancePanel rules={b.guidance} showSummary={false} title="Questions and next steps"
              ask={briefIds.length ? { kind: "brief", scan_ids: briefIds } : null}
              todo={{ kind: "browser", key: `papers:${[...briefIds].sort().join(",")}` }} />
          </div>

          <div className="grid g-main">
            <div className="stack">
              <section className="card">
                <div className="card-head"><h2>Facts of the case</h2></div>
                <table className="data">
                  <tbody>
                    {b.facts.map((f) => <tr key={f.label}><td className="muted small" style={{ width: 170 }}>{f.label}</td><td>{f.value} <Refs refs={f.papers} brief={b} open={openRef} /></td></tr>)}
                    {b.vehicles.map((v) => <tr key={v.registration}><td className="muted small">Vehicle</td><td className="mono">{v.registration} <Refs refs={v.papers} brief={b} open={openRef} /></td></tr>)}
                  </tbody>
                </table>
              </section>

              {b.seizures.length > 0 && (
                <section className="card">
                  <div className="card-head"><h2>Property seized, paper by paper</h2></div>
                  <div className="table-wrap">
                    <table className="data">
                      <thead><tr><th>Item</th>{b.papers.map((p) => <th key={p.ref} className="num" title={`${p.kind_label}: ${p.name}`}>{p.ref}</th>)}<th /></tr></thead>
                      <tbody>
                        {b.seizures.map((s) => (
                          <tr key={s.item}>
                            <td><b>{s.item}</b><div className="small muted">{s.quantity} {s.unit} in most papers</div></td>
                            {b.papers.map((p) => {
                              const v = s.by_paper.find((x) => x.paper === p.ref);
                              return <td key={p.ref} className={`num ${v && v.quantity !== s.quantity ? "qty-odd" : ""}`}>{v ? v.quantity : <span className="muted">·</span>}</td>;
                            })}
                            <td>{s.agreed ? <span className="stamp green">agree</span> : <span className="stamp tape">differ</span>}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <div className="small muted" style={{ marginTop: 6 }}>Columns are the paper numbers. Sample bottles are not counted as seizures.</div>
                </section>
              )}

              {b.lab.length > 0 && (
                <section className="card">
                  <div className="card-head"><h2>Chemical examiner's findings</h2></div>
                  <table className="data">
                    <thead><tr><th>Sample</th><th>Alcohol</th><th>Opinion</th></tr></thead>
                    <tbody>
                      {b.lab.map((x) => (
                        <tr key={x.sample}>
                          <td><b>{x.sample}</b><div className="small muted">{x.what}</div></td>
                          <td className="num">{x.alcohol ?? "—"}</td>
                          <td>{x.opinion ?? "—"} <Refs refs={x.papers} brief={b} open={openRef} />{x.supports_case === false && <div className="stamp tape">does not support the case</div>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              )}

              <section className="card">
                <div className="card-head"><h2>Timeline</h2><span className="small muted">from the dates and times written in the papers</span></div>
                <ul className="timeline">
                  {b.timeline.map((e, i) => (
                    <li key={i}>
                      <div className="small muted">{e.date}{e.time ? `, ${e.time}` : " (time not written)"}</div>
                      <div>{e.event} <Refs refs={e.papers} brief={b} open={openRef} /></div>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="card">
                <div className="card-head"><h2>Who is who</h2></div>
                <table className="data">
                  <thead><tr><th /><th>Name</th><th>Role</th><th>In papers</th></tr></thead>
                  <tbody>
                    {b.people.map((p) => (
                      <tr key={p.name}>
                        <td>{p.label && <span className="accno">{p.label}</span>}</td>
                        <td>
                          <b>{p.name}</b>
                          <div className="small muted">{[p.rank, p.father && `S/o ${p.father}`, p.age && `${p.age} yrs`, p.village].filter(Boolean).join(" · ")}</div>
                        </td>
                        <td>
                          {ROLE[p.role] ?? p.role}
                          {p.status === "arrested" && <div><span className="stamp green">arrested</span></div>}
                          {p.status === "to be arrested" && <div><span className="stamp tape">to be arrested</span></div>}
                        </td>
                        <td><Refs refs={p.papers} brief={b} open={openRef} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            </div>

            <div className="stack">
              <section className="card">
                <div className="card-head"><h2>Needs attention</h2><span className="small muted">{b.checks.length}</span></div>
                {b.checks.length === 0 ? <div className="note ok">The papers agree and nothing needed is missing.</div> : (
                  <ul className="checks">
                    {b.checks.map((c, i) => (
                      <li key={i}><span className={LEVEL[c.level].cls}>{LEVEL[c.level].label}</span><div>{c.text}</div></li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="card">
                <div className="card-head"><h2>Papers a charge sheet needs</h2></div>
                <ul className="needlist">
                  {b.needed_papers.map((n) => (
                    <li key={n.paper} className={n.present ? "have" : "lack"}>
                      <Icon name={n.present ? "check" : "x"} />
                      <div>{n.paper} {n.present ? <Refs refs={n.papers} brief={b} open={openRef} /> : <span className="small muted">{n.why ? `: ${n.why}` : ""}</span>}</div>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="card">
                <div className="card-head"><h2>Next steps</h2></div>
                <ol className="reasons" style={{ fontSize: 14 }}>{b.next_steps.map((s) => <li key={s} style={{ marginBottom: 4 }}>{s}</li>)}</ol>
              </section>

              <section className="card">
                <div className="card-head"><h2>The papers</h2></div>
                <table className="data">
                  <tbody>
                    {b.papers.map((p) => (
                      <tr key={p.ref}>
                        <td>{openRef ? <button type="button" className="ref click" onClick={() => openRef(p.ref)} title="See the paper">{p.ref}</button> : <span className="ref">{p.ref}</span>}</td>
                        <td><b>{p.kind_label}</b><div className="small muted">{p.name}</div></td>
                        <td className="small muted">{p.how ? HOW[p.how] ?? p.how : ""}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {b.not_recognised.length > 0 && <div className="small muted" style={{ marginTop: 6 }}>Paper {b.not_recognised.join(", ")} was not recognised; it is still read for names, quantities and dates.</div>}
              </section>

              {!caseId && can("register_case") && (
                <section className="card">
                  <div className="card-head"><h2>3 · Keep as a case</h2></div>
                  <p className="small" style={{ marginTop: 0 }}>
                    Opens the Register form filled from the FIR among these papers. The officer checks it; on saving, all {ids.length} papers are kept with the case.
                  </p>
                  <button className="btn primary" disabled={!hasFir || startCase.isPending} onClick={() => startCase.mutate()}>
                    <Icon name="plus" />{startCase.isPending ? "Filling…" : "Start a case from these papers"}
                  </button>
                  {!hasFir && <div className="small muted" style={{ marginTop: 6 }}>There is no FIR among these papers.</div>}
                  {startCase.error && <ErrorNote error={startCase.error} />}
                </section>
              )}
            </div>
          </div>
        </>
      )}
      {openedItem && <Lightbox x={openedItem} n={items.indexOf(openedItem) + 1} onClose={() => setOpened(null)} />}
    </div>
  );
}
