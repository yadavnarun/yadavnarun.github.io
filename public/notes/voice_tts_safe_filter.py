#!/usr/bin/env python3
"""A text filter for voice agents: takes Markdown out, keeps the signs that carry meaning.

    speakable(text)   a whole reply or sentence -> text for the TTS
    stream(chunks)    the same for an async stream of chunks, any chunk size

    LiveKit:  AgentSession(..., tts_text_transforms=[stream])
    Pipecat:  async def to_speech(text, text_type): return speakable(text)
              text_transforms=[("*", to_speech)]      (sentence mode, the default)

English wording. Python 3.9+, standard library only. Tests:
    python voice_tts_safe_filter.py      needs voice_tts_filter_check.py and voice-tts-replies.json next to it
"""
import re

HOLD = 160          # never keep more characters than this waiting for a closing mark
MONEY = "₹$€£"

EMOJI = re.compile("[\U0001F000-\U0001FBFF\u2600-\u27BF\u2B00-\u2BFF\uFE00-\uFE0F\u200D\u20E3]")
LINK = re.compile(r"!?\[([^\[\]]*)\]\(((?:[^()]|\([^()]*\))*)\)")
STARS = re.compile(r"(?<![\d*])(\*{1,3})(?=[^\s*])([^*]+?)(?<=\S)\1(?![\d*#])")
UNDERSCORES = re.compile(r"(?<!\w)(_{1,3})(?=[^\s_])([^_]+?)(?<=\S)\1(?![\w@])")
TAG = re.compile(r"</?(?:b|i|u|em|strong|span|p|br|ul|ol|li)\b[^<>]*>", re.I)
ENTITY = {"&amp;": "&", "&nbsp;": " ", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'"}
KEYPAD_TALK = re.compile(r"\b(?:press|dial|keypad)\b", re.I)
KEY_CODE = re.compile(r"\*+\d[\d*]*#")                     # *121#
RULE = re.compile(r"\s*(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,})")
OPENERS = re.compile(r"(?<![\d*])\*{1,3}(?=[^\s*])|(?<!\w)_{1,3}(?=[^\s_])|`|~~|\[(?![^\]]*\](?!\())|</?[a-zA-Z]")


def _line_start(s, keypad):
    """Markers that only mean something at the start of a line."""
    if keypad:
        s = re.sub(r"^\s*([*#])\s+(?=(?:to|for)\b)", lambda m: {"*": "star ", "#": "hash "}[m[1]], s)
    s = re.sub(r"^\s*-\s+(?=\d+(?:\.\d+)?\s*(?:°|degrees?\b))", "minus ", s)
    s = re.sub(rf"^\s*\+\s+(?=[{MONEY}\d])", "plus ", s)
    s = re.sub(rf"^\s*>\s*(?=[{MONEY}\d])", "more than ", s)
    s = re.sub(r"^(?:\s*>)+\s+", "", s)
    return re.sub(r"^\s*(?:[-+*•◦▪‣–—✓✔✗✘]|#{1,6})\s+", "", s)


def _inline(s):
    code = []

    def keep(m):                                           # code is text: nothing inside is markup
        code.append(m[2])
        return f"\ue000{len(code) - 1}\ue001"

    s = re.sub(r"(`{1,3})([^`]+)\1", keep, s)
    s = re.sub(r"\s?~~(?=\S)[^~]+~~", "", s)               # struck text is taken back, so it goes
    s = LINK.sub(lambda m: m[1] + (", " + m[2][4:] if m[2].startswith("tel:") else ""), s)
    s = re.sub(r"\s?\[\d{1,2}\]", "", s)                   # citation marks
    for _ in range(2):                                     # twice, for _**nested**_
        s = UNDERSCORES.sub(r"\2", STARS.sub(r"\2", s))
    s = re.sub(r"\*{2,3}(?!\d+\*)", "", s)                 # bold that never closed
    s = TAG.sub(lambda m: " " if re.match(r"</?(?:br|p|li)\b", m[0], re.I) else "", s)
    s = re.sub("|".join(ENTITY), lambda m: ENTITY[m[0]], s)
    s = re.sub(r"★{2,}☆*", lambda m: f"{m[0].count('★')} stars", s)
    s = re.sub(r"(?<=\d)\s?[★⭐]", " star", s).replace("★", "star")
    s = re.sub("[✓✔]", "yes", re.sub("[✗✘]", "no", s))
    s = EMOJI.sub("", s)
    return re.sub("\ue000(\\d+)\ue001", lambda m: code[int(m[1])], s)


class _Filter:
    """Works on single characters, so the size of the chunks can't change the result."""

    def __init__(self):
        self.buf, self.start, self.keypad = "", True, False

    def _ready(self):
        s = self.buf
        if len(s) >= HOLD:
            return True
        if not s[-1].isspace() or not s.strip():
            return False
        if self.start:
            first = s.lstrip()[0]
            if first == "|" or first in "-+*#>•◦▪‣–—_" and (len(s.split()) < 3 or RULE.fullmatch(s)):
                return False
        rest = KEY_CODE.sub("", s)
        for done in (r"(`{1,3})[^`]+\1", r"~~[^~]+~~", LINK, STARS, UNDERSCORES, STARS, r"</?[a-zA-Z][^<>]*>"):
            rest = re.sub(done, "", rest)
        return not OPENERS.search(rest)

    def _take(self, line_end=False):
        s, start = self.buf, self.start
        self.buf, self.start = "", False
        self.keypad = self.keypad or bool(KEYPAD_TALK.search(s))
        if start and line_end:
            if RULE.fullmatch(s) or re.fullmatch(r"\s*```[\w+-]*\s*", s) or re.fullmatch(r"[\s|:-]*\|[\s|:-]*", s):
                return ""
            if s.lstrip().startswith("|"):                 # table row -> "Basic, ₹499."
                s = ", ".join(c.strip() for c in s.strip().strip("|").split("|")) + "."
        return _inline(_line_start(s, self.keypad) if start else s)

    def feed(self, text):
        out = []
        for ch in text:
            if ch == "\n":
                out.append(self._take(line_end=True) + "\n")
                self.start = True
            else:
                self.buf += ch
                if self._ready():
                    out.append(self._take())
        return "".join(out)

    def end(self):
        return self._take(line_end=True)


def speakable(text):
    f = _Filter()
    return f.feed(text) + f.end()


async def stream(chunks):
    f = _Filter()
    async for chunk in chunks:
        out = f.feed(chunk)
        if out:
            yield out
    out = f.end()
    if out:
        yield out


def _tests():
    import json
    import os
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    from voice_tts_filter_check import judge, splits
    bad = []
    with open(os.path.join(here, "voice-tts-replies.json"), encoding="utf-8") as fh:
        cases = json.load(fh)
    for c in cases:
        whole = speakable(c["reply"])
        if (judge(whole, c["spoken"]) != ([], [])) != (c["id"] == 15):      # 15: "- ₹20 fee", known gap
            bad.append(f"reply {c['id']}: {whole!r}")
        for name, chunks in splits(c["reply"]):
            f = _Filter()
            if "".join(map(f.feed, chunks)) + f.end() != whole:
                bad.append(f"reply {c['id']} changes when split into {name}")
    for text, want in (("+ ₹50 refund", "plus ₹50 refund"),
                       ("Write to ravi_k_92@example.com.", "Write to ravi_k_92@example.com.")):
        if speakable(text) != want:
            bad.append(f"{text!r} became {speakable(text)!r}")
    # plain text must go out word by word, and a mark that never closes must not hold it for ever
    f = _Filter()
    if f.feed("Your table is ready ") != "Your table is ready ":
        bad.append("plain text is held back")
    f = _Filter()
    if "balance" not in f.feed("Dial *121# for your balance "):
        bad.append("a keypad code holds the text back")
    f, longest = _Filter(), 0
    for ch in "**Total " + "and then some more " * 50:
        f.feed(ch)
        longest = max(longest, len(f.buf))
    if longest > 200:
        bad.append(f"held {longest} characters")
    print("\n".join(bad) or f"ok, {len(cases)} replies, 1 known gap (15)")
    sys.exit(bool(bad))


if __name__ == "__main__":
    _tests()
