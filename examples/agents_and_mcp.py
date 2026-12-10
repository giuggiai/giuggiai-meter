"""Cost per agent and per accepted result, allowed models and the MCP budget server, with simulated data.

    python examples/agents_and_mcp.py
"""
import io
import json
import os
import tempfile

tmp = tempfile.mkdtemp()
os.environ["GIUGGIAI_METER_DB"] = os.path.join(tmp, "usage.db")
PRICES = [{"model": "large", "input": 10, "output": 30, "effective_from": "2026-01-01"},
          {"model": "small", "input": 0.5, "output": 1.5, "effective_from": "2026-01-01"}]  # EXAMPLE prices
os.environ["GIUGGIAI_METER_PRICES"] = os.path.join(tmp, "prices.json")
with open(os.environ["GIUGGIAI_METER_PRICES"], "w") as f:
    json.dump(PRICES, f)

import giuggiai_meter as gm
from giuggiai_meter import mcp
from giuggiai_meter import prices as P
from giuggiai_meter import report as R

IDX = P.parse(PRICES)

# two agents work on the same kind of task; every call inside gm.agent / gm.unit is labelled
for agent, model, accepted in (("researcher", "large", (1, 1, 0, 1)), ("summarizer", "small", (1, 0, 0, 1))):
    with gm.agent(agent):
        for k, ok in enumerate(accepted):
            task = f"{agent}-task-{k}"
            with gm.unit(task, kind="brief"):
                gm.log_usage("newsroom", provider="OpenAI", model=model, input_tokens=4_000, output_tokens=800)
            gm.outcome(task, accepted=bool(ok))

print(R.to_table(R.by_agent(IDX)))          # cost and cost per accepted result, per agent

# allowed models: a call on a model outside the list is refused before it reaches the provider
policy = {"budgets": [], "models": {"allow": ["small", "large"]}}
print("\nexpensive-preview ->", gm.check("newsroom", model="expensive-preview", config=policy).action)

# the MCP server answers an agent asking what it spent (the same JSON-RPC an MCP client sends on stdio)
ask = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "spend", "arguments": {"agent": "researcher"}}}
out = io.StringIO()
mcp.serve(io.StringIO(json.dumps(ask) + "\n"), out)
print("MCP spend ->", json.loads(out.getvalue())["result"]["structuredContent"])
