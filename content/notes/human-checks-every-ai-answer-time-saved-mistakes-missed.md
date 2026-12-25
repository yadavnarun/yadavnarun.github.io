---
name: A person approves every AI answer
kind: Method
short: Checking AI answers before they go out usually saves time on paper. The number to worry about is how many mistakes your checker waves through, and you can measure it.
metaTitle: Should a Human Approve Every AI Answer? Time vs Mistakes
metaDesc: Break-even checking time, wrong answers that still get sent, what false alarms cost, and how many planted mistakes you need to measure your checker.
h1: If a person approves every AI answer, does it still save time, and how many mistakes get through?
published: 2026-12-26
updated: 2026-12-26
order: 68
group: Engineering
services: ai-automation, architecture-review
related: how-many-ai-agent-conversations-to-review-each-week, agent-tool-approval-unlisted-tools-run, ai-agent-rollout-how-long-at-5-percent, ai-agent-draft-emails-but-not-send-permissions, bot-still-replies-after-human-takes-over-chat, 98-percent-field-accuracy-how-many-documents-need-review, nobody-approves-ai-agent-action-timeout-default
---

Usually yes, it saves time. Say writing an answer takes 4 minutes, 5% of AI drafts are wrong, and the checker stops 70% of those plus 5% of the good ones. If every stopped draft is rewritten from scratch, checking wins when it takes under about 3 minutes 40 seconds. But 15 wrong answers per 1,000 still go out. That 70% is my example. Measure yours with about 100 planted mistakes.

## The tables

Find your draft error rate, then read across.

^ Wrong answers that still reach customers, per 1,000 checked
| Drafts that are wrong | Checker stops 25% | Stops 50% | Stops 70% | Stops 90% |
|---|---|---|---|---|
| 1 in 100 | 7.5 | 5 | 3 | 1 |
| 1 in 50 | 15 | 10 | 6 | 2 |
| 1 in 20 | 37.5 | 25 | 15 | 5 |
| 1 in 10 | 75 | 50 | 30 | 10 |
| 1 in 5 | 150 | 100 | 60 | 20 |

^ Break-even checking time when writing takes 4 minutes. Check faster than this and you save time. Checker stops 70% of wrong drafts, every stopped draft costs 4 more minutes
| Drafts that are wrong | No good drafts stopped by mistake | 5% stopped by mistake | 10% | 20% |
|---|---|---|---|---|
| 1 in 100 | 238 s | 226 s | 215 s | 191 s |
| 1 in 20 | 232 s | 220 s | 209 s | 186 s |
| 1 in 10 | 223 s | 212 s | 202 s | 180 s |
| 1 in 5 | 206 s | 197 s | 187 s | 168 s |
| 2 in 5 | 173 s | 166 s | 158 s | 144 s |

Different writing time? The table scales. 220 seconds is 92% of 240, so if writing takes 2 minutes, break-even is 110 seconds.

**Checking time includes looking things up.** If the slow part of an answer is opening the order and reading the policy, an honest check needs the same lookups. Someone who approves in 10 seconds probably didn't do them. Short answers are where this hurts: with 1-minute answers and 1-minute checks, you lose 1.4 hours per 1,000.

## The maths in plain words

Take one average answer:

- **Time spent** = checking time + (share of drafts stopped × rewrite time)
- **Share stopped** = wrong drafts × catch rate + good drafts × false alarm rate
- **Time saved** = writing time − time spent
- **Break-even checking time** = writing time − (share stopped × rewrite time)
- **Wrong answers sent** = wrong drafts × (1 − catch rate)

[human-check-calculator.py](/notes/human-check-calculator.py) does it with your numbers. The defaults are made up. I also dealt out 400,000 simulated answers and got the same 15 wrong ones per 1,000.

```bash run it
python3 human-check-calculator.py time --write 240 --check 60 --bad 5 --catch 70 --false-alarm 5
```

```text output
Per 1,000 answers, on average
  writing them all yourself      66.7 h
  checking the AI's instead      22.2 h
  time saved                     44.5 h
  wrong drafts                   50.0
  stopped by the checker         35.0
  SENT TO CUSTOMERS WRONG        15.0
  good drafts stopped by mistake 47.5
Break-even checking time         3.7 min per answer read
Checking spent per mistake found 34.0 min
```

The last line is the real price of the safety step: 34 minutes of reading and false alarms for each mistake found, before fixing it. At 1 wrong draft in 100 it's 2.9 hours.

### The clock rewards a bad checker

^ Same queue, 1-minute checks, 1 in 20 drafts wrong, 5% of good drafts stopped by mistake. Only the catch rate changes
| Wrong drafts stopped | Time saved per 1,000 | Wrong answers sent |
|---|---|---|
| None | 46.8 h | 50 |
| 50% | 45.2 h | 25 |
| 70% | 44.5 h | 15 |
| 90% | 43.8 h | 5 |

Someone who clicks approve on everything looks like your most productive person. So never report time saved without wrong answers sent next to it.

I also left out what a sent mistake costs you later. In the 70% row, the saving is gone once each one takes about 3 hours to clean up.

### What false alarms cost

When 5% of drafts are wrong, 95% are fine, so a small false alarm rate hits a big pile. At 5% false alarms the checker stops 47.5 good drafts and 35 wrong ones per 1,000. More than half of what they stop was fine, and rewriting it costs 3.2 hours. At 10% it's 6.3 hours.

Fixing one line instead of starting over changes this a lot. With a 1-minute fix, break-even goes from 220 to 235 seconds.

## What if you only read some of them?

Everything you don't read goes out as it is. So wrong answers sent = wrong drafts × (1 − share of the mistakes in your pile × catch rate).

^ Per 1,000 answers. 4 minutes to write, 1 to check, 1 in 20 wrong, checker stops 70%, 5% false alarms
| You read | Share of mistakes in that pile | Hours spent | Wrong answers sent |
|---|---|---|---|
| All | 100% | 22.2 | 15 |
| Random half | 50% | 11.1 | 32.5 |
| Random 30% | 30% | 6.6 | 39.5 |
| Risky 30% | 70% | 7.5 | 25.5 |
| Risky 30% | 90% | 7.9 | 18.5 |
| None | 0% | 0 | 50 |

As a safety step, a random pick is weak. A good risk rule (refunds, medical questions, anything with an amount) stops far more for about a third of the hours of reading everything. You do need to know the second column, and the 70% and 90% here are invented. To find yours, read everything for a while and note which mistakes your rule would have sent to the pile.

Random picks are still the right way to find out how often your AI is wrong. That's a different job: [how many conversations to review each week](/notes/how-many-ai-agent-conversations-to-review-each-week).

## How good are people at this?

I found no measured catch rate for people approving AI support replies. **Everything below is medicine, benefits advice or visual search,** so use it as a reason to test and never as your number.

^ Measured human performance. Alphabetical. The third column says what I actually opened
| Study | What happened | What I read |
|---|---|---|
| [Dratsch and others, 2023](https://doi.org/10.1148/radiol.222176) | 27 radiologists read mammograms with a supposed AI. Very experienced ones rated 82.3% correctly when it was right, 45.5% when it was wrong. Inexperienced ones: 79.7% and 19.8% | Abstract only |
| [Fang and others, 2026](https://dx.doi.org/10.2139/ssrn.7108438) | 17 pharmacy students checked AI summaries of drug safety reports against the source. They found about 24% of the AI's own errors | [Their institute's summary](https://aiinstitute.hbs.edu/staying-in-the-drivers-seat-designing-better-human-oversight-for-ai/). It covers the August version, and a newer one came out in September. The paper's page blocked me |
| [Gosciak and others, 2026](https://arxiv.org/abs/2603.11213) | 125 caseworkers answered questions about food benefits. On the 35 questions used to compare suggestions, they got 38% right with no chatbot (these were harder than average). A wrong chatbot suggestion took 18 points off that | Results section of the preprint |
| [Lyell and others, 2017](https://doi.org/10.1186/s12911-017-0425-5) | 120 medical students, simulated prescribing. With no software help they missed the error in 49.1% of scenarios. When the software missed it too and flagged a safe drug instead: 77.8% | Full text |
| [Qazi and others, 2026](https://doi.org/10.1056/aioa2501001) | 44 doctors with 20 hours of AI training. Diagnostic score 84.9% with clean chatbot suggestions, 73.3% when half the cases had planted errors | Abstract only |
| [Wolfe and others, 2005](https://search.bwh.harvard.edu/new/pubs/WolfePrevalenceNature05.pdf) | 12 volunteers looked for tools in made-up bag scans. They missed 7% when half the scans had one, 30% when 1 in 100 did | Full text |

Two things I take from this, and for support work both are my guess. A wrong suggestion can make a person worse than no suggestion, as it did for the caseworkers. And the better your AI gets, the rarer its mistakes, which is when people in the bag study missed more. That one is disputed: in [a 2007 follow-up](https://doi.org/10.1111/j.1467-9280.2007.02006.x) (I read the abstract), many misses like these were people answering too fast, and they could catch them when allowed to correct their last answer. Still, I wouldn't assume a catch rate from month one holds in month six.

## Measure your own catch rate

Plant answers you know are wrong, let them go through the normal queue, count how many get stopped.

^ Where the real catch rate could be, 95% exact range (Clopper-Pearson)
| Planted | You see 50% caught | 70% caught | 90% caught |
|---|---|---|---|
| 20 | 27% to 73% | 46% to 88% | 68% to 99% |
| 30 | 31% to 69% | 51% to 85% | 73% to 98% |
| 50 | 36% to 64% | 55% to 82% | 78% to 97% |
| 100 | 40% to 60% | 60% to 79% | 82% to 95% |
| 200 | 43% to 57% | 63% to 76% | 85% to 94% |

I'd go for 100. Catch 70 and you can say 60% to 79%, which at 1 wrong draft in 20 means 11 to 20 wrong answers sent per 1,000. Thirty is enough to spot a disaster, and that's about it. `plant --planted 100 --caught 70` prints this for your count.

That's one number for the team. Four people with 25 each doesn't give you four usable scores, so don't rank anyone with it.

**Use 100 different mistakes, each read once.** I simulated 20,000 made-up tests per row, always 100 reads, with some mistakes easy and some hard. A 95% range should contain the truth at least 95% of the time:

```bars How often the 95% range really contained the true catch rate
100 mistakes, read once | 96.5 | fine
50 mistakes, read by 2 people | 92.7 | slightly too sure
25 mistakes, read by 4 people | 85.8 | too sure
10 mistakes, read by 10 people | 69.4 | useless
```

The exact drop depends on how uneven your mistakes are, and I made that part up. With plain independent coin flips, the range held 95.4% to 99.2% of the time in all nine setups I tried.

### Without a planted one reaching a customer

A list of planted IDs that the send step skips sounds fine. It fails the day the list doesn't load. So turn it around: send only drafts the live system created, and take the address from there.

I ran both on five made-up cases with [planted-answer-send-gate.py](/notes/planted-answer-send-gate.py):

```text output
reviewer clicks approve on                 block list                  allow list
real answer                                sent to asha                sent to asha
planted, all fine                          not sent                    not sent
planted, list failed to load               sent to old-customer        not sent
planted, typo in the list                  sent to old-customer        not sent
planted, imported again with a new number  sent to old-customer        not sent
planting on a live number: refused, D-102 is in the live number range, pick another
planting on a future number: refused, D-103 is in the live number range, pick another
```

The last line matters. Give planted drafts numbers the live system can never hand out. My first version only refused numbers already in use, so I could plant D-103, let the live system create its own D-103 later, and the allow list sent my wrong answer to that customer.

The whole routine:

1. **Collect real mistakes.** Old wrong drafts, plus good ones with one thing changed: a wrong date, amount, policy or a missing step. Match the mix you really see. If they're all obvious, your catch rate is flattering.
2. **Give each one a fake customer** that exists in your system, with an inbox you own. The checker needs something to look up. Now even a broken send step only mails you.
3. **Never put a mistake into a live customer's ticket.** They'd be waiting while you run a test, and somebody might issue a real refund from it.
4. **Test the send step first.** Approve ten planted ones on purpose and confirm nothing left. Do this before any checker sees one.
5. **Tell the team it's happening,** just not which ones. Say it measures the process.
6. **Mix in about 1 in 50.** 100 planted then takes 5,000 real answers. More is faster, but it makes mistakes more common than they really are, and that alone can change how people look.
7. **Count it as caught only if the planted mistake was fixed.** Rewording the greeting and leaving the wrong refund date is a miss.
8. **Show the answer right after the click,** then take the planted ones out of your reports.
9. **In the same weeks, have a second person look at the stopped real drafts.** That gives you the false alarm rate. Time the checks too, since speed and catch rate belong together.

Don't expect planting to fix anything by itself. In the Fang study, one planted error per three summaries went with 20% of real errors found, against 24% with none. Only the heaviest dose, three per summary, went with more (31%), and people took about 18% longer. In a second bag-scan experiment, adding common extra targets still left 52% of the very rare ones missed. Planting is your measuring tape.

## What to do with the number

- **Low catch rate:** show the source next to the draft and highlight amounts, dates and names, so checking is less work. That's my suggestion, not a tested fix. Then plant again.
- **Mistakes a rule can spot** (amount doesn't match the order): put it in code. Code doesn't get bored.
- **Good catch rate, few mistakes, lots of hours:** move to reading the risky pile, with the table above.
- **The AI can also do things,** like refunds: approval of actions is its own problem. See [which tools run without asking](/notes/agent-tool-approval-unlisted-tools-run).

## Where this is weak

- I assume a stopped draft ends up right. A tired rewrite can be wrong too.
- I compare against people who never make mistakes. If your team gets 2% wrong on its own, 1.5% after approval is an improvement. Check their answers the same way.
- One catch rate for everything is a simplification. It moves with topic, workload and time of day.
- Waiting time isn't in here. An answer in an approval queue at night is late, even if checking takes a minute.
- I'm not the first to do parts of this. [Lijo's paper](https://arxiv.org/abs/2610.35942) works out what a missed error may cost before AI stops paying, and [Kovrr](https://www.kovrr.com/blog-post/oversight-roi-depends-on-a-rate-nobody-measures) has a formula for the value of a review step and says to plant errors. In what I read, neither gave a count of how many to plant or a way to keep them from being sent.

`python3 human-check-calculator.py test` runs the tests, and `simulate` reruns the simulations.

## Quick answers

### How long can checking an AI answer take before it stops saving time?

Take your writing time and subtract the share of drafts you stop times the rewrite time. With 4-minute answers, 5% wrong drafts, a 70% catch rate and 5% false alarms, that's 220 seconds. If 1 draft in 20 or fewer is wrong and false alarms stay around 5%, anything under 90% of the writing time saves time.

### Does human approval stop all AI mistakes?

Only if the checker catches everything, and people didn't in any of the studies above. With 5% wrong drafts and a 70% catch rate, 15 wrong answers per 1,000 still go out.

### How many planted mistakes do I need?

About 100 different ones for a range roughly 20 points wide. With 30, seeing 70% caught means anything from 51% to 85%.

## Sources

- [Dratsch and others: Automation Bias in Mammography, Radiology, May 2023 (abstract)](https://doi.org/10.1148/radiol.222176)
- [Fang and others: The Right Amount of Wrong, working paper, 2026 (not opened)](https://dx.doi.org/10.2139/ssrn.7108438)
- [Fleck and Mitroff: Rare targets are rarely missed in correctable search, Psychological Science, November 2007 (abstract)](https://doi.org/10.1111/j.1467-9280.2007.02006.x)
- [Gosciak and others: LLMs in social services, arXiv 2603.11213v1, 11 March 2026](https://arxiv.org/abs/2603.11213)
- [HBS AI Institute: summary of the Fang paper's August 2026 version, 15 October 2026](https://aiinstitute.hbs.edu/staying-in-the-drivers-seat-designing-better-human-oversight-for-ai/)
- [Kovrr: Oversight ROI depends on a rate nobody measures, 3 September 2026](https://www.kovrr.com/blog-post/oversight-roi-depends-on-a-rate-nobody-measures)
- [Lijo: Counting the Bandages, arXiv 2610.35942, 23 October 2026](https://arxiv.org/abs/2610.35942)
- [Lyell and others: Automation bias in electronic prescribing, BMC Medical Informatics and Decision Making, 2017](https://doi.org/10.1186/s12911-017-0425-5)
- [Qazi and others: Automation bias in LLM-assisted diagnostic reasoning, randomized trial, NEJM AI, 2026 (abstract)](https://doi.org/10.1056/aioa2501001)
- [Wolfe, Horowitz and Kenner: Rare items often missed in visual searches, Nature 435, 26 May 2005](https://search.bwh.harvard.edu/new/pubs/WolfePrevalenceNature05.pdf)
