"""Three risk models, each a time-split backtest on the department's own records.

- Person risk:  will this person be booked again within 12 months?
- Outlet risk:  will this licensed outlet fail its next decoy check?
- Place risk:   will this village see an excise offence next month?

Training uses only years 1-4; year 5 is held out. Labels come from the records themselves
(later cases, later decoy results), so no answer key is involved and the same backtest runs
unchanged on real data. Plain accuracy is reported because the pilot target asks for it, but it
is misleading when most people do not re-offend, so AUC, precision and recall of the top-ranked
list, and the gain over random selection are reported alongside.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import date, timedelta

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, roc_auc_score
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ufir import audit
from ufir.config import get_settings
from ufir.db.models import (
    Case,
    CaseVehicle,
    DecoyCheck,
    District,
    Mandal,
    Outlet,
    Person,
    PersonMention,
    RiskScore,
    Seizure,
    Village,
)

TEST_START = date(2025, 7, 1)
DATA_END = date(2026, 7, 1)
MODEL_VERSION = "lgbm-2026.10"
PARAMS = dict(n_estimators=300, learning_rate=0.04, num_leaves=15, min_child_samples=40,
              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1,
              random_state=7)


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1)


def months_between(a: date, b: date) -> float:
    return (b - a).days / 30.44


def metrics(y: np.ndarray, p: np.ndarray, threshold: float, top_frac: float = 0.1,
            acc_threshold: float = 0.5) -> dict:
    y = np.asarray(y)
    p = np.asarray(p)
    order = np.argsort(-p)
    k = max(1, int(len(p) * top_frac))
    top = y[order[:k]]
    k5 = max(1, int(len(p) * 0.05))
    base = float(y.mean()) if len(y) else 0.0
    pred = (p >= threshold).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    return {
        "n": int(len(y)),
        "base_rate": round(base, 4),
        "accuracy": round(float(accuracy_score(y, (p >= acc_threshold).astype(int))), 4),
        "accuracy_if_always_no": round(1 - base, 4),
        "precision_top5pct": round(float(y[order[:k5]].mean()), 4),
        "auc": round(float(roc_auc_score(y, p)), 4) if 0 < y.sum() < len(y) else None,
        "threshold": round(threshold, 3),
        "precision": round(tp / max(1, pred.sum()), 4),
        "recall": round(tp / max(1, y.sum()), 4),
        f"precision_top{int(top_frac * 100)}pct": round(float(top.mean()), 4),
        f"recall_top{int(top_frac * 100)}pct": round(float(top.sum() / max(1, y.sum())), 4),
        "lift_vs_random": round(float(top.mean()) / base, 2) if base else None,
    }


def best_threshold(y: np.ndarray, p: np.ndarray, objective: str = "f1") -> float:
    """Threshold chosen on training data only (never on the test year)."""
    best_t, best_f = 0.5, -1.0
    for t in np.linspace(0.05, 0.9, 35):
        pred = p >= t
        if objective == "accuracy":
            f = float((pred == (y == 1)).mean())
        else:
            tp = (pred & (y == 1)).sum()
            prec = tp / max(1, pred.sum())
            rec = tp / max(1, (y == 1).sum())
            f = 2 * prec * rec / (prec + rec) if prec + rec else 0
        if f > best_f:
            best_f, best_t = f, float(t)
    return best_t


def evaluate_model(y_tr, p_tr, y_te, p_te, top_frac: float = 0.1) -> dict:
    return metrics(y_te, p_te, best_threshold(y_tr, p_tr), top_frac=top_frac,
                   acc_threshold=best_threshold(y_tr, p_tr, "accuracy"))


def fit(X: pd.DataFrame, y: np.ndarray) -> lgb.LGBMClassifier:
    model = lgb.LGBMClassifier(**PARAMS)
    model.fit(X, y)
    return model


def reasons(model: lgb.LGBMClassifier, X: pd.DataFrame, phrase) -> list[list[dict]]:
    """Top contributing features per row (LightGBM's built-in TreeSHAP values)."""
    contrib = model.predict(X, pred_contrib=True)
    cols = list(X.columns)
    out = []
    for i in range(len(X)):
        row = contrib[i][:-1]
        idx = np.argsort(-row)[:3]
        items = []
        for j in idx:
            if row[j] <= 0.02:
                continue
            v = X.iloc[i, j]
            v = float(v) if isinstance(v, (int, float, np.number)) else str(v)
            items.append({"feature": cols[j], "value": v, "impact": round(float(row[j]), 3),
                          "text": phrase(cols[j], v)})
        out.append(items)
    return out


class Data:
    """Everything the models need, loaded once from the database (resolved data only)."""

    def __init__(self, s: Session):
        self.cases = pd.DataFrame(s.execute(select(
            Case.id, Case.registered_on, Case.station_id, Case.district_id, Case.village_id,
            Case.offence_category).where(Case.dataset == "sample")).all(),
            columns=["case_id", "date", "station", "district", "village", "category"])
        self.cases["date"] = pd.to_datetime(self.cases["date"])
        self.links = pd.DataFrame(s.execute(select(PersonMention.person_id, PersonMention.case_id).where(
            PersonMention.role == "accused", PersonMention.person_id.is_not(None)).distinct()).all(),
            columns=["person_id", "case_id"]).merge(self.cases[["case_id", "date", "category", "station"]], on="case_id")
        qty = pd.DataFrame(s.execute(select(Seizure.case_id, Seizure.quantity_std).where(
            Seizure.document_id.is_(None))).all(), columns=["case_id", "qty"])
        self.case_qty = qty.groupby("case_id")["qty"].max()
        self.case_vehicle = set(s.scalars(select(CaseVehicle.case_id).where(CaseVehicle.document_id.is_(None))))
        self.persons = {p.id: p for p in s.scalars(select(Person))}
        self.village_mandal = dict(s.execute(
            select(Village.id, Village.mandal_id).join(Mandal, Mandal.id == Village.mandal_id)
            .join(District, District.id == Mandal.district_id).where(District.dataset == "sample")).all())
        self.border = {m.id: bool(m.border_state) for m in s.scalars(select(Mandal))}
        self.decoys = pd.DataFrame(s.execute(select(DecoyCheck.outlet_id, DecoyCheck.check_date, DecoyCheck.result))
                                   .all(), columns=["outlet", "date", "result"])
        self.decoys["date"] = pd.to_datetime(self.decoys["date"])
        self.outlets = {o.id: o for o in s.scalars(select(Outlet))}
        self.case_people = self.links.groupby("case_id")["person_id"].apply(set).to_dict()
        self.person_cases = {pid: g.sort_values("date") for pid, g in self.links.groupby("person_id")}
        self.village_case_dates = {v: np.sort(g["date"].values.astype("datetime64[D]"))
                                   for v, g in self.cases.groupby("village")}


# --- Person risk ------------------------------------------------------------------------------

PERSON_PHRASES = {
    "n_cases": lambda v: f"{int(v)} earlier case(s)",
    "cases_12m": lambda v: f"{int(v)} case(s) in the last 12 months",
    "cases_6m": lambda v: f"{int(v)} case(s) in the last 6 months",
    "months_since_last": lambda v: f"last booked {v:.0f} months ago",
    "coaccused_repeat": lambda v: f"linked to {int(v)} repeat offender(s)",
    "n_coaccused": lambda v: f"booked with {int(v)} different associate(s)",
    "max_qty_log": lambda v: f"large seizures (up to {math.expm1(v):.0f} L/kg)",
    "vehicle_cases": lambda v: f"vehicle used in {int(v)} case(s)",
    "home_village_cases_12m": lambda v: f"{int(v)} case(s) in home village in the last year",
    "n_stations": lambda v: f"booked by {int(v)} different stations",
    "border": lambda v: "lives in a border mandal" if v else "",
    "tenure_months": lambda v: f"active for {v:.0f} months",
    "last_category": lambda v: f"last case: {str(v).replace('_', ' ')}",
    "n_categories": lambda v: f"{int(v)} kinds of offence",
    "age": lambda v: f"age {v:.0f}",
}


def _person_arrays(d: Data) -> dict[int, tuple]:
    """Per person, date-sorted numpy arrays (cached on the Data object)."""
    if not hasattr(d, "_parr"):
        qty = d.case_qty.to_dict()
        d._parr = {
            pid: (g["date"].values.astype("datetime64[D]"), g["case_id"].values, g["category"].values,
                  g["station"].values)
            for pid, g in d.person_cases.items()
        }
        d._qty = qty
    return d._parr


def person_features(d: Data, t: date) -> pd.DataFrame:
    T = np.datetime64(t, "D")
    T6, T12 = T - np.timedelta64(183, "D"), T - np.timedelta64(365, "D")
    arr = _person_arrays(d)
    n_before = {pid: int(np.searchsorted(a[0], T)) for pid, a in arr.items()}
    rows = []
    for pid, (dates, cids, cats, stations) in arr.items():
        k = n_before[pid]
        if k == 0:
            continue
        p = d.persons.get(pid)
        past_c = cids[:k]
        co = set()
        for cid in past_c:
            co |= d.case_people.get(cid, set())
        co.discard(pid)
        hv = p.village_id if p else None
        vdates = d.village_case_dates.get(hv)
        rows.append({
            "person_id": pid,
            "n_cases": k,
            "cases_6m": int((dates[:k] >= T6).sum()),
            "cases_12m": int((dates[:k] >= T12).sum()),
            "months_since_last": float((T - dates[k - 1]).astype(int)) / 30.44,
            "tenure_months": float((T - dates[0]).astype(int)) / 30.44,
            "n_categories": len(set(cats[:k])),
            "n_stations": len(set(stations[:k])),
            "n_coaccused": len(co),
            "coaccused_repeat": sum(1 for c in co if n_before.get(c, 0) >= 2),
            "max_qty_log": math.log1p(max((d._qty.get(c) or 0.0) for c in past_c)),
            "vehicle_cases": sum(1 for c in past_c if c in d.case_vehicle),
            "age": (t.year - p.birth_year) if p and p.birth_year else np.nan,
            "home_village_cases_12m": int(((vdates >= T12) & (vdates < T)).sum()) if vdates is not None else 0,
            "border": int(d.border.get(d.village_mandal.get(hv), False)) if hv else 0,
            "last_category": cats[k - 1] or "unknown",
        })
    df = pd.DataFrame(rows)
    df["last_category"] = df["last_category"].astype("category")
    return df


def person_labels(d: Data, df: pd.DataFrame, t: date) -> np.ndarray:
    T, T2 = pd.Timestamp(t), pd.Timestamp(t + timedelta(days=365))
    return np.array([int(((d.person_cases[p]["date"] >= T) & (d.person_cases[p]["date"] < T2)).any())
                     for p in df["person_id"]])


# --- Outlet risk -------------------------------------------------------------------------------

OUTLET_PHRASES = {
    "prior_violations": lambda v: f"{int(v)} earlier decoy failure(s)",
    "violation_rate": lambda v: f"fails {v * 100:.0f}% of checks",
    "last_failed": lambda v: "failed the last check" if v else "",
    "months_since_check": lambda v: f"not checked for {v:.0f} months",
    "is_bar": lambda v: "bar licence" if v else "",
    "village_cases_12m": lambda v: f"{int(v)} excise case(s) nearby in the last year",
    "prior_checks": lambda v: f"{int(v)} earlier check(s)",
    "festive_month": lambda v: "festive season" if v else "",
}


def outlet_rows(d: Data, at: list[tuple[str, pd.Timestamp]]) -> pd.DataFrame:
    by_outlet = {o: g.sort_values("date") for o, g in d.decoys.groupby("outlet")}
    rows = []
    for oid, T in at:
        g = by_outlet.get(oid, d.decoys.iloc[0:0])
        past = g[g["date"] < T]
        o = d.outlets[oid]
        vdates = d.village_case_dates.get(o.village_id)
        nv = int((past["result"] == "violation").sum())
        T_d = np.datetime64(T.date(), "D")
        rows.append({
            "outlet": oid,
            "prior_checks": len(past),
            "prior_violations": nv,
            "violation_rate": (nv + 0.5) / (len(past) + 3),
            "last_failed": int(not past.empty and past["result"].iloc[-1] == "violation"),
            "months_since_check": months_between(past["date"].iloc[-1].date(), T.date()) if not past.empty else 24.0,
            "is_bar": int(o.kind == "bar"),
            "village_cases_12m": int(((vdates >= T_d - np.timedelta64(365, "D")) &
                                      (vdates < T_d)).sum()) if vdates is not None else 0,
            "festive_month": int(T.month in (12, 1, 10)),
        })
    return pd.DataFrame(rows)


# --- Place risk ---------------------------------------------------------------------------------

PLACE_PHRASES = {
    "lag1": lambda v: f"{int(v)} case(s) last month",
    "lag3": lambda v: f"{int(v)} case(s) in the last 3 months",
    "lag12": lambda v: f"{int(v)} case(s) in the last 12 months",
    "same_month_last_year": lambda v: f"{int(v)} case(s) in the same month last year",
    "mandal_lag3": lambda v: f"{int(v)} case(s) in the mandal in the last 3 months",
    "border": lambda v: "border mandal" if v else "",
    "trend": lambda v: "rising trend" if v > 0 else "",
}


def place_panel(d: Data, villages: list[str], months: list[date]) -> pd.DataFrame:
    c = d.cases.dropna(subset=["village"]).copy()
    c["ym"] = c["date"].dt.year * 12 + c["date"].dt.month - 1
    counts = c.groupby(["village", "ym"]).size()
    c["mandal"] = c["village"].map(d.village_mandal)
    mcounts = c.groupby(["mandal", "ym"]).size()

    def cnt(series, key, ym_from, ym_to):
        return int(sum(series.get((key, y), 0) for y in range(ym_from, ym_to)))

    rows = []
    for m in months:
        ym = m.year * 12 + m.month - 1
        for v in villages:
            mandal = d.village_mandal.get(v)
            lag3 = cnt(counts, v, ym - 3, ym)
            lag12 = cnt(counts, v, ym - 12, ym)
            rows.append({
                "village": v, "month": m,
                "lag1": cnt(counts, v, ym - 1, ym), "lag3": lag3, "lag6": cnt(counts, v, ym - 6, ym),
                "lag12": lag12, "same_month_last_year": cnt(counts, v, ym - 12, ym - 11),
                "mandal_lag3": cnt(mcounts, mandal, ym - 3, ym), "border": int(d.border.get(mandal, False)),
                "month_of_year": m.month, "trend": lag3 / 3 - lag12 / 12,
                "label": int(counts.get((v, ym), 0) > 0),
            })
    return pd.DataFrame(rows)


# --- Orchestration ---------------------------------------------------------------------------------


def run(session: Session, actor: str = "system") -> dict:
    d = Data(session)
    report: dict = {"method": __doc__.strip().splitlines()[0], "test_year": f"{TEST_START} to {DATA_END}"}
    score_rows: list[RiskScore] = []

    def band(rank_frac: float) -> str:
        return "high" if rank_frac < 0.1 else "medium" if rank_frac < 0.3 else "low"

    # Person
    train_snaps = [add_months(date(2022, 1, 1), 3 * i) for i in range(11)]  # 2022-01 .. 2024-07
    Xs, ys = [], []
    for t in train_snaps:
        f = person_features(d, t)
        Xs.append(f)
        ys.append(person_labels(d, f, t))
    train = pd.concat(Xs, ignore_index=True)
    y_train = np.concatenate(ys)
    feats = [c for c in train.columns if c != "person_id"]
    model = fit(train[feats], y_train)
    test = person_features(d, TEST_START)
    y_test = person_labels(d, test, TEST_START)
    report["person"] = {"question": "Booked again within 12 months?", "train_rows": len(train),
                        **evaluate_model(y_train, model.predict_proba(train[feats])[:, 1],
                                         y_test, model.predict_proba(test[feats])[:, 1])}
    # Current scores: retrain including the latest fully-labelled snapshot.
    snaps2 = train_snaps + [add_months(date(2024, 10, 1), 3 * i) for i in range(4)]  # up to 2025-07
    Xs2, ys2 = [], []
    for t in snaps2:
        f = person_features(d, t)
        Xs2.append(f)
        ys2.append(person_labels(d, f, t))
    model2 = fit(pd.concat(Xs2)[feats], np.concatenate(ys2))
    now = person_features(d, DATA_END)
    p_now = model2.predict_proba(now[feats])[:, 1]
    rs = reasons(model2, now[feats], lambda c, v: PERSON_PHRASES.get(c, lambda v: c)(v))
    order = np.argsort(-p_now)
    rank = np.empty(len(order))
    rank[order] = np.arange(len(order)) / len(order)
    for i, pid in enumerate(now["person_id"]):
        score_rows.append(RiskScore(entity_type="person", entity_id=str(pid), score=round(float(p_now[i]), 4),
                                    band=band(rank[i]), reasons=[r for r in rs[i] if r["text"]],
                                    model_version=MODEL_VERSION, as_of=DATA_END))

    # Outlet: one row per decoy check, features from earlier checks only.
    at = [(r.outlet, r.date) for r in d.decoys.itertuples()]
    od = outlet_rows(d, at)
    od["label"] = (d.decoys["result"].values == "violation").astype(int)
    od["date"] = d.decoys["date"].values
    ofeats = [c for c in od.columns if c not in ("outlet", "label", "date")]
    tr = od[od["date"] < pd.Timestamp(TEST_START)]
    te = od[od["date"] >= pd.Timestamp(TEST_START)]
    omodel = fit(tr[ofeats], tr["label"].values)
    report["outlet"] = {"question": "Fails its next decoy check?", "train_rows": len(tr),
                        **evaluate_model(tr["label"].values, omodel.predict_proba(tr[ofeats])[:, 1],
                                         te["label"].values, omodel.predict_proba(te[ofeats])[:, 1], top_frac=0.2)}
    omodel2 = fit(od[ofeats], od["label"].values)
    onow = outlet_rows(d, [(o, pd.Timestamp(DATA_END)) for o in d.outlets])
    po = omodel2.predict_proba(onow[ofeats])[:, 1]
    ors = reasons(omodel2, onow[ofeats], lambda c, v: OUTLET_PHRASES.get(c, lambda v: c)(v))
    order = np.argsort(-po)
    rank = np.empty(len(order))
    rank[order] = np.arange(len(order)) / len(order)
    for i, oid in enumerate(onow["outlet"]):
        score_rows.append(RiskScore(entity_type="outlet", entity_id=oid, score=round(float(po[i]), 4),
                                    band=band(rank[i]), reasons=[r for r in ors[i] if r["text"]],
                                    model_version=MODEL_VERSION, as_of=DATA_END))

    # Place: village-month panel.
    villages = sorted(d.village_mandal)
    months_train = [add_months(date(2022, 7, 1), i) for i in range(36)]  # 2022-07 .. 2025-06
    months_test = [add_months(TEST_START, i) for i in range(12)]
    ptr = place_panel(d, villages, months_train)
    pte = place_panel(d, villages, months_test)
    pfeats = [c for c in ptr.columns if c not in ("village", "month", "label")]
    pmodel = fit(ptr[pfeats], ptr["label"].values)
    report["place"] = {"question": "Excise offence in this village next month?", "train_rows": len(ptr),
                       **evaluate_model(ptr["label"].values, pmodel.predict_proba(ptr[pfeats])[:, 1],
                                        pte["label"].values, pmodel.predict_proba(pte[pfeats])[:, 1])}
    pmodel2 = fit(pd.concat([ptr, pte])[pfeats], pd.concat([ptr, pte])["label"].values)
    pnow = place_panel(d, villages, [DATA_END])
    pp = pmodel2.predict_proba(pnow[pfeats])[:, 1]
    prs = reasons(pmodel2, pnow[pfeats], lambda c, v: PLACE_PHRASES.get(c, lambda v: c)(v))
    order = np.argsort(-pp)
    rank = np.empty(len(order))
    rank[order] = np.arange(len(order)) / len(order)
    for i, v in enumerate(pnow["village"]):
        score_rows.append(RiskScore(entity_type="village", entity_id=v, score=round(float(pp[i]), 4),
                                    band=band(rank[i]), reasons=[r for r in prs[i] if r["text"]],
                                    model_version=MODEL_VERSION, as_of=DATA_END))

    # Scores of the department data set come from ufir.forecast and are left alone.
    session.execute(delete(RiskScore).where(RiskScore.model_version.not_like("dept-%")))
    session.add_all(score_rows)
    out = get_settings().eval_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / "risk.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    audit.record(session, actor=actor, action="train_risk_models", model=MODEL_VERSION,
                 payload={k: {kk: v[kk] for kk in ("accuracy", "auc", "lift_vs_random") if kk in v}
                          for k, v in report.items() if isinstance(v, dict)})
    return report
