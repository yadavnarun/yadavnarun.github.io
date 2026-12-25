---
name: 90% on my test set, half on new files
kind: Experiment
short: On my test set the new extractor crushed the old one. On files neither had seen, they tied. How test sets wear out.
metaTitle: Document Extraction Accuracy: Why Test Sets Wear Out
metaDesc: My extractor hit 90% recall on its test set and about half on fresh documents. Why test sets wear out and how many values to check.
h1: My extractor scored 90%. On documents it had never seen, about half
published: 2026-12-23
updated: 2026-12-23
order: 10
group: Engineering
services: llm-application-development, ai-automation
related: how-many-eval-runs, pydantic-dict-field-empty-structured-output, search-that-says-nothing, ai-agent-test-cases, ai-misreads-small-print-scanned-invoice-dpi-after-resizing, 98-percent-field-accuracy-how-many-documents-need-review
---

A test set is used up the moment you fix an error you saw in it. After that it measures how well you fixed those files. My extractor found about 90% of the values in the files I built it on and about half in files it had never seen. Keep a second set you haven't opened, score it once, and expect the lower number.

## One number per document

The job sounds small. Take a slide deck as a PDF and find one figure in it. In practice it's in a table, or a bar chart, or a sentence, and next to it there's the same figure for one division, which is wrong.

I started with rules: rebuild the lines from the PDF, collect candidates several ways, tag each one (whole company, division, subsidiary), pick a winner. No model. Then I set a gate before writing any of it: **at least 85% recall and precision on a checked sample, or no big run**.

I already had an older, simpler version, so it went through the same two sets.

^ Values found, rounded. Two sets of the same size, about 20 values in each
| | Set A, the one I fixed errors on | Set B, never opened |
|---|---|---|
| Old version | a third | half |
| New version, first try | 70% | not run |
| New version, after fixing what I saw | **90%** | **half** |

Read the left column and I'd nearly tripled the score. Read the right one and I'd done nothing.

Could set B just be harder? That's the first thing to ask, and it's why the old version matters. It did no worse on set B than on set A, so nothing says set B was harder. (It found a few more there. With samples this small that part can be luck.) The drop from 90% to half is too big for luck: p is about 0.01.

So keep an old version around and score it on everything. Without that row I couldn't tell "my test set wore out" from "these files are harder".

## Why it happens so fast

Documents come in layouts. A few are common, and there's a long tail you'll see once each. Every error you fix is one layout. The common ones carry over to new files. The rare ones only exist in your test set.

I simulated just that: 400 layouts, a few common, most rare. The extractor starts at 60%. Each round, you look at your 60 test files and fix half of the layouts that still fail.

```bars Score after five rounds of fixing the errors you can see
On your 60 test files | 99 | 99%
On fresh documents | 80 | 80%
```

^ gate-power.py, average of 4,000 runs
| Round | Your test files | Fresh documents |
|---|---|---|
| 0 | 60% | 60% |
| 1 | 85% | 75% |
| 2 | 93% | 78% |
| 5 | 99% | 80% |

The shape comes from what I put in: a few common layouts, and fixes that never break anything. My real result was worse than this.

The first round is worth it. After that, fresh documents barely improve. Machine learning people call this overfitting to the holdout. It doesn't even need you to read the errors. [A NeurIPS paper from this year](https://arxiv.org/abs/2605.05973) shows that if you try many versions on one test set and keep the best, its score is already too high. And there's [a clever fix from 2015](https://research.google/blog/the-reusable-holdout-preserving-validity-in-adaptive-data-analysis/) for reusing one set safely. For documents the simple fix is better: get more documents.

A caution, because this gets quoted wrong a lot. When people rebuilt ImageNet's test set, scores dropped 11 to 14%, and [the authors found](https://arxiv.org/abs/1902.10811) that reuse of the old set was *not* the reason. They thought the new images were a bit harder. [A follow-up](https://arxiv.org/abs/2005.09619) traced most of the drop to noise in how the new set was put together. So "every benchmark is overfitted" isn't what they found. My guess at the difference: nobody was reading those test images one by one and fixing the errors. I was.

## Your gate leaks too

"Ship at 85%" sounds strict. With a small sample it lets a lot of bad extractors through:

^ How often a gate at 85% makes the wrong call
| Checked values | Truly 75%, passes anyway | Truly 80%, passes anyway | Truly 90%, gets rejected |
|---|---|---|---|
| 20 | 23% | 41% | 13% |
| 50 | 5% | 19% | 12% |
| 100 | 1% | 13% | 4% |
| 200 | under 0.1% | 4% | 1% |

Count values, not files. My sets had about one value for every three files, because most of them don't state the figure. Write the range next to the score: 27 of 30 is "somewhere between 74% and 97%".

The rule I'd want is "ship only if the low end of the range clears 85%". That one's expensive when you're close to the line:

^ Values to check for an 80% chance that the low end clears 85%
| Your true score | Values |
|---|---|
| 90% | about 380 |
| 92% | about 180 |
| 95% | about 85 |
| 98% | about 45 |

So with 100 values you can use that rule if you're really around 95%. If you're around 90%, use the plain gate and know what it lets through, or label a lot more.

**Count your attempts too.** Fail the gate, get fresh documents, try again: that sounds clean, and it leaks. An extractor that's truly at 80% passes a plain 85% gate on 100 values 13% of the time. Give it five tries on five fresh sets and it gets through at least once half the time. Write down every attempt and report how many there were.

## What did better in the end

I gave up on rules for the reading part and kept them for everything around it.

```diagram One model call, code on both sides
 PDF ──► code picks up to 4 likely pages
              │
              ▼
         model reads them, returns:
         value as written, unit, scope, page, exact quote
              │
              ▼
 code: is the quote really on that page?      no ──► reject
 code: are the digits inside the quote?       no ──► reject
 code: convert units, apply "whole company"   no ──► reject
              │
              ▼
          one number
```

- **The model only reads the value.** Units, scope and what counts are code.
- **Check the quote against the text you sent.** A [December 2026 paper](https://arxiv.org/abs/2612.09958) did this for 33,372 quotes from ten models. 80% matched exactly, and 97% after fixing spaces, dashes and capitals. When they compared another pipeline's quotes with a *fresh parse* of the same filings, only 37% matched exactly. So keep the text the model saw, and clean up before you reject.
- **A real quote can still be the wrong one.** It proves the words are on the page. It doesn't prove the number is for the whole company and not one division, which is the main trap in this job. In [a medical test](https://arxiv.org/abs/2609.15964), one model gave word-for-word quotes for 98% of its claims, and the quotes fully backed up only 37% of them. That's why scope gets its own check.
- **Freeze before you score.** I hashed the prompt, picked a third set of decks that overlapped with nothing, and hashed the answers before the first model call.

On that third set, about 25 values, it got every one right. That clears the recall half of my gate. Now apply the rest of this article to that number:

- A clean sweep of 25 still fits a true score of about 87%.
- I didn't run the old version on this set, which breaks my own rule. So these files could have been easier.
- The labels were made by a coding agent from the same model family as the extractor, so the two could share a blind spot. That's a real effect: [across more than 350 models](https://arxiv.org/abs/2506.07962), when two models are both wrong they often pick the same wrong answer, and it's worse for models from the same company. A person has to check a random part of the labels before I'd quote that score anywhere.
- A couple of image-only charts were counted as "not stated". Count them as misses and the sweep isn't clean any more.
- I didn't count the opposite mistake: how often it makes up a number when the document doesn't have one. That's the precision half of the gate, so strictly speaking it never passed. Most documents don't state the figure, so that needs its own line in the table.

It looks a lot better than the rules did. How good it really is, I can't say until those five are fixed.

## If the job runs for days, it hands you fresh samples

I had a second extractor pulling facts out of long transcripts, running nonstop. Whatever it produced since yesterday is a sample nobody has looked at:

1. Freeze the rules.
2. Wait until there are 40 new results, take at most 3 per document.
3. Check them. Also check 15 that the filter threw away, or you'll never see what you're losing.
4. Write down the score. That's the real one.
5. Now read the errors and fix the rules. This batch is burnt, the next one is fresh.

Forty is enough to spot new kinds of mistakes. It's not enough for a gate, so for that pool the batches scored under the same rules until you have 100.

Four versions of the rules, four fresh batches of a bit over 40 results, and precision stayed between 75 and 85% the whole time. If I'd scored each version on the batch it was fixed on, I'd have seen a nice climbing line.

At this size I'd miss even a real 15-point gain about half the time, so maybe there was one. But every batch had new kinds of mistakes: a fact that used to be true, the right relation between the wrong two parties, a guess read as a statement.

Then I added a second model pass that looks at each result with its sentence and says keep or drop. The next batch came in a bit over 90%. One batch, so that could still be luck, but others have measured the same thing. It has a price: it works by throwing results out, and some good ones go with the bad. [A team doing this on 293,000 SEC filings](https://arxiv.org/abs/2607.08346) went from 73% precision to 93% by keeping 55% of the results. By my sums that costs about three in ten of the good ones. They also found that a separate second pass works, and asking the model to rate itself while it extracts doesn't: it gives itself top marks. Measure what you lose, or you'll only see the half that looks nice.

## The lesson that cost the most

That second dataset was good in the end. Then I tested whether it was useful for what I wanted, and it wasn't. I stopped less than halfway through. I should've tried the idea on the first few hundred documents, bad extraction and all, before putting all that work into making it accurate.

## Do this on yours

1. Three piles of files: one to build on, one to score once, one in a drawer.
2. Decide the gate and the number of checked values before you start.
3. Score an old version on every pile too. It tells you whether the files got harder.
4. Report the score from the pile you haven't opened, with the range.
5. When you've used it, it joins the first pile. Go get another one.
6. Have a person check part of the labels, and write down who labelled what.

[gate-power.py](/notes/gate-power.py) prints the simulation and the gate table for your own numbers.

## Quick answers

### How many documents do I need to label?

Enough to get 100 values, for a plain gate around 85%. If only a third of your documents contain the thing, that's 300 documents. If your true score is close to the gate, 100 won't settle it.

### Can't I just use cross-validation?

It helps when a program does the fitting. If you're the one reading errors and changing rules, you can't unsee a file. A coding agent can, if you start it fresh for each split and don't let it see the other files. I haven't tried that yet.

### Can a language model make the labels?

As a first draft, yes. Then check a *random* part by hand and use it to correct the score, not only to feel better: if the model's labels are 4 points too generous on the part you checked, take about 4 points off the whole thing. The proper version is called [prediction-powered inference](https://arxiv.org/abs/2606.05308). In one test it made the error bars about 20% smaller than using the hand-made labels alone.

## Sources

- [The reusable holdout, Google Research blog on Dwork et al., 2015](https://research.google/blog/the-reusable-holdout-preserving-validity-in-adaptive-data-analysis/)
- [Recht et al., Do ImageNet Classifiers Generalize to ImageNet?, 2019](https://arxiv.org/abs/1902.10811)
- [Engstrom et al., Identifying Statistical Bias in Dataset Replication, 2020](https://arxiv.org/abs/2005.09619)
- [Correcting the Winner's Curse in Adaptive Benchmarking, NeurIPS 2026](https://arxiv.org/abs/2605.05973)
- [Gun and Liang, exact quote extraction, 2026](https://arxiv.org/abs/2612.09958)
- [Verifiable by Construction: clinical claims and verbatim quotes, 2026](https://arxiv.org/abs/2609.15964)
- [Correlated Errors in Large Language Models, ICML 2025](https://arxiv.org/abs/2506.07962)
