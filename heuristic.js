/* doc2schema — client-side heuristic extractor (mirror of the Python fallback).
   Lets the demo page run with zero backend: paste a document, get schema-valid
   JSON with source-line citations and confidence scores. */
(function (global) {
  "use strict";

  function normKey(s) {
    return String(s || "").replace(/[^a-z0-9]/gi, "").toLowerCase();
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  /* Find an alias in the document. Handles:
       Label: value      Label = value      Label<tab>value
       Label      value   (aligned columns)
       Label value        (single space, e.g. "Currency USD") */
  function aliasLookup(lines, aliases) {
    var best = null;
    (aliases || []).forEach(function (alias) {
      if (!alias || alias.length < 2) return;
      var a = esc(alias.trim());
      var pats = [
        new RegExp("^\\s*" + a + "\\s*[:=\\t]\\s*(.+?)\\s*$", "i"),
        new RegExp("^\\s*" + a + "\\s{2,}(\\S.*?)\\s*$", "i"),
        new RegExp("^\\s*" + a + "\\s+(?=[A-Z0-9$€£¥])(\\S[^\\n]*?)\\s*$", "i"),
      ];
      for (var p = 0; p < pats.length; p++) {
        var rx = pats[p];
        for (var i = 0; i < lines.length; i++) {
          var m = rx.exec(lines[i]);
          if (!m) continue;
          var val = String(m[1]).trim().replace(/^[,;|]+|[,;|]+$/g, "");
          if (!val || val.length > 200) continue;
          if (best === null || alias.length > best.len) {
            best = { len: alias.length, val: val, line: i + 1, text: lines[i].trim() };
          }
          break;
        }
      }
    });
    return best;
  }

  function coerce(value, type) {
    if (type === "number" || type === "integer") {
      if (typeof value === "number") return value;
      var m = String(value).replace(/,/g, "").match(/-?\d+(?:\.\d+)?/);
      if (!m) return null;
      var f = parseFloat(m[0]);
      if (type === "integer") return Math.round(f);
      return f;
    }
    if (type === "boolean") return /\b(yes|true|y|1)\b/i.test(String(value));
    if (type === "array") {
      if (Array.isArray(value)) return value;
      return String(value).split(/\s*[;,]\s*|\s{2,}/).filter(Boolean).slice(0, 50);
    }
    if (type === "object") {
      if (value && typeof value === "object") return value;
      try { return JSON.parse(value); } catch (e) { return null; }
    }
    return value;
  }

  function extract(documentText, schema) {
    var lines = String(documentText || "").split(/\r?\n/);
    var props = (schema && schema.properties) || {};
    var data = {}, citations = {}, missing = [];

    Object.keys(props).forEach(function (pname) {
      var ps = props[pname] || {};
      var type = ps.type || "string";
      var aliases = [pname].concat(ps["x-aliases"] || []);
      var hit = aliasLookup(lines, aliases);
      if (!hit) { missing.push(pname); return; }
      var val = coerce(hit.val, type);
      if (val === null && type !== "string") { missing.push(pname); return; }
      data[pname] = val;
      citations[pname] = {
        line: hit.line,
        source: hit.text.slice(0, 240),
        confidence: 0.9,
      };
    });

    return { data: data, citations: citations, missing: missing, errors: [], extractor: "heuristic" };
  }

  global.doc2schema = { extract: extract, aliasLookup: aliasLookup, coerce: coerce, normKey: normKey };
})(typeof window !== "undefined" ? window : this);
