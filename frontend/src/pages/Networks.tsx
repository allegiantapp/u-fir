import { useCallback } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type GraphElements } from "../api";
import { useI18n } from "../i18n";
import { GraphView } from "../components/GraphView";
import { CATEGORY_SHORT, ErrorNote, Loading, fmtDate } from "../components/ui";

interface NetworkSummary {
  network_id: number;
  people: number;
  cases: number;
  categories: [string, number][];
  districts: string[];
  stations: string[];
  first_case: string;
  last_case: string;
  vehicles: string[];
  key_people: { person_id: number; name: string; cases: number; centrality: number }[];
}

interface Explain {
  people: number;
  links: number;
  links_per_person: number;
  min_people: number;
  min_links_per_person: number;
  pairs_together: number;
  pairs_vehicle: number;
  pairs_phone: number;
  joint_cases: number;
  shared_vehicles: string[];
  strongest: { a_id: number; a: string; b_id: number; b: string; together: number; vehicle: boolean; phone: boolean }[];
  key_person: { person_id: number; name: string; cases: number | null; links: number; together_with: number; between: boolean } | null;
}

const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

/** Why this group counts as a network, in plain words and the network's own numbers, so anyone watching
 *  can follow it. Every figure is for the members the officer may see, the same ones drawn below. */
function HowFound({ e, total }: { e: Explain; total: number }) {
  const okPeople = e.people >= e.min_people;
  const okLinks = e.links_per_person >= e.min_links_per_person;
  const k = e.key_person;
  return (
    <section className="card">
      <div className="card-head">
        <h2>How this network was found</h2>
        <span className="small muted">Plain maths on this computer · no AI model</span>
      </div>
      {total > e.people && (
        <p className="small muted" style={{ marginTop: 0 }}>
          Of this network's {total} people, {e.people} are in your jurisdiction. The figures and the drawing are for those {e.people}.
        </p>
      )}
      <div className="how-found">
        <div>
          <div className="how-n">1</div>
          <h3>Who is linked, and by what</h3>
          <p>{plural(e.people, "person", "people")}, with {plural(e.links, "link")} between them:</p>
          <ul>
            <li><b>{plural(e.pairs_together, "pair")}</b> were booked together in the same case. They were caught together in <b>{plural(e.joint_cases, "case")}</b>.</li>
            <li><b>{plural(e.pairs_vehicle, "pair")}</b> are linked by the same vehicle{e.shared_vehicles.length > 0 && (
              <>, used again and again in their cases: <span className="mono">{e.shared_vehicles.slice(0, 3).join(", ")}</span>{e.shared_vehicles.length > 3 ? ` and ${e.shared_vehicles.length - 3} more` : ""}</>)}.</li>
            {e.pairs_phone > 0 && <li><b>{plural(e.pairs_phone, "pair")}</b> share a phone number.</li>}
          </ul>
        </div>
        <div>
          <div className="how-n">2</div>
          <h3>Why it counts as a network</h3>
          <p>The computer looks for groups who are linked far more to each other than to anyone else (Louvain community detection). A group is kept only if it passes both checks:</p>
          <ul className="how-checks">
            <li className={okPeople ? "ok" : ""}><span>{okPeople ? "✓" : "–"}</span><b>{plural(e.people, "person", "people")}</b>&nbsp;· at least {e.min_people} needed</li>
            <li className={okLinks ? "ok" : ""}><span>{okLinks ? "✓" : "–"}</span><b>{e.links_per_person} links per person</b>&nbsp;· at least {e.min_links_per_person} needed</li>
          </ul>
          {(!okPeople || !okLinks) && <p className="small muted">The full network passes both; only part of it is in your jurisdiction.</p>}
        </div>
        <div>
          <div className="how-n">3</div>
          <h3>Strongest links</h3>
          <ul>
            {e.strongest.map((l) => (
              <li key={`${l.a_id}-${l.b_id}`}>
                <Link to={`/persons/${l.a_id}`}>{l.a}</Link> and <Link to={`/persons/${l.b_id}`}>{l.b}</Link>:{" "}
                {[l.together > 0 && `booked together in ${plural(l.together, "case")}`, l.vehicle && "same vehicle", l.phone && "same phone"].filter(Boolean).join(" · ")}
              </li>
            ))}
          </ul>
        </div>
        {k && (
          <div>
            <div className="how-n">4</div>
            <h3>Why <Link to={`/persons/${k.person_id}`}>{k.name}</Link> is shown as the key person</h3>
            <p>
              Linked directly to <b>{k.links} of the other {e.people - 1}</b>, and booked together with {k.together_with} of them
              {k.cases != null ? `; ${plural(k.cases, "case")} in all` : ""}.
            </p>
            <p className="small muted">
              {k.between
                ? `Of this group, ${k.name} sits most often on the paths between people in the wider records (betweenness centrality): the position an organiser or go-between would hold. An officer should check before acting on it.`
                : "No one in this group stands out as a go-between, so the person with the most cases and links is shown first."}
            </p>
          </div>
        )}
      </div>
      <p className="small muted" style={{ margin: "12px 0 0" }}>
        Every link comes from cases in the records. Click a person in the drawing to open their cases.
      </p>
    </section>
  );
}

export default function Networks() {
  const { id } = useParams();
  const { t } = useI18n();
  const nav = useNavigate();
  const list = useQuery({ queryKey: ["networks"], queryFn: () => api.get<NetworkSummary[]>("/networks") });
  const selected = id ? Number(id) : list.data?.[0]?.network_id;
  const g = useQuery({
    queryKey: ["network-graph", selected],
    queryFn: () => api.get<GraphElements & { summary: NetworkSummary; explain?: Explain }>(`/networks/${selected}/graph`),
    enabled: !!selected,
  });
  const onPerson = useCallback((pid: number) => nav(`/persons/${pid}`), [nav]);
  if (list.isLoading) return <Loading lines={8} />;
  if (list.error) return <ErrorNote error={list.error} />;
  const s = g.data?.summary;

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Intelligence</div>
          <h1>{t("Networks")}</h1>
          <p>
            Groups of people who keep turning up together: booked in the same cases, using the same vehicles or sharing phone
            numbers. Scattered across paper files, they are joined up here. Pick a network to see, step by step, how it was found.
          </p>
        </div>
      </div>
      <div className="grid" style={{ gridTemplateColumns: "minmax(260px, 340px) minmax(0, 1fr)" }}>
        <section className="card" style={{ padding: "10px 12px", maxHeight: 760, overflowY: "auto" }}>
          <ul className="list">
            {list.data!.map((n) => (
              <li key={n.network_id}>
                <Link to={`/networks/${n.network_id}`} style={{ display: "block", textDecoration: "none", color: "inherit" }}>
                  <div className="spread">
                    <b style={{ color: n.network_id === selected ? "var(--tape-ink)" : undefined }}>Network {n.network_id}</b>
                    <span className="small num muted">{n.people} people · {n.cases} cases</span>
                  </div>
                  <div className="small muted">
                    {n.categories.slice(0, 2).map(([c]) => CATEGORY_SHORT[c] ?? c).join(", ")} · {n.districts.join(", ")}
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </section>
        <div className="stack">
          <section className="card">
            {g.isLoading ? <Loading /> : g.data ? <GraphView data={g.data} onPerson={onPerson} /> : <div className="muted">Select a network.</div>}
          </section>
          {s && (
            <section className="card">
              <div className="spread" style={{ alignItems: "flex-start" }}>
                <div>
                  <h2>Network {s.network_id}</h2>
                  <div className="small muted">
                    Active {fmtDate(s.first_case)} – {fmtDate(s.last_case)} · stations {s.stations.join(", ")}
                  </div>
                </div>
                <div className="row">
                  <span className="stamp tape">{s.people} people</span>
                  <span className="stamp ink">{s.cases} cases</span>
                </div>
              </div>
              <div className="grid g-3" style={{ marginTop: 14 }}>
                <div>
                  <div className="eyebrow">Main activity</div>
                  {s.categories.slice(0, 3).map(([c, n]) => <div key={c} className="small">{CATEGORY_SHORT[c] ?? c} <span className="muted">· {n}</span></div>)}
                </div>
                <div>
                  <div className="eyebrow">Key people (who connects the group)</div>
                  {s.key_people.slice(0, 4).map((p) => <div key={p.person_id} className="small"><Link to={`/persons/${p.person_id}`}>{p.name}</Link> <span className="muted">· {p.cases} cases</span></div>)}
                </div>
                <div>
                  <div className="eyebrow">Vehicles used</div>
                  <div className="small mono">{s.vehicles.slice(0, 6).join(", ") || "—"}{s.vehicles.length > 6 ? ` +${s.vehicles.length - 6}` : ""}</div>
                </div>
              </div>
            </section>
          )}
          {g.data?.explain && s && <HowFound e={g.data.explain} total={s.people} />}
        </div>
      </div>
    </div>
  );
}
