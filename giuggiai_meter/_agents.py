"""Agents: label every model call made inside a block with the agent that made it.

    with gm.agent("researcher"):
        client.messages.create(...)          # recorded with source="researcher"

The agent is stored in the `source` column (the label budgets and reports already use), so nothing changes in the
database and a budget can target one agent with {"match": {"agent": "researcher"}}. Order of precedence for the
label of a call: an explicit `source=` / `agent=` argument, then the innermost `gm.agent(...)` block, then
$GIUGGIAI_METER_AGENT, then $GIUGGIAI_METER_SOURCE. Like `gm.unit`, the block follows asyncio tasks and threads
started with `gm.bind(fn)`.
"""
from __future__ import annotations

import contextlib
import contextvars
import os

_CURRENT: contextvars.ContextVar[str | None] = contextvars.ContextVar("giuggiai_meter_agent", default=None)


@contextlib.contextmanager
def agent(name):
    """Every call recorded inside the block is labelled with agent `name` (blocks nest: the innermost wins)."""
    token = _CURRENT.set(str(name))
    try:
        yield str(name)
    finally:
        _CURRENT.reset(token)


def current() -> str | None:
    """The agent of the innermost block, else $GIUGGIAI_METER_AGENT, else None."""
    return _CURRENT.get() or os.environ.get("GIUGGIAI_METER_AGENT") or None


def resolve_source(source: str | None) -> str | None:
    """The label a call is recorded and judged with. An explicit value wins ("" means explicitly none)."""
    if source is not None:
        return source or None
    return current() or os.environ.get("GIUGGIAI_METER_SOURCE") or None
