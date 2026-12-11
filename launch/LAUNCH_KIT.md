# Launch kit — doc2schema

Repo: https://github.com/shadow1x88/doc2schema
Live demo (local): http://127.0.0.1:8787
Registry listing (pending): https://glama.ai/mcp/servers/shadow1x88/doc2schema
Official MCP registry name: `io.github.shadow1x88/doc2schema`

**One-line pitch:** Messy document in. Schema-valid JSON out — with every value tied to the source line it came from.

---

## Show HN

**Title:**
`doc2schema: an MCP server that extracts JSON from messy documents and shows its work`

**Body:**
```
Every LLM will happily answer "what's the total on this invoice?" — and every
one of them will eventually:

  - give you a number with no provenance
  - invent a due date that isn't in the document
  - return a string when your schema wants a number

For an agent writing to a customer's system, an invented value is a liability,
not a feature.

doc2schema is a small MCP server (stdlib only, no dependencies) that fixes the
boring half so the model can't skip it:

  - output keys come from YOUR JSON Schema, not from the model
  - missing fields come back null and are listed in `missing` — never invented
  - type coercion: "$1,234.50" -> 1234.5, "Yes" -> true
  - every value carries the line number and source snippet it came from,
    plus a per-field confidence score
  - validate_schema re-checks the result with zero model calls

The citation layer is the point. An extraction you can't trace is a guess.

Three tools: extract_schema, infer_schema, validate_schema.
Runs over stdio (any MCP client) or HTTP with a built-in demo page.

No key required: with no model configured it falls back to a built-in offline
heuristic extractor, so the free tier has zero marginal cost.

MIT. Python standard library only.

  github.com/shadow1x88/doc2schema
```

---

## Reddit

**r/MCP**
```
Built an MCP server that extracts JSON from documents and shows its work.

The gap I kept hitting: asking a model to pull fields out of a PDF gives you a
number with no provenance, and it will invent a value that isn't in the file
when it can't find one. For anything that writes to a downstream system, that's
a liability.

doc2schema does the deterministic half:
  - keys come from your JSON Schema
  - absent fields -> null, listed explicitly (no invention)
  - "$1,234.50" -> 1234.5
  - every value carries its source line + a confidence score

Tools: extract_schema / infer_schema / validate_schema. Python stdlib only,
no pip install. Works fully offline with a built-in heuristic extractor, so
you can try it before wiring up any model.

  https://github.com/shadow1x88/doc2schema

Feedback welcome — especially on the schema/alias design.
```

**r/selfhosted**
```
doc2schema — self-hosted MCP server, Python standard library only, no
dependencies, no API key required.

Local document extraction with source citations. Point it at a messy invoice /
certificate of insurance / lease, give it a JSON Schema, and get back
schema-valid JSON where every field carries the line it came from and a
confidence score.

Why: LLM extraction is unauditable. It gives you numbers with no provenance
and will invent a field rather than return null. That's fine for a chatbot
and terrible for a pipeline that writes to your accounting system.

Runs offline with a heuristic extractor by default. Bring any
OpenAI-compatible endpoint if you want model-powered extraction.

  https://github.com/shadow1x88/doc2schema
```

**r/n8n**
```
n8n workflow that extracts structured data from documents and writes every
value back to Google Sheets with a source-line citation and confidence score.

  https://github.com/shadow1x88/doc2schema  (import: n8n/doc2schema-extract.json)

The workflow:
  Schedule/Manual Trigger -> Document + Schema -> doc2schema /extract
  -> Flatten with citations -> Append to Sheets

The part that makes it useful downstream: each extracted value gets three
extra columns — the line number it came from, the raw source snippet, and a
confidence score. So a human can spot-check 10 rows in 30 seconds instead of
re-reading every document.

The MCP server it calls is stdlib-only Python, so you can self-host it or
point it at a hosted endpoint.
```

**r/ClaudeAI**
```
Small MCP server for anyone piping documents into Claude: schema-constrained
extraction where absent fields return null instead of getting invented, and
every returned value is cited back to the line it came from.

  github.com/shadow1x88/doc2schema

The citation layer was the point for me — "the total is 324.78" is fine until
you need to know where that number came from.
```

**r/Entrepreneur / r/sidehustle — skip.** This isn't a get-rich post and the
subs punish it.

---

## n8n Community forum

**Title:** `doc2schema — MCP server + n8n workflow that extracts structured data with source citations`

**Body:**
```
Posted this because the "LLM reads my PDF" demos usually stop at the JSON.
This one keeps the provenance.

doc2schema is an MCP server (Python, standard library only) that extracts
schema-valid JSON from a messy document. Alongside the values it returns, for
every field:
  - the line number it came from
  - the raw source snippet
  - a confidence score

Absent fields come back null and are listed explicitly — it won't invent a
due date because it seemed like one was expected.

There's an importable n8n workflow in the repo:
  Manual Trigger -> Document + Schema -> doc2schema /extract
  -> Flatten with citations -> Append to Sheets

So each row in the sheet has the extracted values plus a __line, __confidence
and __source column for every field, which makes spot-checking fast.

Self-hosted, no key needed (there's an offline heuristic extractor), or point
it at any OpenAI-compatible endpoint.

  github.com/shadow1x88/doc2schema
```

---

## Discord / Slack (MCP servers, AI builders, indie hackers)

```
doc2schema — MCP server that extracts JSON from messy documents and cites the
source line for every value.

schema-constrained, absent fields -> null (never invented), type coercion,
per-field confidence. Python stdlib only, runs offline without a key.

github.com/shadow1x88/doc2schema
```

---

## Rules to respect (don't skip these)

- Every subreddit above bans unsolicited self-promotion. **Answer questions and
  participate for a few days before posting anything of your own.**
- Never drop a link without context that stands on its own.
- If a mod removes it, don't repost.
- Hacker News: no marketing language, lead with the problem and the code.
