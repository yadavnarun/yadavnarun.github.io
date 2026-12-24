"""Pass/fail test of the sentence splitters voice agents use, on 72 phone-call replies.

Feeds each reply to each splitter in small pieces, the way an LLM streams it, and counts
  wrong   a cut in the middle of a sentence   (you hear a pause)
  missed  a sentence end it didn't cut at     (you wait longer for the next chunk)
  wait    how many characters it needs after a real sentence end before it lets go

    uv venv --python 3.12
    uv pip install livekit-agents==1.9.7 "openai-agents[voice]==0.30.0" sentencex==1.0.42 pysbd==0.3.4 tiktoken
    uv run --no-project phone_splitter_test.py

Options: --failures prints every wrong or missed cut. --heldout runs the 36 extra replies.
--chunk char, word or whole changes the feeding (default: o200k_base tokens, whose table
tiktoken downloads once; nothing else touches the network). A splitter that isn't installed
is skipped. Put phone_splitter_guard.py next to this file to test that too.

Labels, written before any splitter was run: a "|" goes where a person would end the
sentence. Every line break in a list counts as an end, and a list number stays with its item.
Every sentence that should be cut off is 20 characters or longer and the traps start about 20 in
(the earliest full stop is character 19, or 16 in the extra replies), so a minimum length has
little chance to hide a wrong cut or cause a missed one. All names are made up.
"""
import argparse
import asyncio
import codecs
import re
import statistics

SENTENCES = {
    "money": [
        "Your pending bill is Rs. 4,500 for this month.| Would you like to pay it now?",
        "The total comes to Rs. 1,249.50 including tax.| Shall I send the payment link?",
        "We can bring it down to ₹899 per month.| That offer ends on Sunday.",
        "The deposit for the flat is Rs. 2.5 lakh only.| It is fully refundable.",
        "You were charged twice, Rs. 350 and Rs. 420.| I will refund the smaller one.",
        "The plan now costs $29.99 a month after the trial.| You can cancel at any time.",
    ],
    "time": [
        "Your appointment is at 5 p.m. on Monday with the dentist.| Please come ten minutes early.",
        "The clinic is open from 9 a.m. to 6 p.m. every weekday.| It is closed on Sunday.",
        "The technician will reach you by 5 p.m.| Please keep your phone switched on.",
        "The slot on Friday is at 10.30 in the morning.| Does that work for you?",
        "We close the counter at 8 P.M. Monday to Friday.| Weekend hours are shorter.",
        "The call back is set for 4 p.m. IST tomorrow.| You will get a text before that.",
    ],
    "titles": [
        "I have booked you with Dr. Rao for Tuesday.| Please bring your old reports.",
        "The form was signed by Mr. Khan and Mrs. Khan last week.| Nothing is pending now.",
        "The meeting will be chaired by Shri. Sharma from the trust.| It starts at eleven.",
        "The application is in the name of Smt. Kaur at the moment.| Do you want to change it?",
        "Your case was assigned to Adv. Mehta this morning.| She will call you today.",
        "The site visit is booked with Er. Joshi on Thursday.| He will bring the drawings.",
    ],
    "initials": [
        "The account belongs to A. P. Sharma as per our records.| Am I speaking to him?",
        "I can see a booking for R.K. Menon on the fifth.| Is that the right one?",
        "The parcel was received by S. Kumar at the front desk.| He signed for it at noon.",
        "The cheque should be made out to J. R. D. Fernandes and sons.| Please post it by Friday.",
        "Is this the number for Meera K. Iyer from the school?| I have a message for her.",
        "The driver today is called Suresh K.| He will call you from the gate.",
    ],
    "address": [
        "The shop is on the main road, Opp. City Mall in Sector 9.| Parking is at the back.",
        "Please come to the office Nr. Central Park before noon.| Ask for the front desk.",
        "I have your address as 14 Church St. Fort area for now.| Is that still correct?",
        "The branch is at Plot No. 22 behind the school.| It opens at nine tomorrow.",
        "The courier went to Flat 3, Bldg. 7 by mistake.| I will send it again today.",
        "Take the left turn at M.G. Road and keep walking.| The gate is painted green.",
    ],
    "short forms": [
        "The invoice is from Sunrise Foods Pvt. Ltd. in your name.| It was sent on Monday.",
        "You can bring any photo ID, e.g. a passport or licence.| A clear copy is fine too.",
        "The shop is about, let me see, approx. 3 km from the station.| A cab takes ten minutes.",
        "You can reach me directly on ext. 204 during the day.| Leave a message after six.",
        "The bill covers power, water, etc. for two months.| Rent is billed separately.",
        "The policy you hold is with Acme Inc.| They will call you tomorrow.",
    ],
    "email, web, version": [
        "Please write to care.team@example.com with a photo.| We reply within a day.",
        "I will send it to meera.k.iyer@mail.example.org in a minute.| Please check the spam folder.",
        "You can pay at www.example.com/pay whenever you like.| It takes about a minute.",
        "The app update is version 4.2.1 and it is free.| Shall I send you the link?",
        "Open the file called bill.pdf in that email.| The total is on page two.",
        "The answers are at help.example.net/faq for everyone.| You do not need to log in.",
    ],
    "decimals": [
        "The nearest branch is 2.5 km from your place.| It is open until seven.",
        "Your interest rate goes up to 12.75 percent from April.| The old rate ends in March.",
        "Your credit score went from 7.5 to 8.2 after the update.| That is a good jump.",
        "The parcel weighs about .5 kg with the box.| Delivery is free under one kilo.",
        "Your temperature reading was 98.6 in the morning.| That is completely normal.",
        "The last meter reading I have is 4521.| Can you check it for me?",
    ],
    "lists": [
        "You can pick one of these options now.| 1. Pay the full bill today.| 2. Pay half of it on Monday.",
        "Here is what I can do for you today.|\n1. Move the booking to Monday.|\n2. Cancel it and refund you.",
        "I need three things from you first.|\n1) Your full name please.|\n2) Your date of birth.|\n3) The order number.",
        "These are the plans we have right now:|\n- Basic at 299 a month|\n- Family at 499 a month",
        "Press 1 for billing, 2 for repairs or 3 for sales.| You can also say it out loud.",
        "Let us restart the router together.| Step 1. Switch it off at the wall.| Step 2. Wait for one minute.",
    ],
    "plain English": [
        "Thanks for calling, how can I help you today?| I can check a bill or a booking.",
        "Great, that went through without any trouble!| You will get a text shortly.",
        "Let me have a look at that for you...| Okay, I can see the order now.",
        "The message on the screen says \"Payment failed.\"| I can try it again for you.",
        "I have cancelled the old order for you.| 3 items will come back to your cart.",
        "Is that the blue one or the black one?!| I just want to be sure.",
    ],
    "Hindi": [
        "आपका बिल चार हज़ार पाँच सौ रुपये का है।| क्या आप अभी भुगतान करना चाहेंगे?",
        "आपका भुगतान हमें मिल गया है।|रसीद आपको मैसेज पर मिलेगी।",
        "आपका ऑर्डर आज शाम तक पहुँच जाएगा.| डिलीवरी से पहले कॉल आएगी.",
        "आपका अपॉइंटमेंट कल सुबह डॉ. शर्मा के साथ है।| कृपया दस मिनट पहले आएँ।",
        "यह खाता हमारे रिकॉर्ड में श्री. वर्मा के नाम पर है।| क्या मैं उन्हीं से बात कर रही हूँ?",
        "इस महीने का कुल बकाया रु. 4500 है।| क्या मैं पेमेंट लिंक भेज दूँ?",
    ],
    "Hinglish": [
        "Is mahine ka aapka total bill Rs. 4,500 hai.| Kya main payment link bhej doon?",
        "Aapki booking kal subah Dr. Mehta ke saath hai.| Please time par aa jaiye.",
        "Yeh account hamare record mein Shri. Gupta ji ke naam par hai.| Kya aap wahi hain ji?",
        "Main aapko payment link bhej rahi hoon।| Ek minute rukiye please.",
        "Aapka order आज शाम को deliver होगा।| Kya address same rahega?",
        "Technician kal subah 11 a.m. tak aa jayega ghar par.| Please gate khula rakhna.",
    ],
}


# Written after the first run and before tuning phone_splitter_guard.py. After seeing the results
# on it I only made the guard's word list stricter. Used by --heldout.
HELD_OUT = {
    "money": [
        "The late fee this time is only Rs. 200 on your card.| Shall I waive it for you?",
        "You have already paid INR. 7,350 towards the loan.| Two more payments are left.",
        "We can settle the whole thing at Rs. 18,000 flat.| That is our final number.",
    ],
    "time": [
        "The doctor sees patients till 1 p.m. on Saturdays.| Would you like the last slot?",
        "Your flight now leaves at 6.45 a.m. Tuesday from gate four.| Please arrive early.",
        "The delivery window closes at 9 p.m.| After that it moves to the next day.",
    ],
    "titles": [
        "You will be meeting Prof. Banerjee in the main hall.| He knows about your request.",
        "The flat is registered to Late. Mohan Lal in our books.| Are you his family?",
        "Please hand the keys to Sgt. Thomas at the front gate.| He is there until six.",
    ],
    "initials": [
        "I am calling about the policy of V. S. Pillai from last year.| Is he at home now?",
        "The new manager for your account is Anita B. Desai from today.| She will say hello soon.",
        "This line is registered to P.K. Nair at the moment.| Should I update the name?",
    ],
    "address": [
        "Your parcel is at the depot on Station Rd. Block C today.| It closes at eight.",
        "The new clinic is in Shanti Soc. Lane 4 near the temple.| Look for the blue board.",
        "We have the old address, H. No. 118 near the lake.| Has it changed since then?",
    ],
    "short forms": [
        "The warranty is with Bright Homes Ltd. until next June.| Keep the bill safe.",
        "The room is for two people max.| Extra beds cost more.| Do you need one tonight?",
        "The wait right now is about 15 min. for a new table.| Would you like to hold?",
    ],
    "email, web, version": [
        "The receipt went to anil.das@example.org just now.| Do you see it there?",
        "Please open pay.example.com on your phone.| Then type in the code.",
        "You are still on version 10.3 of the app.| The new one fixes this problem.",
    ],
    "decimals": [
        "The tank is at 0.5 of a litre right now.| Please fill it before you start.",
        "Your plan gives you 1.5 GB every single day.| It resets at midnight.",
        "Your balance in points is exactly 310.| They expire at the end of March.",
    ],
    "lists": [
        "There are two ways to do this today.| 1. I send you a link.| 2. You visit the branch in person.",
        "Your order has these things in it:|\n1. Two large pizzas.|\n2. One bottle of water.",
        "We can do this in two parts then.| Option 1. Pay it all this week.| Option 2. Split it over two months.",
    ],
    "plain English": [
        "Sorry about that, the line dropped for a second.| Where were we in the form?",
        "Could you spell your last name for me, please?| Take all the time you need.",
        "Wow, you have been with us for ten years!| Thank you so much for that.",
    ],
    "Hindi": [
        "आपकी मुलाकात परसों शाम प्रो. जोशी से होगी।| क्या यह समय आपके लिए ठीक है?",
        "आपके खाते में आज सुबह रु. 1200 जमा हुए हैं।| क्या आप रसीद चाहते हैं?",
        "आपकी शिकायत हमने इंजी. राठौर को दे दी है।| वे आपको कल फ़ोन करेंगे।",
    ],
    "Hinglish": [
        "Aapke account mein kal shaam Rs. 1,200 aaye hain.| Kya aapko receipt chahiye abhi?",
        "Aapka naya address B. No. 14 likha hua hai yahan.| Kya yeh bilkul sahi hai?",
        "Kal ki meeting Smt. Rathore ji ke ghar par hogi।| Aap kitne baje aa sakte hain?",
    ],
}


# ---- splitters. Each takes the list of text pieces and returns [(chunk, characters fed so far)].

def livekit(make_tokenizer, transforms=True):
    """transforms=True is what AgentSession does by default: a Markdown filter and an emoji
    filter sit in front of the TTS, and the Markdown one re-cuts the tokens at spaces."""
    async def run(pieces):
        from livekit.agents.voice.transcription.filters import filter_emoji, filter_markdown
        out, fed, stream = [], 0, make_tokenizer().stream()

        async def tokens():
            nonlocal fed
            for piece in pieces:
                fed += len(piece)
                yield piece
            fed = None                   # from here on it's the flush at the end of the reply

        async def read():
            async for event in stream:
                out.append((event.token, fed))

        reader = asyncio.create_task(read())
        async for piece in filter_emoji(filter_markdown(tokens())) if transforms else tokens():
            stream.push_text(piece)
            for _ in range(3):
                await asyncio.sleep(0)
        stream.end_input()
        await reader
        return out
    return run


def openai_voice(make_splitter):
    async def run(pieces):               # same loop as StreamedAudioResult._add_text
        out, fed, buffer, split = [], 0, "", make_splitter()
        for piece in pieces:
            fed += len(piece)
            ready, buffer = split(buffer + piece)
            if ready:
                out.append((ready, fed))
        return out + ([(buffer, None)] if buffer else [])
    return run


# match_endofsentence and the lookahead below follow pipecat 1.19.0, utils/string.py and
# utils/text/simple_text_aggregator.py, shortened: no Markdown emphasis, no tags.
# Their licence covers this part:
#
# BSD 2-Clause License
#
# Copyright (c) 2024–2026, Daily
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice, this
#    list of conditions and the following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
LATIN = set(".!?;\u2026")
OTHER = set("\u3002\uff1f\uff01\uff1b\uff0e\uff61\u0964\u0965\u061f\u061b\u06d4")   # of a longer list
QUOTED_WORD_END = re.compile(r"(?<!\w)([\"'\u201c\u2018\u00ab\u2039\u201e\u201f\u300c\u300e]+)[\w.]+\.$")
LIST_MARKER = re.compile(r"(?m)^[ \t]*\d+\.(?=[ \t])")


def sentencex_split(text, language):
    from sentencex import segment
    sentences, pending = [], ""
    for span in segment(language, text):
        pending += span
        if span.strip():
            sentences.append(pending.rstrip())
            pending = pending[len(sentences[-1]):]
    return sentences


def match_endofsentence(text, *, language="en"):
    text = text.rstrip()
    if not text:
        return 0
    probe = LIST_MARKER.sub(lambda m: " " * len(m[0]), text)
    sentences = sentencex_split(probe, language)
    if not sentences:
        return 0
    if len(sentences) > 1 and (quote := QUOTED_WORD_END.search(sentences[0])):
        a, b = quote.span(1)
        probe = probe[:a] + " " * (b - a) + probe[b:]
        sentences = sentencex_split(probe, language)
    if len(sentences) > 1:
        return len(sentences[0])
    if sentences[0] == probe:
        if text[-1] in LATIN | OTHER:
            return len(text)
        return next((i + 1 for i, ch in enumerate(text) if ch in OTHER), 0)
    return 0


def pipecat(language, wrap=lambda match: match):
    match = wrap(match_endofsentence)

    async def run(pieces):
        out, fed, buffer, state = [], 0, "", "idle"
        for char in "".join(pieces):     # it works character by character whatever you feed it
            buffer, fed = buffer + char, fed + 1
            punctuation, check = char in LATIN | OTHER, False
            if state == "first character" and not char.isspace() and not punctuation:
                state, check = ("in word" if char.isalnum() else "before word"), True
            elif state == "before word" and char.isalnum():
                state = "in word"
            elif state == "in word" and (char.isspace() or punctuation):
                state, check = "idle", True
            if check:
                end = match(buffer[:-1] if punctuation else buffer, language=language)
                if end:
                    out.append((buffer[:end], fed))
                    buffer, state = buffer[end:], "idle"
            if punctuation:
                state = "first character"
        return out + ([(buffer, None)] if buffer else [])
    return run


def splitters():
    """Name, how to run it, and whether it's a default somewhere or an extra."""
    try:
        import phone_splitter_guard as guard
    except ImportError:
        guard = None
    try:
        from livekit.agents import tokenize as tk
        yield "LiveKit basic", livekit(tk.basic.SentenceTokenizer)
        yield "LiveKit blingfire", livekit(lambda: tk.blingfire.SentenceTokenizer(retain_format=True))
        yield "LiveKit blingfire, no filters", livekit(
            lambda: tk.blingfire.SentenceTokenizer(retain_format=True), transforms=False)
        if guard:
            yield "LiveKit blingfire + guard", livekit(guard.livekit_tokenizer)
    except ImportError:
        tk = None
        print("skipped: livekit-agents")
    try:
        from agents.voice import TTSModelSettings
        yield "OpenAI Agents voice", openai_voice(lambda: TTSModelSettings().text_splitter)
        if guard:
            yield "OpenAI Agents voice + guard", openai_voice(guard.openai_splitter)
    except ImportError:
        print("skipped: openai-agents[voice]")
    try:
        import sentencex  # noqa: F401
        yield "Pipecat logic, en", pipecat("en")
        yield "Pipecat logic, hi", pipecat("hi")
        if guard:
            yield "Pipecat logic, en + guard", pipecat("en", guard.guard_match)
            yield "Pipecat logic, hi + guard", pipecat("hi", guard.guard_match)
    except ImportError:
        print("skipped: sentencex")
    try:
        import pysbd
        for code in ("en", "hi") if tk else ():
            segment = pysbd.Segmenter(language=code, clean=False).segment
            yield f"pySBD {code}, LiveKit stream", livekit(
                lambda segment=segment: _Pysbd(tk, segment))
    except ImportError:
        print("skipped: pysbd")


class _Pysbd:
    def __init__(self, tk, segment):
        self.tk, self.segment = tk, segment

    def stream(self):
        return self.tk.BufferedSentenceStream(tokenizer=self.segment, min_token_len=20, min_ctx_len=10)


# ---- scoring

def cut_points(chunks, text):
    """Position in `text` where each chunk ends, ignoring spaces. Allows for dropped characters."""
    at, cuts = 0, []
    for chunk, fed in chunks:
        for char in "".join(chunk.split()):
            found = text.find(char, at)
            if found < 0:
                raise ValueError(f"{chunk!r} is not in {text!r}")
            at = found + 1
        cuts.append((at, fed))
    return cuts[:-1]                     # the last chunk ends where the reply ends


def feed(text, how):
    if how == "token":
        import tiktoken
        decode = codecs.getincrementaldecoder("utf-8")().decode     # a token can be half a letter
        encoding = tiktoken.get_encoding("o200k_base")
        pieces = [decode(encoding.decode_single_token_bytes(t)) for t in encoding.encode(text)]
        return [p for p in pieces if p]
    if how == "whole":
        return [text]
    return re.findall(r"\s*\S+", text) if how == "word" else list(text)


async def score(run, labelled, how):
    text = labelled.replace("|", "")
    right, seen = set(), 0
    for char in labelled:
        if char == "|":
            right.add(seen)
        else:
            seen += 1
    chunks = await run(feed(text, how))
    cuts = cut_points(chunks, text)
    wrong = [at for at, _ in cuts if at not in right]
    missed = sorted(right - {at for at, _ in cuts})
    waits = [fed - at for at, fed in cuts if at in right and fed is not None]
    kept = "".join("".join(c for c, _ in chunks).split()) == "".join(text.split())
    return wrong, missed, waits, kept, chunks


async def main():
    args = argparse.ArgumentParser()
    args.add_argument("--chunk", choices=["token", "char", "word", "whole"], default="token")
    args.add_argument("--heldout", action="store_true")
    args.add_argument("--failures", action="store_true")
    args = args.parse_args()
    data = HELD_OUT if args.heldout else SENTENCES
    # your own lines: "end. |Next" and a "|" after the last sentence are fine too
    data = {g: [re.sub(r"(\s+)\|", r"|\1", s).rstrip("| \n") for s in v] for g, v in data.items()}
    total = sum(map(len, data.values()))
    ends = sum(s.count("|") for group in data.values() for s in group)
    print(f"{total} replies, {ends} sentence ends inside them, fed by {args.chunk}\n")
    matrix = {}
    print(f"{'splitter':<34}{'clean':>6}{'wrong':>7}{'missed':>8}{'wait: median':>14}{'max':>5}")
    for name, run in splitters():
        wrong_all = missed_all = clean = 0
        waits_all, notes = [], []
        for group, items in data.items():
            failed = 0
            for labelled in items:
                wrong, missed, waits, kept, chunks = await score(run, labelled, args.chunk)
                wrong_all, missed_all = wrong_all + len(wrong), missed_all + len(missed)
                waits_all += waits
                clean += not wrong and not missed
                failed += bool(wrong)
                if wrong or missed or not kept:
                    tag = "wrong" if wrong else "missed" if missed else "ok"
                    notes.append(f"    {tag:<7}" + " | ".join(c.strip() for c, _ in chunks).replace("\n", "/")
                                 + ("" if kept else "   [text changed]"))
            matrix.setdefault(group, []).append(failed)
        wait = f"{statistics.median(waits_all):>14g}{max(waits_all):>5}" if waits_all else f"{'-':>14}{'-':>5}"
        print(f"{name:<34}{clean:>6}{wrong_all:>7}{missed_all:>8}{wait}")
        if args.failures:
            print("\n".join(notes))
    sizes = set(map(len, data.values()))
    each = f", out of {min(sizes)}" if len(sizes) == 1 else ""
    print(f"\nReplies with at least one wrong cut{each}, columns in the order above")
    for group, row in matrix.items():
        print(f"{group:<22}" + "".join(f"{n or '.':>4}" for n in row))


asyncio.run(main())
