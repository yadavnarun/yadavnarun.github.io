---
name: Days until you notice a worse agent
kind: Method
short: Chats per day against size of the drop gives you days to an alert. Three alert rules with the same false alarm rate, what breaks them, and a script for your numbers.
metaTitle: AI Agent Got Worse: How Many Days Until You Notice?
metaDesc: At 50 chats a day, a fall from 80% to 70% shows within 3 days half the time. A lookup table, three alert rules with few false alarms, and a free script.
h1: If our AI agent gets worse overnight, how many days until the numbers show it?
published: 2026-12-26
updated: 2026-12-26
order: 76
group: Engineering
services: ai-automation, architecture-review
related: how-many-ai-agent-conversations-to-review-each-week, ai-agent-rollout-how-long-at-5-percent, how-many-eval-runs
---

Say 80% of chats normally go well and that drops to 70% overnight. At 50 labelled chats a day, an alert tuned for one false alarm a year fires within 3 days half the time and within 6 days in 9 cases out of 10. At 20 a day it's 6 and 14 days. At 200 it's 1 and 2. A small drop, 80% to 77%, takes weeks unless you have hundreds of chats a day.

## The table: days to an alert

Find your chats per day. Count only the ones that get a good or bad label.

^ 80% of chats go well when healthy. Days until the alert: half the time / 9 times out of 10. At most one false alarm a year on average
| Labelled chats a day | Falls to 77% | Falls to 75% | Falls to 70% | Falls to 60% |
|---|---|---|---|---|
| 10 | 41 / 108 | 24 / 59 | 11 / 24 | 4 / 8 |
| 20 | 28 / 70 | 16 / 36 | 6 / 14 | 2 / 5 |
| 50 | 16 / 37 | 8 / 18 | 3 / 6 | 1 / 3 |
| 100 | 10 / 23 | 5 / 11 | 2 / 4 | 1 / 1 |
| 200 | 7 / 14 | 3 / 6 | 1 / 2 | 1 / 1 |
| 500 | 3 / 6 | 2 / 3 | 1 / 1 | 1 / 1 |
| 1,000 | 2 / 4 | 1 / 2 | 1 / 1 | 1 / 1 |

Day 1 is the first full bad day, and you check every evening. Each cell uses the running score from the next section, tuned for that drop.

This is the best case. It assumes you know your normal rate exactly and nothing else moves. **If you get 200 chats a day or more, read the part about wobble before you trust the bottom rows.**

And silence proves little when you're small. At 20 chats a day, a fall to 77% is still silent after 30 days 46% of the time. A fall to 75%: 15%.

One nice surprise: slow doesn't mean expensive. By the day half the alerts have fired, a 10-point drop has cost about 12 extra bad chats at 20 a day, 15 at 50 and 20 at 200.

## Three rules you can run in a spreadsheet

- **One-day limit.** Alert when a single day has too many bad chats.
- **7-day count.** Add up the bad chats of the last 7 days. Alert when that's too high.
- **Running score.** Every evening: score + bad chats today − an allowance, never below 0. Alert at a limit. Good days pull it down, bad days pile up. Statisticians call it [CUSUM](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc323.htm).

^ The limits for 50 chats a day, 80% normal, and a 10-point drop you care about
| Rule | Alert when |
|---|---|
| One-day limit | 19 or more bad out of 50 |
| 7-day count | 91 or more bad out of 350, so 26% |
| Running score | take off 12.5 a day, alert at 8 |

I tuned all three so that a healthy agent sets them off at most once in 365 days on average:

^ Days to alert, half the time / 9 times out of 10, and the chance of still being silent after 30 days. 80% normal
| Chats a day | Real rate falls to | One-day limit | 7-day count | Running score |
|---|---|---|---|---|
| 20 | 75% | 50 / 165, silent 66% | 22 / 66, silent 37% | 16 / 36, silent 15% |
| 20 | 70% | 15 / 47, silent 23% | 7 / 15, silent 0.6% | 6 / 14, silent 0.2% |
| 50 | 75% | 24 / 79, silent 42% | 9 / 23, silent 4.2% | 8 / 18, silent 1.2% |
| 50 | 70% | 5 / 16, silent 1.1% | 5 / 7, silent under 0.1% | 3 / 6, silent under 0.1% |
| 200 | 75% | 5 / 15, silent 0.9% | 4 / 6, silent under 0.1% | 3 / 6, silent under 0.1% |
| 200 | 70% | 1 / 2, silent under 0.1% | 2 / 3, silent under 0.1% | 1 / 2, silent under 0.1% |

The one-day limit is the easiest to build, and it's bad at anything small. Counts are whole numbers, so the rules can't hit 365 days exactly (they landed between about 375 and 600). I also forced the one-day limit to exactly 365 and it barely moved: 23 / 75 instead of 24 / 79 at 50 chats and 75%.

**From about 50 chats a day I'd run the 7-day count.** For drops of 5 points and up it costs you a few days at most, anybody can check it, and it doesn't care about weekends. Below that, or if you're hunting small drops, use the running score.

### Tune it for a smaller drop than you fear

At 50 a day, a score tuned for a 20-point fall needs 30 / 99 days to catch a 5-point one. Tuned for 5 points, it catches 5 in 8 / 18 and still gets a 10-point fall in 4 / 6. So go small.

## Get the rule for your numbers

[agent-alert-days.py](/notes/agent-alert-days.py) is one file, only Python needed, nothing leaves your machine. It takes a few seconds.

```bash run it
python3 agent-alert-days.py plan --chats 50 --normal 80 --drop 10
```

```text output
50 labelled chats a day, 80% go well, you care about a fall to 70%

RUNNING SCORE   every evening: score = score + bad today - 12.5   (never below 0)
                alert when the score reaches 8, then start again from 0
                if the number of chats changes, take off 25.00% of that day's chats
                alerts within 3 days half the time, within 6 days 9 times out of 10
                still silent after 30 days: under 0.1%
                false alarm every 388 days on average

7-DAY COUNT     alert when the last 7 days have 91 or more bad chats out of 350 (26.0%)
                alerts within 5 days half the time, within 7 days 9 times out of 10
                still silent after 30 days: under 0.1%
                false alarm every 472 days on average (this rule is simulated)

ONE-DAY LIMIT   alert when a day has 19 or more bad chats out of 50
                alerts within 5 days half the time, within 16 days 9 times out of 10
                still silent after 30 days: 1.1%
                false alarm every 398 days on average
```

`table --normal 90` prints the lookup table for another normal rate. `watch counts.csv --allow 25 --limit 8` runs the score over your own daily counts. `test` checks the maths.

## What breaks it

### Your normal rate moves by itself

This is the big one if you're busy. The table assumes healthy days differ only by luck. At 1,000 chats a day, luck moves the rate by about 1.3 points. But real days have sales, outages and odd customers. Say the true rate wobbles by 3 points a day (a standard deviation) and you kept the rule tuned for a steady agent:

```bars Days between false alarms for a healthy agent, if the real rate wobbles by 3 points. The plan was 365. Score tuned for a 5-point drop
20 chats a day | 276 | 276 days
50 a day | 172 | 172
100 a day | 87 | 87
200 a day | 43 | 43
500 a day | 14 | 14
1,000 a day | 7 | 7
```

Once a week, for nothing. You'd mute it by February. The 7-day count breaks too, only slower: a false alarm about every 225 days at 50 chats, 67 at 200 and 17 at 1,000. Tune for the wobble and it's quiet again, but you pay in days:

^ Same table as the first one, but the healthy rate wobbles by 3 points and the rule knows it
| Labelled chats a day | Falls to 77% | Falls to 75% | Falls to 70% |
|---|---|---|---|
| 20 | 30 / 76 | 17 / 39 | 7 / 15 |
| 50 | 19 / 44 | 10 / 22 | 4 / 8 |
| 200 | 11 / 24 | 5 / 11 | 2 / 4 |
| 1,000 | 8 / 16 | 4 / 7 | 1 / 2 |

From 200 to 1,000 chats, you save three days on a 3-point drop where the perfect world promised five. Give `baseline healthy-days.csv` your past daily counts and it estimates the wobble. Then add `--wobble 3` to `plan`. The 3 is my example, so measure yours. The `baseline` command can't tell wobble from a weekend pattern: the made-up agent in the next section came out as 3.4.

### Weekends are different

I made up a healthy agent that gets 82% on weekdays and 75% on weekends, so 80% over the week.

^ Days between false alarms for that healthy agent. Rules tuned for a flat 80% and a 10-point drop
| Chats a day | One-day limit | 7-day count | Running score | Running score, each weekday with its own normal |
|---|---|---|---|---|
| 50 | 118 | 507 | 116 | 387 |
| 200 | 26 | 425 | 26 | 580 |

Seven days always contain one weekend, so the 7-day count doesn't notice. For the score, use a separate allowance for weekdays and weekends. Fewer chats on weekends is fine, if you take off a percentage of that day's chats and not a fixed number.

### You measured "normal" for two weeks

At 50 chats a day, two weeks is 700 chats, and the rate you get is easily 2 points off. If you measured 82% when it's really 80%, a false alarm comes about every 68 days instead of every 388. Off the other way, at 78%, a 10-point drop takes 5 / 10 days instead of 3 / 6. Counting every baseline you could have ended up with, 14% of teams get false alarms more than four times a year. With 60 days of baseline it's about 1%.

So start with what you have, and redo the number after two months.

### Your "normal" follows the agent down

Some setups compare today with the last 7 days instead of a frozen number. [One guide](https://tianpan.co/blog/2026-05-04-continuous-production-eval-statistical-quality-monitoring-llm-traffic) suggests a CUSUM with a 7-day rolling baseline, on 5% of traffic. Its numbers work out to about 100,000 requests a day, so 5% is thousands of labels. At 50 a day it hurts: after a week, the bad days are the new normal. In my simulation a 10-point drop was still silent after 30 days **30% of the time**, against under 0.1% with a frozen baseline. If it didn't fire in the first week, it mostly didn't fire. At 200 a day it was 1.4%.

Freeze the number. Change it by hand, on purpose, with a date next to it.

### It slides instead of jumping

^ 50 chats a day, falling from 80% to 70% in a straight line. Days from the start of the slide
| The slide takes | One-day limit | 7-day count | Running score |
|---|---|---|---|
| One night | 5 / 16 | 5 / 7 | 3 / 6 |
| 30 days | 24 / 36 | 18 / 25 | 18 / 26 |
| 90 days | 50 / 76 | 36 / 52 | 38 / 55 |

In the 30-day slide you're at 74% when half the alerts have fired. With the rolling baseline from above, that slide is still silent on day 30 in 72% of runs. [Decagon's page on silent drift](https://decagon.ai/glossary/what-is-silent-agent-drift) describes the same trap: the baseline moves so slowly that "the current state looks normal".

### Only some chats have labels

Then use the labelled number. 200 chats a day with 10% labelled is the 20 row: 6 / 14 days, not 1 / 2. If labels arrive three days late, add three. And the 10% has to be random. Ratings and complaints are [a different pile](/notes/how-many-ai-agent-conversations-to-review-each-week).

A sloppy labeller costs you too. If it catches 90% of bad chats and marks 5% of good ones as bad, your 80 to 70 shows up as 78 to 69.5. At 20 a day that's 8 / 17 days.

## A shortcut from a tutorial, checked

[One tutorial](https://dev.to/gabrielanhaia/silent-drift-in-agent-decision-quality-catching-it-before-your-users-do-1ha1) says to alarm when the last 200 runs are five points below baseline. It's easy and it's fast. I ran it on a healthy 80% agent with a perfect baseline, checked once a day: 6 to 7 false alarms a year at 20 chats a day, 10 at 50, and 17 at 200. The post doesn't promise a false alarm rate, and its baseline comes from a test set. If you can live with those, fine. Just know it before the first one wakes you up.

## Or rerun a fixed test set every day

Same cases, every morning, scored the same way. Your traffic stops mattering, and the same cases every day are less noisy than new customers every day.

How much less depends on how alike repeats of one case are. A [voice agent benchmark](https://arxiv.org/html/2605.13841) put 27 to 31% of the variation in task completion down to the scenario. With 30%, 100 fixed cases are as steady as 100 / 0.7 = 143 live chats. I checked that shortcut against exact counts, with every case getting a bit worse, and it held to within a day. When I broke a few random cases completely instead, it could take longer: 10 / 22 days, not 8 / 17, for 100 cases and a 3-point drop.

^ Fixed test set, run once a day, 80% pass when healthy, repeats 0.3 alike. Days to alert after the pass rate on those cases falls
| Cases | Worth this many live chats a day | Falls to 77% | Falls to 75% | Falls to 70% | Falls to 60% |
|---|---|---|---|---|---|
| 50 | 71 | 13 / 29 | 7 / 14 | 3 / 5 | 1 / 2 |
| 100 | 143 | 8 / 17 | 4 / 8 | 2 / 3 | 1 / 1 |
| 200 | 286 | 5 / 10 | 2 / 5 | 1 / 2 | 1 / 1 |

At 20 chats a day, 100 daily cases cut a 10-point drop from 6 / 14 days to 2 / 3. At 1,000 a day your live numbers are quicker, if they don't wobble.

The catch is what it can see. It reacts when the model, a prompt, a tool or your help articles change. It stays green forever if customers start asking something new, or if the broken topic has no cases in it. If your set has half as many refund cases as real life and refunds break, a 10-point live drop is a 5-point one on the set: 4 / 8 days, not 2 / 3.

**Under about 100 labelled chats a day I'd run both.** And if you made the change yourself, run the set before you ship it. The daily run is for changes nobody told you about.

## How I checked it

The running score and one-day numbers are exact: real binomial chances, moved forward one day at a time, no bell curve shortcut. The score starts where a healthy agent's score usually sits. If you start it at 0 and the drop comes right away, it's a bit slower, mostly at 10 or 20 chats a day. It's the [Markov chain method](https://search.r-project.org/CRAN/refmans/success/html/bernoulli_ARL.html) from a 1972 paper by Brook and Evans. Then I wrote a separate simulator and ran up to 20,000 made-up drops for each of the 28 cells in the first table. The chance of having alerted by the "half" day was never more than 1 point apart.

The 7-day count is simulated twice, by two programs. The wobble table is exact except for a grid over the bell curve. The download has the three rules and the wobble. My other test runs (weekends, slides, two-week and rolling baselines, the 200-run shortcut, the test set check) aren't in it.

What it can't tell you:

- All agents, rates and drops here are made up. Only the linked pages are real.
- Chats aren't always independent. One angry customer who opens five chats counts five times here.
- An alert says the number fell. It doesn't say the agent did it. Read 20 bad chats first.
- Harmful mistakes don't belong in this table. One wrong payment is an alert by itself.

## Quick answers

### How many chats a day do I need to catch a drop within a week?

For 9 times out of 10 within 7 days, from a normal 80%: about 11 a day for a 20-point drop, 41 for 10 points, 158 for 5 points and roughly 425 for 3 points. All labelled, no wobble.

### Can I just alert when one day looks bad?

For a huge drop, yes. At 50 chats a day, 80% to 60% gets caught in 1 / 3 days either way. For 80% to 75% the one-day limit is still silent after 30 days 42% of the time.

### We had no alert for a month. Are we fine?

It rules out big drops. At 50 chats a day a 10-point drop would almost surely have fired. A 3-point drop would still be hiding 17% of the time, and at 20 chats a day 46%.

## Sources

- [NIST Engineering Statistics Handbook: CUSUM control charts, read 25 December 2026](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc323.htm)
- [R package success 1.1.0: average run length for the Bernoulli CUSUM, after Brook and Evans 1972](https://search.r-project.org/CRAN/refmans/success/html/bernoulli_ARL.html)
- [Tian Pan: Continuous production eval, 4 May 2026](https://tianpan.co/blog/2026-05-04-continuous-production-eval-statistical-quality-monitoring-llm-traffic)
- [Gabriel Anhaia: Silent drift in agent decision quality, 4 July 2026](https://dev.to/gabrielanhaia/silent-drift-in-agent-decision-quality-catching-it-before-your-users-do-1ha1)
- [Decagon: What is silent agent drift, read 25 December 2026](https://decagon.ai/glossary/what-is-silent-agent-drift)
- [EVA-Bench, version 3, 9 September 2026](https://arxiv.org/html/2605.13841)
