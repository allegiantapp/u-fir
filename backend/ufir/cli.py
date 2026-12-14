"""u-FIR command line: synth -> ingest -> extract -> resolve -> analyze -> eval."""

from __future__ import annotations

import json
import sys

import typer

from ufir.config import get_settings

app = typer.Typer(add_completion=False, help="u-FIR prototype pipeline")

# Telugu text in console output needs UTF-8 on Windows terminals.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


@app.callback()
def main() -> None:
    """u-FIR prototype pipeline."""


@app.command()
def synth(doc_cases: int = typer.Option(400, help="Cases that get full narrative documents")) -> None:
    """Generate the synthetic dataset (export + answer key). Free: no model calls."""
    from ufir.synth.export import write_world

    stats = write_world(get_settings(), n_doc_cases=doc_cases)
    typer.echo(json.dumps(stats, indent=1, default=str, ensure_ascii=False))


@app.command()
def ingest() -> None:
    """Load the export (register, documents, outlets, decoy checks) into a fresh database."""
    from ufir import ingest as ing

    typer.echo(json.dumps(ing.run(get_settings()), indent=1))


@app.command()
def extract(
    engine: str = typer.Option("rules", help="rules (free) | llm (uses the configured provider)"),
    limit: int = typer.Option(0, help="Only the first N documents (0 = all)"),
) -> None:
    """Extract people, seizures, vehicles and sections from documents, linked to source text."""
    from sqlalchemy import select

    from ufir.db import session_scope
    from ufir.db.models import Document
    from ufir.extract import pipeline

    with session_scope() as s:
        ids = list(s.scalars(select(Document.id).order_by(Document.id).limit(limit))) if limit else None
        if engine == "llm":
            typer.echo("Estimated cost: " + pipeline.estimate_llm(s, ids))
        typer.echo(json.dumps(pipeline.run(s, engine=engine, doc_ids=ids), indent=1))


@app.command()
def resolve() -> None:
    """Link mentions of the same person across all records (entity resolution)."""
    from ufir.db import session_scope
    from ufir.resolve.engine import Resolver

    with session_scope() as s:
        typer.echo(json.dumps(Resolver(s).run(), indent=1))


@app.command()
def analyze() -> None:
    """Detect networks and train/backtest the person, outlet and place risk models."""
    from ufir import graph, risk
    from ufir.db import session_scope

    with session_scope() as s:
        typer.echo(json.dumps({"networks": graph.detect(s)}, indent=1))
    with session_scope() as s:
        r = risk.run(s)
        typer.echo(json.dumps({k: v for k, v in r.items() if isinstance(v, dict)}, indent=1, default=str))


@app.command(name="eval")
def eval_() -> None:
    """Score everything against the answer key; writes data/eval/report.json."""
    from ufir.db import session_scope
    from ufir.evals import run_all

    with session_scope() as s:
        r = run_all(s)
    typer.echo(json.dumps({k: v for k, v in r.items() if k not in ("dataset",)}, indent=1, default=str,
                          ensure_ascii=False)[:6000])


@app.command()
def dept(source: str = typer.Option("", help="TESTDATA.xlsx or the zip it came in (default: found in DatSets/)")) -> None:
    """Load the department's test register as its own data set, then build its village forecast."""
    from pathlib import Path

    from ufir import dept as d
    from ufir import forecast
    from ufir.db import init_db, session_scope

    init_db()
    with session_scope() as s:
        report = d.run(get_settings(), s, Path(source) if source else None)
    typer.echo(json.dumps({k: v for k, v in report.items() if k not in ("cases_by_station", "cases_by_nature")},
                          indent=1, ensure_ascii=False))
    with session_scope() as s:
        typer.echo(json.dumps(forecast.run(s, get_settings()), indent=1, default=str, ensure_ascii=False)[:3000])
    from ufir import kinds as k

    with session_scope() as s:
        typer.echo(json.dumps(k.run(s, get_settings()), indent=1, ensure_ascii=False)[:2000])
    from ufir import register

    with session_scope() as s:
        r = register.evaluate_charges(s)
        (get_settings().eval_dir / "dept_sections.json").write_text(
            json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
        typer.echo(json.dumps(r, indent=1, ensure_ascii=False)[:2500])


@app.command(name="all")
def all_() -> None:
    """Free end-to-end run: synth -> ingest -> extract (rules) -> resolve -> analyze -> eval, then
    the department's test register if it is present."""
    synth(doc_cases=400)
    ingest()
    extract(engine="rules", limit=0)
    resolve()
    analyze()
    eval_()
    from ufir import dept as d

    if d.find_source(get_settings()):
        dept(source="")


@app.command()
def kinds() -> None:
    """Work out and test the kind of crime to expect in each village (department test data). No API call."""
    from ufir import kinds as k
    from ufir.db import session_scope

    with session_scope() as s:
        typer.echo(json.dumps(k.run(s, get_settings()), indent=1, ensure_ascii=False))


@app.command(name="ai-status")
def ai_status() -> None:
    """Is the AI model switched on, may it spend, and how much has it spent? Makes no API call."""
    import os
    import shutil

    from ufir.llm.cost import spent_usd

    s = get_settings()
    key = "in .env" if s.anthropic_api_key else ("in the environment" if os.environ.get("ANTHROPIC_API_KEY") else None)
    lines = [
        f"AI model              : {s.llm_provider}" + ("  (no AI: fixed rules and templates)" if s.llm_provider == "offline" else ""),
        f"Paid calls approved   : {s.paid_api_approved}",
        f"Models                : {s.model_reasoning} (chat, drafting), {s.model_bulk} (bulk reading)",
        f"Anthropic key         : {key or 'not set here; the ant sign-in (ant auth login) is used if present'}",
        f"ant tool installed    : {bool(shutil.which('ant'))}",
        f"Spent so far          : ${spent_usd():.4f} of the ${s.spend_limit_usd:.2f} limit",
    ]
    ready = s.llm_provider == "claude" and s.paid_api_approved and (key or shutil.which("ant"))
    lines.append("Ready for Claude      : " + ("yes" if ready else "no"))
    typer.echo("\n".join(lines))


@app.command()
def estimate(task: str = typer.Argument("extract")) -> None:
    """Show the estimated API cost of a paid run, without calling any API."""
    from ufir.db import session_scope
    from ufir.extract import pipeline

    with session_scope() as s:
        if task == "extract":
            typer.echo(pipeline.estimate_llm(s))


if __name__ == "__main__":
    app()
