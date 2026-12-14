import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, qs } from "../api";
import { useI18n } from "../i18n";
import { Icon } from "../components/Icon";
import { CATEGORY_SHORT, Empty, ErrorNote, Loading, fmtDate } from "../components/ui";

interface SearchRes {
  query: string;
  vehicles: { registration: string; cases: { case_id: number; crime_key: string; date: string; category: string }[] }[];
  phones: { phone: string; people: { person_id: number; name: string; cases: number }[] }[];
  people: { person_id: number; name: string; father: string | null; cases: number; network_id: number | null; score: number; matched_variants: string[] }[];
  cases: { case_id: number; crime_key: string; date: string; category: string; match_in: string; snippet: string }[];
}

function Snippet({ text }: { text: string }) {
  const parts = text.split(/(\[[^\]]*\])/g);
  return (
    <span className="mono small" style={{ color: "var(--ink-2)" }}>
      {parts.map((p, i) => (p.startsWith("[") ? <mark key={i} style={{ background: "var(--hl-person)" }}>{p.slice(1, -1)}</mark> : p))}
    </span>
  );
}

type Example = { q: string; label: string; why: string };

/** Searches taken from the officer's own records, each run beforehand so it is sure to find something. */
function ExampleSearches({ heading, onPick }: { heading: string; onPick: (q: string) => void }) {
  const ex = useQuery({ queryKey: ["search-examples"], queryFn: () => api.get<Example[]>("/search/examples"), staleTime: 10 * 60_000 });
  if (!ex.data?.length) return null;
  return (
    <section className="card" style={{ marginTop: 12 }}>
      <div className="card-head"><h2>{heading}</h2><span className="small muted">From the records in your jurisdiction</span></div>
      <ul className="example-searches">
        {ex.data.map((e) => (
          <li key={e.q}>
            <button type="button" onClick={() => onPick(e.q)}>
              <span className="eyebrow">{e.label}</span>
              <b>{e.q}</b>
              <span className="small muted">{e.why}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const { t } = useI18n();
  const nav = useNavigate();
  const q = params.get("q") ?? "";
  const res = useQuery({ queryKey: ["search", q], queryFn: () => api.get<SearchRes>(`/search${qs({ q })}`), enabled: !!q });
  const r = res.data;
  const nothing = r && !r.people.length && !r.cases.length && !r.vehicles.length && !r.phones.length;

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">{t("Search")}</div>
          <h1>{q ? <>Results for “{q}”</> : "Search everything"}</h1>
          <p>Names match in any spelling or in Telugu script, with initials in any order. Vehicle numbers match in any format. Case text is searched in full.</p>
        </div>
      </div>
      {!q && <ExampleSearches heading="Try one of these" onPick={(x) => setParams({ q: x })} />}
      {res.isLoading && <Loading />}
      {res.error && <ErrorNote error={res.error} />}
      {nothing && (
        <>
          <Empty>No matches in your jurisdiction.</Empty>
          <ExampleSearches heading="Searches that do find something here" onPick={(x) => setParams({ q: x })} />
        </>
      )}
      {r && (
        <div className="grid g-main">
          <div className="stack">
            {r.vehicles.map((v) => (
              <section key={v.registration} className="card">
                <div className="card-head"><h2><Icon name="car" size={18} /><span className="mono">{v.registration}</span></h2><span className="stamp tape">{v.cases.length} cases</span></div>
                <ul className="list">
                  {v.cases.map((c) => (
                    <li key={c.case_id} className="spread row-link" onClick={() => nav(`/cases/${c.case_id}`)}>
                      <Link to={`/cases/${c.case_id}`} className="mono">{c.crime_key}</Link>
                      <span className="small muted">{CATEGORY_SHORT[c.category]} · {fmtDate(c.date)}</span>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
            {r.cases.length > 0 && (
              <section className="card">
                <div className="card-head"><h2>{t("Cases")}</h2><span className="small muted">{r.cases.length} shown</span></div>
                <ul className="list">
                  {r.cases.map((c) => (
                    <li key={c.case_id} className="row-link" onClick={() => nav(`/cases/${c.case_id}`)}>
                      <div className="spread">
                        <Link to={`/cases/${c.case_id}`} className="mono">{c.crime_key}</Link>
                        <span className="small muted">{CATEGORY_SHORT[c.category]} · {fmtDate(c.date)} · in {c.match_in}</span>
                      </div>
                      <Snippet text={c.snippet} />
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>
          <div className="stack">
            {r.people.length > 0 && (
              <section className="card">
                <div className="card-head"><h2>{t("People")}</h2></div>
                <ul className="list">
                  {r.people.map((p) => (
                    <li key={p.person_id} className="row-link" onClick={() => nav(`/persons/${p.person_id}`)}>
                      <div className="spread">
                        <Link to={`/persons/${p.person_id}`}><b>{p.name}</b></Link>
                        <span className="row" style={{ gap: 6 }}>
                          {p.network_id && <span className="stamp tape">network</span>}
                          <span className="small num muted">{p.cases} cases</span>
                        </span>
                      </div>
                      {p.father && <div className="small muted">S/o {p.father}</div>}
                      <div className="variants">{p.matched_variants.map((n) => <span key={n}>{n}</span>)}</div>
                    </li>
                  ))}
                </ul>
              </section>
            )}
            {r.phones.map((ph) => (
              <section key={ph.phone} className="card">
                <div className="card-head"><h2 className="mono">{ph.phone}</h2></div>
                {ph.people.map((p) => <div key={p.person_id}><Link to={`/persons/${p.person_id}`}>{p.name}</Link> <span className="small muted">· {p.cases} cases</span></div>)}
              </section>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
