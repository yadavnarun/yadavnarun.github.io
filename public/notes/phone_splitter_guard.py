"""Stop a voice agent's sentence splitter from cutting after "Shri.", "Opp.", "Er." and friends.

One rule, three hooks. joins(left, right) says "that full stop doesn't end the sentence".
It only says no to cuts the splitter proposes, so the worst it does is a longer chunk.
Edit ABBR for your own calls. If your LLM writes all in lowercase, remove first.islower(). Needs only the framework you already use.

    LiveKit      tts.StreamAdapter(tts=my_tts, sentence_tokenizer=livekit_tokenizer())
    OpenAI voice TTSModelSettings(text_splitter=openai_splitter())
    Pipecat      patch_pipecat()   # once, at startup
"""
import re

ABBR = set("""
dr mr mrs ms prof shri sri smt kum adv er ca capt col maj lt gen rev hon
opp nr rd st bldg flr apt dist tal
pvt ltd approx ext tel ph vs rs inr e.g i.e
डॉ श्री श्रीमती सुश्री कु प्रो रु रू नं
""".split())
BEFORE_DIGIT = {"no", "nos", "sec"}      # "No. 22" goes on, "The answer is no. Then" doesn't

LIST_NUMBER = re.compile(r"(?:^|[\n.!?:])\s*(?:(?:step|option)\s+)?\d{1,2}\.\s*$", re.I)
LAST_WORD = re.compile(r"([^\s\"'“‘(\[]+)\.\s*$")


def joins(left: str, right: str) -> bool:
    """True if the full stop at the end of `left` is part of the sentence going on in `right`."""
    word = LAST_WORD.search(left)
    if not word or not right.strip():
        return False
    word = word.group(1).lower()
    first = right.lstrip()[0]
    if word in ABBR or first.islower() or (word in BEFORE_DIGIT and first.isdigit()):
        return True
    if re.fullmatch(r"(?:[^\W\d_]\.)*[^\W\d_]", word) and word not in ("i", "a.m", "p.m"):
        return True                                      # initials: "K.", "R.K."
    return bool(LIST_NUMBER.search(left))                # "1." or "Step 1." opening a sentence


def livekit_tokenizer(min_len: int = 20):
    """LiveKit's own blingfire tokenizer with the rule on top."""
    from livekit.agents import tokenize

    base = tokenize.blingfire.SentenceTokenizer(min_sentence_len=1, retain_format=True)

    def split(text):
        out, start, end = [], 0, 0
        pieces = base.tokenize(text)
        for i, piece in enumerate(pieces):
            end += len(piece)
            rest = "".join(pieces[i + 1:])
            if rest and (not rest.strip()                # only a space so far: wait for a word
                         or joins(text[start:end], rest)
                         or len(text[start:end].strip()) < min_len):
                continue
            out.append((text[start:end], start, end))
            start = end
        return out

    class Guarded(tokenize.SentenceTokenizer):
        def tokenize(self, text, *, language=None):
            return [piece for piece, _, _ in split(text)]

        def stream(self, *, language=None):
            return tokenize.BufferedSentenceStream(
                tokenizer=split, min_token_len=min_len, min_ctx_len=10)

    return Guarded()


def openai_splitter(min_len: int = 20):
    """The OpenAI Agents SDK's own voice splitter with the rule on top."""
    from agents.voice import TTSModelSettings

    base = TTSModelSettings().text_splitter

    def split(buffer):
        ready, rest = base(buffer)
        return ("", buffer) if ready and joins(ready, rest) else (ready, rest)

    return split


def guard_match(match_endofsentence):
    """Wrap Pipecat's match_endofsentence: skip a false stop and look for the next one."""

    def guarded(text, *, language=None):
        probe = text
        while end := match_endofsentence(probe, language=language):
            if not joins(text[:end], text[end:]):
                return end
            stop = text.rfind(".", 0, end)
            if probe[stop] == ",":
                return 0
            probe = probe[:stop] + "," + probe[stop + 1:]    # same length, so offsets still fit
        return 0

    return guarded


def patch_pipecat():
    from pipecat.utils.text import simple_text_aggregator as module

    module.match_endofsentence = guard_match(module.match_endofsentence)
