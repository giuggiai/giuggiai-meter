"""MCP server (stdio, JSON-RPC 2.0, one message per line): let an agent ask what it has spent and what it has left.

    giuggiai-meter mcp            # add it to any MCP client, e.g. {"command": "giuggiai-meter", "args": ["mcp"]}

Tools (read only, nothing is ever written):
  spend        {project?, agent?, period?: day|week|month|total}  -> calls and list cost in USD
  budget_left  {project, agent?, model?}                          -> the budget decision for the next call
  top_models   {month?: YYYY-MM, limit?: 5}                       -> the models that cost most this month
No dependency: the protocol is implemented with the standard library. Prompts and answers are never stored or read.
"""
from __future__ import annotations

import contextlib
import datetime
import json
import sys

PROTOCOL = "2025-06-18"
_SUPPORTED = ("2025-06-18", "2025-03-26", "2024-11-05")

TOOLS = [
    {"name": "spend",
     "description": "Calls and list cost in USD recorded by giuggiai-meter, optionally for one project and/or one agent, "
                    "over the current day, ISO week, month (default) or all time.",
     "inputSchema": {"type": "object", "properties": {
         "project": {"type": "string", "description": "project name (as passed to gm.wrap / log_usage)"},
         "agent": {"type": "string", "description": "agent label (gm.agent / source)"},
         "period": {"type": "string", "enum": ["day", "week", "month", "total"]}}}},
    {"name": "budget_left",
     "description": "What the budgets say about the next call of this project / agent / model: allow, warn, degrade or "
                    "block, with the deciding budget, spent, limit and remaining.",
     "inputSchema": {"type": "object", "required": ["project"], "properties": {
         "project": {"type": "string"}, "agent": {"type": "string"}, "model": {"type": "string"}}}},
    {"name": "top_models",
     "description": "The models that cost the most in a month (default: the current one).",
     "inputSchema": {"type": "object", "properties": {
         "month": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}$"},
         "limit": {"type": "integer", "minimum": 1, "maximum": 50}}}},
]


def _prices():
    """The price index, or None when there is no readable price list (costs are then reported as unknown)."""
    from . import prices as P

    try:
        return P.load()
    except (OSError, ValueError):
        return None


def _start(period: str, today: datetime.date) -> str:
    if period == "day":
        return today.isoformat()
    if period == "week":
        return (today - datetime.timedelta(days=today.weekday())).isoformat()
    if period == "month":
        return today.replace(day=1).isoformat()
    if period == "total":
        return "0000-00-00"
    raise ValueError("period must be day, week, month or total")


def spend(project: str | None = None, agent: str | None = None, period: str = "month",
          db: str | None = None, today: datetime.date | None = None) -> dict:
    from . import connect
    from . import prices as P

    since = _start(period, today or datetime.date.today())
    q = ("SELECT provider, model, log_time, input_tokens, output_tokens, cache_creation_tokens, cache_read_tokens, "
         "images FROM usage WHERE log_time >= ?")
    args: list = [since]
    if project:
        q += " AND slug = ?"
        args.append(project)
    if agent:
        q += " AND source = ?"
        args.append(agent)
    with contextlib.closing(connect(db)) as c:
        rows = c.execute(q, args).fetchall()
    idx = _prices()
    cost, unpriced = 0.0, 0
    for prov, model, t, it, ot, cw, cr, img in rows:
        price = P.pick(idx, model, (t or "")[:10], prov) if idx is not None else None
        unpriced += 0 if price else 1
        cost += P.cost(price, it or 0, ot or 0, cw or 0, cr or 0, img or 0)
    return {"project": project, "agent": agent, "period": period, "since": since, "calls": len(rows),
            "cost_usd": round(cost, 6) if idx is not None else None, "unpriced_calls": unpriced,
            "note": None if idx is not None else "no price list: run `giuggiai-meter init` and fill in your prices"}


def budget_left(project: str, agent: str | None = None, model: str | None = None) -> dict:
    from .budgets import check

    return check(project, model=model, source=agent).to_dict()


def top_models(month: str | None = None, limit: int = 5, db: str | None = None) -> dict:
    from . import report as R

    month = month or datetime.date.today().strftime("%Y-%m")
    idx = _prices()
    if idx is None:
        return {"month": month, "models": [], "note": "no price list: run `giuggiai-meter init` and fill in your prices"}
    rows = sorted(R.monthly(month, idx, db, by="model"), key=lambda r: -r["cost_usd"])[: max(1, min(int(limit), 50))]
    return {"month": month, "models": rows}


_CALLS = {"spend": spend, "budget_left": budget_left, "top_models": top_models}


def handle(msg: dict) -> dict | None:
    """One JSON-RPC message in, the response out (None for notifications)."""
    from . import __version__

    mid, method = msg.get("id"), msg.get("method")
    if mid is None:  # notification (initialized, cancelled, ...): no answer
        return None
    params = msg.get("params") or {}
    if method == "initialize":
        want = params.get("protocolVersion")
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": want if want in _SUPPORTED else PROTOCOL,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "giuggiai-meter", "version": __version__},
            "instructions": "Read-only spend and budget figures recorded by giuggiai-meter. Costs are list prices in USD."}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        fn = _CALLS.get(name)
        if fn is None:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name!r}"}}
        try:
            out = fn(**{k: v for k, v in args.items() if k in fn.__code__.co_varnames[: fn.__code__.co_argcount]
                        and k not in ("db", "today")})
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": json.dumps(out, default=str)}],
                "structuredContent": out, "isError": False}}
        except Exception as e:  # noqa: BLE001 - a tool error is a result the model can read, not a crash
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}


def serve(stdin=None, stdout=None) -> int:
    """Read JSON-RPC messages line by line until end of input. Diagnostics go to stderr, never to stdout."""
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            resp = handle(msg) if isinstance(msg, dict) else {
                "jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
    return 0
