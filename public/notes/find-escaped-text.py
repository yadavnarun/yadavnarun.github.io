# Find escaped text (a literal backslash-u-XXXX) inside an LLM request body.
# Parses the body first, so escapes that are only part of the HTTP JSON don't count.
# Works on any provider's format, because it just walks every string.
#
#   python3 find-escaped-text.py request.json
#   python3 find-escaped-text.py --demo
#   uv run --with tiktoken find-escaped-text.py request.json     (adds token counts)
#
# Exit code 1 if it finds something, so you can use it in a test.
import json, re, sys

ESCAPE = re.compile(r"\\+u([0-9a-fA-F]{4})")

try:
    import tiktoken
    ENC = tiktoken.get_encoding("o200k_base")
except Exception:                      # not installed, or no vocabulary offline
    ENC = None


def strings(node, path="$"):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from strings(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from strings(v, f"{path}[{i}]")


def readable(text):
    """Turn escapes of non-ASCII characters back into characters. For counting and preview only."""
    out = ESCAPE.sub(lambda m: chr(int(m[1], 16)) if int(m[1], 16) > 0x7F else m[0], text)
    return out.encode("utf-16", "surrogatepass").decode("utf-16", "replace")   # joins emoji pairs


def main(body):
    found = 0
    for path, text in strings(body):
        hits = sum(int(h, 16) > 0x7F for h in ESCAPE.findall(text))
        if not hits:
            continue
        found += 1
        clean = readable(text)
        size = f"{len(text)} -> {len(clean)} chars"
        if ENC:
            a, b = (len(ENC.encode(s, disallowed_special=())) for s in (text, clean))
            size += f", {a} -> {b} tokens"
        print(f"{path}\n  {hits} escapes, {size}\n  {clean[:70]}")
    print(f"{found} string(s) with escaped text")
    return 1 if found else 0


def demo():
    row = {"order": "A-1042", "status": "रास्ते में", "note": "Оставить у двери 📦"}
    bad, good = json.dumps(row), json.dumps(row, ensure_ascii=False)
    return {"messages": [{"role": "tool", "tool_call_id": "bad", "content": bad},
                         {"role": "tool", "tool_call_id": "good", "content": good}]}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: find-escaped-text.py request.json | --demo")
    if sys.argv[1] == "--demo":
        body = json.loads(json.dumps(demo()))     # through the wire format and back
    else:
        with open(sys.argv[1], encoding="utf-8") as f:
            body = json.load(f)
    sys.exit(main(body))
