"""What the recorded links look like if one person is taken out of them.

This is arithmetic on the links u-FIR already holds (booked together, same vehicle, same phone),
nothing more. Removing a person from the picture shows who was linked to the rest only through
them, and who then sits between the most people. It does not forecast what anyone will do after an
arrest, and it changes no risk score.
"""

from __future__ import annotations

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir.db.models import Person
from ufir.graph import build_person_graph


def _between(g: nx.Graph) -> dict[int, float]:
    return nx.betweenness_centrality(g, weight=None) if g.number_of_nodes() > 2 else dict.fromkeys(g.nodes, 0.0)


def without(session: Session, person_id: int, allowed: set[int]) -> dict:
    """The linked group of `person_id`, before and after that person is taken out. Only people the
    officer may see are counted or named."""
    g = build_person_graph(session)
    g = g.subgraph([n for n in g.nodes if n in allowed])
    if person_id not in g or g.degree(person_id) == 0:
        return {"linked": False}
    group = g.subgraph(nx.node_connected_component(g, person_id)).copy()
    people = {p.id: p for p in session.scalars(select(Person).where(Person.id.in_(list(group.nodes))))}

    def who(pid: int) -> dict:
        p = people.get(pid)
        return {"person_id": pid, "name": p.display_name if p else f"Person {pid}", "cases": p.case_count if p else 0}

    before = _between(group)
    direct = sorted(group.neighbors(person_id), key=lambda n: -group[person_id][n]["weight"])
    rest = group.copy()
    rest.remove_node(person_id)
    pieces = sorted((sorted(c, key=lambda n: -(people[n].case_count if n in people else 0))
                     for c in nx.connected_components(rest)), key=len, reverse=True)
    after: dict[int, float] = {}
    for c in pieces:
        after.update(_between(rest.subgraph(c)))
    piece_of = {n: i for i, c in enumerate(pieces) for n in c}
    # Who sits between the most people once this person is out: the next names to look at.
    ranked = sorted((n for n in rest.nodes if after.get(n, 0) > 0),
                    key=lambda n: (-after[n], -rest.degree(n)))[:5]
    rank_before = {n: i for i, n in enumerate(sorted(group.nodes, key=lambda n: -before.get(n, 0)), 1)}
    return {
        "linked": True,
        "group": {"people": group.number_of_nodes(), "links": group.number_of_edges()},
        "direct_links": len(direct),
        "pieces": [{"size": len(c), "people": [who(n) for n in c[:8]]} for c in pieces],
        "holds_together": len(pieces) == 1,
        "cut_off": [who(c[0]) for c in pieces if len(c) == 1],
        "largest_left": len(pieces[0]) if pieces else 0,
        "next": [{**who(n), "links": rest.degree(n), "rank_before": rank_before.get(n),
                  "group": piece_of[n] + 1} for n in ranked],
        "piece_of": {str(n): i + 1 for n, i in piece_of.items()},
    }
