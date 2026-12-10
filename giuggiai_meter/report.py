"""Monthly cost report per project and provider, and reconciliation against the providers' official totals."""
from __future__ import annotations

import contextlib
import csv
import io
from collections import defaultdict

from . import connect
from . import prices as P

_BY = {"project": ("slug", "provider"), "model": ("provider", "model"), "agent": ("source",), "provider": ("provider",)}


def monthly(month: str, price_idx: dict, db: str | None = None, by: str = "project") -> list[dict]:
    """Cost rows for YYYY-MM. by="project" (default): {slug, provider, calls, input_tokens, output_tokens, cost_usd,
    unpriced_calls}; by="model": {provider, model, ...}; by="agent": {agent, ...}; by="provider": {provider, ...}."""
    if by not in _BY:
        raise ValueError(f"by must be one of {sorted(_BY)}")
    agg: dict[tuple, dict] = defaultdict(lambda: {"calls": 0, "input_tokens": 0, "output_tokens": 0,
                                                    "cost_usd": 0.0, "unpriced_calls": 0})
    with contextlib.closing(connect(db)) as c:
        rows = c.execute("SELECT slug, provider, model, log_time, input_tokens, output_tokens, cache_creation_tokens, "
                         "cache_read_tokens, images, source FROM usage WHERE substr(log_time, 1, 7) = ?", (month,)).fetchall()
    for slug, provider, model, t, it, ot, cw, cr, img, src in rows:
        price = P.pick(price_idx, model, (t or "")[:10], provider)
        val = {"slug": slug, "provider": provider or "?", "model": model or "?", "source": src or "?"}
        a = agg[tuple(val[k] for k in _BY[by])]
        a["calls"] += 1
        a["input_tokens"] += it or 0
        a["output_tokens"] += ot or 0
        a["cost_usd"] += P.cost(price, it or 0, ot or 0, cw or 0, cr or 0, img or 0)
        a["unpriced_calls"] += 0 if price else 1
    names = ["agent" if k == "source" else k for k in _BY[by]]
    return [{**dict(zip(names, key)), **{k: (round(v, 4) if k == "cost_usd" else v) for k, v in a.items()}}
            for key, a in sorted(agg.items())]


def by_agent(price_idx: dict, db: str | None = None, month: str | None = None) -> list[dict]:
    """Cost per agent (the `source` label, see gm.agent) and per ACCEPTED result.

    Rows {agent, calls, cost, units, accepted, cost_per_accepted}: cost is the list cost in USD of every call of the
    agent; units are the distinct units of work (gm.unit) it worked on; accepted are those with
    gm.outcome(..., accepted=True); cost_per_accepted = cost / accepted (None when nothing was accepted).
    A unit worked on by two agents counts for both."""
    q = ("SELECT u.source, u.unit_id, u.provider, u.model, u.log_time, u.input_tokens, u.output_tokens, "
         "u.cache_creation_tokens, u.cache_read_tokens, u.images, o.accepted FROM usage u "
         "LEFT JOIN outcomes o ON o.unit_id = u.unit_id")
    args: list = []
    if month:
        q += " WHERE substr(u.log_time, 1, 7) = ?"
        args.append(month)
    with contextlib.closing(connect(db)) as c:
        rows = c.execute(q, args).fetchall()
    agg: dict[str, dict] = defaultdict(lambda: {"calls": 0, "cost": 0.0, "units": set(), "accepted": set()})
    for src, uid, prov, model, t, it, ot, cw, cr, img, acc in rows:
        a = agg[src or "?"]
        a["calls"] += 1
        a["cost"] += P.cost(P.pick(price_idx, model, (t or "")[:10], prov), it or 0, ot or 0, cw or 0, cr or 0, img or 0)
        if uid is not None:
            a["units"].add(uid)
            if acc:
                a["accepted"].add(uid)
    out = []
    for name, a in sorted(agg.items()):
        n_acc = len(a["accepted"])
        out.append({"agent": name, "calls": a["calls"], "cost": round(a["cost"], 6), "units": len(a["units"]),
                    "accepted": n_acc, "cost_per_accepted": round(a["cost"] / n_acc, 6) if n_acc else None})
    return out


def cost_center_of(project: str, centers: dict) -> str:
    """The cost center of a project: exact name first, then the first matching shell pattern, else "unassigned"."""
    import fnmatch

    if project in centers:
        return str(centers[project])
    for pat, cc in centers.items():
        if fnmatch.fnmatchcase(project, pat):
            return str(cc)
    return "unassigned"


def export(month: str, price_idx: dict, db: str | None = None, by: str = "cost_center", centers: dict | None = None,
           fmt: str = "csv") -> str:
    """CSV (default) or JSON for finance (chargeback). by="cost_center": {cost_center, projects, calls, cost_usd}, built
    from the monthly report rows, so the cost total equals the report total. `centers` maps project names or shell
    patterns to cost centers (default: "cost_centers" in the budgets file); unmapped projects go to "unassigned".
    fmt="json" gives a list of the same rows, with `projects` as a list of names instead of a space-separated string."""
    if by != "cost_center":
        raise ValueError("by must be cost_center")
    if fmt not in ("csv", "json"):
        raise ValueError("fmt must be csv or json")
    if centers is None:
        from .budgets import budgets_path

        try:
            import json as _json
            from pathlib import Path as _Path

            centers = _json.loads(_Path(budgets_path()).read_text(encoding="utf-8")).get("cost_centers") or {}
        except (OSError, ValueError):
            centers = {}
    agg: dict[str, dict] = defaultdict(lambda: {"projects": set(), "calls": 0, "cost_usd": 0.0})
    for r in monthly(month, price_idx, db):
        a = agg[cost_center_of(r["slug"], centers)]
        a["projects"].add(r["slug"])
        a["calls"] += r["calls"]
        a["cost_usd"] += r["cost_usd"]
    rows = [{"cost_center": cc, "projects": sorted(a["projects"]), "calls": a["calls"],
             "cost_usd": round(a["cost_usd"], 4)} for cc, a in sorted(agg.items())]
    if fmt == "json":
        import json as _json

        return _json.dumps(rows, indent=2) + "\n"
    rows = [{**r, "projects": " ".join(r["projects"])} for r in rows]
    return to_csv(rows) if rows else "cost_center,projects,calls,cost_usd\n"


def unpriced(month: str, price_idx: dict, db: str | None = None) -> list[dict]:
    """Calls of YYYY-MM whose model has no price: rows {slug, provider, model, calls}, most frequent first."""
    agg: dict[tuple, int] = defaultdict(int)
    with contextlib.closing(connect(db)) as c:
        rows = c.execute("SELECT slug, provider, model, log_time FROM usage WHERE substr(log_time, 1, 7) = ?",
                         (month,)).fetchall()
    for slug, provider, model, t in rows:
        if not P.pick(price_idx, model, (t or "")[:10], provider):
            agg[(slug, provider or "?", model or "?")] += 1
    return [{"slug": s, "provider": p, "model": m, "calls": n}
            for (s, p, m), n in sorted(agg.items(), key=lambda kv: (-kv[1], kv[0]))]


def reconcile(report: list[dict], official: dict[str, float]) -> list[dict]:
    """Compare computed cost per provider with the official monthly cost from each provider console (USD).
    Returns rows {provider, computed_usd, official_usd, diff_usd, diff_pct}."""
    comp: dict[str, float] = defaultdict(float)
    for r in report:
        comp[r["provider"]] += r["cost_usd"]
    out = []
    for prov in sorted(set(comp) | set(official)):
        c, o = round(comp.get(prov, 0.0), 4), official.get(prov)
        diff = None if o is None else round(c - o, 4)
        pct = None if (o in (None, 0)) else round(100 * (c - o) / o, 1)
        out.append({"provider": prov, "computed_usd": c, "official_usd": o, "diff_usd": diff, "diff_pct": pct})
    return out


def to_csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def to_table(rows: list[dict]) -> str:
    if not rows:
        return "(no data)"
    cols = list(rows[0].keys())
    width = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols}
    line = "  ".join(c.ljust(width[c]) for c in cols)
    return "\n".join([line, "  ".join("-" * width[c] for c in cols)]
                     + ["  ".join(str(r[c]).ljust(width[c]) for c in cols) for r in rows])


from ._html import to_html  # noqa: F401 - re-exported: report.to_html(...)
from ._unitreport import units  # noqa: F401 - report.units(...)
from .plans import report as plans  # noqa: F401 - report.plans(...)
