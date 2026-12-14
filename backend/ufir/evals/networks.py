"""How well detected networks recover the hidden criminal networks."""

from __future__ import annotations

from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir.db.models import Person, PersonMention
from ufir.evals.common import load_key


def evaluate(session: Session) -> dict:
    key = load_key("mentions.json")
    nets = load_key("networks.json")
    # Map each resolved person to its majority true identity.
    votes: dict[int, Counter] = defaultdict(Counter)
    for m in session.scalars(select(PersonMention).where(PersonMention.person_id.is_not(None))):
        t = key.get(m.external_ref or "")
        if t:
            votes[m.person_id][t] += 1
    true_of = {p: c.most_common(1)[0][0] for p, c in votes.items()}
    detected: dict[int, set[str]] = defaultdict(set)
    for p in session.scalars(select(Person).where(Person.network_id.is_not(None))):
        if p.id in true_of:
            detected[p.network_id].add(true_of[p.id])

    results = []
    for n in nets:
        members = set(n["members"])
        best, best_id = 0.0, None
        for nid, d in detected.items():
            j = len(members & d) / len(members | d)
            if j > best:
                best, best_id = j, nid
        results.append({"network": n["id"], "size": len(members), "best_jaccard": round(best, 3),
                        "detected_as": best_id})
    recovered = sum(1 for r in results if r["best_jaccard"] >= 0.5)
    return {
        "hidden_networks": len(nets),
        "detected_networks": len(detected),
        "recovered(jaccard>=0.5)": recovered,
        "mean_best_jaccard": round(sum(r["best_jaccard"] for r in results) / len(results), 3) if results else 0,
        "per_network": results,
    }
