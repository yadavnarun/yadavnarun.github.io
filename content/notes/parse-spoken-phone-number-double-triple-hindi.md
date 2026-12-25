---
name: Spoken digits to a phone number
kind: Tool
short: One Python file that reads "oh double seven" and "शून्य डबल सात" out of a transcript, and asks again when it can't be sure. With 96 test phrases as a CSV.
metaTitle: Parse Spoken Phone Numbers: Double, Triple, Hindi (Python)
metaDesc: Turn "oh double seven triple zero" or its Hindi version into a phone number. One stdlib Python parser, 96 test phrases and a read-back script.
h1: Turning "oh double seven" into a phone number, in English and Hindi
published: 2026-12-25
updated: 2026-12-25
order: 28
group: Engineering
services: voice-ai-agents, ai-automation
related: hindi-text-breaks-python-search-libraries, next-friday-date-parser-test, ai-voice-agent-card-payments, voice-agent-tts-text-filter-removes-words, mask-customer-data-before-llm-what-gets-through, ai-phone-agent-last-four-digits-identify-caller, ai-booking-agent-wrong-hour-timezone-clock-change, ai-phone-agent-duplicate-contacts-crm-phone-number-match
---

Work out every number the words could mean, keep the ones that match a real phone number pattern, and accept only if exactly one is left. Otherwise ask again. [spoken_phone_number.py](/notes/spoken_phone_number.py) does that for English and Hindi, in Devanagari or Latin script, with only the standard library. On 48 phrases I held back while building it, it read 35 of 37 numbers and asked again on the other two. Even then, read the number back.

```text it in action
$ python3 spoken_phone_number.py UK "oh double seven double oh nine hundred one two three"
Result(status='ok', number='07700900123', reason='', inferred=True)
Let me check that carefully. I have zero seven seven zero zero, nine zero zero, one two three. Is every digit right?
```

`inferred=True` means the words had more than one reading and only one fit. "Nine hundred one two three" is 900123, or 901 then 23.

## What it got right, next to the usual options

The regex is the quick version many of us would write: ten English digit words plus "oh", then double and triple. compromise is a JavaScript language library that turns number words into numerals. Every tool's output went through the same finder and the same phone number pattern, so nobody lost points for spaces.

^ Phrases handled correctly, out of 96 made-up ones. For the last row, correct means giving no number. compromise 14.22.0, Python 3.15, Node 24, 25 December 2026.
| Kind of phrase | Phrases | compromise | Digits already in the text | Short regex | This parser |
|---|---|---|---|---|---|
| Plain digit words | 8 | 3 | 0 | 8 | 8 |
| Double or triple | 13 | 0 | 0 | 10 | 13 |
| Tens, hundreds, thousands | 13 | 0 | 0 | 0 | 12 |
| Words mixed with numerals | 11 | 4 | 4 | 9 | 11 |
| Hindi in Devanagari | 13 | 1 | 1 | 1 | 13 |
| Hindi in Latin script | 9 | 0 | 0 | 0 | 9 |
| Chatter around the number | 9 | 1 | 1 | 6 | 8 |
| Should ask again | 20 | 20 | 20 | 15 | 19 |

compromise isn't built for phone numbers, so read its column as "what you get if you reach for a general library". It doesn't know "oh" or "double", and it adds things up: "eight hundred five fifty five" became 1355.

The regex gave a number on five phrases that should have been a question. It ignored "no sorry, four eight" at the end, for example. One of the five only lost an extension, which you may not mind.

## Don't trust my 96 phrases too much

They're made up, not call recordings. No speech engine was involved, and the parser was written to pass half of them. So I split them:

^ The two halves. I wrote and hashed both before the first line of the parser, and didn't open the held-back half until the other one passed.
| Set | Numbers read | Asked, but it was readable | Rightly asked | Wrong number |
|---|---|---|---|---|
| Built against | 39 of 39 | 0 | 8 of 9 | 1 |
| Held back | 35 of 37 | 2 | 11 of 11 | 0 |

Since seeing the held-back score I've made one change to the parsing: more than 40 number words in a row now gets a question, because a long enough string of "one thousand two hundred three" froze it. The longest run in the CSV is 13 words, so the scores didn't move. Both halves come from the same head though, so this shows the logic holds together. It says nothing about accuracy on your calls. For that, [pull phrases from your own transcripts](/notes/ai-agent-test-cases) and add them to the CSV.

The three misses:

- **"after nine two one two five five five oh one four"** came back as a number, and it's wrong. A digit is missing at the end, and the "nine" from "after nine" filled the gap. Nothing in the text gives it away. Only the read-back catches this one.
- **"nine sixty five hundred"** can be 9, 60, 500. The parser reads "sixty five hundred" as 6500, ends up one digit short, and asks.
- **"I'm free from two to four, ring..."** looks like 2, 2, 4, three stray digits. It asks.

## The rules it follows

```diagram From words to one number, or a question
 "it's for two one two triple five oh one forty seven"
        │
        ▼
 cut into runs of number words      "it's" ends a run, "um" doesn't
        │
        ▼
 list every reading of each run     42125550147
        │
        ▼
 keep what matches the plan         none, too long
        │
        ▼
 drop an edge word like "for"       2125550147
        │
        ▼
 exactly one left?  ── no ──►  ask again
        │ yes
        ▼
 read it back, digit by digit
```

- **Double and triple take one digit.** "Double seven" is 77. "Double twenty three" gets a question. So does "double 77", because the speech engine may have expanded it already.
- **Hundreds stay open.** "Nine hundred one" is 901 or 900 and 1, and both are kept until the end. "Twenty five" is always 25.
- **Some digits are ordinary words.** "For", "to" and "oh" count as digits inside a number and can be dropped at its edges. Hindi "do" (दो) is both "two" and "give", so "likh do zero double saat" (write down: zero...) works too.
- **Corrections it knows cancel everything.** "Sorry", "no", "actually", "नहीं", "galat" or "extension" after the first digit means ask again. I don't try to patch a number. It only knows the words on its list, though: "one two four, oops, three" keeps the 4, so add what your callers say.
- **Hindi "nau" (9) can show up as "no".** That becomes a question, never a nine.
- **Hindi needs a full table.** The numbers up to 99 each have their own word, so 25 is पच्चीस, and you can't build it from 20 and 5. The file has all of them in both scripts. I checked the Devanagari values against the tables in number-parser and hindi-normalize, and none disagreed. hindi-normalize knows 60 spellings that mine doesn't. An unknown spelling breaks the run, which usually ends in a question, so add the ones your engine writes.

If you write your own, don't split Hindi with `\w+`. Python [cuts the words at the vowel signs](/notes/hindi-text-breaks-python-search-libraries).

## The phone number pattern does most of the work

The parser needs to know what a complete number looks like. I damaged each of the 76 readable phrases by losing or repeating one word at a time, the way a bad line would:

```text python3 spoken_phone_number.py --damage spoken-phone-fixtures.csv
one word lost, with the plan: 758 phrases, 676 asked again, 64 still correct, 15 WRONG NUMBER, 3 WRONG but marked inferred
one word repeated, with the plan: 758 phrases, 640 asked again, 70 still correct, 42 WRONG but marked inferred, 6 WRONG NUMBER
one word lost, any 7 to 15 digits: 758 phrases, 560 WRONG NUMBER, 137 asked again, 61 still correct
one word repeated, any 7 to 15 digits: 758 phrases, 509 WRONG NUMBER, 196 asked again, 53 still correct
```

With a real pattern, 66 of 1,516 damaged phrases became a wrong number. With "any 7 to 15 digits", 1,069 did. If your check is only a loose length range, a lost digit can go straight into your CRM.

45 of those 66 were marked `inferred`. A repeated digit plus "nine hundred one" can land on the right length by accident. If a wrong number is expensive for you, treat `inferred` as "ask again". On my phrases that means asking on 10 numbers it had read correctly.

The patterns are one line each, so swap in yours:

```python in spoken_phone_number.py
PLANS = {
    "UK": r"(0|\+?44)[1-9]\d{9}",
    "US": r"(\+?1)?[2-9]\d\d[2-9]\d{6}",
    "IN": r"(\+?91|0)?[6-9]\d{9}",
    "ANY": r"\+?\d{7,15}",
}
```

- The UK line only accepts numbers with ten digits after the 0.
- The India line follows a [2019 TRAI paper](https://www.trai.gov.in/sites/default/files/2024-09/CP_20092019.pdf) that puts mobiles on 9, 8, 7 and parts of 6. It covers mobiles only, and **no test phrase uses it**. I didn't find an Indian range reserved for fiction, so the Hindi phrases read out UK and US test numbers.
- A pattern can't catch a swapped digit. A 5 heard as a 9 is still a perfectly good phone number.

LiveKit users: `GetPhoneNumberTask` in livekit-agents 1.9.7 checks the model's answer with `^\+?[1-9]\d{6,14}$`. I ran that step alone. It rejects 07700900123 because of the leading zero and accepts +447700900123. Its prompt covers "oh" and "plus" and doesn't mention double or triple. Use `extra_instructions` to explain double and triple and to ask for the international form.

## Read it back from the parsed digits

Build the sentence from the saved number, never from the transcript, and say single digits. "Double" is how you got here.

```python the whole loop
from spoken_phone_number import parse, read_back

YES = {"yes", "yeah", "correct", "that's right", "haan", "haan ji", "हाँ", "हां", "जी हाँ", "जी हां"}

def collect_number(say, listen, plan, tries=2):
    say("What's the best number to reach you on?")
    while True:
        heard = parse(listen(), plan)
        again = read_back(heard)
        if heard.status == "ok":
            say(again)
            if listen().lower().strip(" .!।") in YES:
                return heard.number
            again = "Okay, I've dropped that one. From the first digit, please."
        tries -= 1
        if tries < 1:
            return None  # out of tries: keypad, or a person
        say(again)
```

I ran it with typed answers:

```text a caller who changes their mind
agent:  What's the best number to reach you on?
caller: oh double seven double oh nine double oh one two three
agent:  I have zero seven seven zero zero, nine zero zero, one two three. Is every digit right?
caller: yes but the last one is four
agent:  Okay, I've dropped that one. From the first digit, please.
caller: oh double seven double oh nine double oh one two four
agent:  I have zero seven seven zero zero, nine zero zero, one two four. Is every digit right?
caller: yeah
saved:  07700900124
```

- Only a clean yes counts. "Yes but the last one is four" is a no.
- After a no, throw the whole number away. Merging a correction into old digits is one more place to guess.
- After two tries, switch to the keypad or a person.
- `read_back(heard, "hi")` says it in Hindi: "मैंने लिखा है: शून्य सात सात शून्य शून्य..."
- If callers pause between groups, wait for the whole number before parsing. Half a number just triggers "ask again".

## What other tools do, from their source

I didn't have these installed, so I read the code on 25 December 2026 and ran none of it. Only one of the nine pairs Hindi with double, and it has no triple.

^ Read at source, not run. Rows are alphabetical.
| Tool | Double and triple | "oh" as zero | Hindi number words | Worth knowing |
|---|---|---|---|---|
| [Glen Robertson's gist](https://gist.github.com/glenrobertson/0ad29536ac050d86d739214541c4701b) | yes | yes | no | Its command line keeps letters only, so numerals in the text disappear |
| [Hindi_ASR demo](https://huggingface.co/spaces/cdactvm/Hindi_ASR/blob/main/processDoubles.py) | double only | no | Devanagari | Repeats whatever word comes after डबल |
| [hindi-normalize](https://github.com/Tushar-9802/hindi-normalize/blob/main/src/hindi_normalize/numbers.py) 0.1.0 | no | no | Devanagari, up to 999 | Never adds up neighbours like दो तीन |
| [NeMo, English](https://github.com/NVIDIA/NeMo-text-processing/blob/main/nemo_text_processing/inverse_text_normalization/en/taggers/telephone.py) | yes | yes | no | Phone numbers are shaped 3-3-4 |
| [NeMo, Hindi](https://github.com/NVIDIA/NeMo-text-processing/blob/main/nemo_text_processing/inverse_text_normalization/hi/taggers/telephone.py) | no | no | Devanagari | Phone digits have to come one at a time |
| [number-parser](https://github.com/scrapinghub/number-parser) 0.3.2 | no | no | Devanagari | General numbers in five languages |
| [spokenTowritten](https://github.com/Raman-Raje/spokenTowritten/blob/master/spokenTowritten/text2digits.py) 1.1 | yes | partly | no | "oh" is added, not appended. By my trace "nine oh one" gives 10 |
| [text2digits](https://github.com/careless25/text2digits) 0.1.2 | no | yes | no | Knows lakh and crore |
| [Whisper's English normalizer](https://github.com/openai/whisper/blob/main/whisper/normalizers/english.py) | yes | yes | no | Doesn't expand "double 7", and "hundred" after a leading zero drops the zero |

## When you don't need this

If your speech engine already writes `07700 900123` for your language, keep the pattern check and the read-back and skip the parser. Look at real transcripts first, because it varies by language. Deepgram's docs say its numerals feature [leaves numbers as words in Hindi](https://developers.deepgram.com/docs/numerals), even with a multilingual model.

You could also let the LLM do it. I didn't test that. If you do, run the same pattern check on what it returns.

## Files

- [spoken_phone_number.py](/notes/spoken_phone_number.py): the parser, the read-back and both tests. Python 3.9 or newer.
- [spoken-phone-fixtures.csv](/notes/spoken-phone-fixtures.csv): 96 phrases with the expected number, or `ASK`. Numbers come from [Ofcom's drama ranges](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama) and the [555-0100 to 555-0199 block](https://cnac.ca/other_codes/555/555_line_numbers.htm) set aside for film and TV. A wrong parse can land outside those ranges, so never dial the output.

## Quick answers

### How do I convert "double seven triple zero" to digits in Python?

Turn digit words into digits first, then repeat the digit after "double" twice and after "triple" three times: 77000. That's enough for clean English. For "nine hundred", corrections, Hindi or missing digits, use a parser that keeps every reading and checks them against a phone number pattern.

### What does "nine hundred one two three" mean in a phone number?

It could be 900123, or 901 followed by 23. The words alone don't tell you. If only one of them gives a complete number, use that one and read it back slowly. If both or neither do, ask the caller again.

## Sources

- [Ofcom: telephone numbers for use in TV and radio drama](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama)
- [Canadian Numbering Administrator: 555 line numbers](https://cnac.ca/other_codes/555/555_line_numbers.htm)
- [TRAI consultation paper on numbering resources, 20 September 2019](https://www.trai.gov.in/sites/default/files/2024-09/CP_20092019.pdf)
- [Deepgram docs: numerals](https://developers.deepgram.com/docs/numerals)
- [LiveKit docs: GetPhoneNumberTask](https://docs.livekit.io/agents/prebuilt/tasks/get-phone-number/)
- [compromise on GitHub](https://github.com/spencermountain/compromise)
- [Whisper: English text normalizer](https://github.com/openai/whisper/blob/main/whisper/normalizers/english.py)
- [NeMo text processing: Hindi telephone grammar](https://github.com/NVIDIA/NeMo-text-processing/blob/main/nemo_text_processing/inverse_text_normalization/hi/taggers/telephone.py)
