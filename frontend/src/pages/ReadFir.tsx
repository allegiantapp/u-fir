import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, fetchObjectUrl, upload, type FirReading, type Highlight, type LayoutPage, type Prefill, type ScanReading } from "../api";
import { useAuth } from "../auth";
import { AiReadingPanel, useAiReady } from "../components/AiReading";
import { DocView, HighlightLegend } from "../components/DocView";
import { Icon } from "../components/Icon";
import { GuidancePanel } from "../components/Guidance";
import { LiveScan, Transcript } from "../components/LiveScan";
import { ErrorNote } from "../components/ui";

// A filled FIR in the department's earlier 15-item format. The people and the case are invented.
const SAMPLE = `FIRST INFORMATION REPORT
(Under Section 173 BNSS)
1. District Srikakulam Police Station Palasa Year 2026 FIR No. 112 Date 14-08-2026
2. Act A.P. Prohibition Act, 1995 Sections 7-B r/w 8-A, 8-B
3.
a. Occurrence of offence: Date 14-08-2026 Time Period 06:30 hrs
b. Information received at Police Station Date 14-08-2026 Time 08:00 hrs
c. General Diary Reference: Entry No_________ Time____________
4. Type of Information Written
5. Place of Occurrence:
a. Direction and distance from P.S 12 km North Beat No_______
b. Address Outskirts of Garudabhadra village, Palasa Mandal
c. In case., outside the limit of this P.S., then Name of Police Station__________ District__________
6. Complainant/Informant:
a. Name B. Srinivasa Rao
b. Father's/Husband's Name B. Appanna
c. Date/Year of Birth 1984
d. Nationality Indian
e. Address P&E Station, Palasa
7. Details of known/suspected/unknown accused with full particulars.
i. Kolla Venkata Ramana S/o Appa Rao, aged 37 yrs, R/o Garudabhadra
ii. Pilla Ramu @ Chinna S/o Suri, aged 29 yrs, R/o Garudabhadra
8. Reasons for delay in reporting by the complainant/informant Nil
9. Particulars of properties stolen 20 Ltrs of ID liquor in two plastic cans; Bajaj Pulsar AP 39 AB 1234
10. Total value of property stolen____________________
11. Inquest Report/U.D case NO., if any Nil
12. FIR Contents: On 14-08-2026 at 06:30 hrs, while conducting vehicular checking at the outskirts of Garudabhadra village, the accused were caught transporting 20 Ltrs of ID liquor in two plastic cans on a Bajaj Pulsar bearing No. AP 39 AB 1234.
13. Action Taken: Since the above information reveals commission of offence(s) u/s as mentioned at Item No.2:
1. Registered the case and took up the investigation
14. Signature/Thumb impression of the complainant/informant.
15. Date and time of dispatch to the court ___________________
`;

const FIELD_LABELS: [string, string][] = [
  ["district", "District"], ["station", "Police station"], ["year", "Year"], ["fir_no", "FIR number"], ["fir_date", "FIR date"],
  ["occurrence_date", "Date of occurrence"], ["occurrence_time", "Time of occurrence"],
  ["info_received_date", "Information received on"], ["info_received_time", "Information received at"],
  ["gd_entry_no", "General diary entry"], ["info_type", "Type of information"],
  ["direction_distance", "Direction and distance from station"], ["beat_no", "Beat number"], ["address", "Place of occurrence"],
  ["complainant_name", "Complainant"], ["complainant_father", "Complainant's father / husband"],
  ["complainant_birth", "Complainant's year of birth"], ["complainant_nationality", "Nationality"],
  ["complainant_address", "Complainant's address"], ["delay_reasons", "Reasons for delay"], ["property", "Property"],
  ["property_value", "Value of property"], ["inquest", "Inquest / U.D. case"], ["dispatch_to_court", "Dispatch to court"],
];

function highlightsOf(r: FirReading): Highlight[] {
  const out: Highlight[] = [];
  r.accused.forEach((a) => a.span && out.push({ start: a.span[0], end: a.span[1], kind: "person", label: a.accused_no ? `A${a.accused_no}` : "person" }));
  r.seizures.forEach((s) => out.push({ start: s.span[0], end: s.span[1], kind: "seizure", label: s.item }));
  r.vehicles.forEach((v) => out.push({ start: v.span[0], end: v.span[1], kind: "vehicle", label: v.registration }));
  r.sections.forEach((s) => out.push({ start: s.span[0], end: s.span[1], kind: "section", label: `${s.act} s.${s.section}`, valid: s.in_catalogue }));
  return out;
}

type Live = { name: string; isPdf: boolean; ai: boolean; pictures: (string | null)[] | null; layout: LayoutPage[] | null; res: ScanReading | null };
type Upload = { blob: Blob; name: string; ai: boolean };

/** What was found in the paper, each with how far into the reading its line comes (0 to 1), so that it can
 *  appear on screen when the replay reaches that line. */
function foundItems(res: ScanReading): { at: number; k: string; v: string }[] {
  const r = res.reading;
  const text = res.text;
  const n = Math.max(1, text.split("\n").length);
  const at = (start: number | undefined) => (start === undefined || start < 0 ? 1 : (text.slice(0, start).split("\n").length) / n);
  const out: { at: number; k: string; v: string }[] = [];
  if (r.crime_no) out.push({ at: at(text.indexOf(r.crime_no)), k: "FIR", v: r.crime_no });
  if (r.date) {
    const [y, m, d] = r.date.split("-");
    const shown = d && m && y ? `${d}-${m}-${y}` : r.date;
    out.push({ at: at(text.indexOf(shown)), k: "Date", v: shown });
  }
  if (r.place) {
    const place = r.place.replace(/^\s*[a-z]\.\s*address\s*/i, "");
    out.push({ at: at(text.indexOf(place.slice(0, 20))), k: "Place", v: place });
  }
  r.accused.forEach((a) => out.push({ at: at(a.span?.[0]), k: a.accused_no ? `Accused A${a.accused_no}` : "Person",
    v: [a.name, a.father && `S/o ${a.father}`, a.age && `${a.age} yrs`, a.village && `R/o ${a.village}`].filter(Boolean).join(", ") }));
  r.seizures.forEach((x) => out.push({ at: at(x.span[0]), k: "Seized", v: `${x.quantity} ${x.unit} of ${x.item}` }));
  r.vehicles.forEach((v) => out.push({ at: at(v.span[0]), k: "Vehicle", v: v.registration }));
  r.sections.forEach((x) => out.push({ at: at(x.span[0]), k: "Section", v: `${x.act} s.${x.section}` }));
  return out.sort((a, b) => a.at - b.at);
}

export default function ReadFir() {
  const { can } = useAuth();
  const nav = useNavigate();
  const [text, setText] = useState("");
  const [readText, setReadText] = useState("");
  const [scan, setScan] = useState<ScanReading | null>(null);
  const [live, setLive] = useState<Live | null>(null);
  const [shown, setShown] = useState({ n: 0, total: 0 });
  const [replayed, setReplayed] = useState(false);
  const [fast, setFast] = useState(false);
  // Handwriting and Telugu are read by the AI model; everything else by the offline reader.
  const [useAi, setUseAi] = useState(false);
  const [last, setLast] = useState<Upload | null>(null);
  const aiReady = useAiReady();
  const qc = useQueryClient();
  const tests = useQuery({
    queryKey: ["sample-scans"],
    queryFn: async () => (await (await fetch("/sample-scans/index.json")).json()) as { file: string; about: string; ai?: boolean }[],
    staleTime: Infinity,
  });
  const read = useMutation({
    mutationFn: (body: string) => api.post<FirReading>("/documents/read-fir", { text: body }),
    onSuccess: (_r, body) => setReadText(body),
  });
  const scanRead = useMutation({
    mutationFn: async (f: Upload) => {
      const res = await upload<ScanReading>(`/documents/read-scan${f.ai ? "?ai=true" : ""}`, f.blob, f.name);
      // A PDF has no picture of its own in the browser: the server draws its pages.
      const pictures = /\.pdf$/i.test(f.name)
        ? await Promise.all(Array.from({ length: Math.min(res.pages, 10) }, (_, i) =>
            fetchObjectUrl(`/scans/${res.scan_id}/page/${i + 1}`).catch(() => null)))
        : null;
      return { res, pictures };
    },
    onMutate: (f) => {
      const isPdf = /\.pdf$/i.test(f.name);
      setLast(f);
      setLive({ name: f.name, isPdf, ai: f.ai, pictures: isPdf ? null : [URL.createObjectURL(f.blob)], layout: null, res: null });
      setShown({ n: 0, total: 0 });
      setReplayed(false);
      setFast(false);
      setScan(null);
      read.reset();
    },
    onSuccess: ({ res, pictures }) => {
      if (res.ai) qc.invalidateQueries({ queryKey: ["system"] });  // the spend shown at the top moves on
      setLive((l) => l && { ...l, pictures: pictures ?? l.pictures, layout: res.layout, res });
      setScan(res);
      setText(res.text);
    },
    onError: () => { setLive(null); qc.invalidateQueries({ queryKey: ["system"] }); },
  });
  const pick = async (file: string, ai: boolean) => {
    setUseAi(ai);
    const blob = await (await fetch(`/sample-scans/${encodeURIComponent(file)}`)).blob();
    scanRead.mutate({ blob, name: file, ai });
  };
  const replayDone = () => {
    setReplayed(true);
    if (live?.res) read.mutate(live.res.text);
  };
  const busy = scanRead.isPending || (!!live?.res && !replayed);
  const found = useMemo(() => (live?.res ? foundItems(live.res) : []), [live?.res]);
  const progress = shown.total ? shown.n / shown.total : 0;
  const startCase = useMutation({
    mutationFn: () => api.post<Prefill>("/documents/prefill", { text, scan_id: scan?.scan_id ?? null }),
    onSuccess: (p) => nav("/register", { state: { prefill: p, scanName: scan?.filename ?? null } }),
  });
  const r = read.data;
  const form = r?.form;
  const required = form?.blank_items.filter((b) => b.required) ?? [];
  const optional = form?.blank_items.filter((b) => !b.required) ?? [];

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">FIR reader</div>
          <h1>Read an FIR</h1>
          <p>
            Upload a scanned or photographed paper, or paste the text of an FIR. u-FIR picks out the accused, property, vehicles and
            sections, and for the official format lists the items left blank. Nothing enters the records until an officer saves a
            case from it.
          </p>
        </div>
      </div>

      <section className="card" style={{ marginBottom: 18 }}>
        <div className="card-head">
          <h2><Icon name="doc" size={18} />Scanned paper</h2>
          <label className="btn sm primary" style={{ cursor: busy ? "default" : "pointer", opacity: busy ? 0.6 : 1 }}>
            {busy ? "Reading the scan…" : "Upload a scan or photo"}
            <input type="file" accept="image/*,.pdf" style={{ display: "none" }} disabled={busy}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) scanRead.mutate({ blob: f, name: f.name, ai: useAi }); e.target.value = ""; }} />
          </label>
        </div>
        <p className="small muted" style={{ marginTop: 0 }}>
          A picture (PNG, JPG, TIFF) or a PDF, up to 15 MB. Typed or printed English is read on this computer by an offline text
          reader: no AI model, nothing sent out. Handwriting and Telugu script need the AI model: tick the box below and the page
          picture is sent to the AI model (Claude), which writes out what is on the paper, line by line in its own script, and an
          English version. It takes about half a minute and about 10 cents a page.
        </p>
        <label className="row small" style={{ gap: 8, margin: "0 0 10px", alignItems: "center", cursor: "pointer" }}>
          <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} disabled={busy} />
          <span><b>Handwritten or in Telugu:</b> read with the AI model</span>
          {useAi && !aiReady.ready && <span className="stamp amber">{aiReady.why} The offline reader will be offered instead.</span>}
        </label>
        {tests.data && tests.data.length > 0 && (
          <>
            <div className="small" style={{ fontWeight: 600, margin: "4px 0 6px" }}>
              Test pictures <span className="stamp sample" style={{ marginLeft: 6 }}>Sample · made up</span>
              <span className="muted" style={{ fontWeight: 400 }}> · click one to read it, or upload the same files from the "Sample scans" folder</span>
            </div>
            <div className="test-pics" style={{ marginBottom: 14 }}>
              {tests.data.map((t) => (
                <button key={t.file} className="test-pic" disabled={busy} onClick={() => pick(t.file, !!t.ai)} title={t.about}>
                  <div className="pic">
                    {/\.pdf$/i.test(t.file) ? <span className="ext">PDF</span> : <img src={`/sample-scans/${encodeURIComponent(t.file)}`} alt="" loading="lazy" />}
                  </div>
                  <div className="small" style={{ fontWeight: 600, lineHeight: 1.25 }}>{t.file.replace(/^\d+\s+/, "").replace(/\.\w+$/, "")}</div>
                  <div className="small muted" style={{ lineHeight: 1.3 }}>{t.about}</div>
                  {t.ai && <div className="small" style={{ fontWeight: 600, color: "var(--navy)" }}>Read by the AI model</div>}
                </button>
              ))}
            </div>
          </>
        )}
        {scanRead.error && (
          <div className="stack" style={{ gap: 6 }}>
            <ErrorNote error={scanRead.error} />
            {last?.ai && (
              <div>
                <button className="btn sm" onClick={() => { setUseAi(false); scanRead.mutate({ ...last, ai: false }); }}>
                  Try the offline reader instead
                </button>{" "}
                <span className="small muted">It reads printed English well, handwriting poorly and Telugu not at all.</span>
              </div>
            )}
          </div>
        )}
        {live && (
          <div className="grid" style={{ gridTemplateColumns: "minmax(0, 1.15fr) minmax(0, 1fr)", gap: 16, alignItems: "start" }}>
            <LiveScan pictures={live.pictures} layout={live.layout} duration={fast ? 0 : Math.min(5200, Math.max(2600, (live.res?.lines ?? 20) * 170))}
              onProgress={(n, total) => setShown({ n, total })} onDone={replayDone} maxHeight={620}
              placeholder={live.ai ? "Sent to the AI model, which is reading the page (about half a minute)…"
                : live.isPdf ? "Opening the PDF and reading it on this computer…" : "Reading on this computer…"} caption={live.name} />
            <div className="stack" style={{ gap: 10 }}>
              <div>
                <div className="spread small" style={{ marginBottom: 4 }}>
                  <b>{!live.res ? "The reader is working on the paper" : replayed ? "Read" : "Reading the paper line by line"}</b>
                  {live.res && !replayed && <button className="btn sm ghost" onClick={() => setFast(true)}>Skip</button>}
                </div>
                <div className="progress"><div style={{ width: `${(live.res ? progress : 0.04) * 100}%` }} /></div>
              </div>
              <div>
                <div className="small muted" style={{ marginBottom: 4 }}>{live.ai ? "The writing as on the paper, read by the AI model" : "Text read"}</div>
                <Transcript layout={live.layout} shown={shown.n} />
              </div>
              <div>
                <div className="small muted" style={{ marginBottom: 4 }}>Found so far</div>
                {found.filter((f) => f.at <= progress + 1e-9).length === 0 ? (
                  <div className="small muted">Names, property, vehicles and sections appear here as their lines are read.</div>
                ) : (
                  <ul className="found-list">
                    {found.filter((f) => f.at <= progress + 1e-9).map((f, i) => (
                      <li key={`${f.k}-${i}`}><span className="k">{f.k}</span><span>{f.v}</span></li>
                    ))}
                  </ul>
                )}
              </div>
              {scan && replayed && scan.ai && (
                <>
                  <AiReadingPanel ai={scan.ai} compact />
                  <div className="small muted">
                    The English version is in the box below, where it can be corrected; the FIR reader and "Start a case from this"
                    work on it. The original picture is kept exactly as received (fingerprint{" "}
                    <span className="mono">{scan.scan_id.slice(0, 12)}…</span>) and is attached to the case if one is saved from it.
                  </div>
                </>
              )}
              {scan && replayed && !scan.ai && last && (scan.telugu_characters > 0 || (scan.how === "ocr" && (scan.confidence ?? 1) < 0.85)) && (
                <div className="note info" style={{ borderLeftWidth: 4 }}>
                  <b>{scan.telugu_characters > 0 ? "This paper has Telugu writing." : "Much of this paper was read with low confidence."}</b>{" "}
                  If it is handwritten or in Telugu, the offline reader cannot read it properly, and the text below is not reliable.
                  <div className="row" style={{ gap: 8, marginTop: 8, alignItems: "center" }}>
                    <button className="btn primary" disabled={!aiReady.ready || scanRead.isPending}
                      onClick={() => { setUseAi(true); scanRead.mutate({ ...last, ai: true }); }}>
                      Read it again with the AI model
                    </button>
                    <span className="small muted">{aiReady.ready ? "About half a minute and about 10 cents; the picture is sent to the AI model." : aiReady.why}</span>
                  </div>
                </div>
              )}
              {scan && replayed && !scan.ai && (
                <>
                  <div className={`note ${(scan.confidence ?? 0) >= 0.9 && !scan.unsure_lines.length ? "ok" : ""}`}>
                    <b>{scan.how === "pdf_text" ? "Text taken from the PDF." : "Read by the offline text reader."}</b>{" "}
                    {scan.lines} lines{scan.how === "ocr" ? `, average confidence ${Math.round((scan.confidence ?? 0) * 100)}%` : ""}.
                    The text is in the box below, where it can be corrected before reading again.
                    {scan.unsure_lines.length > 0 && (
                      <>
                        <div style={{ marginTop: 6 }}><b>Read with low confidence (amber on the picture), check against the paper:</b></div>
                        <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{scan.unsure_lines.map((l, i) => <li key={i} className="mono small">{l}</li>)}</ul>
                      </>
                    )}

                  </div>
                  <div className="small muted">
                    The original file is kept exactly as received (fingerprint <span className="mono">{scan.scan_id.slice(0, 12)}…</span>)
                    and is attached to the case if one is saved from it. The reader finishes the page in a second or two; the screen
                    replays what it found, line by line, at the places it found them.
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-head">
          <h2><Icon name="doc" size={18} />FIR text</h2>
          <div className="row" style={{ gap: 6 }}>
            <button className="btn sm ghost" onClick={() => setText(SAMPLE)}>Use a sample</button>
            <button className="btn sm primary" disabled={!text.trim() || read.isPending} onClick={() => read.mutate(text)}>
              {read.isPending ? "Reading…" : "Read"}
            </button>
          </div>
        </div>
        {scan?.ai && text && (
          <div className="small muted" style={{ margin: "0 0 6px" }}>
            The English version written by the AI model ({scan.ai.model}) from the page. AI-drafted: check it against the paper.
          </div>
        )}
        <textarea className="input" rows={12} value={text} onChange={(e) => setText(e.target.value)} aria-label="FIR text"
          placeholder="Paste the FIR here" />
        {read.error && <ErrorNote error={read.error} />}
      </section>

      {r && (!live || replayed) && (
        <div className="stack" style={{ marginTop: 18 }}>
          {can("register_case") && (
            <section className="card spread" style={{ alignItems: "center" }}>
              <div>
                <h2 style={{ margin: 0 }}>Start a case from this paper</h2>
                <div className="small muted">
                  Fills the "Register a case" form with what was read{scan ? ", and attaches the scan to the case" : ""}. You check
                  every field before saving; nothing is saved until you do.
                </div>
              </div>
              <button className="btn primary" disabled={startCase.isPending || text !== readText} onClick={() => startCase.mutate()}
                title={text !== readText ? "The text was changed: press Read again first" : undefined}>
                <Icon name="plus" />{startCase.isPending ? "Filling…" : "Start a case from this"}
              </button>
              {startCase.error && <ErrorNote error={startCase.error} />}
            </section>
          )}
          <GuidancePanel rules={r.guidance} ask={readText.trim() ? { kind: "reading", text: readText } : null}
            todo={{ kind: "browser", key: `fir:${readText}` }} />
          <div className={`note ${r.official_format ? (required.length ? "" : "ok") : "info"}`}>
            {!r.official_format && "Read as free text: this is not one of the department's FIR formats, so no completeness check was made."}
            {r.official_format && !required.length && "Official FIR format. Every essential item is filled."}
            {r.official_format && required.length > 0 && (
              <>
                <b>Official FIR format, {required.length} essential item{required.length > 1 ? "s" : ""} blank:</b>
                <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                  {required.map((b) => <li key={b.item}>Item {b.item}: {b.name}</li>)}
                </ul>
              </>
            )}
          </div>

          <section className="card">
            <div className="card-head">
              <h2>What was found</h2>
              <span className="small muted">
                {[r.crime_no && `FIR ${r.crime_no}`, r.date, r.place].filter(Boolean).join(" · ")}
              </span>
            </div>
            <ul className="list">
              {r.accused.map((a, i) => (
                <li key={`a${i}`}>
                  <b>{a.accused_no ? `A${a.accused_no} ` : ""}{a.name}</b>{a.alias ? ` @ ${a.alias}` : ""}
                  <span className="small muted">
                    {[a.father && `S/o ${a.father}`, a.age && `${a.age} yrs`, a.village && `R/o ${a.village}`].filter(Boolean).map((x) => ` · ${x}`).join("")}
                  </span>
                </li>
              ))}
              {r.seizures.map((s, i) => <li key={`s${i}`}>Seized: <b>{s.quantity} {s.unit}</b> of {s.item}</li>)}
              {r.vehicles.map((v) => <li key={v.registration}>Vehicle: <span className="mono">{v.registration}</span></li>)}
              {r.sections.map((s, i) => (
                <li key={`x${i}`} className="spread">
                  <span>{s.act} s.{s.section}</span>
                  <span className={`stamp ${s.in_catalogue ? "green" : "amber"}`}>{s.in_catalogue ? "verified section" : "not in catalogue"}</span>
                </li>
              ))}
              {!r.accused.length && !r.seizures.length && !r.vehicles.length && !r.sections.length && (
                <li className="small muted">No accused, property, vehicle or section could be read from this text.</li>
              )}
            </ul>
          </section>

          {form && (
            <section className="card">
              <div className="card-head"><h2>Form items</h2></div>
              <div className="table-wrap">
                <table className="data">
                  <tbody>
                    {FIELD_LABELS.filter(([k]) => form.fields[k]).map(([k, label]) => (
                      <tr key={k}><td className="muted" style={{ width: "40%" }}>{label}</td><td>{form.fields[k]}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {optional.length > 0 && (
                <div className="small muted" style={{ marginTop: 10 }}>
                  Also blank: {optional.map((b) => `item ${b.item} (${b.name.toLowerCase()})`).join("; ")}.
                </div>
              )}
            </section>
          )}

          <section className="card">
            <div className="card-head"><h2>Where each fact came from</h2><HighlightLegend /></div>
            <DocView text={readText} highlights={highlightsOf(r)} />
          </section>
        </div>
      )}
    </div>
  );
}
