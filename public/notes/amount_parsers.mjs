// The amounts from amount_parsers.py through JavaScript number parsers.
//
//   python3 amount_parsers.py --list list.json
//   node amount_parsers.mjs list.json [out.csv]
//
// Tests zod, sugar and compromise if they're installed. Sends nothing.
import { appendFileSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";

const require = createRequire(join(process.cwd(), "x.js"));
const amounts = JSON.parse(readFileSync(process.argv[2], "utf8"));
const parsers = [
  ["Number()", "", (s) => Number(s)],
  ["parseFloat()", "", (s) => parseFloat(s)],
  ["parseFloat()", "commas removed first", (s) => parseFloat(s.replaceAll(",", ""))],
  ["parseFloat()", "all but digits and points removed", (s) => parseFloat(s.replace(/[^\d.]/g, ""))],
  ["JSON.parse", "amount as a JSON number", (s) => JSON.parse(`{"a": ${s}}`).a],
];
const optional = async (name, add) => {
  let mod;
  try { mod = require(name); } catch { console.log(`(${name} isn't installed, skipped)`); return; }
  add(mod);
};
await optional("zod", ({ z }) => {
  parsers.push(["Zod", "z.number(), JSON string", (s) => z.number().parse(s)]);
  parsers.push(["Zod", "z.number(), JSON number", (s) => z.object({ a: z.number() }).parse(JSON.parse(`{"a": ${s}}`)).a]);
  parsers.push(["Zod", "z.coerce.number()", (s) => z.coerce.number().parse(s)]);
});
await optional("sugar", (Sugar) => {
  parsers.push(["Sugar", "String.toNumber", (s) => Sugar.String.toNumber(s)]);
});
await optional("compromise", (nlp) => {
  parsers.push(["compromise", "numbers().get()", (s) => {
    const found = nlp(s).numbers().get();
    if (found.length !== 1) throw new Error(`${found.length} numbers`);
    return found[0]?.num ?? found[0];
  }]);
});

const judge = (parse, text, truth) => {
  let got;
  try { got = parse(text); } catch { return ["rejected", ""]; }
  if (typeof got !== "number" || Number.isNaN(got)) return ["rejected", String(got)];
  return [got === Number(truth) ? "right" : "wrong", String(got)];
};
console.log("parser".padEnd(18) + "setting".padEnd(36) + " right wrong rejected   1.250     1.250,00");
for (const [name, setting, parse] of parsers) {
  const n = { right: 0, wrong: 0, rejected: 0 };
  for (const [style, text, truth] of amounts) {
    const [verdict, got] = judge(parse, text, truth);
    n[verdict]++;
    if (process.argv[3]) {
      const cells = [name, setting, style, text, truth, got, verdict];
      appendFileSync(process.argv[3], cells.map((c) => (/[",]/.test(c) ? `"${c}"` : c)).join(",") + "\r\n");
    }
  }
  const show = ["1.250", "1.250,00"].map((t) => judge(parse, t, 0)[1] || "rejected");
  console.log(name.padEnd(18) + setting.padEnd(36) + String(n.right).padStart(6) + String(n.wrong).padStart(6)
    + String(n.rejected).padStart(9) + "   " + show[0].padEnd(10) + show[1]);
}
