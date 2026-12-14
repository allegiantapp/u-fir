"""Write the simulated world to disk.

export/      what the department would hand over (the only thing the pipeline reads)
answer_key/  ground truth for evaluation (read only by ufir.evals)
"""

from __future__ import annotations

import csv
import json
import random
import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from ufir.config import Settings
from ufir.synth.narratives import Renderer
from ufir.synth.world import Generator, World, year_index


def _select_document_cases(world: World, rng: random.Random, n: int) -> list:
    """Favour cases involving repeat offenders and networks (the interesting ones to link),
    spread across stations and years."""
    counts = Counter(pid for c in world.cases for pid in c.accused)
    scored = []
    for c in world.cases:
        repeat = max(counts[p] for p in c.accused)
        weight = 1.0 + min(repeat, 6) * 0.6 + (1.5 if c.network_id else 0.0)
        scored.append((rng.random() ** (1 / weight), c))
    scored.sort(key=lambda t: t[0], reverse=True)
    return [c for _, c in scored[:n]]


def write_world(settings: Settings, n_doc_cases: int = 400) -> dict:
    seed = settings.synthetic_seed
    world = Generator(settings.reference_dir, seed).generate()
    rng = random.Random(seed + 1)
    renderer = Renderer(world, rng)

    out = settings.synthetic_dir
    if out.exists():
        shutil.rmtree(out)
    exp, key = settings.export_dir, settings.answer_key_dir
    (exp / "documents").mkdir(parents=True)
    key.mkdir(parents=True)

    # Organisation reference data the department already has.
    (exp / "stations.json").write_text(json.dumps(world.stations, indent=1, ensure_ascii=False), encoding="utf-8")

    # Case register: every case, semi-structured free-text fields.
    mention_truth: dict[str, str] = {}
    with open(exp / "register.jsonl", "w", encoding="utf-8") as f:
        for c in world.cases:
            row, persons = renderer.register_row(c)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            for r in persons:
                mention_truth[f"REG:{c.crime_key}#A{r.accused_no}"] = r.person_id

    # Documents for a subset of cases.
    doc_truth = []
    with open(exp / "documents" / "index.jsonl", "w", encoding="utf-8") as idx:
        for c in _select_document_cases(world, rng, n_doc_cases):
            for text, t in renderer.documents_for(c):
                (exp / "documents" / f"{t.external_id}.txt").write_text(text, encoding="utf-8")
                idx.write(json.dumps({"external_id": t.external_id, "station_id": t.station_id,
                                      "crime_ref": f"{c.crime_no}/{c.year}", "doc_type": t.doc_type,
                                      "doc_date": t.doc_date, "file": f"{t.external_id}.txt"}) + "\n")
                doc_truth.append(asdict(t))
                for p in t.persons:
                    mention_truth[f"DOC:{t.external_id}#A{p['accused_no']}"] = p["person_id"]

    # Licensed outlets and decoy-check results.
    with open(exp / "outlets.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["licence_no", "name", "kind", "station_id", "village", "lat", "lon"])
        for o in world.outlets:
            wr.writerow([o.id, o.name, o.kind, o.station_id, world.villages[o.village_id]["name_en"],
                         f"{o.lat:.5f}", f"{o.lon:.5f}"])
    with open(exp / "decoy_checks.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["check_ref", "licence_no", "check_date", "result", "violation"])
        for d in world.decoys:
            wr.writerow([d.ref, d.outlet_id, d.date.strftime("%d-%m-%Y"), d.result, d.violation_type or ""])

    # --- Answer key -------------------------------------------------------------------------------
    def dump(name: str, obj) -> None:
        (key / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str), encoding="utf-8")

    dump("persons.json", {pid: {**asdict(p), "surname": p.surname[0], "given": p.given[0],
                                "nickname": p.nickname[0] if p.nickname else None, "father": p.father[0]}
                          for pid, p in world.persons.items()})
    dump("mentions.json", mention_truth)
    dump("cases.json", {c.crime_key: {"category": c.category, "sections": c.sections, "accused": c.accused,
                                       "village_id": c.village_id, "date": c.date.isoformat(),
                                       "network_id": c.network_id, "vehicles": c.vehicles,
                                       "year_index": year_index(c.date)} for c in world.cases})
    dump("documents.json", doc_truth)
    dump("networks.json", [asdict(n) for n in world.networks])
    dump("outlets.json", {o.id: {"compliance": o.compliance} for o in world.outlets})

    stats = {
        "cases": len(world.cases),
        "people_in_records": len({p for c in world.cases for p in c.accused}),
        "accused_mentions_in_register": sum(len(c.accused) for c in world.cases),
        "documents": len(doc_truth),
        "document_cases": n_doc_cases,
        "outlets": len(world.outlets),
        "decoy_checks": len(world.decoys),
        "networks": len(world.networks),
        "stations": len(world.stations),
        "cases_by_category": Counter(c.category for c in world.cases),
        "cases_by_year_index": Counter(year_index(c.date) for c in world.cases),
        "repeat_offenders(>=2 cases)": sum(1 for v in Counter(p for c in world.cases for p in c.accused).values() if v >= 2),
        "documents_by_language": Counter(d["language"] for d in doc_truth),
    }
    dump("stats.json", stats)
    return stats
