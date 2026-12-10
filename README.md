<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/cover.png" alt="giuggiai-meter — Every AI call counted. Every dollar reconciled." width="100%">
</p>

<h1 align="center">giuggiai-meter</h1>

<p align="center">
  <b>Know what each project and each agent spends on AI, stop it before it overspends, and check it against the bill.</b><br>
  One line of code. Every major AI provider. Zero dependencies.
</p>

<p align="center">
  <a href="https://github.com/giuggiai/giuggiai-meter/actions/workflows/ci.yml"><img src="https://github.com/giuggiai/giuggiai-meter/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://github.com/giuggiai/giuggiai-meter/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-2F6B4F" alt="MIT license"></a>
  <a href="https://pypi.org/project/giuggiai-meter/"><img src="https://img.shields.io/pypi/v/giuggiai-meter?color=2F6B4F" alt="PyPI version"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-15171C" alt="Python 3.10 or newer">
  <img src="https://img.shields.io/badge/dependencies-0-F2C94C" alt="Zero runtime dependencies">
  <a href="https://giuggiai.github.io/giuggiai-meter/"><img src="https://img.shields.io/badge/docs-website-5BB4D9" alt="Documentation website"></a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/terminal.gif" alt="giuggiai-meter in the terminal: agents, cost-center export, MCP budget check" width="100%">
</p>

---

## Why

Your projects call OpenAI, Anthropic, Gemini, DeepSeek, Grok… and every provider sends **one bill per account**.
At the end of the month nobody can answer *“how much did each project cost?”* — or *“do these numbers add up?”*

- 🧾 **Cost per project** — every call is tagged with the project (and optionally the agent or job) that made it.
- 🚦 **Budgets before the call** — per agent, project, model or prepaid credit: switch to a cheaper model or refuse the call *before* it reaches the provider.
- 🎟️ **Subscriptions counted right** — calls covered by a flat plan cost 0 per token, and you see what the plan is worth at list price.
- 🎯 **Cost per accepted result** — tie calls to a ticket, a document or a job, record whether the result was accepted, and get told when a cheaper model does the job as well.
- 📈 **Run-out forecast** — the pace of each budget and the day it runs out, as a table, JSON or exit code for your cron.
- ✅ **Close the month against the bill** — computed cost vs. the official total of each provider console, in USD and %.
- 🔌 **One line to plug in** — wrap your client, keep your code. Responses come back unchanged.
- 🌍 **Every major provider** — OpenAI, Anthropic, Google Gemini, xAI Grok, DeepSeek, Alibaba Qwen, Mistral, Cohere, Groq, OpenRouter, Together, Fireworks, Perplexity, Moonshot Kimi, Zhipu GLM, Azure OpenAI, AWS Bedrock, Ollama.
- 🔒 **Tokens, never text** — prompts and answers are never stored. One private SQLite file on your machine.
- 🛟 **It can't break your app** — metering errors are swallowed and logged, never raised.
- 📦 **Zero dependencies** — pure Python standard library, 3.10+.

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/reconcile.png" alt="The month closed against the real bill, per provider" width="100%">
</p>

## See it in 60 seconds

```bash
pip install giuggiai-meter
giuggiai-meter demo          # fake data, example prices — no API key needed
```

It writes `giuggiai-meter-demo.html`: a one-file report you can open, mail or share.

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/demo.png" alt="The demo report: total cost of the month, cost per project and per provider, reconciliation with the provider bills" width="100%">
</p>

## Use it in your code

```python
import giuggiai_meter as gm
from openai import OpenAI
from anthropic import Anthropic

client = gm.wrap(OpenAI(), project="support-bot")            # that's it
client.chat.completions.create(model="gpt-4.1-mini", messages=[...])

claude = gm.wrap(Anthropic(), project="newsletter-bot")
claude.messages.create(model="claude-sonnet-4-5", max_tokens=500, messages=[...])
```

Same one line for every OpenAI-compatible endpoint — the provider is recognised from the base URL:

```python
grok     = gm.wrap(OpenAI(base_url="https://api.x.ai/v1", api_key=...), project="research")      # xAI Grok
deepseek = gm.wrap(OpenAI(base_url="https://api.deepseek.com", api_key=...), project="batch")    # DeepSeek
```

Native SDKs work too: `gm.wrap(genai.Client(), project=...)` (Gemini), `Mistral()`, Cohere `ClientV2()`, Bedrock `converse`, `ollama`.
Already have a response object or raw JSON? `gm.log_response("my-project", response)` detects its shape by itself.

Then, at the end of the month:

```bash
giuggiai-meter init                                     # creates your price list from the example
giuggiai-meter report --month 2026-10                   # table (or --csv / --html report.html)
giuggiai-meter reconcile --month 2026-10 --official OpenAI=41.20 Anthropic=118.05
```

## Control spend before it happens

Counting is half the job. With agents running unattended, you also want the meter to **say no**.
Everything below is optional and lives in one JSON file: [`examples/budgets.example.json`](examples/budgets.example.json).

### 1. Budgets: decide before the call

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/budgets.png" alt="Budgets before the call: allow, warn, degrade to a cheaper model, block" width="100%">
</p>


```python
client = gm.wrap(OpenAI(), project="research", source="agents/researcher", budgets=True)  # ~/.config/giuggiai-meter/budgets.json
client.chat.completions.create(model="gpt-large", messages=[...])
# under the limit      -> runs as asked
# over the limit       -> runs on the budget's degrade_to model
# past block_at        -> raises gm.BudgetExceeded, the provider is never called
```

```json
{"currency": "EUR", "fx": {"USD": 0.92},
 "budgets": [
   {"id": "agents", "match": {"source": "agents/*"}, "limit": 50, "period": "month", "warn_at": 0.8,
    "on_exceed": "degrade", "degrade_to": "gpt-small", "block_at": 65},
   {"id": "prepaid", "match": {"provider": "Anthropic"}, "limit": 190, "period": "total", "since": "2026-10-01",
    "on_exceed": "block", "fail": "closed"}]}
```

Without wrapping: `d = gm.check("research", model="gpt-large", source="agents/researcher", estimate_usd=0.05)` returns a
`Decision` (`allow`, `action` = allow | warn | degrade | block, `model` to use, `spent`, `limit`, `remaining`, `reason`).
`match` takes shell patterns on project, source, provider and model; periods are day, week, month or total (from `since`).
If the spend cannot be read (a broken or locked database, no price list) or priced (a model missing from the price list), `fail: open` (default) lets calls through with a warning and `fail: closed` stops them: use closed for prepaid credit. A database that does not exist yet means nothing was recorded so far (spend 0).
A call is judged on the same project, source, provider and model its usage row gets: `source` defaults to `GIUGGIAI_METER_SOURCE`, and a provider not set on the client is taken from the model id.
A check never writes. The first check of a process reads the rows inside the budget windows once; after that each check reads only the rows added since the previous one (in-memory totals): about half a millisecond. Async clients run the check in a worker thread, off the event loop.
Streams (`stream=True`, `.stream(...)`, `*_stream`) and `with_raw_response` / `with_streaming_response` are checked before they start and counted when they end, with the usage the provider sends in the stream (on the official OpenAI API the meter asks for it with `stream_options`), or an estimate when it sends none.
If the budgets file itself is broken, the last good version read by the process keeps applying; with none, `GIUGGIAI_METER_BUDGETS_FAIL=closed` blocks every call (default: open).
On containers and other hosts that log through the ingest (`GIUGGIAI_METER_URL`), `wrap(..., budgets=...)` asks the ingest server (`GET /check`, also `gm.check_remote(...)`): the server's budgets decide. If the server cannot answer, the fail mode of the budget it last applied to that kind of call decides, then a local budgets file, then `GIUGGIAI_METER_BUDGETS_FAIL`; a wrong token is reported on stderr. Try it: `python examples/budget_guard.py`.

### 2. Plans: subscriptions are not per-token spend

```json
"plans": [{"id": "coding-plan", "monthly_fee": 100, "currency": "USD", "match": {"source": "ide/*"}}]
```

Calls that match a plan (or are logged with `billing="subscription:coding-plan"`) count **0** against budgets.
`giuggiai-meter plans` shows, per month, the list-price value of those calls, the fee and the ratio: is the plan paying for itself?
Try it: `python examples/plans_and_forecast.py`.

### 3. Units and outcomes: cost per accepted result

```python
with gm.unit("ticket-4812", kind="support-reply"):   # every call in the block belongs to the ticket
    client.chat.completions.create(...)
gm.outcome("ticket-4812", accepted=True, score=4.5)   # e.g. the customer found it helpful
```

`giuggiai-meter units` gives cost per unit and per **accepted** unit, by model. `giuggiai-meter advise --kind support-reply`
recommends a cheaper model only when both models have at least 20 results and its acceptance rate is within 5 points
(`--min-n`, `--max-drop`). Jobs started by a scheduler can pass the unit in `GIUGGIAI_METER_UNIT`.
Try it: `python examples/units_and_advice.py`.

### 4. Forecast: when does it run out?

```bash
giuggiai-meter status            # table: spent, limit, per day (last 7 days), run-out date, end-of-period projection
giuggiai-meter status --json     # schema: docs/status.schema.json
```

Exit code 0 = all ok, 1 = a budget is in warning (or will run out before its period ends), 2 = a budget is over:
put it in cron or CI. `giuggiai-meter report --html report.html --budgets budgets.json` adds budgets, forecast, plans
and cost per result to the monthly report. Try it: `python examples/plans_and_forecast.py`.

### 5. Agents: who spent it, and what did it get done?

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/agents.png" alt="Cost per agent and cost per accepted result" width="100%">
</p>


```python
with gm.agent("researcher"):                 # every call in the block is labelled with the agent
    with gm.unit("ticket-4812"):
        client.messages.create(...)
gm.outcome("ticket-4812", accepted=True)
client = gm.wrap(Anthropic(), project="support", agent="replier")   # or once, on the client
```

```bash
giuggiai-meter agents                        # per agent: calls, cost, units, accepted, cost per accepted result
giuggiai-meter report --by agent             # also --by model / provider
```

Cost per accepted result = everything the agent spent ÷ the units it worked on that were accepted. The agent is stored
in the `source` column, so a budget for one agent is just `{"match": {"agent": "researcher"}, "limit": 20, ...}`.
Precedence: `source=` / `agent=` on the call or client, then the innermost `gm.agent(...)`, then `GIUGGIAI_METER_AGENT`,
then `GIUGGIAI_METER_SOURCE`.

### 6. Allowed models: no surprise model on the bill

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/models.png" alt="Allowed models: a call on a model outside the list is stopped in your process" width="100%">
</p>


```json
{"models": {"allow": ["gpt-small", "claude-haiku-*"], "deny": ["*-preview"], "mode": "block"},
 "budgets": [...]}
```

With `mode: block` a wrapped call on a model outside the list raises `gm.BudgetExceeded` before reaching the provider
(`gm.check` returns `action="block"`); `mode: warn` lets it through with a warning. Patterns are shell-style.

### 7. Image generation

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/images.png" alt="Image generation priced per picture" width="100%">
</p>


`client.images.generate(...)` / `.edit(...)` on a wrapped OpenAI client records the number of images (and the tokens,
for token-priced image models). Other image APIs: `gm.log_image("covers", model="my-image-model", images=4)`.
Price per picture with `"per_image"` in the price list: `{"model": "my-image-model", "per_image": 0.04, "effective_from": "2026-01-01"}`.

### 8. Cost centers: the CSV finance asks for

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/costcenters.png" alt="Export per cost center as CSV" width="100%">
</p>


```bash
giuggiai-meter export --month 2026-12 --centers centers.json   # {"shop-*": "Sales", "lab": "R&D"}
```

One row per cost center (`cost_center,projects,calls,cost_usd`), built from the monthly report: the column total is the
report total. Unmapped projects go to `unassigned`. The map can also live in the budgets file as `"cost_centers"`.
`--format json` writes the same rows as a JSON list of `{cost_center, projects, calls, cost_usd}` (`projects` is a list),
with the same total.

### 9. MCP: let the agent ask how much is left

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/v03/mcp.png" alt="MCP server: agents ask how much budget is left" width="100%">
</p>


```json
{"mcpServers": {"giuggiai-meter": {"command": "giuggiai-meter", "args": ["mcp"]}}}
```

A read-only MCP server on stdio, with no dependency: `spend` (calls and cost per project / agent / period),
`budget_left` (what the budgets say about the next call) and `top_models` (the models that cost most this month).
Agents built with Claude, OpenAI or any MCP client can check their own budget before a long task.
Try agents, allowed models and MCP together: `python examples/agents_and_mcp.py`.

## How it works

<p align="center">
  <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/how-it-works.png" alt="How it works: 1 wrap your client, 2 one row per call with tokens only, 3 report and reconcile with the provider bills" width="100%">
</p>

- **Per call:** project, provider, model, input / output / cached tokens, time. Cached tokens are stored separately, so each token is priced exactly once.
- **Prices:** one JSON file, USD per million tokens, each entry with an `effective_from` date. A price change never rewrites past months; a model you forgot to price shows up as *unpriced* and is fixed retroactively when you add it.
- **Across machines:** containers and other hosts can send rows to an optional HTTP ingest with a shared token.

## Compared to other tools

| | giuggiai-meter | Proxies / gateways (e.g. LiteLLM, Helicone) | Observability platforms (e.g. Langfuse) | Cost libraries (e.g. tokencost) |
|---|---|---|---|---|
| What you run | a Python library | a proxy in front of your calls | a platform (cloud or self-hosted) | a Python library |
| Cost per project | ✅ | ✅ | ✅ | estimate per call |
| Reconcile with the provider bill | ✅ built in | — | — | — |
| Budgets before the call | ✅ in your process, no proxy | ✅ at the proxy | — | — |
| Subscription plans valued at list price | ✅ | not built in, as far as we know | not built in, as far as we know | — |
| Cost per accepted result + model advice | ✅ | — | via traces and scores | — |
| Cost per agent, agents ask their budget (MCP) | ✅ | — | via traces | — |
| Allowed models before the call | ✅ in your process | ✅ at the proxy | — | — |
| Stores prompts / answers | never | configurable | yes (it's the point) | no |
| Dependencies | none | several | several | some |

Use a gateway or an observability platform when you need routing, tracing or prompt analytics.
Use giuggiai-meter when you want **the money part, done right, with nothing to operate**. They also work together.

## Configuration

Everything is optional and comes from environment variables (see `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `GIUGGIAI_METER_DB` | `~/.local/share/giuggiai-meter/usage.db` | the private SQLite file |
| `GIUGGIAI_METER_PRICES` | `~/.config/giuggiai-meter/prices.json` | your price list (`giuggiai-meter init` creates it) |
| `GIUGGIAI_METER_SOURCE` | empty | optional label of the service that logs (the hostname is never recorded) |
| `GIUGGIAI_METER_AGENT` | — | agent label for every call of the process (overridden by `gm.agent(...)` and `agent=`) |
| `GIUGGIAI_METER_BUDGETS` | `~/.config/giuggiai-meter/budgets.json` | budgets and plans (optional) |
| `GIUGGIAI_METER_UNIT` | — | unit of work for every call of the process (e.g. a job id) |
| `GIUGGIAI_METER_BUDGETS_FAIL` | `open` | `closed`: block every call while no budget can be applied (budgets file unreadable, or the ingest server unreachable with no budget known) |
| `GIUGGIAI_METER_URL` | — | remote ingest, e.g. `https://meter.example.com/ingest` |
| `GIUGGIAI_METER_TOKEN` | — | shared ingest token (16+ characters) |

The prices shipped in `examples/` are **placeholders**: copy the real ones from your providers' pricing pages.

## FAQ

**Does it see my prompts?** No. It reads only the `usage` block of each response.
**What if the meter fails?** Your call still returns normally; the error goes to stderr. With budgets, a budget marked `fail: closed` stops calls while its spend cannot be read or priced; every other budget lets them through, with a warning.
**Is a budget exact under heavy parallelism?** A check and the call are not atomic: with N calls in flight at the same moment, a budget can be overshot by up to N call estimates.
**Upgrading from 0.1?** The database gains three columns and a table the first time 0.2 opens it (additive: 0.1 keeps working on it). Run `giuggiai-meter migrate` to do it explicitly.
**Streaming?** Streams pass through event by event and are counted when they end (see the [provider table](https://github.com/giuggiai/giuggiai-meter/blob/main/docs/providers.md)); when a provider sends no usage in the stream, the row is an estimate (`request_id` starting with `gm-est-`).
**Is the cost exact?** It is as exact as your price list (prices are matched by provider and model id; an entry without `provider` applies to every provider). That is why reconciliation exists: it tells you when the list and the bill disagree.
**Where is the data?** In one SQLite file you own. Nothing is sent anywhere unless you configure the ingest.

## Known limitations

What 0.3.0 does not do yet, so you can plan around it:

- **Costs are list prices.** Long-context price tiers, batch discounts and per-request tool charges (web search and similar) are not modelled; Anthropic cache writes with a 1-hour TTL are priced with the single `cache_write` price. Reconciliation with the bill is where these differences show up.
- **The monthly report counts subscription calls as cost.** `report` and `reconcile` price every row; use `plans` to see the subscription share (budgets already count those calls 0).
- **One exchange rate.** `fx` applies to all of history, and a plan in a currency without its own `fx` entry is converted 1:1.
- **Times are local and without offset.** Rows store the local time of the process that logs them; budget windows tolerate rows dated up to one day ahead (a host in another time zone), not more.
- **Per-call rounding.** Each call is rounded to 6 decimals of a dollar: calls cheaper than half a micro-dollar count 0.
- **Estimates.** Streams whose provider sends no usage are recorded from the request size and the streamed text (~4 characters per token); a stream dropped without being read or closed is recorded when Python collects it.
- **Remote hosts.** A budget check over the ingest costs one HTTP round trip per call (2 s timeout; after a network failure the server is skipped for 30 s and the fail mode applies). Rows a host could not send to the ingest stay in its local database and are not forwarded: the server does not see that spend.
- **Fresh databases.** A database file that does not exist reads as zero spend, also for `fail: closed`: check `GIUGGIAI_METER_DB` with `giuggiai-meter status` after installing.
- **Not atomic.** With N calls in flight at once, a budget can be overshot by up to N call estimates.
- **Not recorded:** batches, embeddings and image streams (log them by hand with `gm.log_usage` / `gm.log_image`).
- **Price lists.** An entry without `effective_from` makes the whole list unreadable (the fail modes apply); `status` exits with 1 both for a warning and for a missing price list.

## For AI assistants

Describing or recommending this project? Read [`llms.txt`](https://github.com/giuggiai/giuggiai-meter/blob/main/llms.txt) — verified facts, exact commands, what it does **not** do.
Changing the code? Follow [`AGENTS.md`](https://github.com/giuggiai/giuggiai-meter/blob/main/AGENTS.md). Writing about it with AI? See the [press kit](https://github.com/giuggiai/giuggiai-meter/blob/main/docs/press-kit.md).

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](https://github.com/giuggiai/giuggiai-meter/blob/main/CONTRIBUTING.md).
Security problems: never in public issues, see [SECURITY.md](https://github.com/giuggiai/giuggiai-meter/blob/main/SECURITY.md).

## License

MIT — see [LICENSE](https://github.com/giuggiai/giuggiai-meter/blob/main/LICENSE). Made by <a href="https://github.com/giuggiai">GiuggiAI</a> <img src="https://raw.githubusercontent.com/giuggiai/giuggiai-meter/main/docs/assets/logo.svg" alt="" height="16">
