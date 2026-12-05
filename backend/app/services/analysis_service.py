"""Governed analyses (D-23): rankings under one shared rule (D-07), metric breakdowns, and
fixed SQL questions. Scope and period are injected exactly as for the metrics."""

import statistics

import duckdb

from app.auth.scope import NATIONAL, Scope
from app.core.db import read_dates
from app.core.errors import InvalidRequest
from app.core.periods import resolve_period
from app.metrics.registry import Analysis, load_analyses, load_ranking_rule
from app.services.metric_service import bind_params, built_at, compute_metric, format_value


def get_analysis(name: str) -> Analysis:
    analyses = load_analyses()
    if name not in analyses:
        raise InvalidRequest(f"unknown analysis {name!r}; known analyses: {', '.join(analyses)}")
    return analyses[name]


def _rows_from_sql(con, analysis: Analysis, scope: Scope, start, end) -> tuple[list[dict], int]:
    cur = con.execute(
        analysis.sql, {"start": start, "end": end, "scope_region_id": scope.region_id}
    )
    names = [d[0] for d in cur.description]
    rows = [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
    kept = [r for r in rows if not r.pop("closed_or_deleted")]
    for r in kept:
        r["label"] = f"{r['outlet_code']} {r['outlet_name']}"
    return kept, len(rows) - len(kept)


def _rows_from_metric(con, analysis: Analysis, scope: Scope, period: str) -> list[dict]:
    result = compute_metric(con, analysis.metric, scope=scope, period=period, breakdown=analysis.by)
    return [
        {
            "key": r.key,
            "label": r.label,
            "orders": r.count,
            "cases_short": None if r.denominator is None else r.denominator - r.numerator,
            "value": r.value,
        }
        for r in result.rows
    ]


def _count(n: int, entity: str) -> str:
    return f"{n} {entity[:-1] if n == 1 else entity}"


def run_ranking(
    con: duckdb.DuckDBPyConnection,
    name: str,
    *,
    scope: Scope = NATIONAL,
    period: str | None = None,
    params: dict | None = None,
) -> dict:
    analysis = get_analysis(name)
    period = period or analysis.default_period
    rule = load_ranking_rule()
    bound = bind_params(analysis.name, analysis.params, params)
    dates = read_dates(con)
    p = resolve_period(period, dates)
    metric_total = compute_metric(con, analysis.metric, scope=scope, period=period)

    excluded = {}
    if analysis.sql:
        rows, closed = _rows_from_sql(con, analysis, scope, p.start, p.end)
        excluded = {"closed_or_deleted": closed}
    else:
        rows = _rows_from_metric(con, analysis, scope, period)

    min_orders = bound["min_orders"]
    qualifying = sorted(
        (r for r in rows if r["orders"] >= min_orders and r["value"] is not None),
        key=lambda r: (r["value"], -(r["cases_short"] or 0), str(r["label"])),
    )
    entity = analysis.entity
    view = "national" if scope.region_id is None else scope.label
    if not qualifying:
        message = (
            f"No {entity[:-1]} in the {view} view has {min_orders}+ orders in this period "
            f"({p.range_label}), so there is nothing to rank."
        )
    elif len(qualifying) < rule.min_qualifying:
        message = (
            f"Only {_count(len(qualifying), entity)} {'has' if len(qualifying) == 1 else 'have'} "
            f"{min_orders}+ orders in this period ({p.range_label}): choose a longer period for a "
            "meaningful ranking."
        )
    else:
        message = None

    metric = metric_total.metric
    shown = [
        {
            **r,
            "rank": i,
            "formatted": format_value(metric, r["value"]),
        }
        for i, r in enumerate(qualifying[: bound["n"]], start=1)
    ]
    return {
        "analysis": analysis.name,
        "label": analysis.label,
        "entity": entity,
        "definition": analysis.description,
        "note": rule.note,
        "scope": scope.to_dict(),
        "period": p.to_dict(),
        "params": bound,
        "rows": shown,
        "qualifying": len(qualifying),
        "min_qualifying": rule.min_qualifying,
        "considered": len(rows),
        "ranked_among": (
            f"{len(qualifying)} of {_count(len(rows), entity)} had {min_orders}+ orders "
            "in this period"
        ),
        "excluded": excluded,
        "message": message,
        "view_average": {
            "label": f"{scope.label} average",
            "value": metric_total.total.value,
            "formatted": metric_total.total.formatted,
            "orders": metric_total.total.count,
        },
        "as_of": dates.as_of.isoformat(),
        "data_built_at": built_at(con),
    }


# --- breakdowns and fixed SQL analyses ---


def _header(con, analysis: Analysis, scope: Scope, p, bound: dict, dates) -> dict:
    return {
        "analysis": analysis.name,
        "label": analysis.label,
        "definition": analysis.description,
        "scope": scope.to_dict(),
        "period": p.to_dict(),
        "params": bound,
        "caveat": analysis.caveat,
        "as_of": dates.as_of.isoformat(),
        "data_built_at": built_at(con),
    }


def _pct(x: float | None, digits: int = 1) -> str:
    return "n/a" if x is None else f"{x * 100:.{digits}f}%"


def _lakh(inr: float | None) -> str:
    return "n/a" if inr is None else f"₹{inr / 1e5:,.1f} lakh"


def run_breakdown(con, analysis: Analysis, scope: Scope, period: str, bound: dict) -> dict:
    """A metric by one dimension; for a metric with a sensitivity table (OTIF), every row also
    carries its value at each tolerance."""
    res = compute_metric(con, analysis.metric, scope=scope, period=period, breakdown=analysis.by)
    metric = res.metric
    rows = [
        {"key": r.key, "label": r.label, "value": r.value, "formatted": r.formatted,
         "count": r.count, "numerator": r.numerator, "denominator": r.denominator}
        for r in res.rows
    ]  # fmt: skip
    if metric.sensitivity:
        param = metric.sensitivity["param"]
        for v in metric.sensitivity["values"]:
            at = compute_metric(
                con, metric.name, scope=scope, period=period, breakdown=analysis.by,
                params={param: v},
            )  # fmt: skip
            by_key = {r.key: r for r in at.rows}
            for row in rows:
                row.setdefault("sensitivity", {})[f"{v:.2f}"] = by_key[row["key"]].formatted
    return {
        "rows": [{**r, "key": r["key"].isoformat() if hasattr(r["key"], "isoformat") else r["key"]}
                 for r in rows],
        "total": {"value": res.total.value, "formatted": res.total.formatted,
                  "count": res.total.count},
        "count_noun": metric.count_noun,
        "params_used": res.params,
        "caveat": metric.caveat or analysis.caveat,
    }  # fmt: skip


def _fetch(con, sql: str, args: dict) -> list[dict]:
    cur = con.execute(sql, args)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def returns_by_category_reason(con, analysis, scope, p, bound) -> dict:
    raw = _fetch(
        con, analysis.sql, {"start": p.start, "end": p.end, "scope_region_id": scope.region_id}
    )
    cats: dict[str, dict] = {}
    for r in raw:
        c = cats.setdefault(r["category"], {"category": r["category"], "notes": 0,
                                            "credited_inr": 0.0, "rejected": 0, "pending": 0,
                                            "reasons": []})  # fmt: skip
        c["notes"] += r["notes"]
        c["credited_inr"] += r["credited_inr"] or 0.0
        c["rejected"] += r["rejected"]
        c["pending"] += r["pending"]
        c["reasons"].append({"reason": r["reason"], "notes": r["notes"]})
    rows = []
    for c in sorted(cats.values(), key=lambda c: (-c["notes"], c["category"])):
        c["reasons"].sort(key=lambda x: (-x["notes"], x["reason"]))
        for x in c["reasons"]:
            x["share"] = x["notes"] / c["notes"]
            x["share_formatted"] = _pct(x["share"])
        lead = c["reasons"][0]
        rows.append({**c, "credited_formatted": _lakh(c["credited_inr"]),
                     "leading_reason": lead["reason"], "leading_notes": lead["notes"],
                     "leading_share": lead["share"],
                     "leading_share_formatted": _pct(lead["share"])})  # fmt: skip
    leads = {r["leading_reason"] for r in rows}
    message = None
    if len(rows) > 1 and len(leads) == 1:
        shares = [r["leading_share"] for r in rows]
        message = (
            f"{next(iter(leads))} is the leading reason in every category "
            f"({_pct(min(shares))}–{_pct(max(shares))} of credit notes)."
        )
    total = sum(r["notes"] for r in rows)
    return {"rows": rows, "total_notes": total, "message": message,
            "ranked_by": "credit-note count (values are flagged, see caveat)"}  # fmt: skip


def routes_late(con, analysis, scope, p, bound) -> dict:
    rule = load_ranking_rule()
    raw = _fetch(con, analysis.sql, {"start": p.start, "end": p.end,
                                     "scope_region_id": scope.region_id,
                                     "threshold_min": bound["threshold_min"]})  # fmt: skip
    threshold, share = bound["threshold_min"], bound["share"]
    compared = [r for r in raw if r["deliveries"] >= rule.min_orders]
    for r in raw:
        r["share"] = r["late"] / r["deliveries"]
        r["share_formatted"] = _pct(r["share"])
    breaching = sorted((r for r in compared if r["share"] > share),
                       key=lambda r: (-r["share"], r["label"]))  # fmt: skip
    shares = [r["share"] for r in compared]
    span = f"{_pct(min(shares))}–{_pct(max(shares))}" if shares else "n/a"
    every = bool(compared) and len(breaching) == len(compared)
    over = f"more than {_pct(share, 0)} of deliveries over {threshold} minutes late"
    if not compared:
        message = f"No route has {rule.min_orders}+ deliveries in this period to compare."
    elif every:
        message = (
            f"Every route ({len(compared)} of {len(compared)} with {rule.min_orders}+ deliveries) "
            f"has {over} ({span}), so there is no 'worst' list: "
            "lateness is network-wide, not route-specific."
        )
    else:
        message = f"{len(breaching)} of {len(compared)} routes have {over}."
    late = sum(r["late"] for r in raw)
    deliveries = sum(r["deliveries"] for r in raw)
    return {
        "every_route_breaches": every,
        "routes_compared": len(compared),
        "routes_breaching": len(breaching),
        "routes_below_min_deliveries": len(raw) - len(compared),
        "share_range": {"min": min(shares, default=None), "max": max(shares, default=None),
                        "median": statistics.median(shares) if shares else None,
                        "formatted": span},
        "overall": {"late": late, "deliveries": deliveries,
                    "share": late / deliveries if deliveries else None,
                    "share_formatted": _pct(late / deliveries) if deliveries else "n/a"},
        # D-07: when every route breaches, no worst list
        "rows": [] if every else breaching,
        "message": message,
    }  # fmt: skip


def discontinued_after_date(con, analysis, scope, p, bound) -> dict:
    raw = _fetch(
        con, analysis.sql, {"start": p.start, "end": p.end, "scope_region_id": scope.region_id}
    )
    (ordering,) = con.execute(
        "SELECT count(DISTINCT outlet_id) FROM clean.orders WHERE order_date BETWEEN $s AND $e "
        "AND ($r IS NULL OR region_id = $r)",
        {"s": p.start, "e": p.end, "r": scope.region_id},
    ).fetchone()
    skus = sorted({s for r in raw for s in r.pop("skus")})
    lines = sum(r["lines"] for r in raw)
    delivered = sum(r["delivered_lines"] for r in raw)
    top = sorted(raw, key=lambda r: (-r["lines"], r["outlet_code"]))[: bound["n"]]
    message = None
    if ordering and len(raw) >= 0.9 * ordering:
        message = (
            f"Nearly every outlet that ordered in this period ({len(raw)} of {ordering}) ordered a "
            f"discontinued SKU after its date, and {delivered:,} of {lines:,} such lines were "
            "delivered: the product master's discontinuation dates are the likelier error."
        )
    return {
        "outlets": len(raw),
        "outlets_ordering": ordering,
        "lines": lines,
        "delivered_lines": delivered,
        "skus": len(skus),
        "max_days_after": max((r["max_days_after"] for r in raw), default=None),
        "rows": top,
        "message": message,
    }


FREIGHT_NATIONAL = (
    "Freight cost per case is national only: carrier invoices name a warehouse and route but not "
    "the outlet's region, and every warehouse serves every region."
)
FREIGHT_DISPUTED_NOTE = (
    "Rates include disputed invoices (what carriers billed); the disputed amount and its share of "
    "the all-in bill are shown beside them."
)
FREIGHT_NOT_LOADED = (
    "Freight invoices have not been loaded yet (they come from the partner billing API via "
    "`kestrel ingest freight`, which needs PARTNER_API_KEY)."
)


def _rupees(x: float | None) -> str:
    return "n/a" if x is None else f"₹{x:,.2f}"


def _per_case(amount: float, cases: float) -> float | None:
    return amount / cases if cases else None


def _freight_rows(con, analysis, scope, p) -> list[dict] | None:
    if scope.region_id is not None:
        raise InvalidRequest(FREIGHT_NATIONAL)
    (held,) = con.execute("SELECT count(*) FROM clean.freight_invoices").fetchone()
    if not held:
        return None
    return _fetch(con, analysis.sql, {"start": p.start, "end": p.end, "scope_region_id": None})


def _freight_figures(r: dict) -> dict:
    cases = r["delivered_cases"]
    base, all_in = _per_case(r["base_inr"], cases), _per_case(r["all_in_inr"], cases)
    disputed = _per_case(r["disputed_all_in_inr"], cases)
    share = r["disputed_all_in_inr"] / r["all_in_inr"] if r["all_in_inr"] else None
    return {
        "invoices": r["invoices"],
        "delivered_cases": cases,
        "base_per_case": base,
        "base_per_case_formatted": _rupees(base),
        "all_in_per_case": all_in,
        "all_in_per_case_formatted": _rupees(all_in),
        "base_inr": r["base_inr"],
        "all_in_inr": r["all_in_inr"],
        "disputed_invoices": r["disputed_invoices"],
        "disputed_all_in_inr": r["disputed_all_in_inr"],
        "disputed_all_in_formatted": _lakh(r["disputed_all_in_inr"]),
        "disputed_all_in_per_case_formatted": _rupees(disputed),
        "disputed_share": share,
        "disputed_share_formatted": _pct(share),
    }


def freight_per_case_by_warehouse(con, analysis, scope, p, bound) -> dict:
    rows = _freight_rows(con, analysis, scope, p)
    if rows is None:
        return {"loaded": False, "message": FREIGHT_NOT_LOADED, "rows": []}
    return {
        "loaded": True,
        "rows": [{"warehouse": f"{r['warehouse_code']} {r['warehouse_name']}",
                  "warehouse_code": r["warehouse_code"], **_freight_figures(r)} for r in rows],
        "note": FREIGHT_DISPUTED_NOTE,
    }  # fmt: skip


def freight_cost_per_case(con, analysis, scope, p, bound) -> dict:
    rows = _freight_rows(con, analysis, scope, p)
    if rows is None:
        return {"loaded": False, "message": FREIGHT_NOT_LOADED}
    keys = ("invoices", "base_inr", "all_in_inr", "disputed_invoices",
            "disputed_base_inr", "disputed_all_in_inr", "delivered_cases")  # fmt: skip
    total = {k: sum(r[k] for r in rows) for k in keys}
    return {
        "loaded": True,
        **_freight_figures(total),
        "note": FREIGHT_DISPUTED_NOTE,
    }


SQL_RUNNERS = {
    "freight_cost_per_case": freight_cost_per_case,
    "freight_per_case_by_warehouse": freight_per_case_by_warehouse,
    "returns_by_category_reason": returns_by_category_reason,
    "routes_late": routes_late,
    "discontinued_after_date": discontinued_after_date,
}


def run_analysis(
    con: duckdb.DuckDBPyConnection,
    name: str,
    *,
    scope: Scope = NATIONAL,
    period: str | None = None,
    params: dict | None = None,
) -> dict:
    """Run any governed analysis by name."""
    analysis = get_analysis(name)
    if analysis.kind == "ranking":
        return run_ranking(con, name, scope=scope, period=period, params=params)
    period = period or analysis.default_period
    bound = bind_params(analysis.name, analysis.params, params)
    dates = read_dates(con)
    p = resolve_period(period, dates)
    head = _header(con, analysis, scope, p, bound, dates)
    if analysis.kind == "breakdown":
        body = run_breakdown(con, analysis, scope, period, bound)
    else:
        body = SQL_RUNNERS[name](con, analysis, scope, p, bound)
    return {**head, **body}
