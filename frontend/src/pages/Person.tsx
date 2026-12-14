import { useCallback, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type GraphElements, type RiskInfo } from "../api";
import { useI18n } from "../i18n";
import { GraphView, PIECE_COLOURS } from "../components/GraphView";
import { Icon } from "../components/Icon";
import { ErrorNote, Loading, Reasons, RiskBadge, fmtDate } from "../components/ui";

interface PersonDetail {
  person_id: number;
  display_name: string;
  father_name: string | null;
  birth_year: number | null;
  village: { id: string; name: string; name_te: string | null } | null;
  phones: string[];
  names_in_records: string[];
  mention_count: number;
  case_count: number;
  cases_outside_your_jurisdiction: number;
  network_id: number | null;
  risk: RiskInfo | null;
  cases: { case_id: number; crime_key: string; date: string; category: string; station_id: string; status: string }[];
  associates: { person_id: number; name: string; shared_cases: number; cases: number }[];
}

interface Who { person_id: number; name: string; cases: number }
interface Without {
  linked: boolean;
  group: { people: number; links: number };
  direct_links: number;
  pieces: { size: number; people: Who[] }[];
  holds_together: boolean;
  cut_off: Who[];
  largest_left: number;
  next: (Who & { links: number; rank_before: number | null; group: number })[];
  piece_of: Record<string, number>;
}

export default function PersonPage() {
  const { id } = useParams();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const p = useQuery({ queryKey: ["person", id], queryFn: () => api.get<PersonDetail>(`/persons/${id}`) });
  const g = useQuery({ queryKey: ["person-graph", id], queryFn: () => api.get<GraphElements>(`/persons/${id}/graph`) });
  const onPerson = useCallback((pid: number) => nav(`/persons/${pid}`), [nav]);
  const [out, setOut] = useState(false);
  const w = useQuery({ queryKey: ["person-without", id], queryFn: () => api.get<Without>(`/persons/${id}/without`), enabled: out });
  // The same picture with this person removed, each remaining person coloured by the group they fall into.
  const shown = useMemo<GraphElements | undefined>(() => {
    if (!g.data || !out || !w.data?.linked) return g.data;
    const me = `P${id}`, sizes = w.data.pieces.map((p) => p.size);
    // People left with no link at all share the last (grey) colour; the groups take the others.
    const piece: Record<string, number> = {};
    for (const [pid, n] of Object.entries(w.data.piece_of)) piece[pid] = sizes[n - 1] === 1 ? PIECE_COLOURS.length : ((n - 1) % (PIECE_COLOURS.length - 1)) + 1;
    return {
      elements: g.data.elements
        .filter((e) => e.data.id !== me && e.data.source !== me && e.data.target !== me)
        .map((e) => (e.data.source ? e : { data: { ...e.data, piece: piece[String(e.data.id).slice(1)] } })),
    };
  }, [g.data, out, w.data, id]);
  if (p.isLoading) return <Loading lines={10} />;
  if (p.error || !p.data) return <ErrorNote error={p.error} />;
  const d = p.data;
  const telugu = d.names_in_records.filter((n) => /[ఀ-౿]/.test(n));
  const latin = d.names_in_records.filter((n) => !/[ఀ-౿]/.test(n));

  return (
    <div className="rise">
      <header className="file-head">
        <div className="spread" style={{ alignItems: "flex-start" }}>
          <div>
            <div className="crime">Person #{d.person_id} · resolved from {d.mention_count} mentions in {d.case_count} cases</div>
            <h1 style={{ marginTop: 4 }}>{d.display_name}</h1>
            <div className="row" style={{ marginTop: 8 }}>
              {d.case_count > 1 && <span className="stamp tape">Repeat offender · {d.case_count} cases</span>}
              {d.network_id && <Link to={`/networks/${d.network_id}`} className="stamp tape" style={{ textDecoration: "none" }}><Icon name="network" />Network {d.network_id}</Link>}
              {d.risk && <RiskBadge risk={d.risk} />}
            </div>
          </div>
        </div>
        <dl className="facts">
          <div><dt>Father</dt><dd>{d.father_name ?? "—"}</dd></div>
          <div><dt>Born (approx.)</dt><dd>{d.birth_year ?? "—"}</dd></div>
          <div><dt>Village</dt><dd>{d.village ? (lang === "te" && d.village.name_te ? d.village.name_te : d.village.name) : "—"}</dd></div>
          <div><dt>Phone</dt><dd className="mono">{d.phones.join(", ") || "—"}</dd></div>
        </dl>
      </header>

      <div className="grid g-main">
        <div className="stack">
          <section className="card">
            <div className="card-head">
              <h2>{t("Same person, written differently")}</h2>
              <span className="small muted">{d.names_in_records.length} spellings across records</span>
            </div>
            <p className="small muted" style={{ marginTop: -4 }}>
              These records were linked by name (Telugu-aware, order- and initial-insensitive), father's name, age at each case,
              village, phone and co-accused. Uncertain links go to an officer for review instead of merging automatically.
            </p>
            <div className="variants" style={{ gap: 6 }}>
              {latin.map((n) => <span key={n} style={{ fontSize: 13, padding: "2px 8px" }}>{n}</span>)}
              {telugu.map((n) => <span key={n} style={{ fontSize: 13, padding: "2px 8px", fontFamily: "Noto Sans Telugu" }}>{n}</span>)}
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <h2><Icon name="network" size={18} />Connections</h2>
              <div className="row">
                <span className="small muted">two steps out · click a person to open</span>
                {(g.data?.elements.length ?? 0) > 1 && (
                  <button className={`btn sm ${out ? "primary" : ""}`} onClick={() => setOut((v) => !v)} aria-pressed={out}>
                    {out ? "Put this person back" : "What if this person is taken out?"}
                  </button>
                )}
              </div>
            </div>
            {out && (w.isLoading ? <Loading lines={3} /> : w.error || !w.data ? <ErrorNote error={w.error} /> : !w.data.linked ? (
              <div className="note info" style={{ marginBottom: 10 }}>No recorded link to anyone else, so nothing changes.</div>
            ) : (
              <div className="note info" style={{ marginBottom: 10 }}>
                <b>With {d.display_name} taken out of the picture.</b>{" "}
                {d.display_name} is linked directly to {w.data.direct_links} of the {w.data.group.people - 1} other people in this group.{" "}
                {w.data.holds_together ? (
                  <>The other {w.data.group.people - 1} stay linked to each other: the group does not depend on this person.</>
                ) : (
                  <>
                    The other {w.data.group.people - 1} fall into <b>{w.data.pieces.length} separate groups</b>; the largest has {w.data.largest_left} people
                    {w.data.cut_off.length > 0 && <>, and <b>{w.data.cut_off.length}</b> {w.data.cut_off.length === 1 ? "person is" : "people are"} left with no recorded link to anyone</>}.
                  </>
                )}
                {w.data.next.length > 0 && (
                  <div style={{ marginTop: 8 }}>
                    <span className="eyebrow">Who then sits between the most people</span>
                    <ul className="list" style={{ marginTop: 2 }}>
                      {w.data.next.slice(0, 3).map((n) => (
                        <li key={n.person_id} className="spread" style={{ padding: "5px 0" }}>
                          <span><span style={{ color: PIECE_COLOURS[(n.group - 1) % (PIECE_COLOURS.length - 1)] }}>●</span> <Link to={`/persons/${n.person_id}`}>{n.name}</Link></span>
                          <span className="small muted num">{n.cases} case{n.cases === 1 ? "" : "s"} · {n.links} link{n.links === 1 ? "" : "s"} left{n.rank_before ? ` · was no. ${n.rank_before} in the group` : ""}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                <div className="small muted" style={{ marginTop: 8 }}>
                  Each colour below is one group that remains; grey is a person left with no recorded link. This is arithmetic on the links on record (booked together, same vehicle, same phone).
                  It does not predict what anyone will do after an arrest, and it changes no risk score.
                </div>
              </div>
            ))}
            {g.isLoading ? <Loading /> : shown ? <GraphView data={shown} onPerson={onPerson} height={440} legend={!out} /> : null}
          </section>

          <section className="card">
            <div className="card-head"><h2>{t("Cases")}</h2><span className="small muted">{d.cases.length} in your jurisdiction</span></div>
            {d.cases_outside_your_jurisdiction > 0 && (
              <div className="note info" style={{ marginBottom: 10 }}>
                {d.cases_outside_your_jurisdiction} more case(s) exist outside your jurisdiction. Contact the district office for details.
              </div>
            )}
            <div className="table-wrap">
              <table className="data">
                <thead><tr><th>Crime no.</th><th>Date</th><th>Offence</th><th>Status</th></tr></thead>
                <tbody>
                  {[...d.cases].reverse().map((c) => (
                    <tr key={c.case_id}>
                      <td><Link to={`/cases/${c.case_id}`} className="mono">{c.crime_key}</Link></td>
                      <td className="num">{fmtDate(c.date)}</td>
                      <td>{c.category}</td>
                      <td className="small">{c.status.replace("_", " ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>

        <div className="stack">
          {d.risk && (
            <section className="card">
              <div className="card-head"><h2><Icon name="risk" size={18} />{t("Risk")}</h2></div>
              <RiskBadge risk={d.risk} />
              <div className="eyebrow" style={{ marginTop: 12 }}>{t("Why this score")}</div>
              <Reasons risk={d.risk} />
              <div className="small muted" style={{ marginTop: 10 }}>
                Likelihood of being booked again within 12 months, from a model backtested on held-out records. A prompt for
                attention, never evidence. Caste, religion and similar attributes are not used.
              </div>
            </section>
          )}
          <section className="card">
            <div className="card-head"><h2>Booked together with</h2></div>
            {d.associates.length === 0 ? <div className="muted small">Always booked alone.</div> : (
              <ul className="list">
                {d.associates.map((a) => (
                  <li key={a.person_id} className="spread">
                    <Link to={`/persons/${a.person_id}`}>{a.name}</Link>
                    <span className="small muted num">{a.shared_cases} shared · {a.cases} total</span>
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
