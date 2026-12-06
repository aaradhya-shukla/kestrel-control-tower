"""explain_change (D-24): did a metric really move, and if so, where did the change come from?

1. Compare the period with the previous one of the same kind (week, month, FY quarter).
2. Noise floor: 2 x the sample standard deviation of the metric's weekly values for the same
   scope, over complete Monday–Sunday weeks only. A change below it is "no meaningful change".
3. Above it, decompose the change by order status (incl. no-stock cancellations), warehouse and
   route. For a rate R = N / D, segment i contributes
       (n_i1 - R0 * d_i1) / D1  -  (n_i0 - R0 * d_i0) / D0
   and the contributions add up exactly to R1 - R0. Never by short-reason code: those codes
   are uniform noise (F-14) and would be cited as false drivers.
4. Say whether the change is concentrated or spread. A descriptive rule, not a statistical test:
   concentrated in X only if X accounts for more than half of the change and no other entity
   accounts for at least half as much as X. For no-stock cancellations, the same "more than
   half" rule applies to the count of cancellations per warehouse, route and SKU.
"""

import statistics

import duckdb

from app.auth.scope import NATIONAL, Scope
from app.core.db import read_dates
from app.core.errors import InvalidRequest
from app.core.periods import Period, complete_weeks, previous_period, resolve_period
from app.services.metric_service import built_at, compute_metric, get_metric

DIMENSIONS = ("order_status", "warehouse", "route")  # never short_reason_code (F-14)
DIMENSION_LABELS = {"order_status": "Order status", "warehouse": "Warehouse", "route": "Route"}
TOP = 3


def _pts(x: float) -> str:
    return f"{'+' if x > 0 else '−' if x < 0 else ''}{abs(x):.1f} pts"


def _noise_floor(con, name: str, scope: Scope, dates, scale: int) -> dict:
    """2 x sample SD of weekly values (in the metric's display units), complete weeks only."""
    weeks = set(complete_weeks(dates.data_start, dates.as_of))
    rows = compute_metric(con, name, scope=scope, period="all_time", breakdown="week").rows
    values = [r.value * scale for r in rows if r.key in weeks and r.value is not None]
    if len(values) < 2:
        raise InvalidRequest(
            f"not enough complete weeks of {name} in {scope.label} for a noise floor"
        )
    sd = statistics.stdev(values)
    return {"value": 2 * sd, "sd": sd, "weeks": len(values)}


def _contributions(con, name, scope, cur: Period, prev: Period, by: str, r0, d1, d0) -> list[dict]:
    def rows(p: Period) -> dict:
        spec = f"{p.start.isoformat()}..{p.end.isoformat()}"
        res = compute_metric(con, name, scope=scope, period=spec, breakdown=by)
        return {r.label: r for r in res.rows}

    now, before = rows(cur), rows(prev)
    out = []
    for label in set(now) | set(before):
        a, b = now.get(label), before.get(label)
        n1, dd1 = (a.numerator, a.denominator) if a else (0, 0)
        n0, dd0 = (b.numerator, b.denominator) if b else (0, 0)
        out.append(
            {
                "label": label,
                "contribution_pts": ((n1 - r0 * dd1) / d1 - (n0 - r0 * dd0) / d0) * 100,
                "count_now": a.count if a else 0,
                "count_before": b.count if b else 0,
                "value_now": a.formatted if a else "n/a",
                "value_before": b.formatted if b else "n/a",
            }
        )
    return out


def _concentration(entries: list[dict], change: float, noun: str) -> dict:
    """More than half of the change, and no runner-up at half the leader or more."""
    same_way = sorted(
        (e for e in entries if e["contribution_pts"] * change > 0),
        key=lambda e: -abs(e["contribution_pts"]),
    )
    if not same_way:
        return {"concentrated": False, "text": f"No {noun} moved in the direction of the change."}
    lead = same_way[0]
    share = lead["contribution_pts"] / change
    runner = abs(same_way[1]["contribution_pts"]) if len(same_way) > 1 else 0.0
    if share > 0.5 and runner < abs(lead["contribution_pts"]) / 2:
        return {
            "concentrated": True,
            "text": f"Concentrated in {noun} {lead['label']} ({share:.0%} of the change).",
        }
    leaders = ", ".join(f"{e['label']} {_pts(e['contribution_pts'])}" for e in same_way[:TOP])
    return {
        "concentrated": False,
        "text": f"Spread across {noun}s with no clear concentration (largest: {leaders}).",
    }


def _no_stock(con, scope: Scope, cur: Period, prev: Period) -> dict:
    # qualified: warehouses and routes carry their own region_id
    where = "o.is_no_stock_cancel AND o.order_date BETWEEN $s AND $e"
    where += " AND ($r IS NULL OR o.region_id = $r)"

    def count(p: Period) -> int:
        return con.execute(
            f"SELECT count(*) FROM marts.service_orders o WHERE {where}",
            {"s": p.start, "e": p.end, "r": scope.region_id},
        ).fetchone()[0]

    args = {"s": cur.start, "e": cur.end, "r": scope.region_id}
    by_wh = con.execute(
        f"SELECT w.warehouse_code, count(*) FROM marts.service_orders o "
        f"JOIN clean.warehouses w USING (warehouse_id) WHERE {where} GROUP BY 1 ORDER BY 2 DESC, 1",
        args,
    ).fetchall()
    by_route = con.execute(
        f"SELECT r.route_code, count(*) FROM marts.service_orders o "
        f"JOIN clean.routes r USING (route_id) WHERE {where} GROUP BY 1 ORDER BY 2 DESC, 1",
        args,
    ).fetchall()
    by_sku = con.execute(
        f"SELECT p.sku_code, count(DISTINCT o.order_id) FROM marts.service_orders o "
        f"JOIN clean.order_lines l USING (order_id) JOIN clean.products p USING (product_id) "
        f"WHERE {where} GROUP BY 1 ORDER BY 2 DESC, 1",
        args,
    ).fetchall()
    now = count(cur)
    result = {
        "now": now,
        "before": count(prev),
        "warehouses": [{"label": k, "orders": n} for k, n in by_wh],
        "routes": [{"label": k, "orders": n} for k, n in by_route],
        "top_sku": {"label": by_sku[0][0], "orders": by_sku[0][1]} if by_sku else None,
    }
    if now == 0:
        result["text"] = "No no-stock cancellations in this period."
        return result
    majority = [
        f"{noun} {rows[0][0]} ({rows[0][1]} of {now})"
        for noun, rows in (("warehouse", by_wh), ("route", by_route), ("SKU", by_sku))
        if rows and rows[0][1] > now / 2
    ]
    wh = ", ".join(f"{k} {n}" for k, n in by_wh)
    sku_part = (
        f"no SKU appears on more than {by_sku[0][1]} of them"
        if by_sku and by_sku[0][1] <= now / 2
        else ""
    )
    if majority:
        result["concentrated"] = True
        result["text"] = (
            f"The {now} no-stock cancellations are concentrated: " + "; ".join(majority) + "."
        )
    else:
        result["concentrated"] = False
        result["text"] = (
            f"The {now} no-stock cancellations are spread, with no clear concentration: they span "
            f"{len(by_wh)} warehouses ({wh}) and {len(by_route)} routes, and {sku_part}."
        )
    return result


def explain_change(
    con: duckdb.DuckDBPyConnection,
    name: str,
    *,
    scope: Scope = NATIONAL,
    period: str = "last_week",
) -> dict:
    metric = get_metric(name)
    dates = read_dates(con)
    cur_p = resolve_period(period, dates)
    prev_p = previous_period(cur_p, dates)
    spec = lambda p: f"{p.start.isoformat()}..{p.end.isoformat()}"  # noqa: E731
    cur = compute_metric(con, name, scope=scope, period=spec(cur_p)).total
    prev = compute_metric(con, name, scope=scope, period=spec(prev_p)).total
    if cur.value is None or prev.value is None:
        raise InvalidRequest(
            f"{metric.label} has no data in one of the two periods in {scope.label}"
        )

    percent = metric.unit == "percent"
    scale = 100 if percent else 1  # changes in percentage points, or per-100 units
    change = (cur.value - prev.value) * scale
    floor = _noise_floor(con, name, scope, dates, scale)
    meaningful = abs(change) >= floor["value"]
    fmt = _pts if percent else (lambda x: f"{x:+.2f}")
    unit = " pts" if percent else ""

    headline = (
        f"{metric.label} in {scope.label}: {prev.formatted} ({prev_p.range_label}) → "
        f"{cur.formatted} ({cur_p.range_label}), {fmt(change)}."
    )
    floor_text = (
        f"Noise floor {floor['value']:.1f}{unit} (2 × {floor['sd']:.2f}{unit} weekly standard "
        f"deviation over {floor['weeks']} complete weeks)."
    )
    result = {
        "metric": metric.name,
        "label": metric.label,
        "definition": metric.description,
        "scope": scope.to_dict(),
        "period": cur_p.to_dict(),
        "previous_period": prev_p.to_dict(),
        "now": {"value": cur.value, "formatted": cur.formatted, "count": cur.count},
        "before": {"value": prev.value, "formatted": prev.formatted, "count": prev.count},
        "change": {"value": change, "formatted": fmt(change)},
        "noise_floor": {
            "value": floor["value"],
            "formatted": f"{floor['value']:.1f}{unit}",
            "sd": floor["sd"],
            "weeks": floor["weeks"],
        },
        "headline": headline,
        "meaningful": meaningful,
        # one sentence for the front page; the UI shows it as given
        "verdict": (
            f"Beyond normal variation (±{floor['value']:.1f}{unit})."
            if meaningful
            else f"Within normal variation (±{floor['value']:.1f}{unit}): no change to explain."
        ),
        "drivers": {},
        # the drivers again, in display order with a label per dimension (empty within the floor)
        "decomposition": [],
        "concentration": {},
        "no_stock_cancellations": None,
        "as_of": dates.as_of.isoformat(),
        "data_built_at": built_at(con),
    }
    if not meaningful:
        result["summary"] = [
            headline,
            floor_text,
            "No meaningful change: the movement is within normal week-to-week variation.",
        ]
        return result

    if not percent:
        raise InvalidRequest(f"explain_change decomposes rates only, not {metric.label}")
    r0, d1, d0 = prev.value, cur.denominator, prev.denominator
    summary = [headline, floor_text + " The change is beyond it."]
    for by in DIMENSIONS:
        if by not in metric.breakdowns:
            continue
        entries = _contributions(con, name, scope, cur_p, prev_p, by, r0, d1, d0)
        entries.sort(key=lambda e: e["contribution_pts"] * (1 if change > 0 else -1), reverse=True)
        for e in entries:
            e["formatted"] = _pts(e["contribution_pts"])
            e["share_of_change"] = e["contribution_pts"] / change
        # drivers: the largest contributions in the direction of the change
        result["drivers"][by] = [e for e in entries if e["contribution_pts"] * change > 0][:TOP]
        result["decomposition"].append(
            {"dimension": by, "label": DIMENSION_LABELS[by], "drivers": result["drivers"][by]}
        )
        if by != "order_status":
            result["concentration"][by] = _concentration(entries, change, by)

    # no-stock cancellations belong to the order set: order-dated metrics only
    if "order_status" in metric.breakdowns and metric.date_basis == "order_date":
        ns = _no_stock(con, scope, cur_p, prev_p)
        result["no_stock_cancellations"] = ns
        cancelled = next(
            (e for e in _contributions(con, name, scope, cur_p, prev_p, "order_status", r0, d1, d0)
             if e["label"] == "CANCELLED"),
            None,
        )  # fmt: skip
        if cancelled:
            rest = change - cancelled["contribution_pts"]
            summary.append(
                f"No-stock cancellations went from {ns['before']} to {ns['now']} and account for "
                f"{_pts(cancelled['contribution_pts'])}; fill on delivered and partial orders "
                f"accounts for {_pts(rest)}."
            )
        if ns["now"]:
            summary.append(ns["text"])
    for by in ("warehouse", "route"):
        if by in result["concentration"]:
            summary.append(result["concentration"][by]["text"])
    result["summary"] = summary
    return result
