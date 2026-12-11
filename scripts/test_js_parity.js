// parity check: JS heuristic (browser) vs Python heuristic (server)
const fs = require("fs");
const path = require("path");
const mod = require(path.join(__dirname, "..", "web", "heuristic.js"));
const d2 = mod.doc2schema || global.doc2schema || mod;

const DOC = `INVOICE

Invoice #: INV-20482
Date: 2026-03-11
Due Date: 2026-04-10

From: Northline Supply Co.
Remit To: Northline Supply Co, 44 Harbor Rd, Tampa FL 33602

Subtotal                 302.60
Tax                        22.18
Amount Due               324.78
Currency USD
`;

const SCHEMA = {
  type: "object",
  properties: {
    invoice_number: { type: "string", "x-aliases": ["Invoice #", "Invoice No"] },
    invoice_date: { type: "string", "x-aliases": ["Date"] },
    due_date: { type: "string", "x-aliases": ["Due Date"] },
    vendor_name: { type: "string", "x-aliases": ["From", "Vendor", "Remit To"] },
    total_amount: { type: "number", "x-aliases": ["Amount Due", "Total"] },
    currency: { type: "string", "x-aliases": ["Currency"] },
    not_present: { type: "string", "x-aliases": ["Purchase Order"] },
  },
};

const out = d2.extract(DOC, SCHEMA);
console.log("JS data    :", JSON.stringify(out.data));
console.log("JS missing :", JSON.stringify(out.missing));
console.log("JS cites   :");
for (const [k, v] of Object.entries(out.citations)) {
  console.log(`   ${k.padEnd(14)} L${v.line} conf=${v.confidence} :: ${v.source.slice(0, 52)}`);
}

const EXPECT = {
  invoice_number: "INV-20482",
  invoice_date: "2026-03-11",
  due_date: "2026-04-10",
  vendor_name: "Northline Supply Co, 44 Harbor Rd, Tampa FL 33602",
  total_amount: 324.78,
  currency: "USD",
};
let fail = 0;
for (const [k, v] of Object.entries(EXPECT)) {
  const got = out.data[k];
  const ok = String(got) === String(v);
  if (!ok) fail++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${k} = ${JSON.stringify(got)} (want ${JSON.stringify(v)})`);
}
if (!out.missing.includes("not_present")) { console.log("FAIL  absent field not reported missing"); fail++; }
else console.log("PASS  absent field reported missing, not invented");
console.log(fail === 0 ? "JS PARITY OK" : `JS PARITY FAILURES: ${fail}`);
process.exit(fail === 0 ? 0 : 1);
