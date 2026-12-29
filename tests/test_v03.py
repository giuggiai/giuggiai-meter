"""0.3.0: agents, images, allowed models, cost-center export, MCP server."""
import datetime
import io
import json
import sqlite3
from types import SimpleNamespace

import pytest

import giuggiai_meter as gm
from giuggiai_meter import budgets as B
from giuggiai_meter import ingest
from giuggiai_meter import mcp as M
from giuggiai_meter import prices as P
from giuggiai_meter import report as R
from giuggiai_meter.__main__ import main

PRICES = [{"model": "m", "provider": "OpenAI", "input": 1_000_000, "output": 0, "effective_from": "2000-01-01"},
          {"model": "img", "provider": "OpenAI", "per_image": 0.04, "effective_from": "2000-01-01"},
          {"model": "gpt-img", "provider": "OpenAI", "input": 5.0, "output": 40.0, "effective_from": "2000-01-01"}]
MONTH = datetime.date.today().strftime("%Y-%m")


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("GIUGGIAI_METER_DB", str(tmp_path / "usage.db"))
    for k in ("GIUGGIAI_METER_URL", "GIUGGIAI_METER_TOKEN", "GIUGGIAI_METER_SOURCE", "GIUGGIAI_METER_AGENT",
              "GIUGGIAI_METER_UNIT"):
        monkeypatch.delenv(k, raising=False)
    p = tmp_path / "prices.json"
    p.write_text(json.dumps(PRICES))
    monkeypatch.setenv("GIUGGIAI_METER_PRICES", str(p))
    monkeypatch.setenv("GIUGGIAI_METER_BUDGETS", str(tmp_path / "none.json"))
    return tmp_path


def sources():
    with gm.connect() as c:
        return [r[0] for r in c.execute("SELECT source FROM usage ORDER BY rowid")]


IDX = P.parse(PRICES)


# ---------------------------------------------------------------- agents

def test_agent_block_labels_calls_and_explicit_wins(monkeypatch):
    monkeypatch.setenv("GIUGGIAI_METER_SOURCE", "from-env")
    gm.log_usage("p", model="m")
    with gm.agent("writer"):
        gm.log_usage("p", model="m")
        with gm.agent("inner"):
            gm.log_usage("p", model="m")
        gm.log_usage("p", model="m", source="explicit")
        gm.log_usage("p", model="m", agent="kw")
    monkeypatch.setenv("GIUGGIAI_METER_AGENT", "env-agent")
    gm.log_usage("p", model="m")
    assert sources() == ["from-env", "writer", "inner", "explicit", "kw", "env-agent"]


def test_agent_on_wrap_and_budget_match_agent():
    class _C:
        def create(self, **kw):
            return SimpleNamespace(id="x1", model="m", usage=SimpleNamespace(prompt_tokens=3, completion_tokens=1))

    class OpenAI:
        def __init__(self):
            self.chat = SimpleNamespace(completions=_C())
            self.base_url = "https://api.openai.com/v1"

    gm.wrap(OpenAI(), project="p", agent="researcher").chat.completions.create(model="m", messages=[])
    assert sources() == ["researcher"]
    cfg = {"budgets": [{"id": "r", "match": {"agent": "researcher"}, "limit": 0, "period": "total"}]}
    with gm.agent("researcher"):
        assert gm.check("p", model="m", config=cfg, prices=IDX).action == "block"
    assert gm.check("p", model="m", config=cfg, prices=IDX).action == "allow"


def test_cost_per_accepted_result_by_agent():
    with gm.agent("writer"):
        for uid in ("u1", "u2", "u3"):
            with gm.unit(uid):
                gm.log_usage("p", provider="OpenAI", model="m", input_tokens=1)  # 1.0 USD each
    with gm.agent("checker"):
        gm.log_usage("p", provider="OpenAI", model="m", input_tokens=2)
    gm.outcome("u1", accepted=True)
    gm.outcome("u2", accepted=True)
    gm.outcome("u3", accepted=False)
    rows = {r["agent"]: r for r in R.by_agent(IDX)}
    assert rows["writer"] == {"agent": "writer", "calls": 3, "cost": 3.0, "units": 3, "accepted": 2, "cost_per_accepted": 1.5}
    assert rows["checker"]["cost_per_accepted"] is None and rows["checker"]["cost"] == 2.0


def test_report_by_agent_and_model_cli(capsys):
    with gm.agent("a1"):
        gm.log_usage("p", provider="OpenAI", model="m", input_tokens=1)
    assert main(["report", "--month", MONTH, "--by", "agent", "--csv"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("agent,") and "a1," in out
    assert main(["agents", "--csv"]) == 0
    assert "a1,1,1.0" in capsys.readouterr().out


# ---------------------------------------------------------------- images

def test_log_image_priced_per_image_everywhere():
    gm.log_image("p", model="img", images=3, provider="OpenAI")
    m = {r["model"]: r for r in R.monthly(MONTH, IDX, by="model")}
    assert m["img"]["cost_usd"] == pytest.approx(0.12)
    cfg = {"budgets": [{"id": "all", "match": {}, "limit": 0.1, "period": "month"}]}
    d = gm.check("p", model="img", config=cfg, prices=IDX)
    assert d.action == "block" and d.spent == pytest.approx(0.12)


def test_wrap_images_generate_counts_pictures_and_tokens():
    class _Images:
        def generate(self, **kw):
            return SimpleNamespace(data=[1, 2], usage=SimpleNamespace(input_tokens=10, output_tokens=1000))

    class OpenAI:
        def __init__(self):
            self.images = _Images()
            self.base_url = "https://api.openai.com/v1"

    r = gm.wrap(OpenAI(), project="p").images.generate(model="gpt-img", prompt="a cat", n=2)
    assert len(r.data) == 2
    with gm.connect() as c:
        row = c.execute("SELECT provider, model, input_tokens, output_tokens, images FROM usage").fetchone()
    assert row == ("OpenAI", "gpt-img", 10, 1000, 2)


def test_ingest_accepts_images_and_rejects_bad():
    assert ingest.clean_row({"request_id": "r", "slug": "s", "images": 4})["images"] == 4
    with pytest.raises(ingest.BadRow):
        ingest.clean_row({"request_id": "r", "slug": "s", "images": -1})


def test_v2_database_gains_images_column(tmp_path):
    db = tmp_path / "old.db"
    c = sqlite3.connect(db)
    c.executescript(gm._DDL)
    for col, typ in (("billing", "TEXT"), ("unit_id", "TEXT"), ("unit_kind", "TEXT")):
        c.execute(f"ALTER TABLE usage ADD COLUMN {col} {typ}")
    c.close()
    assert "usage.images" in gm.migrate(str(db))["added"]


# ---------------------------------------------------------------- allowed models

def test_allowed_models_block_warn_and_deny():
    allow = {"budgets": [], "models": {"allow": ["m", "claude-*"]}}
    assert gm.check("p", model="claude-x", config=allow).action == "allow"
    d = gm.check("p", model="other", config=allow)
    assert d.action == "block" and "not in the allowed" in d.reason
    deny = {"budgets": [], "models": {"deny": ["*-preview"], "mode": "warn"}}
    assert gm.check("p", model="x-preview", config=deny).action == "warn"
    assert gm.check("p", model=None, config=allow).action == "allow"


def test_allowed_models_invalid_config():
    for bad in ({"allow": "m"}, {"deny": [1]}, {"mode": "stop"}, ["m"]):
        with pytest.raises(B.BudgetError):
            B.parse({"models": bad})


def test_wrapped_call_on_denied_model_never_reaches_provider():
    calls = []

    class _C:
        def create(self, **kw):
            calls.append(kw)

    class OpenAI:
        def __init__(self):
            self.chat = SimpleNamespace(completions=_C())
            self.base_url = "https://api.openai.com/v1"

    client = gm.wrap(OpenAI(), project="p", budgets={"budgets": [], "models": {"allow": ["m"]}})
    with pytest.raises(gm.BudgetExceeded):
        client.chat.completions.create(model="expensive", messages=[])
    assert calls == []


# ---------------------------------------------------------------- export

def test_export_cost_centers_total_equals_report(tmp_path, capsys):
    for proj, n in (("shop-api", 1), ("shop-web", 2), ("lab", 3), ("misc", 4)):
        gm.log_usage(proj, provider="OpenAI", model="m", input_tokens=n)
    centers = {"lab": "R&D", "shop-*": "Sales"}
    text = R.export(MONTH, IDX, centers=centers)
    lines = text.strip().splitlines()
    assert lines[0] == "cost_center,projects,calls,cost_usd"
    got = {line.split(",")[0]: float(line.split(",")[-1]) for line in lines[1:]}
    assert got == {"R&D": 3.0, "Sales": 3.0, "unassigned": 4.0}
    assert sum(got.values()) == pytest.approx(sum(r["cost_usd"] for r in R.monthly(MONTH, IDX)), abs=1e-9)
    f = tmp_path / "cc.json"
    f.write_text(json.dumps(centers))
    assert main(["export", "--month", MONTH, "--centers", str(f)]) == 0
    assert "Sales,shop-api shop-web,2,3.0" in capsys.readouterr().out


def test_export_json_total_equals_csv_and_report(tmp_path, capsys):
    for proj, n in (("shop-api", 1), ("shop-web", 2), ("lab", 3), ("misc", 4)):
        gm.log_usage(proj, provider="OpenAI", model="m", input_tokens=n)
    f = tmp_path / "cc.json"
    f.write_text(json.dumps({"lab": "R&D", "shop-*": "Sales"}))
    assert main(["export", "--month", MONTH, "--centers", str(f)]) == 0
    csv_lines = capsys.readouterr().out.strip().splitlines()[1:]
    csv_total = sum(float(line.split(",")[-1]) for line in csv_lines)
    assert main(["export", "--month", MONTH, "--centers", str(f), "--format", "json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows == [
        {"cost_center": "R&D", "projects": ["lab"], "calls": 1, "cost_usd": 3.0},
        {"cost_center": "Sales", "projects": ["shop-api", "shop-web"], "calls": 2, "cost_usd": 3.0},
        {"cost_center": "unassigned", "projects": ["misc"], "calls": 1, "cost_usd": 4.0},
    ]
    json_total = sum(r["cost_usd"] for r in rows)
    report_total = sum(r["cost_usd"] for r in R.monthly(MONTH, IDX))
    assert json_total == pytest.approx(csv_total, abs=1e-9)
    assert json_total == pytest.approx(report_total, abs=1e-9)


def test_export_json_empty_month_and_bad_format():
    assert json.loads(R.export("1999-01", IDX, centers={}, fmt="json")) == []
    with pytest.raises(ValueError):
        R.export(MONTH, IDX, centers={}, fmt="xml")
    with pytest.raises(SystemExit):
        main(["export", "--format", "xml"])


# ---------------------------------------------------------------- MCP

def _talk(*msgs):
    out = io.StringIO()
    M.serve(io.StringIO("\n".join(m if isinstance(m, str) else json.dumps(m) for m in msgs) + "\n"), out)
    return [json.loads(x) for x in out.getvalue().splitlines()]


def test_mcp_protocol_and_tools():
    with gm.agent("a1"):
        gm.log_usage("p", provider="OpenAI", model="m", input_tokens=2)
    r = _talk({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
              {"jsonrpc": "2.0", "method": "notifications/initialized"},
              {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
              {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "spend", "arguments": {"agent": "a1"}}},
              {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "budget_left", "arguments": {"project": "p"}}},
              {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "top_models", "arguments": {"limit": 1}}},
              {"jsonrpc": "2.0", "id": 6, "method": "nope"},
              "not json")
    by = {x["id"]: x for x in r}
    assert len(r) == 7  # the notification gets no answer
    assert by[1]["result"]["serverInfo"]["version"] == gm.__version__
    assert {t["name"] for t in by[2]["result"]["tools"]} == {"spend", "budget_left", "top_models"}
    sp = by[3]["result"]["structuredContent"]
    assert sp["calls"] == 1 and sp["cost_usd"] == 2.0 and by[3]["result"]["isError"] is False
    assert by[4]["result"]["structuredContent"]["action"] == "allow"
    assert by[5]["result"]["structuredContent"]["models"][0]["model"] == "m"
    assert by[6]["error"]["code"] == -32601 and by[None]["error"]["code"] == -32700


def test_mcp_without_price_list_is_not_an_error(monkeypatch, tmp_path):
    monkeypatch.setenv("GIUGGIAI_METER_PRICES", str(tmp_path / "missing.json"))
    r = _talk({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "spend", "arguments": {}}})
    res = r[0]["result"]
    assert res["isError"] is False and res["structuredContent"]["cost_usd"] is None
    r = _talk({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "spend", "arguments": {"period": "year"}}})
    assert r[0]["result"]["isError"] is True
