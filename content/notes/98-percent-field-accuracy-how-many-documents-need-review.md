---
name: What 98% extraction accuracy means per document
kind: Method
short: With 20 fields at 98%, anywhere from 2 to 40 of every 100 documents contain a mistake. The exact range, seven measured systems, and the number to ask for instead.
metaTitle: 98% Extraction Accuracy: How Many Documents Need Review?
metaDesc: Between 2 and 40 in every 100 have a mistake, at 20 fields each. The exact range, seven measured systems, what to ask and how many documents to check.
h1: The vendor says 98% extraction accuracy. How many documents still need a person?
published: 2026-12-26
updated: 2026-12-26
order: 85
group: Engineering
services: ai-automation, llm-application-development
related: extraction-accuracy-fresh-samples, human-checks-every-ai-answer-time-saved-mistakes-missed, ai-agent-acceptance-criteria-pass-mark-contract, ai-invoice-extraction-1-250-becomes-1-25-decimal-comma
---

At 98% per field and 20 fields per document, between 2 and 40 of every 100 documents have at least one wrong field. That one number can't narrow it down. The usual formula says 33. And those are only the documents that are wrong: if the system can't point at them, a person has to open all 100. Ask for the share of documents with zero errors instead.

## Find your row

^ Documents with at least one wrong field, per 100. Lowest possible to highest possible, with the usual formula in brackets
| Fields per document | 95% per field | 97% | 98% | 99% | 99.5% |
|---|---|---|---|---|---|
| 5 | 5 to 25 (23) | 3 to 15 (14) | 2 to 10 (10) | 1 to 5 (5) | 0.5 to 2.5 (2) |
| 10 | 5 to 50 (40) | 3 to 30 (26) | 2 to 20 (18) | 1 to 10 (10) | 0.5 to 5 (5) |
| 20 | 5 to 100 (64) | 3 to 60 (46) | **2 to 40 (33)** | 1 to 20 (18) | 0.5 to 10 (10) |
| 30 | 5 to 100 (79) | 3 to 90 (60) | 2 to 60 (45) | 1 to 30 (26) | 0.5 to 15 (14) |
| 50 | 5 to 100 (92) | 3 to 100 (78) | 2 to 100 (64) | 1 to 50 (39) | 0.5 to 25 (22) |

**Why it's a range.** Take 100 documents with 20 fields: at 98%, 40 of the 2,000 values are wrong. A bad document holds at least 1 wrong value and at most 20, so those 40 fill at most 40 documents and at least 2.

With `n` fields and accuracy `a`, the share of fully correct documents is between `max(0, 1 - n(1 - a))` and `a`. I checked that with linear programming over every right/wrong pattern up to 8 fields, and by listing every way to spread the errors over up to 6 small documents. Both ends can really happen.

The formula in brackets is `1 - a^n`. It assumes errors land independently, like coin flips, and then few documents get two. So it sits near the bad end while `n(1 - a)` is small. At 50 fields and 98% it doesn't, because the bad end is all of them.

## Where real systems land

I wanted to know which end reality prefers. [VAREX](https://arxiv.org/abs/2603.15118) is a 2026 benchmark of 1,777 one-page US government forms with about 12 scored fields each, and it publishes both numbers. I read [its scoring code](https://github.com/udibarzi/varex-bench/blob/main/evaluation/score.py) to make sure they come from the same fields. The accuracy and perfect-document columns are theirs, the rest is my arithmetic.

^ Every VAREX model above 94% in the paper, reading images. Documents with a wrong field, per 100. Alphabetical
| Model | Field accuracy | Possible range | Formula | Measured | Wrong fields per bad document |
|---|---|---|---|---|---|
| Gemini 2.5 Flash | 97.3% | 3 to 32 | 28 | **19** | 1.7 |
| Gemini 2.5 Pro | 98.0% | 2 to 24 | 21 | **17** | 1.4 |
| GPT-4o | 94.8% | 5 to 62 | 47 | **36** | 1.7 |
| Llama 4 Maverick | 95.6% | 4 to 52 | 41 | **31** | 1.7 |
| Llama 4 Scout | 94.3% | 6 to 68 | 50 | **37** | 1.8 |
| Ministral 14B | 94.8% | 5 to 62 | 47 | **34** | 1.8 |
| Qwen3-VL 8B | 96.6% | 3 to 40 | 34 | **22** | 1.9 |

All seven beat the formula. They had 65% to 81% of the bad documents it predicts, so errors do bunch up, just not that much: fewer than two wrong fields per bad document.

The last column gives you the shortcut I'd remember:

**bad documents per 100 = wrong fields per 100 documents ÷ wrong fields per bad document**

At 20 fields and 98%, that's 40 divided by something. If 1.4 to 1.9 held for you, it'd be about 21 to 29. That's a guess borrowed from clean typed forms with fewer fields, so use it to plan a test and not a team.

Two warnings about this table. The authors think about 1.5% of the fields in their answer key are off, so some "mistakes" aren't the model's. And the forms differ in length, which makes the low end of the range approximate and the formula look somewhat too gloomy even without bunching. I tried three made-up length mixes, and all seven systems still came in below it.

## One more number settles it

Ask: **what share of documents had zero wrong fields, in the same test that gave you 98%?**

```bash run it
python3 document-accuracy-range.py range --fields 20 --accuracy 98 --perfect 80
```

```text output
20 fields per document, 98.0% of fields right
  wrong fields per 100 documents     40.0
  documents with a wrong field       2.0% to 40.0%
  if errors were independent         33.2%
  documents with a wrong field, from --perfect   20.0%
  wrong fields in each of those, on average      2.00
```

Now you know that 20 in 100 are bad and that each needs about two fixes. If the vendor says 40% were perfect, the script tells you the two numbers can't come from one test. Close calls can be rounding: 97.5% rounds to 98% too, and it allows 50 bad documents in 100.

[document-accuracy-range.py](/notes/document-accuracy-range.py) is one file, plain Python, and sends nothing anywhere.

### What blank and easy fields do to the average

Say 20 fields are scored, and on a typical document some are blank and correctly left blank. If the scorer counts those as right, they lift the average.

^ The same 40 wrong fields per 100 documents, 98% reported every time
| Blank fields per document | Accuracy on fields that had something in them |
|---|---|
| 0 | 98.0% |
| 5 | 97.3% |
| 10 | 96.0% |
| 15 | 92.0% |

Easy fields do the same thing. Nineteen fields at 98.7% and one at 85% average out to 98%. But no more than 85 documents in 100 can be fully right, because every perfect document needs that one field too. So ask for accuracy per field and look at the worst one you need.

Scorers can go the other way as well. VAREX skips fields that are blank in the answer key, so a value the model invents there doesn't count against it.

My favourite fix is to ask for **wrong fields per 100 documents**, on the fields you'll use, with invented values counted as wrong. Padding the form with blanks can't improve that one.

## How many documents to check yourself

One document is one trial: perfect or not. Pick them at random from your own recent pile and use the exact binomial range.

^ Where the real share of perfect documents could be, 95% exact range (Clopper-Pearson)
| Documents checked | You see 70% perfect | 80% perfect | 90% perfect |
|---|---|---|---|
| 50 | 55% to 82% | 66% to 90% | 78% to 97% |
| 100 | 60% to 79% | 71% to 87% | 82% to 95% |
| 200 | 63% to 76% | 74% to 85% | 85% to 94% |
| 400 | 65% to 74% | 76% to 84% | 87% to 93% |

I'd start with 200. For a yes or no on the vendor's claim, decide what you'd refuse and let the script pick:

^ Smallest check where a truthful vendor fails at most 5% of the time and a bad one passes at most 5%
| Vendor claims | You'd refuse | Check | Accept if at most |
|---|---|---|---|
| 70% perfect | 60% | 248 documents | 86 have an error |
| 80% | 70% | 204 | 50 |
| 90% | 80% | 135 | 19 |

The reasoning behind pass marks like these is in [the pass mark note](/notes/ai-agent-acceptance-criteria-pass-mark-contract).

**Don't count fields as your sample size.** 200 documents with 20 fields look like 4,000 checks, and they aren't, because mistakes on one bad scan come together. I simulated 20,000 made-up tests per row, all at 98%:

^ How often a 95% range really contained the truth. Made-up data, 200 documents, 20 fields
| Wrong fields per bad document | Range from 4,000 fields | Range from 200 documents |
|---|---|---|
| 1.2, no bunching | 95.9% | 95.6% |
| 1.5 | 88.4% | 95.4% |
| 2.1 | 71.2% | 96.4% |
| 2.4 | 53.1% | 95.2% |

If you tune anything after looking at these documents, [take fresh ones](/notes/extraction-accuracy-fresh-samples) for the next score.

## What a confidence cut changes

Everything so far counts documents that are wrong. Nobody knows which ones until something flags them. Many tools give each field a confidence score. The usual setup is to send a document to a person when any of its fields is under your cut.

Here's that on **made-up data**: 1,000 documents, 20 fields, 97.9% of fields right, 277 documents with a mistake. I invented how well the scores separate right from wrong, so copy the shape and not the counts.

^ Made-up data. A document goes to a person if any field scores under the cut
| Cut | Sent to a person | Of those, nothing wrong | Wrong and not sent |
|---|---|---|---|
| 0.5 | 48 | 0 | 229 |
| 0.7 | 141 | 0 | 136 |
| 0.8 | 202 | 3 | 78 |
| 0.9 | 520 | 262 | 19 |
| 0.95 | 981 | 704 | 0 |

Going from 0.8 to 0.9 stops 59 more bad documents and sends 259 good ones along with them. **False alarms pile up per document exactly like errors do.** At 0.9 only 2.1% of the right fields score too low, but each document has 20 chances to trip. That's 36% of the good documents in the queue.

So "how many need a person" is a pair of numbers: documents sent, and wrong documents that went through. One without the other means nothing.

There's a second leak. At 0.8, 49 of the documents that were sent also had a wrong field *above* the cut. A reviewer who only looks at the highlighted fields misses those. People miss things anyway, and [how to measure that](/notes/human-checks-every-ai-answer-time-saved-mistakes-missed) is its own note.

To get this table for your vendor, put your checked sample in a CSV with `document, field, right, confidence`:

```bash try it on the made-up file first
python3 document-accuracy-range.py demo > made-up.csv
python3 document-accuracy-range.py sheet made-up.csv
```

Pick the cut on one sample, then score it on another. Even if you check 200 documents that weren't sent and find nothing wrong, up to 1.5% of everything that wasn't sent could still be bad (exact, 95% sure).

## A sentence for the contract

An engineer's draft, **not legal advice**. Change the brackets.

```text document-accuracy-clause.txt
On [204] documents picked at random by the Buyer from those received between
[dates], and not shown to the Vendor beforehand, at most [50] may contain an
error, where a document contains an error if any field in Schedule A is wrong,
missing, or filled in when the document leaves it blank; documents the system
fails to process count as containing an error; the Buyer marks the results
against the original documents; and the Vendor also reports, for the same
documents and at the confidence cut used in production, how many were sent to
a person and how many with an error were not.
```

The brackets fit "claims 80%, refuse 70%". Schedule A should list your fields and what counts as a match, like whether "Ltd" and "Limited" are the same.

## Who covers part of this already

The best page I found is [LlamaIndex's](https://www.llamaindex.ai/blog/ocr-document-processing-review-queues), from September 2026. It does the independent formula, says real results are "somewhat kinder", and explains well why flagging errors matters more than accuracy. [AppZen](https://www.appzen.com/learn/automated-invoice-capture-how-to-read-accuracy-claims) also says bunching makes the real share higher, and tells buyers to ask for the document-level number and to test on 300 to 500 of their own invoices. [FurtherAI](https://www.furtherai.com/blog/underwriting-summary-accuracy-evaluation) has the formula, the bunching and a table of sample sizes, but tells you to treat the formula as "the pessimistic bound". It isn't one: at 20 fields and 98% it says 33, and 40 can happen. All three sell software for this.

What I added: the exact range, the check against seven measured systems, the pass or fail sample sizes, and the calculator. The maths is old: the high end is [Boole's inequality](https://en.wikipedia.org/wiki/Boole%27s_inequality). I didn't see it applied to this question in the pages I opened.

## Where this is weak

- The range assumes 98% is the average over the same fields you count, on documents like yours. The vendor's test files may be cleaner.
- If your documents differ a lot in length, use the average number of fields. The high end still holds. The low end can go lower: 38 wrong fields can all sit in one 100-line invoice.
- VAREX is typed, single-page, English and synthetic values. Scans and handwriting may bunch differently.
- It treats every field as equal. A wrong bank account and a wrong fax number aren't, so you may want a separate count for the fields that move money.

## Quick answers

### Is 98% extraction accuracy good?

You can't tell from that number alone. With 20 fields per document it allows anything from 60% to 98% of documents being fully correct. Ask for the share of documents with zero errors, on documents like yours.

### Does 98% accuracy mean 2% of documents need review?

Only in the best case, where every error sits in documents that are completely wrong. With 10 fields it can be up to 20%, and with 20 fields up to 40%. If nothing flags the wrong ones, you'd have to check all of them to find them.

### How many documents should I test before I trust the vendor's number?

About 200 random ones from your own pile. If 160 of 200 are perfect, the real share is between 74% and 85%. With 50 documents and the same 80%, it's between 66% and 90%.

## Sources

- [VAREX: A Benchmark for Multi-Modal Structured Extraction from Documents, version 2, April 2026](https://arxiv.org/abs/2603.15118)
- [VAREX scoring code, read on 25 December 2026](https://github.com/udibarzi/varex-bench/blob/main/evaluation/score.py)
- [LlamaIndex: why a better extractor doesn't shrink your review queue, 16 September 2026](https://www.llamaindex.ai/blog/ocr-document-processing-review-queues)
- [AppZen: automated invoice capture and how to read an accuracy claim, updated 10 December 2026](https://www.appzen.com/learn/automated-invoice-capture-how-to-read-accuracy-claims)
- [FurtherAI: how to measure underwriting summary accuracy, 9 September 2026](https://www.furtherai.com/blog/underwriting-summary-accuracy-evaluation)
- [Boole's inequality, Wikipedia](https://en.wikipedia.org/wiki/Boole%27s_inequality)
