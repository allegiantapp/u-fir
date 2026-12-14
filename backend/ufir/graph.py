"""Criminal-network detection over resolved people.

People are linked when they are booked together, use the same vehicle across cases, or share a
phone number. Communities in that graph are candidate networks; betweenness centrality highlights
the people who connect otherwise separate groups (likely organisers or suppliers).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

import networkx as nx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ufir import audit
from ufir.db.models import Case, CaseVehicle, Person, PersonMention, Vehicle

MIN_NETWORK_PEOPLE = 4
LINK_DENSITY = 1.2  # links per member


def build_person_graph(session: Session, before=None) -> nx.Graph:
    """Weighted person-person graph. `before` restricts to cases registered before a date."""
    case_q = select(Case.id, Case.registered_on)
    case_date = dict(session.execute(case_q).all())
    keep = {cid for cid, d in case_date.items() if before is None or (d and d < before)}

    case_people: dict[int, set[int]] = defaultdict(set)
    for cid, pid in session.execute(
        select(PersonMention.case_id, PersonMention.person_id).where(
            PersonMention.role == "accused", PersonMention.person_id.is_not(None))
    ):
        if cid in keep:
            case_people[cid].add(pid)

    g = nx.Graph()
    for cid, people in case_people.items():
        for p in people:
            g.add_node(p)
        for a, b in combinations(sorted(people), 2):
            w = g[a][b]["weight"] + 1.0 if g.has_edge(a, b) else 1.0
            g.add_edge(a, b, weight=w, co_accused=g.get_edge_data(a, b, {}).get("co_accused", 0) + 1)

    # Same vehicle used in different cases links the people in those cases.
    vehicle_cases: dict[int, set[int]] = defaultdict(set)
    for cid, vid in session.execute(select(CaseVehicle.case_id, CaseVehicle.vehicle_id)):
        if cid in keep:
            vehicle_cases[vid].add(cid)
    for vid, cids in vehicle_cases.items():
        if len(cids) < 2 or len(cids) > 30:
            continue
        people = set().union(*(case_people[c] for c in cids))
        for a, b in combinations(sorted(people), 2):
            if not g.has_edge(a, b):
                g.add_edge(a, b, weight=0.0, co_accused=0)
            g[a][b]["weight"] += 0.7
            g[a][b]["shared_vehicle"] = True

    # Shared phone numbers between different people.
    phone_people: dict[str, set[int]] = defaultdict(set)
    for pid, phone in session.execute(
        select(PersonMention.person_id, PersonMention.phone_norm).where(
            PersonMention.phone_norm.is_not(None), PersonMention.person_id.is_not(None))
    ):
        phone_people[phone].add(pid)
    for phone, people in phone_people.items():
        for a, b in combinations(sorted(people), 2):
            if not g.has_edge(a, b):
                g.add_edge(a, b, weight=0.0, co_accused=0)
            g[a][b]["weight"] += 1.0
            g[a][b]["shared_phone"] = True
    return g


def detect(session: Session, actor: str = "system") -> dict:
    g = build_person_graph(session)
    core = g.subgraph([n for n in g.nodes if g.degree(n) > 0]).copy()
    communities = nx.community.louvain_communities(core, weight="weight", seed=7, resolution=1.0) if core.number_of_nodes() else []
    # Betweenness on the linked part of the graph (sampled for speed).
    k = min(400, core.number_of_nodes()) if core.number_of_nodes() else 0
    btw = nx.betweenness_centrality(core, k=k, weight=None, seed=7) if k else {}

    session.execute(update(Person).values(network_id=None, centrality=None))
    person_cases = dict(session.execute(select(Person.id, Person.case_count)).all())
    net_id = 0
    networks = []
    assign: dict[int, int] = {}
    for comm in sorted(communities, key=len, reverse=True):
        members = list(comm)
        # A network needs enough people and enough repeated links between them; a family pair
        # booked once with a helper is not a network.
        if len(members) < MIN_NETWORK_PEOPLE or core.subgraph(members).number_of_edges() < LINK_DENSITY * len(members):
            continue
        net_id += 1
        for p in members:
            assign[p] = net_id
        networks.append({"network_id": net_id, "size": len(members)})
    for p in g.nodes:
        session.execute(update(Person).where(Person.id == p).values(
            network_id=assign.get(p), centrality=round(btw.get(p, 0.0), 6)))
    stats = {"people_linked": core.number_of_nodes(), "links": core.number_of_edges(),
             "networks": len(networks), "people_in_networks": len(assign)}
    audit.record(session, actor=actor, action="detect_networks", payload=stats)
    return stats


def network_summary(session: Session, network_id: int) -> dict:
    people = list(session.scalars(select(Person).where(Person.network_id == network_id)))
    ids = [p.id for p in people]
    rows = session.execute(
        select(Case.id, Case.offence_category, Case.district_id, Case.station_id, Case.registered_on,
               Case.village_id)
        .join(PersonMention, PersonMention.case_id == Case.id)
        .where(PersonMention.person_id.in_(ids), PersonMention.role == "accused")
        .distinct()
    ).all()
    vehicles = session.execute(
        select(Vehicle.reg_norm, Vehicle.id).join(CaseVehicle).where(CaseVehicle.case_id.in_([r[0] for r in rows]))
    ).all()
    return {
        "network_id": network_id,
        "people": len(people),
        "cases": len(rows),
        "categories": Counter(r[1] for r in rows).most_common(),
        "districts": sorted({r[2] for r in rows}),
        "stations": sorted({r[3] for r in rows}),
        "first_case": min((r[4] for r in rows if r[4]), default=None),
        "last_case": max((r[4] for r in rows if r[4]), default=None),
        "vehicles": sorted({v[0] for v in vehicles}),
        "key_people": [
            {"person_id": p.id, "name": p.display_name, "cases": p.case_count, "centrality": p.centrality}
            for p in sorted(people, key=lambda p: (p.centrality or 0, p.case_count), reverse=True)[:5]
        ],
    }



def explain_network(session: Session, sub: nx.Graph, people: dict[int, Person]) -> dict:
    """Plain facts that show why a group counts as a network: who is linked and by what, the rule it
    passes, its strongest links and why its key person is key. Built from `sub`, the part of the network
    the officer may see, so every number matches the drawing."""
    members = list(sub.nodes)
    n, links = len(members), sub.number_of_edges()
    edges = list(sub.edges(data=True))
    case_members: dict[int, set[int]] = defaultdict(set)
    for cid, pid in session.execute(select(PersonMention.case_id, PersonMention.person_id).where(
            PersonMention.person_id.in_(members), PersonMention.role == "accused")):
        case_members[cid].add(pid)
    joint_cases = sum(1 for ps in case_members.values() if len(ps) >= 2)
    vehicle_cases: dict[int, set[int]] = defaultdict(set)
    for cid, vid in session.execute(select(CaseVehicle.case_id, CaseVehicle.vehicle_id).where(
            CaseVehicle.case_id.in_(list(case_members)))):
        vehicle_cases[vid].add(cid)
    shared_ids = [vid for vid, cids in vehicle_cases.items() if len(cids) >= 2]
    regs = dict(session.execute(select(Vehicle.id, Vehicle.reg_norm).where(Vehicle.id.in_(shared_ids))).all())
    shared_vehicles = [regs[v] for v in sorted(shared_ids, key=lambda v: -len(vehicle_cases[v])) if v in regs]

    def name(pid: int) -> str:
        return people[pid].display_name if pid in people else f"Person {pid}"

    strongest = [{"a_id": a, "a": name(a), "b_id": b, "b": name(b), "together": d.get("co_accused", 0),
                  "vehicle": bool(d.get("shared_vehicle")), "phone": bool(d.get("shared_phone"))}
                 for a, b, d in sorted(edges, key=lambda t: -t[2]["weight"])[:3]]
    ranked = sorted(members, key=lambda p: ((people[p].centrality or 0) if p in people else 0,
                                            people[p].case_count if p in people else 0), reverse=True)
    key = None
    if ranked:
        k = ranked[0]
        cen = [(people[p].centrality or 0) if p in people else 0 for p in ranked]
        key = {"person_id": k, "name": name(k), "cases": people[k].case_count if k in people else None,
               "links": sub.degree(k), "together_with": sum(1 for _, _, d in sub.edges(k, data=True) if d.get("co_accused")),
               "between": bool(cen[0] > 0 and (len(cen) == 1 or cen[0] > cen[1]))}
    return {
        "people": n, "links": links, "links_per_person": round(links / n, 1) if n else 0,
        "min_people": MIN_NETWORK_PEOPLE, "min_links_per_person": LINK_DENSITY,
        "pairs_together": sum(1 for *_, d in edges if d.get("co_accused")),
        "pairs_vehicle": sum(1 for *_, d in edges if d.get("shared_vehicle")),
        "pairs_phone": sum(1 for *_, d in edges if d.get("shared_phone")),
        "joint_cases": joint_cases, "shared_vehicles": shared_vehicles,
        "strongest": strongest, "key_person": key,
    }

def ego_graph(session: Session, person_id: int, depth: int = 2, limit: int = 60) -> dict:
    """Cytoscape-ready neighbourhood of one person: people, cases and vehicles."""
    g = build_person_graph(session)
    if person_id not in g:
        nodes = {person_id}
    else:
        nodes = set(nx.ego_graph(g, person_id, radius=depth).nodes)
        if len(nodes) > limit:  # keep the strongest neighbours
            ranked = sorted(nodes - {person_id}, key=lambda n: -g[person_id][n]["weight"] if g.has_edge(person_id, n) else 0)
            nodes = {person_id, *ranked[: limit - 1]}
    people = {p.id: p for p in session.scalars(select(Person).where(Person.id.in_(nodes)))}
    elements = []
    for pid, p in people.items():
        elements.append({"data": {"id": f"P{pid}", "label": p.display_name, "type": "person",
                                  "cases": p.case_count, "network": p.network_id,
                                  "focus": pid == person_id}})
    for a, b, d in g.subgraph(nodes).edges(data=True):
        kinds = [k for k in ("shared_vehicle", "shared_phone") if d.get(k)]
        if d.get("co_accused"):
            kinds.insert(0, "co_accused")
        elements.append({"data": {"id": f"E{a}-{b}", "source": f"P{a}", "target": f"P{b}",
                                  "weight": round(d["weight"], 2), "kinds": kinds,
                                  "co_accused": d.get("co_accused", 0)}})
    return {"elements": elements}
