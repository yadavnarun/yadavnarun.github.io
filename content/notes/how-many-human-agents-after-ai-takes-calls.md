---
name: People needed after AI takes calls
kind: Method
short: If AI finishes 60% of the calls, how many people do the rest need? A grid, the break-even, and a simulation of the messy parts.
metaTitle: How Many Human Agents Do You Need After AI Takes Calls?
metaDesc: At 30 calls an hour, AI finishing 60% takes you from 5 people on the phones to 3, or 4 if calls run longer. Full grid, break-even, two free scripts.
h1: AI takes 60% of the calls. How many people do you still need?
published: 2026-12-25
updated: 2026-12-25
order: 51
group: Engineering
services: voice-ai-agents, ai-automation, architecture-review
related: what-counts-as-resolved-ai-agent-same-logs, ai-voice-agent-uptime-sla-what-vendors-commit-to, how-many-past-tickets-to-scope-ai-agent, ai-phone-agent-how-many-simultaneous-calls-buffer
---

More than the percentage suggests. At 30 calls an hour of 5 minutes each, an AI that finishes 60% of them takes you from 5 people on the phones to 3, or to 4 if the remaining calls run 50% longer. At 120 calls an hour it's 14 down to 7, or 9. The saving is gone when the remaining calls take a bit over twice as long.

## The grid: people on the phones

Every input here is an example: 5-minute calls before AI, and a target of 80% answered within 20 seconds. "AI finishes" means the call never reaches a person, today or on a second call.

^ People needed on the phones in one hour. Bold means no saving compared with having no AI.
| Calls an hour (without AI) | AI finishes | Rest same length | 25% longer | 50% longer | Twice as long |
|---|---|---|---|---|---|
| 10 (3 people) | 20% | 2 | **3** | **3** | **3** |
| 10 (3 people) | 40% | 2 | 2 | 2 | **3** |
| 10 (3 people) | 60% | 2 | 2 | 2 | 2 |
| 10 (3 people) | 80% | 1 | 1 | 2 | 2 |
| 30 (5 people) | 20% | 4 | **5** | **6** | **7** |
| 30 (5 people) | 40% | 4 | 4 | **5** | **6** |
| 30 (5 people) | 60% | 3 | 3 | 4 | 4 |
| 30 (5 people) | 80% | 2 | 2 | 2 | 3 |
| 60 (8 people) | 20% | 7 | **8** | **9** | **12** |
| 60 (8 people) | 40% | 6 | 7 | 7 | **9** |
| 60 (8 people) | 60% | 4 | 5 | 6 | 7 |
| 60 (8 people) | 80% | 3 | 3 | 4 | 4 |
| 120 (14 people) | 20% | 12 | **14** | **16** | **21** |
| 120 (14 people) | 40% | 9 | 11 | 13 | **16** |
| 120 (14 people) | 60% | 7 | 8 | 9 | 12 |
| 120 (14 people) | 80% | 4 | 5 | 6 | 7 |
| 300 (30 people) | 20% | 25 | **30** | **36** | **47** |
| 300 (30 people) | 40% | 19 | 24 | 28 | **36** |
| 300 (30 people) | 60% | 14 | 17 | 20 | 25 |
| 300 (30 people) | 80% | 8 | 10 | 11 | 14 |

This counts people on the phones in one hour. It says nothing about who should have a job. The people freed up in that hour might be doing callbacks, email, or checking what the AI said.

For your own numbers, [people-after-ai-calls.py](/notes/people-after-ai-calls.py) is one file and only needs Python:

```bash run it
python3 people-after-ai-calls.py plan --calls 30 --minutes 5 --share 60 --longer 50
```

```text output
Target: 80% of calls answered in 20 seconds. All inputs are examples.

                       calls/h  min each  on phones  answered   busy  employed
No AI, or AI is down      30.0       5.0          5       89%    50%         9
AI working                12.0       7.5          4       93%    38%         8

Break-even: the saving is gone once the remaining calls take more than 114% longer.
'Employed' assumes the same team size for all 50 open hours a week.
```

## The break-even

Work is calls times minutes. If AI finishes 60% of the calls, 40% are left, and at 2.5 times the length they're the same amount of work as before. So the rule of thumb is **1 / (1 - AI share)**. The real limit comes a bit earlier, because people come in whole numbers and because long calls free somebody up less often.

^ The most the remaining calls can grow while you still save at least one person. 5-minute calls, 80% in 20 seconds.
| Calls an hour | AI finishes 20% | 40% | 60% | 80% |
|---|---|---|---|---|
| 10 | +15% | +52% | +126% | +348% |
| 30 | +9% | +44% | +114% | +324% |
| 60 | +14% | +51% | +124% | +344% |
| 120 | +21% | +60% | +138% | +373% |
| 300 | +21% | +60% | +138% | +373% |
| 1,000 | +23% | +63% | +143% | +384% |
| Rule of thumb | +25% | +67% | +150% | +400% |

At 20% you have almost no room. At 60% you have a lot.

### How much longer will they get?

I looked for a solid measured number and didn't find one. The planning pages I read say calls get longer, or assume a figure. The closest is secondhand: [CX Today](https://cxtoday.com/handle-time-rose-and-nobody-complained-heres-why) reports that one unnamed customer of an AI vendor cut its calls by two-thirds over a few years, and total handle minutes by only 50%. That works out to about 50% longer per call. It's one company, told by the vendor, and it also fixed the reasons people were calling, so don't plan on it. You can estimate it from your own call log, before anything goes live.

Here's a made-up log of 1,000 calls that average 5 minutes. 600 are easy ones at 3 minutes, and 400 are hard ones at 8. AI takes all the easy ones. The rest now average 8 minutes, so they're 60% longer, and nobody got slower. **The AI took 60% of the calls and 36% of the work.** At 30 calls an hour that's 4 people.

So: group last month's calls by reason, mark the reasons you'd give the AI, and divide the average length of the others by the average of all of them. If you don't have reasons yet, [read some tickets first](/notes/how-many-past-tickets-to-scope-ai-agent).

There's a nice limit hiding in there. Those hard calls were already in your old average, so sorting alone can never leave you with more work than you started with. At 60% and 30 calls an hour, the easy calls would have to average 1.2 minutes or less before sorting used up the whole saving. At 20% it happens easily: 30 calls an hour, AI takes 3-minute ones, the rest go up 10%, and you still need 5 people.

To go past the limit, something has to add new work. Callers explaining everything twice. People fixing what the AI got wrong. Second calls. That part is worth measuring from week one.

Same for the share. If 1 in 10 of the "finished" calls comes back to a person, your 60% is 54%. At 120 calls an hour and 50% longer, that's 10 people and not 9. Vendors count this very differently, so [check what "resolved" means](/notes/what-counts-as-resolved-ai-agent-same-logs) before you type it in.

## The small-team floor

You can't put 0.6 of a person on the phones. And one person alone can't take many calls if callers expect a fast answer, because every call that lands during another call waits.

^ Most calls an hour a team can take and still answer 80% within 20 seconds
| People on the phones | 3-minute calls | 5-minute | 7.5-minute | 10-minute |
|---|---|---|---|---|
| 1 | 4.4 | 2.5 | 1.7 | 1.2 |
| 2 | 16.0 | 9.3 | 6.1 | 4.5 |
| 3 | 30.0 | 17.5 | 11.5 | 8.6 |
| 4 | 45.1 | 26.3 | 17.3 | 12.9 |
| 5 | 61.0 | 35.6 | 23.4 | 17.5 |
| 6 | 77.4 | 45.3 | 29.8 | 22.2 |

One person can do 2.5 five-minute calls an hour at that target, and is on a call 21% of the time. Going from one to two almost quadruples it. That's why small teams save less: they were already paying for coverage more than for calls. A slower target barely helps a lone person: give them 2 minutes instead of 20 seconds and it's 3.2 calls an hour instead of 2.5. For a tiny team, agreed callbacks are the way out, because then calls can queue up without anyone holding the line.

## On the phones is not employed

The grid is seats. People also have breaks, leave, training and sick days, which planners call shrinkage. [Call Centre Helper](https://www.callcentrehelper.com/erlang-c-formula-example-121281.htm) puts the industry average at about 30 to 35%, and [Ger Koole's book](https://www.gerkoole.com/CCO/downloads/CCO_Koole_first_chapters.pdf) says 40% "is not exceptional". Use your own.

People employed = seats × open hours a week ÷ (hours one person works × share of those on the phones). With 50 open hours, 40-hour weeks and 30% away, 5 seats is 9 people and 4 seats is 8. **One seat, 24 hours a day, 7 days a week, is 6 people.**

That formula uses your busiest hour all week. A real rota runs the grid hour by hour.

## After hours

Say 4 calls an hour from 7pm to 9am, 5 minutes each. AI finishes 60%, and the rest run 50% longer. That leaves 1.6 calls an hour.

- **Staff it:** 1 person on the phones instead of 2, and 81% get answered in 20 seconds. For 14 hours, 7 nights a week, one seat is 4 people employed. When that person takes a break, there's nobody.
- **Call them back:** about 22 calls a night, which is 2.8 hours of calls waiting at 9am. Add that to your morning, on top of the normal rush.
- **Split it:** urgent reasons ring someone, everything else gets a callback time.

Whichever you pick, the AI has to know. A transfer into an empty room is worse than "we'll call you at 9". LiveKit's [transfer docs](https://docs.livekit.io/telephony/features/transfers/warm) describe one way: if the person isn't available, the agent goes back to the caller, explains, and tries again or ends the call.

## The day the AI is down

Now every call comes to the team you sized for 40% of them. I simulated that, with callers who hang up after 2 minutes on average (also an example):

^ Made-up calls. AI off all day, average call back to 5 minutes. Team sized for AI finishing 60%, rest 50% longer.
| Calls an hour | Team with AI | Answered in 20 s | Hang up | Team without AI | Answered in 20 s | Hang up |
|---|---|---|---|---|---|---|
| 30 | 4 | 82% | 9.6% | 5 | 92% | 3.8% |
| 120 | 9 | 55% | 21% | 14 | 92% | 2.8% |
| 300 | 20 | 42% | 23% | 30 | 92% | 2.6% |

The small team had slack, so it still clears 80%, but about 1 in 10 callers hang up. The big one loses almost a quarter of its callers. The first row of `plan` is the number you need that day, so decide now where those people come from: other teams, an on-call list, or a message that offers a callback. It'll happen, since [vendors don't promise 100% either](/notes/ai-voice-agent-uptime-sla-what-vendors-commit-to).

## What Erlang C leaves out

All the grid numbers come from Erlang C, a formula from 1917. [It assumes](https://aviman.technion.ac.il/files/References/Gans-Koole-Mandelbaum-CCReview.pdf) calls come at random at a steady rate, and it ignores people who hang up or call again. So I built a [queue simulation](/notes/handover-queue-sim.py) and broke those rules one at a time.

### Callers who hang up

^ Made-up calls, 5 minutes each, no AI, average patience 2 minutes. Hanging up counts as not answered.
| Calls an hour | Erlang C team | Answered in 20 s | Hang up | Smallest team that still hits 80% | Hang up |
|---|---|---|---|---|---|
| 10 | 3 | 96% | 2.4% | 2 | 11% |
| 30 | 5 | 92% | 3.9% | 4 | 9.7% |
| 60 | 8 | 91% | 3.7% | 7 | 7.2% |
| 120 | 14 | 92% | 2.9% | 12 | 7.1% |
| 300 | 30 | 92% | 2.6% | 27 | 6.1% |

Erlang C asks for 1 to 3 people too many here, because everyone who gives up shortens the line for the rest. You can run the smaller team and still hit 80%. Look at the last column first though. You hit the target *because* more people gave up.

### Handovers in bunches

I expected handovers to be bunchy by nature. They aren't. If callers ring at random and the AI passes on 40% of them after a chat, the result is still random: 95%, 90% and 93% answered in time at 30, 120 and 300 calls an hour, the same as a plain steady queue.

They bunch up when something makes them. A lookup breaks, and suddenly the AI hands over *every* call. I simulated bad spells of about 10 minutes, roughly every two hours, with the same 40% handed over on average:

^ Made-up calls. AI finishes 60% on average, the rest run 50% longer, average patience 2 minutes. Team from the grid.
| Calls an hour | People | Answered in 20 s, steady | Whole day, with bad spells | During a bad spell | Hang up during one |
|---|---|---|---|---|---|
| 30 | 4 | 95% | 92% | 76% | 15% |
| 120 | 9 | 90% | 83% | 45% | 31% |
| 300 | 20 | 93% | 83% | 32% | 34% |

The daily number still clears 80% and everybody's happy. Meanwhile, at the two bigger volumes, about a third of the callers in those bad spells hung up. **Put an alert on the handover rate per 5 minutes,** and give the AI a second option for when the line is long, like a callback.

## Fill this in before you launch

1. Calls in your busiest hour, and average minutes including notes afterwards.
2. The share that never reaches a person. Use the low end of what you've measured, minus the ones who call back.
3. Length of the reasons you're keeping, divided by the overall average.
4. Run `plan`. Then run it again with the share 10 points lower and the calls 25% longer. If that changes the team, keep the bigger one until you have a month of real data.
5. Seats to people, with your own shrinkage.
6. One line each for after hours and for AI down: who picks up, and what the AI says if nobody does.

## How I checked it

- **Published examples.** The script matches [Call Centre Helper's](https://www.callcentrehelper.com/erlang-c-formula-example-121281.htm) four steps (39.0%, 64.0%, 79.6%, 88.8% for 11 to 14 people), Koole's 28 people for 100 calls in 15 minutes, and [Rework's](https://resources.rework.com/libraries/ai-for-customer-service/ai-support-volume-forecasting) table. Rework also has the one worked example I found where the calls left after AI get longer: 30% fewer calls, 30% longer, 25 people down to 23. I get 23 too.
- **Simulation against formula.** With nobody hanging up, within 0.2 points on three cases. With hang-ups, a [2005 paper](https://aviman.technion.ac.il/files/References/Erlang_A.pdf) says 3.1% give up and the average wait is 3.7 seconds for 50 people. The simulation says the same. Each table is a fresh run, so the same case can differ by 0.1 point between two of them.
- **Grid against exact fractions.** I recalculated all 100 combinations with the textbook formula. No differences.

Not covered: people who hang up and ring straight back, several skills or languages (each one is its own small team, with its own floor), chat, and forecasts that are wrong. The 2-minute patience and the bad spells are invented, so change them at the top of the file. In a bad spell I kept every call at the longer length, which is a bit harsh, since some of those would be easy ones.

## Quick answers

### Does 60% fewer calls mean 60% fewer people?

No. At the same call length, 60% fewer calls means 40% fewer people on the phones at 30 calls an hour, 50% fewer at 120 and 53% fewer at 300. If the remaining calls run 50% longer, it's 20%, 36% and 33%.

### What's the minimum number of people if AI answers first?

One per hour you promise a live person, and two if someone has to be there during breaks. One person can take about 2.5 five-minute calls an hour with 80% answered in 20 seconds. Around the clock, one seat is about 6 people employed at 40 hours a week and 30% away.

### Can I use an online Erlang calculator for this?

Yes. Put in the calls that are left and their new, longer average. If you keep the old average, the answer comes out too low.

## Sources

- [Call Centre Helper: Erlang C formula with a worked example, modified 29 July 2026](https://www.callcentrehelper.com/erlang-c-formula-example-121281.htm)
- [Gans, Koole and Mandelbaum: Telephone Call Centers, 2003](https://aviman.technion.ac.il/files/References/Gans-Koole-Mandelbaum-CCReview.pdf)
- [Mandelbaum and Zeltyn: The Palm/Erlang-A Queue, 19 June 2005](https://aviman.technion.ac.il/files/References/Erlang_A.pdf)
- [Ger Koole: Call Center Optimization, first chapters, 2013](https://www.gerkoole.com/CCO/downloads/CCO_Koole_first_chapters.pdf)
- [Rework: AI forecasting for support volume and staffing, 11 October 2026](https://resources.rework.com/libraries/ai-for-customer-service/ai-support-volume-forecasting)
- [CX Today: Average handle time rose and nobody complained, 9 November 2026](https://cxtoday.com/handle-time-rose-and-nobody-complained-heres-why)
- [LiveKit docs: agent-assisted warm transfer](https://docs.livekit.io/telephony/features/transfers/warm)
