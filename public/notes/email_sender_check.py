#!/usr/bin/env python3
"""Is this email really from the customer's domain? A cautious check for an email agent.

    python3 email_sender_check.py --demo
    python3 email_sender_check.py mail.eml --customers customers.txt --server mx.shop.example
    python3 email_sender_check.py mail.eml --customers customers.txt --dmarc-verdict PASS

customers.txt has one email address per line. --server is the name your own mail server
writes at the start of its Authentication-Results header. No other name is believed.
--dmarc-verdict is for services that hand you the DMARC result as a separate field.

Answers: matched        one clear address, on your list, DMARC passed for its domain
         second_check   the address is a customer's, or unreadable, and nothing proves it
         unknown        a readable address that isn't on your list
"matched" proves the domain. It does not prove who typed the message.

LIMIT: if your server doesn't delete headers that arrive already using its name, a sender
can write one. Ask your mail provider about that before you use --server.

Reads files only, no network calls. Python 3.9+, standard library only. MIT licence.
All sample emails below are made up, and so are their DMARC results.
"""
import argparse
import json
import re
import sys

MAX_HEADER_BYTES = 256 * 1024     # more than this and the answer is second_check
MAX_FIELDS = 1000
MAX_VALUE = 20_000                # one From or Authentication-Results header

FIELD = re.compile(r"([!-9;-~]{1,100}):(.*)", re.S)
LOCAL = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*")
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
RESULT = re.compile(r"dmarc\s*=\s*([a-z]+)(?=\s|$)(.*)", re.S)
HEADER_FROM = re.compile(r"(?:^|\s)header\.from\s*=\s*(\S+)")


class Unclear(Exception):
    """Two mail programs could read this differently, so don't guess."""


def read_headers(raw):
    """The header part of a raw email as [(name in lower case, value)]."""
    cut = len(raw) > MAX_HEADER_BYTES
    raw = raw[:MAX_HEADER_BYTES].replace(b"\r\n", b"\n")
    end = 0 if raw.startswith(b"\n") else raw.find(b"\n\n")
    if end < 0 and cut:
        raise Unclear("headers too long")
    head = (raw if end < 0 else raw[:end]).rstrip(b"\n")
    if b"\r" in head or b"\0" in head:
        raise Unclear("broken characters in the headers")
    lines = head.decode("utf-8", "replace").split("\n") if head else []
    fields = []
    for line in lines:
        if line[:1] in (" ", "\t"):
            if not fields:
                raise Unclear("broken first header line")
            fields[-1].append(line)
        else:
            fields.append([line])
        if len(fields) > MAX_FIELDS:
            raise Unclear("too many headers")
    out = []
    for parts in fields:
        found = FIELD.fullmatch("".join(parts))
        if not found:
            raise Unclear("a header line that isn't a header")
        out.append((found[1].lower(), found[2].strip()))
    return out


def outside_quotes(text, comments):
    """Yield (character, is it plain text). Drops (comments) if allowed, else refuses them."""
    quoted, depth, skip = False, 0, False
    for ch in text:
        if skip:
            skip = False
            if not depth:
                yield ch, False
        elif ch == "\\" and (quoted or depth):
            skip = True
        elif quoted:
            quoted = ch != '"'
            yield ch, False
        elif ch == "(":
            if not comments:
                raise Unclear("a comment inside the From header")
            depth += 1
            yield " ", True
        elif depth:
            depth -= ch == ")"
        else:
            quoted = ch == '"'
            yield ch, not quoted
    if quoted or depth or skip:
        raise Unclear("an unclosed quote or bracket")


def one_address(value):
    """The single address in a From header, in lower case, or Unclear."""
    if len(value) > MAX_VALUE:
        raise Unclear("From header too long")
    # quoted text can say anything, so blank it out and look at what is left
    plain = "".join(ch if ok else '"' for ch, ok in outside_quotes(value, comments=False))
    if "<" in plain:
        name, _, rest = plain.partition("<")
        if re.search(r"[,:;@>]", name) or not rest.endswith(">"):
            raise Unclear("more than one possible sender in the From header")
        address = rest[:-1]
    else:
        address = plain
    address = address.strip()
    if not address.isascii():          # some foreign letters turn into a-z in lower case
        raise Unclear("unusual letters in the From address")
    address = address.lower()
    local, at, domain = address.rpartition("@")
    if not (at and len(local) <= 64 and LOCAL.fullmatch(local) and good_domain(domain)):
        raise Unclear("no single readable address in the From header")
    return address


def good_domain(domain):
    labels = domain.split(".")
    return (len(domain) <= 253 and len(labels) > 1
            and all(len(x) <= 63 and LABEL.fullmatch(x) for x in labels))


def dmarc_from_header(fields, server):
    """(result, domain) from the top results header that carries our server's name."""
    for name, value in fields:
        if name != "authentication-results":
            continue
        if len(value) > MAX_VALUE:
            raise Unclear("results header too long")
        parts, now = [], []
        try:
            for ch, plain in outside_quotes(value, comments=True):
                if ch == ";" and plain:
                    parts.append("".join(now))
                    now = []
                else:
                    now.append(ch if plain else "?" if ch.isspace() or ch == ";" else ch)
        except Unclear:
            raise Unclear("a results header that can't be read")
        parts.append("".join(now))
        first = parts[0].strip().lower().split()
        if not first or first[0].strip('"') != server.strip().lower():
            continue                       # someone else's opinion, or a forgery
        found = [m for m in (RESULT.fullmatch(p.strip().lower()) for p in parts[1:]) if m]
        if len(found) != 1:
            return ("missing" if not found else "given twice"), ""
        domains = HEADER_FROM.findall(found[0][2])
        if not value.isascii():
            return "unusual letters", ""
        return found[0][1], domains[0].strip('"').rstrip(".") if len(domains) == 1 else ""
    return "missing", ""


def check(raw, is_customer, server=None, dmarc_verdict=None):
    """raw: bytes of the email. is_customer: function, address -> True or False."""
    if bool(server) == bool(dmarc_verdict):
        raise ValueError("give either server or dmarc_verdict")
    if server and not re.fullmatch(r"[^\s=;]+", server.strip()):   # "spf=pass" isn't a name
        raise ValueError("server must be one server name, with no space, = or ;")

    def answer(what, why, address=None):
        return {"answer": what, "why": why, "address": address}
    try:
        fields = read_headers(raw)
        senders = [v for n, v in fields if n == "from"]
        if len(senders) != 1:
            return answer("second_check", f"{len(senders)} From headers, there must be one")
        address = one_address(senders[0])
        if not is_customer(address):
            return answer("unknown", "not on the customer list", address)
        if any(n == "auto-submitted" and v.lower() != "no" for n, v in fields):
            return answer("second_check", "an automatic message, nobody wrote it", address)
        if dmarc_verdict:
            result, domain = dmarc_verdict.strip().lower(), address.rpartition("@")[2]
        else:
            result, domain = dmarc_from_header(fields, server)
        if result != "pass":
            return answer("second_check", f"DMARC result: {result[:20]}", address)
        if domain != address.rpartition("@")[2]:
            return answer("second_check", "DMARC passed for some other domain", address)
        return answer("matched", "DMARC passed for the From domain", address)
    except Unclear as problem:
        return answer("second_check", str(problem))


# ---------------------------------------------------------------- made-up sample emails

SERVER = "mx.shop.example"
CUSTOMERS = {"maya@riverside.example", "omar@mailbox.example", "li@smallshop.example"}


def sample(sender, results=None, extra=""):
    top = f"Authentication-Results: {SERVER};\n {results}\n" if results else ""
    return (f"{top}{extra}From: {sender}\nTo: support@shop.example\n"
            "Subject: My order\n\nHi, where is my order?\n").encode()


def dmarc(result, domain, spf="pass", dkim="pass"):
    return f"spf={spf}; dkim={dkim}; dmarc={result} header.from={domain}"


MAYA = "Maya Rao <maya@riverside.example>"
RIVER, OTHER = "riverside.example", "other.example"
FAILED = dmarc("fail", RIVER, "fail", "none")
# (what it is, did the customer really send it, raw email)
SAMPLES = [
    ("Normal email", True, sample(MAYA, dmarc("pass", RIVER))),
    ("Address in capitals", True, sample("MAYA@Riverside.Example", dmarc("pass", RIVER))),
    ("Reply-To is their other address", True,
     sample(MAYA, dmarc("pass", RIVER), "Reply-To: maya@home.example\n")),
    ("Forwarded automatically, SPF broken, DKIM intact", True,
     sample(MAYA, dmarc("pass", RIVER, spf="fail"))),
    ("Forwarded automatically, SPF broken, no DKIM", True,
     sample("li@smallshop.example", dmarc("fail", "smallshop.example", "fail", "none"))),
    ("Through a mailing list that edits the message", True,
     sample(MAYA, dmarc("fail", RIVER, "pass", "fail"), "List-Id: <buyers.lists.example>\n")),
    ("Through a list that puts its own address in From", True,
     sample('"Maya Rao via buyers" <buyers@lists.example>', dmarc("pass", "lists.example"))),
    ("Forwarded by hand by a colleague", True,
     sample("Tom <tom@riverside.example>", dmarc("pass", RIVER))),
    ("Domain has no DMARC record", True,
     sample("li@smallshop.example", dmarc("none", "smallshop.example"))),
    ("DNS error during the check", True,
     sample(MAYA, dmarc("temperror", RIVER, "temperror", "temperror"))),
    ("Plus address", True,
     sample("maya+shop@riverside.example", dmarc("pass", RIVER))),

    ("Customer's address in From, checks failed", False, sample(MAYA, FAILED)),
    ("Same, with a Reply-To somewhere else", False,
     sample(MAYA, FAILED, "Reply-To: maya@other.example\n")),
    ("Customer's address as the display name", False,
     sample('"maya@riverside.example" <someone@other.example>', dmarc("pass", OTHER))),
    ("Lookalike domain", False,
     sample("Maya Rao <maya@riverslde.example>", dmarc("pass", "riverslde.example"))),
    ("Two From headers, customer first", False,
     sample(MAYA, dmarc("pass", OTHER)).replace(
         b"To: support", b"From: someone@other.example\nTo: support", 1)),
    ("Two From headers, customer second", False,
     sample("someone@other.example", dmarc("pass", OTHER)).replace(
         b"To: support", b"From: maya@riverside.example\nTo: support", 1)),
    ("Two addresses in one From header", False,
     sample("maya@riverside.example, someone@other.example", dmarc("pass", OTHER))),
    ("Customer's address in a comment", False,
     sample("someone(maya@riverside.example)@other.example", dmarc("pass", OTHER))),
    ("Results header from another server name", False,
     sample(MAYA, FAILED, f"Authentication-Results: mx.other.example; {dmarc('pass', RIVER)}\n")),
    ("Results header using your server's name, below the real one", False,
     sample(MAYA, FAILED, f"Authentication-Results: {SERVER}; {dmarc('pass', RIVER)}\n")),
    ("Results header using your server's name, no real one", False,
     sample(MAYA, None, f"Authentication-Results: {SERVER}; {dmarc('pass', RIVER)}\n")),
    ("Out-of-office reply from the customer's mailbox", False,
     sample(MAYA, dmarc("pass", RIVER), "Auto-Submitted: auto-replied\n")),
    ("Colleague on the same domain using their address", False, sample(MAYA, dmarc("pass", RIVER))),
    ("Someone else inside the customer's mailbox", False,
     sample("omar@mailbox.example", dmarc("pass", "mailbox.example"))),
]


def plain_match(raw):
    """What a quick lookup does: Python's own email reader, then compare the address."""
    from email import message_from_bytes
    from email.utils import parseaddr
    return parseaddr(str(message_from_bytes(raw)["From"]))[1].lower() in CUSTOMERS


def text_match(raw):
    """Worse: is a customer's address anywhere in the first From header?"""
    from email import message_from_bytes
    value = str(message_from_bytes(raw)["From"]).lower()
    return any(c in value for c in CUSTOMERS)


def sloppy_dmarc(raw):
    """Plain match, plus the words dmarc=pass in any results header at all."""
    from email import message_from_bytes
    results = message_from_bytes(raw).get_all("Authentication-Results") or []
    return plain_match(raw) and any("dmarc=pass" in str(r).lower() for r in results)


def demo():
    totals = {}
    for honest in (True, False):
        print("REALLY FROM THE CUSTOMER" if honest else "\nNOT FROM THE CUSTOMER")
        print(f"{'':60}{'plain':7}this check")
        for name, real, raw in SAMPLES:
            if real is not honest:
                continue
            plain, got = plain_match(raw), check(raw, CUSTOMERS.__contains__, server=SERVER)
            print(f"{name:60}{'yes' if plain else 'no':7}{got['answer']}: {got['why']}")
            for key, yes in (("all", True), ("plain", plain), ("text", text_match(raw)),
                             ("sloppy", sloppy_dmarc(raw)),
                             ("strict", got["answer"] == "matched")):
                totals[honest, key] = totals.get((honest, key), 0) + yes
    print()
    for key, label in (("text", "customer's address anywhere in From"),
                       ("plain", "plain match on the From address"),
                       ("sloppy", "plain match + any dmarc=pass"), ("strict", "this check")):
        print(f"{label:38}accepts {totals[True, key]:2} of {totals[True, 'all']} real,"
              f" {totals[False, key]:2} of {totals[False, 'all']} not real")


def on_list(path, address):
    with open(path, encoding="utf-8-sig", errors="replace") as lines:
        whole = True                       # False while inside an overlong line
        while True:
            line = lines.readline(1000)
            if not line:
                return False
            if whole and line.strip().lower() == address:
                return True
            whole = line.endswith("\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("email", nargs="?", help="a raw email file, or - for standard input")
    ap.add_argument("--customers")
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--server")
    how.add_argument("--dmarc-verdict")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        return demo()
    if not (a.email and a.customers and (a.server or a.dmarc_verdict)):
        ap.error("need an email, --customers, and --server or --dmarc-verdict")
    try:
        if a.email == "-":
            raw = sys.stdin.buffer.read(MAX_HEADER_BYTES * 2)
        else:
            with open(a.email, "rb") as f:
                raw = f.read(MAX_HEADER_BYTES * 2)
        got = check(raw, lambda x: on_list(a.customers, x), a.server, a.dmarc_verdict)
    except OSError as problem:
        sys.exit(f"can't read {problem.filename}: {problem.strerror}")
    except ValueError as problem:
        ap.error(str(problem))
    print(json.dumps(got))
    sys.exit(0 if got["answer"] == "matched" else 1)


if __name__ == "__main__":
    main()
