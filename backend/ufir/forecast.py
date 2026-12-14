"""Next-month forecast for each village, on the department's test register only.

Question: will this village see at least one excise case next month?

The register covers under two years, so the model is deliberately simple: for each village and each
month it looks only at how many cases there were in the months before. It is checked the honest
way: trained on the earlier months, then asked about the last four months it has never seen, and
compared with the plain rule an officer would use anyway ("the villages with the most cases in the
last three months"). Both results are written to data/eval/dept_forecast.json.

Nothing made up is added: no sample history, no outside data. Seasonal patterns (festival months,
harvest) cannot be learned from this little history and are not claimed.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ufir import audit
from ufir.config import Settings
from ufir.db.models import Case, District, Mandal, RiskScore, Village
from ufir.risk import add_months, fit, reasons

DATASET = "dept"
MODEL_VERSION = "dept-lgbm-2026.12"
HISTORY = 6  # months of history every row needs
TEST_MONTHS = 4
FEATURES = ["lag1", "lag3", "lag6", "active_months_6", "months_since_last", "rate_so_far", "mandal_lag3", "trend"]
PHRASES = {
    "lag1": lambda v: f"{int(v)} case(s) last month",
    "lag3": lambda v: f"{int(v)} case(s) in the last 3 months",
    "lag6": lambda v: f"{int(v)} case(s) in the last 6 months",
    "active_months_6": lambda v: f"cases in {int(v)} of the last 6 months",
    "months_since_last": lambda v: f"last case {int(v)} month(s) ago" if v < 24 else "",
    "rate_so_far": lambda v: f"about {v:.1f} case(s) a month since the register begins",
    "mandal_lag3": lambda v: f"{int(v)} case(s) in the mandal in the last 3 months",
    "trend": lambda v: "rising in the last 3 months" if v > 0 else "",
}


def month_index(d: date, start: date) -> int:
    return (d.year - start.year) * 12 + d.month - start.month


def load_counts(session: Session):
    """(villages, mandal of each village, first month, number of complete months, counts[v, m],
    kinds of crime per village in the last 12 months, cases left out because no village is recorded)."""
    rows = session.execute(select(Case.village_id, Case.registered_on, Case.offence_category).where(
        Case.dataset == DATASET, Case.origin == "register", Case.registered_on.is_not(None))).all()
    if not rows:
        return None
    first = min(r[1] for r in rows)
    last = max(r[1] for r in rows)
    start = date(first.year, first.month, 1)
    n = month_index(last, start) + 1
    if add_months(date(last.year, last.month, 1), 1).toordinal() - last.toordinal() > 4:
        n -= 1  # the last month is not complete, so it is not used as an answer
    vm = dict(session.execute(
        select(Village.id, Village.mandal_id).join(Mandal, Mandal.id == Village.mandal_id)
        .join(District, District.id == Mandal.district_id).where(District.dataset == DATASET)).all())
    villages = sorted(vm)
    pos = {v: i for i, v in enumerate(villages)}
    counts = np.zeros((len(villages), n), dtype=np.int32)
    kinds: dict[str, Counter] = defaultdict(Counter)
    no_village = 0
    for vid, d, nature in rows:
        if vid not in pos:
            no_village += 1
            continue
        m = month_index(d, start)
        if m < n:
            counts[pos[vid], m] += 1
            if m >= n - 12 and nature:
                kinds[vid][nature] += 1
    return villages, vm, start, n, counts, kinds, no_village


def features(counts: np.ndarray, mandal_of: list[str], t: int) -> pd.DataFrame:
    """One row per village for target month `t`, built only from months before `t`."""
    past = counts[:, :t]
    lag1 = past[:, -1]
    lag3 = past[:, -3:].sum(axis=1)
    lag6 = past[:, -6:].sum(axis=1)
    active = (past[:, -6:] > 0).sum(axis=1)
    has = past > 0
    last_idx = np.where(has.any(axis=1), t - 1 - np.argmax(has[:, ::-1], axis=1), -1)
    since = np.where(last_idx >= 0, t - last_idx, 24)
    mandal_lag3 = pd.Series(lag3).groupby(pd.Series(mandal_of)).transform("sum").to_numpy()
    return pd.DataFrame({
        "lag1": lag1, "lag3": lag3, "lag6": lag6, "active_months_6": active, "months_since_last": since,
        "rate_so_far": past.sum(axis=1) / t, "mandal_lag3": mandal_lag3, "trend": lag3 / 3 - lag6 / 6,
    })


def panel(counts: np.ndarray, mandal_of: list[str], months: range) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    xs, ys, ms = [], [], []
    for t in months:
        xs.append(features(counts, mandal_of, t))
        ys.append((counts[:, t] > 0).astype(int))
        ms.append(np.full(counts.shape[0], t))
    return pd.concat(xs, ignore_index=True), np.concatenate(ys), np.concatenate(ms)


def score_ranking(y: np.ndarray, p: np.ndarray, months: np.ndarray, top_n: int = 20) -> dict:
    """How good a ranking is: plain counts an officer can check, plus AUC."""
    order = np.argsort(-p, kind="stable")
    k = max(1, int(len(p) * 0.1))
    base = float(y.mean())
    per_month = []
    for m in sorted(set(months)):
        idx = np.where(months == m)[0]
        top = idx[np.argsort(-p[idx], kind="stable")[:top_n]]
        per_month.append(int(y[top].sum()))
    return {
        "villages_with_a_case_share": round(base, 4),
        "auc": round(float(roc_auc_score(y, p)), 4) if 0 < y.sum() < len(y) else None,
        "top10pct_had_a_case": round(float(y[order[:k]].mean()), 4),
        "top10pct_share_of_all_affected_villages": round(float(y[order[:k]].sum() / max(1, y.sum())), 4),
        "times_better_than_chance": round(float(y[order[:k]].mean()) / base, 2) if base else None,
        f"of_top_{top_n}_each_month_had_a_case": per_month,
        f"of_top_{top_n}_average": round(float(np.mean(per_month)), 1),
    }


def run(session: Session, settings: Settings, actor: str = "system") -> dict:
    loaded = load_counts(session)
    if not loaded:
        return {"error": "The department data set is not loaded. Run `ufir dept` first."}
    villages, vm, start, n, counts, kinds, no_village = loaded
    mandal_of = [vm[v] for v in villages]
    if n < HISTORY + TEST_MONTHS + 3:
        return {"error": f"Only {n} complete months of data; at least {HISTORY + TEST_MONTHS + 3} are needed."}

    train_months = range(HISTORY, n - TEST_MONTHS)
    test_months = range(n - TEST_MONTHS, n)
    x_tr, y_tr, _ = panel(counts, mandal_of, train_months)
    x_te, y_te, m_te = panel(counts, mandal_of, test_months)
    model = fit(x_tr[FEATURES], y_tr)
    p_te = model.predict_proba(x_te[FEATURES])[:, 1]
    simple = x_te["lag3"].to_numpy(dtype=float) + x_te["lag6"].to_numpy(dtype=float) / 1000  # ties broken by 6 months
    model_score = score_ranking(y_te, p_te, m_te)
    simple_score = score_ranking(y_te, simple, m_te)

    # Final model: every complete month, then the month after the register ends.
    x_all, y_all, _ = panel(counts, mandal_of, range(HISTORY, n))
    final = fit(x_all[FEATURES], y_all)
    now = features(counts, mandal_of, n)
    p_now = final.predict_proba(now[FEATURES])[:, 1]
    why = reasons(final, now[FEATURES], lambda c, v: PHRASES.get(c, lambda _: c)(v))
    order = np.argsort(-p_now, kind="stable")
    rank = np.empty(len(order))
    rank[order] = np.arange(len(order)) / len(order)
    target = add_months(start, n)

    vids = select(Village.id).join(Mandal, Mandal.id == Village.mandal_id) \
        .join(District, District.id == Mandal.district_id).where(District.dataset == DATASET)
    session.execute(delete(RiskScore).where(RiskScore.entity_type == "village", RiskScore.entity_id.in_(vids)))
    names = dict(session.execute(select(Village.id, Village.name_en).where(Village.id.in_(vids))).all())
    mandal_names = dict(session.execute(select(Mandal.id, Mandal.name_en)).all())
    top = []
    for i, v in enumerate(villages):
        r = [x for x in why[i] if x["text"]]
        k = kinds.get(v)
        if k:
            kind, kn = k.most_common(1)[0]
            r.append({"feature": "usual_kind", "value": kind, "impact": 0.0,
                      "text": f"mostly {kind} ({kn} of {sum(k.values())} cases in the last 12 months)"})
        band = "high" if rank[i] < 0.1 else "medium" if rank[i] < 0.3 else "low"
        session.add(RiskScore(entity_type="village", entity_id=v, score=round(float(p_now[i]), 4), band=band,
                              reasons=r, model_version=MODEL_VERSION, as_of=target))
    for i in order[:15]:
        v = villages[i]
        top.append({"village": names.get(v), "mandal": mandal_names.get(vm[v]), "chance": round(float(p_now[i]), 3),
                    "cases_last_3_months": int(now["lag3"].iloc[i])})

    def ym(t: int) -> str:
        return f"{add_months(start, t):%b %Y}"

    wider = ((model_score["top10pct_had_a_case"], model_score["auc"] or 0)
             > (simple_score["top10pct_had_a_case"], simple_score["auc"] or 0))
    top20 = model_score["of_top_20_average"] > simple_score["of_top_20_average"]
    verdict = ("The model is better than the simple rule on both checks." if wider and top20 else
               "The model ranks the wider list (top 10% of villages) better; for the 20 worst villages the "
               "simple rule does as well or better." if wider else
               "The model is better only for the 20 worst villages; the simple rule ranks the wider list as well "
               "or better." if top20 else
               "On this data the model is not better than the simple rule.")
    report = {
        "question": "Will this village see at least one excise case next month?",
        "data": "Department test register only. No sample data, no outside data.",
        "model": MODEL_VERSION,
        "villages": len(villages),
        "months_of_data": n,
        "period": f"{ym(0)} to {ym(n - 1)}",
        "trained_on": f"{ym(train_months[0])} to {ym(train_months[-1])} ({len(x_tr)} village-months)",
        "tested_on": f"{ym(test_months[0])} to {ym(test_months[-1])} ({len(x_te)} village-months, never seen in training)",
        "test_months": [ym(t) for t in test_months],
        "model_result": model_score,
        "simple_rule_result": simple_score,
        "simple_rule": "Rank villages by the number of cases in the last 3 months.",
        "model_beats_simple_rule": bool(wider and top20),
        "verdict": verdict,
        "forecast_month": f"{target:%B %Y}",
        "top_villages": top,
        "cases_left_out_no_village_recorded": no_village,
        "limits": [
            f"Only {n} months of history, from 14 stations in 2 districts.",
            "Seasonal patterns (festivals, harvest months) cannot be learned from under two years.",
            "It forecasts where cases are booked, which also depends on where raids are carried out.",
            "A forecast is a prompt for patrol planning, not proof against anyone.",
        ],
    }
    settings.eval_dir.mkdir(parents=True, exist_ok=True)
    (settings.eval_dir / "dept_forecast.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    audit.record(session, actor=actor, action="train_village_forecast", model=MODEL_VERSION,
                 payload={"villages": len(villages), "months": n, "forecast_month": report["forecast_month"],
                          "auc": model_score["auc"], "simple_rule_auc": simple_score["auc"]})
    return report
