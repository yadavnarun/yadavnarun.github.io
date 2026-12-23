// Compiles content/notes/*.md into src/data/notes.json. Runs before gen-seo (see package.json).
//
// Each file: a `---` header of `key: value` lines, the direct answer as the first paragraph, then `##` sections.
// Blocks: paragraphs, `###`, `-` lists, `1.` steps, tables (a `^ caption` line above the table),
// ```lang title fences, ```diagram caption (ASCII, drawn as is) and ```bars caption (label | value | note).
// `## Quick answers` (### question + paragraph) and `## Sources` (- [name](url)) are read separately.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";

const dir = new URL("../content/notes/", import.meta.url);
const list = (v) => (v || "").split(",").map((x) => x.trim()).filter(Boolean);
const slugify = (t) => t.toLowerCase().replace(/[`'’"]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const cells = (l) => l.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));

const blocks = (lines, file) => {
  const out = [];
  let caption = "";
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (!l.trim()) continue;
    const fence = l.match(/^```(\w+)?\s*(.*)$/);
    if (fence) {
      const body = [];
      while (++i < lines.length && lines[i] !== "```") body.push(lines[i]);
      if (i >= lines.length) throw new Error(`${file}: unclosed code fence`);
      const [, lang = "text", title] = fence;
      if (lang === "bars") {
        const rows = body.filter((x) => x.trim()).map((x) => {
          const [label, value, note = ""] = cells(x);
          if (!Number.isFinite(+value)) throw new Error(`${file}: bars need a number: ${x}`);
          return { label, value: +value, note };
        });
        out.push({ bars: { caption: title, rows } });
      } else if (lang === "diagram") out.push({ diagram: { caption: title, text: body.join("\n") } });
      else out.push({ code: { lang, title, text: body.join("\n") } });
    } else if (l.startsWith("### ")) out.push({ h3: l.slice(4) });
    else if (l.startsWith("^ ")) caption = l.slice(2);
    else if (l.startsWith("|")) {
      const t = [];
      while (i < lines.length && lines[i].startsWith("|")) t.push(cells(lines[i++]));
      i--;
      const [head, , ...rows] = t;
      if (rows.some((r) => r.length !== head.length)) throw new Error(`${file}: uneven table "${caption}"`);
      if (!caption) throw new Error(`${file}: table needs a "^ caption" line`);
      out.push({ table: { caption, head, rows } });
      caption = "";
    } else {
      const kind = /^- /.test(l) ? "list" : /^\d+\. /.test(l) ? "steps" : "p";
      const strip = kind === "list" ? /^- / : /^\d+\. /;
      if (kind === "p") {
        const para = [l];
        while (i + 1 < lines.length && lines[i + 1].trim() && !/^(```|### |\||- |\d+\. |\^ )/.test(lines[i + 1])) para.push(lines[++i]);
        out.push({ p: para.join(" ") });
      } else {
        const items = [l.replace(strip, "")];
        while (i + 1 < lines.length && strip.test(lines[i + 1])) items.push(lines[++i].replace(strip, ""));
        out.push({ [kind]: items });
      }
    }
  }
  return out;
};

const notes = readdirSync(dir).filter((f) => f.endsWith(".md")).map((file) => {
  const src = readFileSync(new URL(file, dir), "utf8");
  const m = src.match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/);
  if (!m) throw new Error(`${file}: missing header`);
  const meta = Object.fromEntries(m[1].split("\n").map((l) => [l.slice(0, l.indexOf(":")).trim(), l.slice(l.indexOf(":") + 1).trim()]));
  // Split on `## ` outside code fences.
  const parts = [{ h: "", lines: [] }];
  let inFence = false;
  for (const l of m[2].split("\n")) {
    if (l.startsWith("```")) inFence = !inFence;
    if (!inFence && l.startsWith("## ")) parts.push({ h: l.slice(3), lines: [] });
    else parts.at(-1).lines.push(l);
  }
  const intro = blocks(parts.shift().lines, file);
  const take = (h) => { const i = parts.findIndex((p) => p.h === h); return i < 0 ? [] : blocks(parts.splice(i, 1)[0].lines, file); };
  const qa = take("Quick answers");
  const sources = take("Sources").flatMap((b) => b.list || []).map((t) => {
    const s = t.match(/^\[(.+)\]\((\S+)\)$/);
    if (!s) throw new Error(`${file}: bad source: ${t}`);
    return [s[1], s[2]];
  });
  const sections = parts.map((p) => ({ id: slugify(p.h), h: p.h, blocks: blocks(p.lines, file) }));
  const words = m[2].replace(/```[\s\S]*?```/g, " ").split(/\s+/).length;
  const n = {
    slug: file.replace(/\.md$/, ""), name: meta.name, kind: meta.kind, short: meta.short, metaTitle: meta.metaTitle, metaDesc: meta.metaDesc,
    h1: meta.h1, published: meta.published, updated: meta.updated, order: +meta.order || 99, group: meta.group, minutes: Math.max(1, Math.round(words / 220)),
    answer: intro[0]?.p, sections,
    faqs: qa.flatMap((b, i) => (b.h3 ? [{ q: b.h3, a: qa[i + 1]?.p }] : [])),
    sources, services: list(meta.services), related: list(meta.related),
  };
  for (const k of ["name", "kind", "short", "metaTitle", "metaDesc", "h1", "published", "updated", "group", "answer"]) if (!n[k]) throw new Error(`${file}: missing ${k}`);
  if (n.metaTitle.length > 60) throw new Error(`${file}: metaTitle is ${n.metaTitle.length} characters (max 60)`);
  if (n.metaDesc.length > 155) throw new Error(`${file}: metaDesc is ${n.metaDesc.length} characters (max 155)`);
  if (new Set(sections.map((s) => s.id)).size !== sections.length) throw new Error(`${file}: two sections share a heading`);
  if (src.includes("—")) throw new Error(`${file}: em dash`);
  return n;
}).sort((a, b) => a.order - b.order);
const slugs = new Set(notes.map((n) => n.slug));
const site = JSON.parse(readFileSync(new URL("../src/data/site.json", import.meta.url)));
const offers = new Set([...site.services, ...site.industries].map((o) => o.slug));
for (const n of notes) {
  if (!["Engineering", "Reference"].includes(n.group)) throw new Error(`${n.slug}: group must be Engineering or Reference`);
  for (const s of n.services) if (!offers.has(s)) throw new Error(`${n.slug}: unknown service ${s}`);
}
if (new Set(notes.map((n) => n.order)).size !== notes.length) throw new Error("two notes share an order number");
for (const n of notes) for (const r of n.related) if (!slugs.has(r)) throw new Error(`${n.slug}: unknown related note ${r}`);
writeFileSync(new URL("../src/data/notes.json", import.meta.url), JSON.stringify(notes, null, 1) + "\n");
// Cards, footer and hub only need this much. Full articles stay out of the shared bundle (see src/lib/notes.ts).
const card = ({ slug, name, kind, short, h1, updated, minutes, order, group, services }) => ({ slug, name, kind, short, h1, updated, minutes, order, group, services });
writeFileSync(new URL("../src/data/notes-index.json", import.meta.url), JSON.stringify(notes.map(card), null, 1) + "\n");
console.log(`build-notes: ${notes.length} notes`);
