#!/usr/bin/env node
// Find half an emoji (a lone surrogate) in a saved chat, and write a repaired copy.
//
//   node repair-lone-surrogates.mjs chat.json                  only look
//   node repair-lone-surrogates.mjs chat.json repaired.json    look, and write a repaired copy
//
// Works on .json, and on .jsonl line by line. It doesn't care about the shape of the chat.
// Every broken half becomes U+FFFD. Strings without a broken half are copied as they are,
// so numbers, spaces and key order don't change. The input is never written to, and an
// output file that already exists is never overwritten.
//
// It also looks inside strings that hold JSON (tool call arguments), up to 5 levels deep.
//
// Exit code: 0 = clean, 1 = found something, 2 = some or all of the file couldn't be checked.
// Node 20+, no packages.
// From https://narun.in/notes/no-low-surrogate-in-string-surrogates-not-allowed-llm-api (MIT licence)
import { lstatSync, readFileSync, statSync, writeFileSync } from "node:fs";

const MAX_FILE = 200e6, MAX_DOC = 10e6, MAX_SHOWN = 100;
const ESCAPE = /\\u[dD][89a-fA-F]/;          // quick test: worth a closer look?
const LONE = /\p{Surrogate}/gu;              // with the u flag this only matches halves without a partner
const hex = (n) => n.toString(16);

let count = 0;
const shown = [];

// A surrogate written as raw bytes (ED A0..BF xx) isn't UTF-8. Turn it into an escape first.
function decode(buf) {
  const s = buf.toString("latin1");
  if (/\xed[\xa0-\xbf]/.test(s)) {
    buf = Buffer.from(s.replace(/\xed([\xa0-\xbf])([\x80-\xbf])/g, (_, a, b) =>
      "\\u" + hex(0xd000 | (a.charCodeAt(0) & 0x3f) << 6 | b.charCodeAt(0) & 0x3f)), "latin1");
  }
  return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(buf);
}

// Going through Buffer makes a real copy. A slice would keep the whole long path in memory.
const short = (path) => path.length <= 300 ? path : Buffer.from(`${path.slice(0, 140)} ... ${path.slice(-140)}`).toString();

function where(stack) {
  return stack.map(({ isObject, step }) => {
    if (!isObject) return `[${step}]`;
    const key = JSON.parse(step).toWellFormed();
    return /^[A-Za-z_]\w*$/.test(key) ? "." + key : `[${JSON.stringify(key)}]`;
  }).join("");
}

// Check one JSON document, return it repaired. Throws if it isn't JSON.
function document(text, path, depth = 0) {
  JSON.parse(text);
  if (!ESCAPE.test(text)) return text;
  const out = [], stack = [], mark = /["{}[\],]/g;
  let copied = 0, m;
  while ((m = mark.exec(text))) {
    const c = m[0], top = stack.at(-1);
    if (c === "{" || c === "[") stack.push({ isObject: c === "{", step: 0, wantsKey: c === "{" });
    else if (c === "}" || c === "]") stack.pop();
    else if (c === ",") {
      top.wantsKey = top.isObject;
      if (!top.isObject) top.step++;
    } else {
      let end = m.index, slashes;
      do {
        end = text.indexOf('"', end + 1);
        for (slashes = 0; text[end - 1 - slashes] === "\\"; slashes++);
      } while (slashes % 2);
      const raw = text.slice(m.index, ++end);
      const isKey = Boolean(top?.wantsKey);
      if (isKey) Object.assign(top, { step: raw, wantsKey: false });
      if (ESCAPE.test(raw)) {
        const value = JSON.parse(raw);
        const fixed = string(value, () => path() + where(stack) + (isKey ? " (the key)" : ""), depth);
        if (fixed !== value) {
          out.push(text.slice(copied, m.index), JSON.stringify(fixed));
          copied = end;
        }
      }
      mark.lastIndex = end;
    }
  }
  return out.join("") + text.slice(copied);
}

function string(value, path, depth) {
  for (const m of value.matchAll(LONE)) {
    count++;
    if (shown.length < MAX_SHOWN) {
      const i = m.index;
      shown.push({ path: short(path()), i, code: m[0].charCodeAt(0), last: i === value.length - 1,
        around: JSON.stringify(value.slice(Math.max(0, i - 20), i + 20).toWellFormed()) });
    }
  }
  value = value.toWellFormed();
  if (depth < 5 && /^\s*[{[]/.test(value) && ESCAPE.test(value)) {
    try { value = document(value, () => path() + " -> $", depth + 1); } catch { /* not JSON, so the escape is only text */ }
  }
  return value;
}

function main([input, output, extra]) {
  if (!input || extra) {
    console.log("node repair-lone-surrogates.mjs chat.json [repaired.json]");
    return 2;
  }
  if (output && lstatSync(output, { throwIfNoEntry: false })) {
    console.log(`${output} exists already. I don't overwrite files.`);
    return 2;
  }
  let data;
  try {
    if (statSync(input).size > MAX_FILE) {
      console.log(`Bigger than ${MAX_FILE / 1e6} MB. Split it first.`);
      return 2;
    }
    data = readFileSync(input);
  } catch (e) {
    console.log(`Can't read it: ${e.message}`);
    return 2;
  }
  const lines = /\.(jsonl|ndjson)$/i.test(input), pieces = [], blocks = [];
  let unread = 0, copied = 0, joined = 0;
  for (let from = 0, number = 1; from <= data.length; number++) {
    let to = lines ? data.indexOf(10, from) : -1;
    if (to < 0) to = data.length;
    const raw = data.subarray(from, to);
    const name = lines ? `line ${number}: $` : "$";
    try {
      if (raw.length > MAX_DOC) throw new Error(`one JSON document over ${MAX_DOC / 1e6} MB`);
      if (!lines || raw.toString("latin1").trim()) {
        const text = decode(raw), bom = text.startsWith("\ufeff") ? "\ufeff" : "", before = count;
        const fixed = document(text.slice(bom.length), () => name);
        if (count > before || /\xed[\xa0-\xbf]/.test(raw.toString("latin1"))) {
          pieces.push(data.subarray(copied, from), Buffer.from(bom + fixed));
          if (pieces.length > 1e4) blocks.push(Buffer.concat(pieces.splice(0)));
          copied = to;
          joined += count === before;
        }
      }
    } catch (e) {
      if (++unread <= 10) console.log(`NOT CHECKED ${lines ? name.slice(0, -3) : input}: ${e.message.toWellFormed().slice(0, 150)}`);
    }
    from = to + 1;
  }

  shown.forEach(({ path, i, code, around }, n) => {
    console.log(`${path}\n    char ${i}, ${code < 0xdc00 ? "high" : "low"} half \\u${hex(code)}: ${around}`);
    const before = shown[n - 1];
    if (before && code >= 0xdc00 && i === 0 && before.code < 0xdc00 && before.last) {
      const whole = String.fromCharCode(before.code, code).codePointAt(0);
      console.log(`    if this belongs to the half above, it was U+${hex(whole).toUpperCase()}`);
    }
  });
  if (count > shown.length) console.log(`... and ${count - shown.length} more`);
  if (joined) console.log(`${joined} part(s) with a whole emoji written as two raw halves, which isn't valid UTF-8`);
  console.log(`${count} broken half(s)` + (unread ? `, ${unread} part(s) not checked` : ""));
  if (output) {
    if (copied) {
      writeFileSync(output, Buffer.concat([...blocks, ...pieces, data.subarray(copied)]), { flag: "wx" });
      console.log(`Repaired copy: ${output}`);
    } else console.log(`Nothing to repair${unread ? " in the part I could check" : ""}, so I wrote no copy.`);
  }
  return unread ? 2 : copied ? 1 : 0;
}

process.exitCode = main(process.argv.slice(2));
