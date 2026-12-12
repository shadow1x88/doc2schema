# doc2schema

`mcp-name: io.github.shadow1x88/doc2schema`

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-shadow1x88-doc2schema-1528cab9/badge.svg)](https://www.tensorblock.co/mcp/servers/github-shadow1x88-doc2schema-1528cab9)

[![MCP server](https://glama.ai/mcp/servers/shadow1x88/doc2schema/badges/score.svg)](https://glama.ai/mcp/servers/shadow1x88/doc2schema) ![CI](https://github.com/shadow1x88/doc2schema/actions/workflows/ci.yml/badge.svg) ![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg) ![Python](https://img.shields.io/badge/python-3.9%2B-blue)

## Where to find it

| | |
|---|---|
| Repo | https://github.com/shadow1x88/doc2schema |
| MCP registry | `io.github.shadow1x88/doc2schema` — [registry listing](https://registry.modelcontextprotocol.io) (search `doc2schema`) |
| Glama | [glama.ai/mcp/servers/shadow1x88/doc2schema](https://glama.ai/mcp/servers/shadow1x88/doc2schema) |
| Awesome lists | [punkpeye (99k★)](https://github.com/punkpeye/awesome-mcp-servers/pull/22663) · [YuzeHao](https://github.com/YuzeHao2023/Awesome-MCP-Servers/pull/1308) · [TensorBlock](https://github.com/TensorBlock/awesome-mcp-servers/pull/9213) |
| n8n workflow | [`n8n/doc2schema-extract.json`](n8n/doc2schema-extract.json) — import into n8n, points at `doc2schema /extract` |
| Paid | Pro $12/mo · Lifetime $79 — hosted endpoint + n8n node + priority support |


**Messy document in. Schema-valid JSON out — with per-field confidence and the exact source line each value came from.**

Runs as an **MCP server**, a **CLI**, or an **n8n node**. Python standard library only — no dependencies, nothing to install.

```jsonc
// every value is tied back to where it came from
{
  "invoice_number": "INV-20482",
  "total_amount":   324.78,
  "due_date":       "2026-04-10"
}
```
```jsonc
"citations": {
  "total_amount": { "line": 12, "source": "Amount Due    324.78", "confidence": 0.92 }
}
```

---

## Why this exists

Every LLM will happily answer *"what's the total on this invoice?"* — and every one of them will eventually:

- give you a number with no provenance
- **invent a due date that isn't in the document**
- return a string when your schema wants a number
- give you the same answer twice with different confidence

`doc2schema` does the boring half so the model can't skip it:

| Guarantee | How |
|---|---|
| Schema-constrained | output keys come from your JSON Schema, not the model |
| No invented values | missing fields come back `null` and are listed in `missing` |
| Type coercion | `"$1,234.50"` → `1234.5`, `"Yes"` → `true` |
| **Provenance** | every value carries `line`, `source` and `confidence` |
| Auditable | `validate_schema` re-checks the result with zero model calls |

The citation layer is the point. An extraction you can't trace is a guess.

---


## Free tier

```bash
git clone https://github.com/shadow1x88/doc2schema
cd doc2schema
python doc2schema.py --http --port 8787
```

No account, no API key, no network. The offline heuristic extractor handles
key/value lines, aligned columns, `Label value` pairs and schema-alias matching,
and returns the same schema-valid JSON with source lines and confidence scores.
Add any OpenAI-compatible endpoint when you want model-powered extraction.

## Install

Nothing to install.

```bash
# A) run it straight from the repo
git clone https://github.com/shadow1x88/doc2schema
cd doc2schema
python doc2schema.py --http --port 8787     # HTTP API + live demo page
python doc2schema.py                          # MCP server over stdio

# B) or install it as a package
pip install doc2schema
doc2schema --http --port 8787
```

### MCP client config

```json
{
  "mcpServers": {
    "doc2schema": {
      "command": "python",
      "args": ["C:/path/to/doc2schema.py"],
      "env": {
        "LEADFLOW_BASE_URL": "https://api.openai.com/v1",
        "LEADFLOW_API_KEY": "sk-...",
        "LEADFLOW_MODEL": "gpt-4o-mini"
      }
    }
  }
}
```

Or, after `pip install doc2schema`:

```json
{
  "mcpServers": {
    "doc2schema": {
      "command": "doc2schema",
      "env": { "LEADFLOW_MODEL": "gpt-4o-mini" }
    }
  }
}
```

Any OpenAI-compatible endpoint works (OpenRouter, Together, Groq, Ollama, vLLM, LM Studio).

**No key? It still works.** With no model configured, `doc2schema` falls back to a built-in offline heuristic extractor — key/value lines, aligned columns, `Label value` pairs, and schema-alias matching. Slower on weird layouts, but it runs with zero network and zero cost. That's what the live demo uses.

### Tools

| Tool | Model calls | Purpose |
|---|---|---|
| `extract_schema(document, schema, instructions?)` | yes | Extract + validate + cite |
| `infer_schema(document, max_fields?)` | yes | Propose a JSON Schema from the document |
| `validate_schema(data, schema)` | **no** | Pure-Python validation + coercion |

---

## HTTP API

```bash
curl -s http://127.0.0.1:8787/extract \
  -H 'Content-Type: application/json' \
  -d '{"document":"Invoice #: INV-1\nAmount Due  99.50",
       "schema":{"type":"object","properties":{
         "invoice_number":{"type":"string","x-aliases":["Invoice #"]},
         "total_amount":{"type":"number","x-aliases":["Amount Due"]}}}}'
```

Response:

```jsonc
{
  "data":       { "invoice_number": "INV-1", "total_amount": 99.5 },
  "citations": { "total_amount": { "line": 2, "source": "Amount Due  99.50", "confidence": 0.9 } },
  "missing":    [],
  "errors":     [],
  "extractor":  "heuristic"
}
```

`x-aliases` is the important bit — it's how you tell the extractor that your PDF calls it `Inv #` but your schema calls it `invoice_number`.

---

## Pricing

| Plan | Price | Includes |
|---|---|---|
| **Free** | $0 | unlimited local runs, all 3 tools, offline heuristic, no signup |
| **Pro** | $12/mo | model-powered extraction, hosted endpoint, n8n node, 1,000 calls/mo |
| **Lifetime** | $79 | everything, unlimited, self-host, 1 machine |

Payments via Stripe. No telemetry — nothing leaves your machine unless you point it at a model endpoint.

---

## Design notes

- **Stdlib only.** No `pip install`, no lockfile, no supply chain. Clone and run.
- **Bring your own key.** The server never proxies your model traffic through anyone's account.
- **Graceful degradation.** Model → `opencode` subprocess → offline heuristic.
- **Deterministic scoring.** Citations and confidence are computed from the document, not hallucinated by the model.

## Roadmap

- [ ] n8n node + Make scenario
- [ ] PDF / DOCX input
- [ ] Table extraction with row-level citations
- [ ] Batch mode over a directory of documents

## License

MIT.
