---
name: How many agent conversations to review
kind: Method
short: About 75 random conversations a week, plus the flagged ones. Why a percentage is the wrong unit, and what happens when your reviewer misses things.
metaTitle: How Many AI Agent Conversations to Review Each Week
metaDesc: About 75 random ones a week, plus flagged ones. Exact counts by weekly volume and failure rate, a reviewer who misses things, a script and a weekly plan.
h1: How many AI agent conversations should a person review each week?
published: 2026-12-26
updated: 2026-12-26
order: 48
group: Engineering
services: ai-automation, voice-ai-agents, architecture-review
related: how-many-eval-runs, how-many-past-tickets-to-scope-ai-agent, what-counts-as-resolved-ai-agent-same-logs, ai-agent-rollout-how-long-at-5-percent, human-checks-every-ai-answer-time-saved-mistakes-missed, ai-agent-got-worse-how-many-days-to-notice
---

Read about 75 random conversations a week, plus the flagged ones. If your reviewer spots 4 out of 5 failures, 75 gives a 95% chance of catching a problem that hits 1 conversation in 20, at any weekly volume. A 1 in 100 problem needs up to 373 reads, so five weeks of 75. Keep the two piles apart: flagged ones find problems but can't tell you how often they happen.

## The table: reads per week

Pick your row, then the rarest failure you want to be 95% sure of spotting at least once. These are random picks from the whole week.

^ Reviewer spots 80% of the failures they read. "All, 80%" means that reading every single conversation still only gets you to 80%.
| Conversations a week | Hits 1 in 20 | Hits 1 in 50 | Hits 1 in 100 | Hits 1 in 200 |
|---|---|---|---|---|
| 100 | 56 | 97 | all, 80% | less than one a week |
| 200 | 64 | 132 | 195 | all, 80% |
| 400 | 69 | 156 | 263 | 389 |
| 1,000 | 72 | 173 | 323 | 563 |
| 2,000 | 73 | 180 | 347 | 647 |
| 10,000 | 74 | 185 | 368 | 726 |
| No limit | 74 | 186 | 373 | 748 |

Go down a column and the number flattens out. From 1,000 to 10,000 conversations, the 1 in 20 count goes from 72 to 74. Go across and it explodes. **How rare the failure is decides your count. Past a couple of thousand a week, your volume mostly doesn't.**

The 80% is my assumption, not a measured fact. How to measure yours is further down.

This is about a live agent. For tests before launch, see [how many eval runs you need](/notes/how-many-eval-runs). For reading old tickets before you build anything, see [how many past tickets to read](/notes/how-many-past-tickets-to-scope-ai-agent).

## Why a percentage is the wrong unit

"We review 5%" sounds like a standard. Here's what it buys, even with a perfect reviewer:

^ Chance that a random 5% of the week contains at least one example of the failure
| Conversations a week | 5% is | Hits 1 in 20 | Hits 1 in 100 | Hits 1 in 200 |
|---|---|---|---|---|
| 200 | 10 reads | 41% | 9.8% | 5.0% |
| 400 | 20 | 65% | 19% | 9.8% |
| 1,000 | 50 | 93% | 40% | 23% |
| 2,000 | 100 | 99.5% | 64% | 40% |
| 10,000 | 500 | over 99.9% | 99.4% | 92% |
| 20,000 | 1,000 | over 99.9% | over 99.9% | 99.4% |

Same 5%, and at 200 a week you're nearly blind while at 20,000 you're probably reading more than you need. Now turn it around and keep the result fixed:

```bars Share of the week you'd have to read to be 95% sure of meeting a 1 in 100 failure
100 a week | 95 | 95 reads
200 a week | 77.5 | 155 reads
400 a week | 52.8 | 211 reads
1,000 a week | 25.8 | 258 reads
2,000 a week | 13.8 | 277 reads
10,000 a week | 2.9 | 294 reads
100,000 a week | 0.3 | 298 reads
```

### The maths, in two lines

For a big week, the chance of spotting at least one failure in `n` random reads is `1 - (1 - rate × catch)^n`, where `catch` is the share of failures your reviewer notices. That's the binomial version, and it's the "no limit" row.

In a small week you never read the same conversation twice, so every good one you read makes the bad ones left over more likely. That's the hypergeometric version, and it's all the other rows. At 200 a week it cuts 373 reads to 195. At 2,000 a week and a 1 in 50 failure, it only saves 6.

I checked the counts up to 2,000 a week against exact fractions, then dealt out 4,000 made-up weeks for each of 69 combinations and counted. The biggest gap between maths and simulation was 1.1 points.

## A reviewer who misses things

The sample size maths in the guides further down assumes that if a bad conversation lands in front of someone, they see it. A polite wrong answer about the refund window is easy to nod through.

^ Reads for a 95% chance of spotting at least one, by how good the reviewer is
| Failure | Conversations a week | Spots everything | Spots 80% | Spots 60% |
|---|---|---|---|---|
| 1 in 20 | 400 | 55 | 69 | 92 |
| 1 in 20 | 2,000 | 58 | 73 | 97 |
| 1 in 100 | 400 | 211 | 263 | 352 |
| 1 in 100 | 2,000 | 277 | 347 | 463 |

Rule of thumb: divide the perfect-reviewer count by the share they spot. 299 / 0.8 is 374, and the exact answer is 373.

**In a small week, more reading can't fix this.** Take 100 conversations with one failure in them. Someone who spots 80% and reads all 100 still has a 20% chance of missing it. You need a second reader or more weeks.

I don't know a good public number for how much people miss when they read AI chats. In a different job, looking for tools in made-up bag scans, people [missed 30% of them when 1 scan in 100 had one](https://search.bwh.harvard.edu/new/pubs/WolfePrevalenceNature05.pdf) and 7% when half the scans did. That's pictures and not text, so don't copy the numbers. It's a good reason not to assume 100% though.

**To measure yours:** take 30 old conversations you already know are bad, mix them blind into a few weeks of normal reading, and count how many get marked. If it's 24 of 30, that's 80%, and the honest range is about 63% to 90%. Then plan with the lower end, because these are failures somebody already caught once, so they're probably the easier ones. Keep the 30 out of your weekly rate.

The other mistake exists too: marking a good conversation as bad. If only 1% really fail, and the reviewer spots 80% of those but wrongly marks 2% of the good ones, your sheet says 2.8%. So have a second person check every failure before it counts.

## Random finds the rate, flagged finds the problems

A flag here is anything that pushes a conversation to the top: a low rating, a request for a human, a keyword, an AI grader's fail.

I made up a support queue to see how far off you get. 2,000 conversations a week, and two kinds of failure. Loud ones upset the customer (2% of conversations), and the flag catches 70% of them. Quiet ones are polite wrong answers (3%), and the flag fires on those as often as on a good chat (8%). Each week, one person reads 75 random ones and 75 flagged ones (or all of them, if fewer got flagged) and never misses anything.

^ Made-up data, 2,000 simulated weeks per row. Middle result, with the range 90% of weeks fell in.
| What happened | Real failure rate | Rate from 75 random | Rate from 75 flagged |
|---|---|---|---|
| Normal week | 5.0% | 5% (1 to 9) | **17%** (11 to 25) |
| Same agent, pickier flag | 5.0% | 5% (1 to 9) | **35%** (25 to 44) |
| Quiet failures double | 8.0% | 8% (3 to 13) | 20% (13 to 28) |
| Loud ones fixed, quiet ones double | 6.5% | 7% (1 to 11) | **9%** (5 to 16) |

Look at rows one and two. The agent is identical. Somebody tuned the flag, and the "failure rate" doubled.

Then look at the last row against the first. The agent got **worse**, from 5.0% to 6.5%, and the flagged number **fell** from 17% to 9%. You'd put that on a slide as a win.

The reason is one division. The rate in the flagged pile is the real rate, times the share of failures that get flagged, divided by the share of all conversations that get flagged. The last two change whenever the flag, the customers or the kind of failure changes. How far off you get depends entirely on your flag, so don't use my 17% to correct yours.

Flags are still worth reading. In the normal week, 75 flagged reads turned up 13.3 failures on average and 75 random ones turned up 3.7. But for the quiet failures it was 1.9 against 2.2. A flag that can't see a kind of failure gives you no head start on it.

### Can I just add the two piles together?

No. In the same simulation, 75 random plus 75 flagged, lumped together, said 11% when the truth was 5%.

There is a correct way: pick at random *inside* the flagged group, pick at random inside the unflagged group, and weight each rate by the size of its group. That gave 5% with a range of 2 to 9. But 150 plain random picks gave 2 to 8, so here it didn't even save work. Keep two piles.

## What 75 reads can't tell you

Spotting a problem once is easier than measuring it. Say you find 4 failures in 75 random reads. That's 5.3%, and the 95% range is 2.1% to 13%. If your reviewer spots 80%, it's more like 6.7%, somewhere from 2.6% to 16%.

^ You read this many at random and 5% of them failed. Where the real rate could be, at 95%.
| Random reads | Real rate is somewhere in |
|---|---|
| 60 | 1.7% to 14% |
| 100 | 2.2% to 11% |
| 200 | 2.7% to 9.0% |
| 400 | 3.3% to 7.6% |
| 1,000 | 3.8% to 6.5% |

So don't panic, or celebrate, over one week. An agent that fails 5% of the time and didn't change at all shows at least twice as many failures as the week before **23% of the time**, at 75 reads a week. Report the last four or five weeks added up, and start a new count after every change to the agent.

## The weekly plan

[weekly-review-count.py](/notes/weekly-review-count.py) fills it in for your numbers. One file, only Python needed, nothing leaves your machine. This is for 2,000 conversations and 8 reading hours, with 12 conversations somebody has to read anyway:

```bash run it
python3 weekly-review-count.py plan --volume 2000 --hours 8 --minutes 5 --must-read 12
```

```text output
2,000 conversations, 8 hours at 5 minutes each = 96 reads
Goal: 95% sure of spotting a failure that hits 1 in 20. Reviewer spots 80% of the failures they read.

  1. Must read (money, safety, complaints)      12
  2. Random, from the whole week                73
  3. Other flagged ones, with what's left       11

What 73 random reads get you:
  1 in 20   this week: 95.1%       95% sure after 1 week
  1 in 50   this week: 69.7%       95% sure after 3 weeks
  1 in 100  this week: 44.8%       95% sure after 6 weeks
  1 in 200  this week: 25.7%       95% sure after 11 weeks
Weeks add up only if the agent stays the same. After a change, start counting again.
```

Five minutes a conversation is my guess. Time yourself on ten and change it. If all your hours went into random reads:

^ 2,000 conversations a week, 5 minutes each, reviewer spots 80%. Everything spent on random picks.
| Hours a week | Reads | Spots a 1 in 20 failure this week | Spots a 1 in 100 failure this week | 95% sure of the 1 in 100 after |
|---|---|---|---|---|
| 2 | 24 | 63% | 18% | 16 weeks |
| 4 | 48 | 86% | 32% | 8 weeks |
| 8 | 96 | 98% | 54% | 4 weeks |
| 12 | 144 | 99.8% | 70% | 3 weeks |

The routine, on one page:

1. **Monday: export the whole of last week.** All of it, including the ones marked resolved and the ones already flagged. If you only draw from "resolved", you get a rate for "resolved".
2. **Draw the random pile first.** `python3 weekly-review-count.py pick --volume 2000 --count 73` prints row numbers. In a spreadsheet, add a column of random numbers, freeze it, sort by it. Don't swap out boring ones.
3. **Pull the must-reads.** Payments, safety, legal threats, complaints. If there are more than your hours allow, that's a staffing problem and sampling won't solve it.
4. **Read, and mark pass or fail** against a short written list. Write the reason for each fail. A conversation that lands in two piles gets read once and counts in both.
5. **Second person checks every fail,** and a handful of passes.
6. **Spend what's left on flagged ones.** Look for causes, not for a rate.
7. **Write two separate lines.** "Random: 4 of 75 failed, 15 of 300 over four weeks." "Flagged: found 6 problems, 2 are new." Never one number.
8. **After any change** to the prompt, model, tools or help articles: restart the count, and read extra from the conversations it touches.

Spread matters too. If you pull all your reads from Monday and something broke on Thursday, no sample size saves you.

## What the guides say

I read what comes up for this question. Several of these sites sell something related, like automated review or a course. Rows are in alphabetical order.

^ Read on 25 December 2026. The last column is my calculation for the random part, with a perfect reviewer.
| Guide | What it recommends | What the random part can catch |
|---|---|---|
| [eesel](https://www.eesel.ai/blog/en/how-to-review-ai-support-conversations.md) | Every flagged conversation plus "20 to 30 random resolved ones" a week, more if they keep turning up problems. Daily in week one | 30 reads: a failure in 1 in 20 of the resolved ones 79% of the time, 1 in 100 26% |
| [Fin](https://fin.ai/learn/monitor-ai-agent-quality-at-scale-with-automated-qa) | "Monitor 100% of conversations with auto QA scoring", people take failures and unclear cases. A random sample is the "health check" | No count given |
| [Hamel Husain and Shreya Shankar](https://hamel.dev/blog/posts/evals-faq/how-often-should-i-re-run-error-analysis-on-my-production-system.html) | "100+ fresh traces each review cycle", typically 2 to 4 weeks. In between, 10 to 20 a week, "focusing on outliers" | 100 reads, if random: 1 in 20 99.4%, 1 in 100 63% |
| [JustCall](https://justcall.io/troubleshoot/ai-voice-agent-qa/) | "Pull ten calls per queue or campaign" at random, weekly, plus daily checks around launches | 10 reads: 1 in 20 40% for that queue |
| [Kaizo](https://kaizo.com/blog/qa-monitoring-cadence/) | Score everything automatically, look at patterns weekly, and keep sampling to check the grader | No count given |
| [Richpanel](https://www.richpanel.com/learn/ai-support-qa-reviewing-every-conversation) | Review everything automatically, tie checks to changes, and keep 50 to 100 human-scored conversations to test the grader | Does its own maths, see below |
| [Sagnik Bhattacharya](https://sagnikbhattacharya.com/blog/spot-check-ai-support-replies-weekly-sampling-routine) | "About 30 for most small businesses" a week, split across groups with extra picks from the risky ones | 30 reads, if plain random: 1 in 20 79%. The page has the same sum and gets the same number |
| [Tian Pan](https://tianpan.co/blog/2026-05-02-weekly-transcript-review-ai-feature-quality) | Three people read 20 together each week, picked by group, 3 of them random | 3 reads: 1 in 20 14%. The random ones are there to calibrate |

These answer different questions, so don't read the last column as a score. Reading 20 together teaches a team what "good" means, and no table of mine does that.

You'll also see "2 to 5%" a lot. In [Zowie's page](https://getzowie.com/glossary/quality-assurance-ai-agents) it describes how human teams were traditionally reviewed, as the thing to move away from. I didn't find anyone recommending it for AI agents.

Richpanel's is the best worked example I found. It gives the chance that 240 random reviews out of 12,000 a month contain zero cases of a failure: 30% for a 0.5% failure, 9% for a 1% failure. I reran those and they're right. What it leaves out is the reviewer who misses things, and how many reads you'd need instead.

### If an AI already scores everything

Then your random pile has a second job: checking the grader. Hide its score while you read. Flagged picks can't do this, since they only show what the grader noticed. And 75 random reads with a 5% failure rate contain about 4 failures, which is far too few to say how good the grader is at catching them. For that you need a separate set with plenty of known failures in it.

## What this doesn't cover

- **Rare and terrible.** At 1 in 1,000 even a perfect reviewer needs about 3,000 random reads. Use a check in code on every conversation, and read every hit.
- **"At least once" is a low bar.** You might see one odd failure and not realise it's a pattern.
- **One failure rate for the week.** In real life it moves by topic, day and language. A random pick across the whole week still works for the total, but it says little about Hindi calls if there are only 40 of them. Treat a group you care about as its own week, with its own row in the table.
- **The flag numbers are invented.** [flagged-vs-random-sim.py](/notes/flagged-vs-random-sim.py) has them at the top, so put in your own. `python3 weekly-review-count.py check` reruns the maths against simulated weeks.

## Quick answers

### Is reviewing 5% of AI conversations enough?

It depends on what 5% comes to. At 200 conversations a week it's 10 reads, and a failure that hits 1 in 100 shows up in that pile 9.8% of the time. At 10,000 a week it's 500 reads and 99.4%. Set a number of reads and ignore the percentage.

### How many should I review if we only have 100 conversations a week?

56 random ones for a failure that hits 1 in 20, if your reviewer spots 80%. For anything rarer, read all of them and add up several weeks. One pass over all 100 still misses a single failure 20% of the time.

### How long does a weekly review take?

75 conversations at 5 minutes each is a bit over 6 hours, before you fix anything. The 5 minutes is an assumption, so time ten of yours. Phone calls you have to listen to will take longer.

## Sources

- [eesel: How to review AI support conversations, 17 November 2026](https://www.eesel.ai/blog/en/how-to-review-ai-support-conversations.md)
- [Fin: Monitor AI agent quality at scale with automated QA, 15 April 2026](https://fin.ai/learn/monitor-ai-agent-quality-at-scale-with-automated-qa)
- [Hamel Husain and Shreya Shankar: How often should I re-run error analysis, 27 July 2025](https://hamel.dev/blog/posts/evals-faq/how-often-should-i-re-run-error-analysis-on-my-production-system.html)
- [JustCall: AI voice agent QA, updated 19 November 2026](https://justcall.io/troubleshoot/ai-voice-agent-qa/)
- [Kaizo: QA monitoring cadence, 25 July 2026](https://kaizo.com/blog/qa-monitoring-cadence/)
- [Richpanel: AI support QA, reviewing every conversation, updated 4 August 2026](https://www.richpanel.com/learn/ai-support-qa-reviewing-every-conversation)
- [Sagnik Bhattacharya: How to spot-check AI support replies, 29 September 2026](https://sagnikbhattacharya.com/blog/spot-check-ai-support-replies-weekly-sampling-routine)
- [Tian Pan: Why the weekly transcript review beats your AI dashboard, 2 May 2026](https://tianpan.co/blog/2026-05-02-weekly-transcript-review-ai-feature-quality)
- [Zowie: Quality assurance, 18 March 2026](https://getzowie.com/glossary/quality-assurance-ai-agents)
- [Wolfe, Horowitz and Kenner: Rare items often missed in visual searches, Nature 435, 26 May 2005](https://search.bwh.harvard.edu/new/pubs/WolfePrevalenceNature05.pdf)
- [Epitools FreeCalc: the same maths with imperfect tests, used in animal health](https://epitools.ausvet.com.au/freecalctwo)
