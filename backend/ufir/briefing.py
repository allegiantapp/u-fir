"""A short brief to open a review meeting, put together from plain counts.

Every sentence is built from the same counts the Reports screen shows, limited to what the signed-in
officer may see, and each one says where to check it. Nothing here is estimated or worded by a model.
The one forecast point is marked as a forecast.

With the AI model switched on, the same points can also be reworded into one flowing paragraph. The
model is given only these sentences, and any figure in its text that is not in them is listed for
the officer.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ufir import datasets, reports
from ufir.auth import dataset_of, station_scope
from ufir.db.models import Case, District, PersonMention, Station, User

WINDOW = 90  # days, the same window as the dashboard
MIN_CHANGE = 5  # a rise or fall smaller than this is not called out

AI_SYSTEM = (
    "You are preparing the opening brief for a review meeting of the Andhra Pradesh Prohibition & Excise "
    "Department. You are given numbered points; each is a sentence built from counts of the case register. "
    "Rewrite them as one brief of 8 to 12 short lines in plain English for senior officers.\n"
    "Rules:\n"
    "1. Use only the figures, place names and dates given. Do not add, combine, round or work out any new figure.\n"
    "2. Do not give causes, opinions or advice that the points do not contain.\n"
    "3. Keep the forecast point clearly worded as a forecast, not as something that happened.\n"
    "4. Do not name any person."
)


def _n(x: float) -> str:
    """A whole number with Indian digit grouping (1,23,456)."""
    n = int(round(x))
    s = str(abs(n))
    if len(s) > 3:
        head, tail, parts = s[:-3], s[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + s


def _d(d: date | None) -> str:
    return f"{d.day} {d:%b %Y}" if d else "date not recorded"


def _pct(part: float, whole: float) -> int:
    return round(100 * part / whole) if whole else 0


def _short(station: str | None) -> str:
    return (station or "").replace("Prohibition & Excise Station, ", "").strip() or "(station not recorded)"


def _village(label: str) -> str:
    return label.split(",")[0].strip()


def _changes(now: list[dict], before: list[dict]) -> list[tuple[int, str, int, int]]:
    """(change, label, before, now) for every group seen in either period."""
    a = {r["key"]: r for r in before}
    b = {r["key"]: r for r in now}
    out = []
    for k in a.keys() | b.keys():
        label = (b.get(k) or a.get(k))["label"]
        x, y = (a.get(k) or {}).get("cases", 0), (b.get(k) or {}).get("cases", 0)
        out.append((y - x, label, x, y))
    return out


def scope_label(session: Session, user: User) -> str:
    stations = list(session.scalars(select(Station).where(station_scope(user, Station.id)).order_by(Station.name)))
    if len(stations) == 1:
        return _short(stations[0].name) + " station"
    if user.role == "district_officer" and user.district_id:
        d = session.get(District, user.district_id)
        return f"{d.name_en if d else user.district_id} district ({len(stations)} stations)"
    return f"all {len(stations)} stations in this data set"


def build(session: Session, user: User) -> dict:
    today = datasets.today_for(session, dataset_of(user))
    end, start = today - timedelta(days=1), today - timedelta(days=WINDOW)
    p_end, p_start = start - timedelta(days=1), today - timedelta(days=2 * WINDOW)
    now, before = reports.Filters(date_from=start, date_to=end), reports.Filters(date_from=p_start, date_to=p_end)
    period = f"{_d(start)} to {_d(end)}"
    earlier = f"{_d(p_start)} to {_d(p_end)}"

    def counts(group: str, f: reports.Filters) -> dict:
        return reports.summary(session, user, f, group)

    def where(group: str, span: str = period) -> str:
        return f"Reports > Counts for review, grouped by {group}, {span}"

    st_now, st_before = counts("station", now), counts("station", before)
    tot, prev = st_now["totals"], st_before["totals"]
    total = tot["cases"]
    lines: list[dict] = []

    def add(topic: str, text: str, check: str, kind: str = "count", tab: str | None = None) -> None:
        lines.append({"topic": topic, "text": text, "check": check, "kind": kind, "tab": tab})

    # 1. How many cases, against the period before.
    if prev["cases"]:
        diff = total - prev["cases"]
        word = "the same as" if diff == 0 else (f"up {_pct(diff, prev['cases'])}% from" if diff > 0
                                               else f"down {_pct(-diff, prev['cases'])}% from")
        text = (f"{_n(total)} cases were registered in the last {WINDOW} days ({period}), {word} "
                f"{_n(prev['cases'])} in the {WINDOW} days before.")
    else:
        text = f"{_n(total)} cases were registered in the last {WINDOW} days ({period})."
    add("Cases", text, where("station") + f"; then {earlier}")

    if total == 0:
        return _finish(session, user, today, period, earlier, lines, None)

    # 2. Kind of crime.
    nat_now, nat_before = counts("nature", now), counts("nature", before)
    top = nat_now["rows"][0]
    text = f"The commonest kind was {top['label']}: {_n(top['cases'])} of {_n(total)} cases ({_pct(top['cases'], total)}%)."
    moves = sorted(_changes(nat_now["rows"], nat_before["rows"]))
    if moves and moves[-1][0] >= MIN_CHANGE:
        _, label, x, y = moves[-1]
        text += f" {label} rose the most, from {_n(x)} to {_n(y)}."
    if moves and moves[0][0] <= -MIN_CHANGE:
        _, label, x, y = moves[0]
        text += f" {label} fell the most, from {_n(x)} to {_n(y)}."
    add("Kind of crime", text, where("kind of crime") + f"; then {earlier}")

    # 3. Stations, when the officer sees more than one.
    many = len({r["key"] for r in st_now["rows"]} | {r["key"] for r in st_before["rows"]}) > 1
    if many:
        first = st_now["rows"][0]
        text = f"{_short(first['label'])} registered the most cases ({_n(first['cases'])})."
        moves = sorted(_changes(st_now["rows"], st_before["rows"]))
        if moves[-1][0] >= MIN_CHANGE:
            _, label, x, y = moves[-1]
            text += f" The sharpest rise was at {_short(label)}, from {_n(x)} to {_n(y)}."
        if moves[0][0] <= -MIN_CHANGE:
            _, label, x, y = moves[0]
            text += f" The sharpest fall was at {_short(label)}, from {_n(x)} to {_n(y)}."
        add("Stations", text, where("station") + f"; then {earlier}")

    # 4. Villages.
    vil = counts("village", now)
    named = [r for r in vil["rows"] if r["key"]]
    blank = sum(r["cases"] for r in vil["rows"] if not r["key"])
    top5 = named[:5]
    if top5:
        share = sum(r["cases"] for r in top5)
        names = ", ".join(f"{_village(r['label'])} ({_n(r['cases'])})" for r in top5)
        text = (f"The {len(top5)} villages with the most cases were {names}. Together they had {_n(share)} of the "
                f"{_n(total)} cases ({_pct(share, total)}%), out of {_n(len(named))} villages with at least one case.")
        if blank:
            text += f" {_n(blank)} cases have no village recorded."
        add("Villages", text, where("village"))

    # 5. What was seized.
    bits = []
    if tot["litres"]:
        bits.append(f"{_n(tot['litres'])} litres")
    if tot["kgs"]:
        bits.append(f"{_n(tot['kgs'])} kg")
    if tot["vehicles"]:
        bits.append(f"{_n(tot['vehicles'])} vehicles")
    if bits:
        text = "Seized in these cases: " + ", ".join(bits) + "."
        if prev["cases"] and (prev["litres"] or prev["kgs"]):
            was = [f"{_n(prev['litres'])} litres"] if prev["litres"] else []
            was += [f"{_n(prev['kgs'])} kg"] if prev["kgs"] else []
            text += f" In the {WINDOW} days before it was {' and '.join(was)}."
        add("Seizures", text, where("station") + ", Litres, Kg and Vehicles columns")

    # 6. Accused in the period.
    if tot["accused"]:
        text = f"{_n(tot['accused'])} accused are named in these cases"
        # The sample register does not say who was arrested, so nothing is claimed about it there.
        text += (f": {_n(tot['arrested'])} shown as arrested and {_n(tot['to_be_arrested'])} as still to be arrested."
                 if tot["arrested"] + tot["to_be_arrested"] else ".")
        no_accused = session.scalar(select(func.count()).select_from(Case).where(
            *reports.conditions(user, now),
            Case.id.not_in(select(PersonMention.case_id).where(PersonMention.role == "accused"))))
        if no_accused:
            text += f" {_n(no_accused)} of the {_n(total)} cases name no accused at all."
        add("Accused", text, where("station") + ", Accused, Arrested and To be arrested columns")

    # 7. Everyone still to be arrested, whatever the date of the case.
    pend = reports.pending_arrests(session, user, reports.Filters(), limit=25)
    if pend["total"]:
        text = f"Across the whole register, {_n(pend['total'])} accused are still to be arrested."
        oldest = next((i for i in pend["items"] if i["date"]), None)
        if oldest:
            text += (f" The longest pending is in Cr. No. {oldest['crime_no']} of {_short(oldest['station'])}, "
                     f"registered on {_d(oldest['date'])}: {_n(oldest['days_pending'])} days as of {_d(today)}.")
        if many:
            rows = counts("station", reports.Filters())["rows"]
            worst = max(rows, key=lambda r: r["to_be_arrested"] - r["arrested_later"])
            left = worst["to_be_arrested"] - worst["arrested_later"]
            if left:
                text += f" {_short(worst['label'])} has the most: {_n(left)}."
        add("Arrests pending", text, "Reports > Accused still to be arrested (oldest case first)", tab="pending")

    # 7a. The coming month as it was in earlier years of the register. A look back, said as one.
    from ufir import seasons

    cal = seasons.calendar(session, user, reports.Filters())
    coming = cal["coming"]
    if coming["years"]:
        last = coming["years"][-1]
        text = f"{coming['name']} {last['year']}, the same month last year, had {_n(last['cases'])} cases"
        if last["kinds"]:
            text += ": " + ", ".join(f"{k['label']} {_n(k['cases'])}" for k in last["kinds"][:3])
        text += "."
        repeat = [r["label"] for r in cal["rows"] if coming["month"] in r["above_every_year"]]
        if repeat:
            text += f" Above its usual level in {coming['name']} in every year of the register: {', '.join(repeat)}."
        elif len(coming["years"]) == 1:
            text += f" The register holds one earlier {coming['name']} only, so this is a look back, not a pattern."
        add("Same month last year", text, "Reports > Season calendar", tab="seasons")

    # 8. Next month, from the forecast. Said as a forecast, never as a count.
    fc = reports.villages(session, user, sort="forecast", limit=5)
    ranked = [v for v in fc["items"] if v["forecast"] is not None][:3]
    high_now = None
    if ranked and fc["forecast_month"]:
        names = ", ".join(f"{v['name']} ({round(v['forecast'] * 100)}%)" for v in ranked)
        add("Forecast", f"Forecast for {fc['forecast_month']}, not a count: the villages ranked most likely to see at "
                        f"least one case are {names}. It is a prompt for patrol planning, not a statement that "
                        f"anything will happen.",
            "Villages & forecast, ordered by Most likely next month; test results on the Evaluation page", kind="forecast")
        high = {v["village_id"] for v in reports.villages(session, user, sort="forecast", limit=3000)["items"]
                if v["band"] == "high"}
        high_now = [_village(r["label"]) for r in top5 if r["key"] in high]
        if high_now:
            add("For discussion", "Busy in the last 90 days and also ranked High for "
                                  f"{fc['forecast_month']}: {', '.join(high_now)}.",
                "The Villages line above, set against the forecast list", kind="forecast")
    return _finish(session, user, today, period, earlier, lines, fc.get("forecast_month"))


def _finish(session: Session, user: User, today: date, period: str, earlier: str, lines: list[dict],
            forecast_month: str | None) -> dict:
    ds = datasets.describe(dataset_of(user))
    scope = scope_label(session, user)
    head = f"Review brief: {scope}. {ds['label']}, register up to {_d(today - timedelta(days=1))}."
    text = "\n".join([head, ""] + [f"{i}. {ln['text']}" for i, ln in enumerate(lines, 1)]
                     + ["", "Every figure above is a count from the register and can be checked on the Reports "
                            "screen. The forecast line is a forecast, not a count."])
    return {"dataset": ds, "scope": scope, "as_of": today, "period": period, "previous_period": earlier,
            "forecast_month": forecast_month, "lines": lines, "text": text, "answered_by": "rules"}


def ai_wording(brief: dict) -> dict:
    """The same points reworded by the AI model. Raises LLMUnavailable when no model is switched on,
    or when a paid call has not been approved."""
    from ufir.casefile import unsupported_figures
    from ufir.llm import LLMUnavailable, get_provider

    provider = get_provider()
    if provider.is_offline:
        raise LLMUnavailable("The AI model is switched off (offline mode). The brief above was put together by "
                             "fixed rules from the register counts and is complete without it.")
    points = [f"{i}. {ln['text']}" for i, ln in enumerate(brief["lines"], 1)]
    text = (provider.text(tier="reasoning", system=AI_SYSTEM, prompt="\n".join(points), max_tokens=1200) or "").strip()
    if not text:
        raise LLMUnavailable("The AI model returned no text")
    model = provider.model_for("reasoning") or provider.name
    return {"text": text, "model": model, "figures_not_in_counts": unsupported_figures(text, {"points": points})}
