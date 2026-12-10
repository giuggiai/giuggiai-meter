# Press kit — giuggiai-meter

Everything you need to talk about giuggiai-meter correctly: in a post, a video, a newsletter or an AI-generated summary.

## One-liner
**giuggiai-meter tells you what each project really spends on AI — and checks it against the bill.**

## 30-second pitch
Every AI provider sends one bill per account, so nobody knows which project spent what.
giuggiai-meter adds one line to your code: from then on every call is recorded with its project, model and tokens — never the text.
At the end of the month you get a cost report per project and a check against the official totals of each provider console.
Since 0.3 it also tells you which agent spent it and what each accepted result cost, and agents can ask their remaining budget through MCP.
Open source (MIT), zero dependencies, works with OpenAI, Anthropic, Gemini, Grok, DeepSeek, Qwen, Mistral and more.

## Benefits (use these words)
- Cost per project, not per account.
- The month closed against the real bill, in dollars and percent.
- One line of code, every major provider.
- Tokens, never text: prompts stay private.
- Zero dependencies, nothing to operate.
- Cost per agent and per accepted result: which agent spent it, and what it got done (0.3).
- Agents can ask their own budget through MCP before a long task (0.3).

## Verified facts
See [`llms.txt`](../llms.txt). Only claim what is listed there.

## Assets
| File | Use |
|---|---|
| `docs/assets/cover.png` (2560×1280, 2:1) | link preview, header image |
| `docs/assets/how-it-works.png` | explainer slide |
| `docs/assets/demo.png` | screenshot of the report |
| `docs/assets/logo.svg` | GiuggiAI mark |

Figures in the images are **illustrative**, not real billing data.

## Video script — 30 s, vertical 9:16

### Italiano
1. (0–3 s) *“Quanto ti costa l'AI, progetto per progetto? Non lo sai. Nessuno lo sa.”*
2. (3–10 s) Schermo: una sola bolletta per OpenAI, una per Anthropic. *“Ogni provider ti manda un totale. Punto.”*
3. (10–18 s) Codice: `gm.wrap(OpenAI(), project="support-bot")`. *“Con giuggiai-meter aggiungi una riga. Da lì ogni chiamata viene contata: progetto, modello, token. Mai il testo.”*
4. (18–26 s) Report e timbro RECONCILED. *“A fine mese: costo per progetto e il confronto con la bolletta vera.”*
5. (26–30 s) *“Open source, gratis, zero dipendenze. Link in bio.”*

### English
1. (0–3 s) *“How much does AI cost you, project by project? You don't know. Nobody does.”*
2. (3–10 s) *“Every provider sends you one total. That's it.”*
3. (10–18 s) *“With giuggiai-meter you add one line. Every call is counted: project, model, tokens. Never the text.”*
4. (18–26 s) *“End of the month: cost per project, checked against the real bill.”*
5. (26–30 s) *“Open source, free, zero dependencies. Link in bio.”*

## Don'ts
- Don't say it “cuts your AI costs”: it **measures** them; savings come from what you decide after.
- Don't say it records streaming, batches or embeddings automatically.
- Don't say it is a proxy, a gateway or an observability platform.
- Don't present the example prices or the figures in the images as real.
- Don't imply endorsement by OpenAI, Anthropic, Google or any other provider; their names are used only to say which APIs it supports.

## AI-generated content
If you write, summarise or translate content about giuggiai-meter with an AI tool:
- base it on `llms.txt` and this press kit, and check every claim against them;
- say it is AI-assisted when your platform or your audience expects it;
- never let the AI invent features, numbers, benchmarks, users or quotes;
- link the repository so readers can verify.

## Contact
Write to **oss@giuggiai.com** or open an issue on the repository with the label `press`.
