"""Evaluation against the synthetic answer key (extraction, resolution, networks) plus the
time-split risk backtests produced by `ufir.risk`."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy.orm import Session

from ufir.config import get_settings


def run_all(session: Session) -> dict:
    from ufir.evals import extraction, networks, resolution, sections

    s = get_settings()
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "data": "synthetic (seeded simulation); see answer_key/stats.json",
        "extraction": extraction.evaluate(session),
        "resolution": resolution.evaluate(session),
        "networks": {k: v for k, v in networks.evaluate(session).items() if k != "per_network"},
        "sections": sections.evaluate(session),
    }
    risk_path = s.eval_dir / "risk.json"
    if risk_path.exists():
        report["risk"] = json.loads(risk_path.read_text(encoding="utf-8"))
    stats_path = s.answer_key_dir / "stats.json"
    if stats_path.exists():
        report["dataset"] = json.loads(stats_path.read_text(encoding="utf-8"))
    s.eval_dir.mkdir(parents=True, exist_ok=True)
    (s.eval_dir / "report.json").write_text(json.dumps(report, indent=1, default=str, ensure_ascii=False),
                                            encoding="utf-8")
    return report
