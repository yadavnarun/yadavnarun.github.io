#!/usr/bin/env python3
"""Which replies to your appointment texts would unsubscribe the customer?

Checks replies against opt-out words under four matching rules, and checks a
reminder text for words that clash. Standard library only, sends nothing.

  python3 sms-reply-word-check.py replies.txt             one reply per line, or a CSV with a "reply" column
  python3 sms-reply-word-check.py replies.txt --provider Twilio
  python3 sms-reply-word-check.py --reminder "Reply C to confirm or CANCEL to cancel."

Keep sms-opt-out-words-by-provider.csv in the same folder for --provider and
for the full reminder check. Without it, only the seven words in the US FCC
rule are used. Real replies are personal data: keep the file on your machine.

This shows what a rule would catch. It is no reason to undo an opt-out.
"""
import argparse
import csv
import io
import re
import sys
import unicodedata
from pathlib import Path

FCC = ["STOP", "QUIT", "END", "REVOKE", "OPT OUT", "CANCEL", "UNSUBSCRIBE"]
OPT_IN = ["START", "UNSTOP", "YES"]
RULES = ["whole, strict", "whole, cleaned", "first word", "contains"]
MAX_REPLIES, MAX_CHARS, MAX_BYTES = 5000, 1600, 5_000_000
WORDS_FILE = Path(__file__).resolve().with_name("sms-opt-out-words-by-provider.csv")


def words_in(text):
    """Lower-case words. Punctuation and emoji are dropped, accents are kept."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("\u2019", "'")
    text = re.sub("[\ufe00-\ufe0f\u200b-\u200d\u20e3]", "", text)
    text = "".join(c if unicodedata.category(c)[0] in "LMN" or c == "'" else " " for c in text)
    return [w for w in (part.strip("'") for part in text.split()) if w]


def hits(reply, keywords):
    """For each rule, does the reply hit any keyword? Same order as RULES."""
    said = words_in(reply)
    found = [False] * 4
    for keyword in keywords:
        k = words_in(keyword)
        n = len(k)
        found[0] |= reply.strip().casefold() == keyword.casefold()   # ignores case and outer spaces only
        found[1] |= said == k                                        # also ignores punctuation and emoji
        found[2] |= said[:n] == k
        found[3] |= any(said[i:i + n] == k for i in range(len(said) - n + 1))
    return found


def check(reply, opt_out, opt_in):
    """OUT, IN or - for each rule. An opt-out word wins over an opt-in word."""
    return ["OUT" if o else "IN" if i else "-" for o, i in zip(hits(reply, opt_out), hits(reply, opt_in))]


def load_providers():
    if not WORDS_FILE.exists():
        return {}
    with open(WORDS_FILE, encoding="utf-8-sig", newline="") as f:
        return {r["provider"]: {"out": r["opt_out_words"].split("; "),
                                "in": r["opt_in_words"].split("; "),
                                "rule": r["matching_rule"]} for r in csv.DictReader(f)}


def load_replies(path):
    if Path(path).stat().st_size > MAX_BYTES:
        sys.exit("That file is over 5 MB. Split it.")
    text = Path(path).read_text(encoding="utf-8-sig")
    if str(path).lower().endswith(".csv"):
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
        if not rows or "reply" not in rows[0]:
            sys.exit('The CSV needs a column called "reply".')
        replies = [r["reply"] or "" for r in rows]
    else:
        replies = text.splitlines()
    replies = [r for r in replies if r.strip()]
    if not replies:
        sys.exit("No replies found in that file.")
    if len(replies) > MAX_REPLIES:
        sys.exit(f"{len(replies)} replies. The limit is {MAX_REPLIES}, so split the file.")
    return [r[:MAX_CHARS] for r in replies]


def check_reminder(text, providers):
    """List words in a reminder that would opt somebody out or back in."""
    lists = providers or {"FCC rule": {"out": FCC, "in": OPT_IN}}
    shouting = text.isupper()
    problems = 0
    seen = set()
    for kind, label in (("out", "opt-out"), ("in", "opt-in")):
        for word in sorted({w for p in lists.values() for w in p[kind] if w}):
            pattern = r"(?<!\w)" + r"[\s-]?".join(map(re.escape, words_in(word))) + r"(?!\w)"
            for m in re.finditer(pattern, text, re.I):
                if m.span() in seen:
                    continue
                seen.add(m.span())
                if m[0].upper() == "STOP":
                    if re.match(r"\W*(?:to\s+)?cancel", text[m.end():], re.I):
                        problems += 1
                        print('CLASH  "STOP to cancel" can be read as "cancel my visit". Write "STOP to end texts".')
                    continue
                if re.search(r"\bstop\W+to\W+$", text[:m.start()], re.I):
                    continue                                    # "STOP to end texts" is fine
                asked = re.search(r"\b(reply|text|send|respond|type|with)\W+$", text[:m.start()], re.I)
                asked = asked or re.search(r"\b(reply|text|send|respond|type)\b[^.!?\n]*\bor\W+$", text[:m.start()], re.I)
                where = [n for n, p in lists.items() if any(words_in(w) == words_in(word) for w in p[kind])]
                count = f"{label} word on {len(where)} of {len(lists)} lists"
                asked = asked or (m[0].isupper() and not shouting)
                if asked and kind == "in":
                    print(f"NOTE   asks for {m[0]}: {count}. If somebody has opted out, it can opt them back in")
                elif asked:
                    problems += 1
                    names = f" ({', '.join(where)})" if len(where) < 4 else ""
                    print(f"CLASH  asks for {m[0]}: {count}{names}")
                else:
                    print(f'NOTE   mentions "{m[0]}": {count}. People may type it back')
    if "stop" not in words_in(text):
        print("NOTE   no STOP line. Check whether this text has to carry one")
    if not problems:
        print("No clash found with the words I know.")
    return problems


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("replies", nargs="?", help="text file or CSV")
    a.add_argument("--provider", help="use this provider's documented words")
    a.add_argument("--reminder", help="your reminder text")
    args = a.parse_args()
    if not args.replies and not args.reminder:
        a.error("give me a file of replies, or --reminder")
    providers = load_providers()
    if args.reminder:
        problems = check_reminder(args.reminder[:MAX_CHARS], providers)
        if not args.replies:
            sys.exit(1 if problems else 0)
    opt_out, opt_in = FCC, OPT_IN
    if args.provider:
        name = {p.casefold(): p for p in providers}.get(args.provider.casefold())
        if not name:
            sys.exit(f"I don't have {args.provider}. I have: {', '.join(providers) or 'no provider file'}")
        opt_out, opt_in = providers[name]["out"], providers[name]["in"]
        print(f"{name}. Matching rule on its pages: {providers[name]['rule']}")
    try:
        replies = load_replies(args.replies)
    except (OSError, UnicodeDecodeError) as e:
        sys.exit(f"Could not read {args.replies}: {e}")
    print(f"{'reply':<40}" + "".join(f"{r:<16}" for r in RULES))
    totals = [0] * 4
    for reply in replies:
        result = check(reply, opt_out, opt_in)
        totals = [t + (r == "OUT") for t, r in zip(totals, result)]
        shown = " ".join(reply.split())
        print(f"{shown[:38]:<40}" + "".join(f"{r:<16}" for r in result))
    print(f"{'opted out, of ' + str(len(replies)):<40}" + "".join(f"{t:<16}" for t in totals))


if __name__ == "__main__":
    main()
