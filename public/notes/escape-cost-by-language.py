# How many tokens does json.dumps() add when it escapes non-ASCII text?
# Reads the Universal Declaration of Human Rights in each language from
# github.com/eric-muller/udhr (pinned commit, nothing is saved), builds the same
# search-style tool result in every language, and counts tokens raw and escaped.
#
#   uv run --with tiktoken escape-cost-by-language.py
#   uv run --with tiktoken escape-cost-by-language.py --encoding cl100k_base hin tam
#   uv run --with tiktoken escape-cost-by-language.py --blocks     (cost of one escaped character)
#
# tiktoken fetches its vocabulary from OpenAI's public bucket on first use.
import argparse, http.client, json, sys, unicodedata
import xml.etree.ElementTree as ET
import tiktoken

SHA = "e6a1b6f8cb048fba115d6b81bab47875a4eca0d8"
HOST, PATH = "raw.githubusercontent.com", f"/eric-muller/udhr/{SHA}/data/udhr/udhr_%s.xml"
NS = "{http://efele.net/udhr}"
LANGS = {
    "arb": "Arabic", "ben": "Bengali", "cmn_hans": "Chinese (simplified)", "eng": "English",
    "fra": "French", "deu_1996": "German", "ell_monotonic": "Greek", "heb": "Hebrew",
    "hin": "Hindi", "jpn": "Japanese", "kor": "Korean", "pol": "Polish", "rus": "Russian",
    "spa": "Spanish", "tam": "Tamil", "tel": "Telugu", "tha": "Thai", "tur": "Turkish",
    "ukr": "Ukrainian", "urd": "Urdu", "vie": "Vietnamese",
}
BLOCKS = {
    "Arabic letters": (0x621, 0x64A), "Chinese characters": (0x4E00, 0x9FFF), "Cyrillic letters": (0x410, 0x44F),
    "Devanagari": (0x905, 0x94D), "Hangul syllables": (0xAC00, 0xD7A3), "Hiragana": (0x3041, 0x3096),
    "Tamil": (0xB85, 0xBCD), "Thai": (0xE01, 0xE4E),
}


def articles(conn, key):
    """The 30 articles as (title, text). Preambles and notes differ, so skip them."""
    conn.request("GET", PATH % key)
    r = conn.getresponse()
    body = r.read()
    if r.status != 200:
        sys.exit(f"{key}: HTTP {r.status}")
    root = ET.fromstring(unicodedata.normalize("NFC", body.decode("utf-8")).encode("utf-8"))
    out = []
    for a in root.iter(NS + "article"):
        text = " ".join((p.text or "").strip() for p in a.iter(NS + "para"))
        out.append(((a.findtext(NS + "title") or "").strip(), text))
    return out


def tool_result(arts):
    """A plain search result: English keys, ids and dates around the translated text."""
    return {"results": [
        {"id": f"doc-{n:04d}", "score": round(0.95 - n / 100, 2), "updated_at": "2026-12-01T10:00:00Z",
         "url": f"https://example.com/docs/{n}", "title": title, "snippet": text}
        for n, (title, text) in enumerate(arts, 1)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoding", default="o200k_base")
    ap.add_argument("--blocks", action="store_true")
    ap.add_argument("langs", nargs="*", default=list(LANGS))
    args = ap.parse_args()
    enc = tiktoken.get_encoding(args.encoding)
    count = lambda s: len(enc.encode(s, disallowed_special=()))

    if args.blocks:
        for name, (a, b) in BLOCKS.items():
            costs = [count(json.dumps(chr(c))[1:-1]) for c in range(a, b + 1)
                     if unicodedata.category(chr(c)) != "Cn"]      # skip unassigned code points
            print(f"{name:<20} {sum(costs) / len(costs):.1f} tokens per escaped character ({min(costs)}-{max(costs)})")
        return

    print(f"{args.encoding}, tokens for one tool result with 30 rows")
    print(f"{'language':<22}{'raw':>7}{'escaped':>9}{'twice':>8}{'x':>7}{'text only x':>13}{'per article':>14}")
    conn = http.client.HTTPSConnection(HOST, timeout=60)
    for key in args.langs:
        arts = articles(conn, key)
        if len(arts) != 30:
            sys.exit(f"{key}: expected 30 articles, got {len(arts)}")
        data = tool_result(arts)
        raw = json.dumps(data, ensure_ascii=False)
        escaped = json.dumps(data)
        twice = json.dumps([{"type": "text", "text": escaped}])
        ratios = [count(json.dumps(t)) / count(json.dumps(t, ensure_ascii=False)) for _, t in arts]
        texts = [t for _, t in arts]
        text_x = count(json.dumps(texts)) / count(json.dumps(texts, ensure_ascii=False))
        print(f"{LANGS.get(key, key):<22}{count(raw):>7}{count(escaped):>9}{count(twice):>8}"
              f"{count(escaped) / count(raw):>7.1f}{text_x:>13.1f}{min(ratios):>8.1f}-{max(ratios):.1f}", flush=True)


if __name__ == "__main__":
    main()
