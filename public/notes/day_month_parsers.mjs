// The JavaScript parsers from the article, for day_month_test.py:
//
//   python3 day_month_test.py --cmd "node day_month_parsers.mjs chrono-default"
//
// Reads one date per line, prints YYYY-MM-DD or an empty line. Install only the library you
// want to test, next to this file: chrono-node, compromise + compromise-dates, spacetime,
// sugar, zod. If they live elsewhere, set PARSERS_FROM=/that/folder/x.mjs (the file name
// doesn't matter, it only says where to look for node_modules). MIT licence.
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const need = createRequire(process.env.PARSERS_FROM ?? import.meta.url);

const local = d => d && !isNaN(d)
  ? [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(n => String(n).padStart(2, "0")).join("-")
  : "";
const compromise = options => {
  const nlp = need("compromise");
  nlp.plugin(need("compromise-dates"));
  return s => (nlp(s).dates(options).get()[0]?.start ?? "").slice(0, 10);
};
const zod = pick => { const schema = pick(need("zod").z); return s => schema.safeParse(s); };

const parsers = {
  "date": () => s => local(new Date(s)),
  "chrono-default": () => { const c = need("chrono-node"); return s => local(c.parseDate(s)); },
  "chrono-strict": () => { const c = need("chrono-node"); return s => local(c.strict.parseDate(s)); },
  "chrono-gb": () => { const c = need("chrono-node"); return s => local(c.en.GB.parseDate(s)); },
  "compromise-default": () => compromise({}),
  "compromise-dmy": () => compromise({ dmy: true }),
  "spacetime-default": () => { const t = need("spacetime"); return s => { const d = t(s); return d.isValid() ? d.format("iso-short") : ""; }; },
  "spacetime-dmy": () => { const t = need("spacetime"); return s => { const d = t(s, null, { dmy: true }); return d.isValid() ? d.format("iso-short") : ""; }; },
  "sugar-default": () => { const S = need("sugar"); return s => local(S.Date.create(s)); },
  "sugar-en-gb": () => { const S = need("sugar"); return s => local(S.Date.create(s, "en-GB")); },
  "zod-iso-date": () => { const f = zod(z => z.iso.date()); return s => f(s).data ?? ""; },
  "zod-coerce-date": () => { const f = zod(z => z.coerce.date()); return s => local(f(s).data); },
};

const make = parsers[process.argv[2]];
if (!make) { console.error("one of: " + Object.keys(parsers).join(", ")); process.exit(2); }
const parse = make();
const lines = readFileSync(0, "utf8").split("\n").slice(0, -1);
console.log(lines.map(line => { try { return parse(line); } catch { return ""; } }).join("\n"));
