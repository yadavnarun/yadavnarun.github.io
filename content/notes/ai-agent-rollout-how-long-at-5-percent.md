---
name: How long to stay at 5% of traffic
kind: Method
short: Two weeks at 5% is 700 conversations for one company and 35 for another. How to turn days into conversations, with tables, a stop rule and a calculator.
metaTitle: AI Agent Rollout: How Long to Stay at 5% of Traffic
metaDesc: Stay until 150 AI conversations have been read and a full week has passed. Days by call volume and share, a tested early-stop rule and a free script.
h1: How long should a new AI agent stay on 5% of your calls?
published: 2026-12-25
updated: 2026-12-25
order: 55
group: Engineering
services: voice-ai-agents, ai-automation, architecture-review
related: how-many-ai-agent-conversations-to-review-each-week, how-many-eval-runs, voice-agent-rollback-calls-in-progress, ai-phone-agent-how-many-simultaneous-calls-buffer, human-checks-every-ai-answer-time-saved-mistakes-missed, ai-agent-got-worse-how-many-days-to-notice
---

Keep it on a small share until it has handled about 150 conversations that somebody read, and at least one full week has passed. 150 gives you a 95% chance of meeting a fault that hits 1 conversation in 50. At 200 calls a day, 5% gets you there in 15 days. At 50 calls a day it takes 60, so give the agent 22% for two weeks instead.

## The table: days until you've probably seen it

Find your daily volume. That's all your calls or chats, including the ones people still handle.

^ Days until a fault in 2% of AI conversations has a 95% chance of showing up at least once, if every AI conversation gets read. Shares are rounded up
| Calls or chats a day | At 5% | At 10% | At 25% | At 100% | Share that does it in one week | In two weeks |
|---|---|---|---|---|---|---|
| 20 | 150 | 75 | 30 | 8 | not even 100% | 54% |
| 50 | 60 | 30 | 12 | 3 | 43% | 22% |
| 100 | 30 | 15 | 6 | 2 | 22% | 11% |
| 200 | 15 | 8 | 3 | 1 | 11% | 5.4% |
| 500 | 6 | 3 | 2 | 1 | 4.3% | 2.2% |
| 1,000 | 3 | 2 | 1 | 1 | 2.2% | 1.1% |

So 5% is a fine number if you get about 214 a day and wait two weeks, or about 430 a day and wait one. Anything under 7 days in this table is still 7 days for you, and I'll get to why.

The 2% is my example. Pick the rarest fault you'd want to catch before more customers meet the agent:

^ AI conversations needed for a 95% chance, and what that means at a 5% share
| Fault hits | To see it once | To see it 3 times | Days to see it once, 50 a day | 200 a day | 1,000 a day |
|---|---|---|---|---|---|
| 1 in 10 | 29 | 61 | 12 | 3 | 1 |
| 1 in 20 | 59 | 124 | 24 | 6 | 2 |
| 1 in 50 | 149 | 313 | 60 | 15 | 3 |
| 1 in 100 | 299 | 628 | 120 | 30 | 6 |

Once is enough for something harmful, like a wrong payment. For a clumsy answer you may want three before you call it a pattern, and three cost about twice as many conversations as one.

The maths is one line. With `v` conversations a day, share `s` and fault rate `f`, the chance of seeing it within `d` days is `1 - (1 - s × f)^(v × d)`. It's the same idea I used for [test runs before launch](/notes/how-many-eval-runs). Here the calendar gets a say too.

## A small share buys time, and that's all

It sounds like 5% should mean fewer burned customers. But on average you meet a 2% fault after 50 AI conversations, whatever the share. What the share changes is how many more pile up before somebody looks.

^ Average number of customers who get the 2% fault before you stop, if you stop at the first one you read
| Calls or chats a day | Share | AI conversations read every evening | Read once a week |
|---|---|---|---|
| 50 | 5% | 1.0 | 1.2 |
| 50 | 25% | 1.1 | 2.1 |
| 50 | 100% | 1.6 | 7 |
| 200 | 5% | 1.1 | 1.9 |
| 200 | 25% | 1.6 | 7 |
| 200 | 100% | 4.1 | 28 |
| 1,000 | 5% | 1.6 | 7 |
| 1,000 | 25% | 5.0 | 35 |
| 1,000 | 100% | 20 | 140 |

At 50 a day, going from 5% to 25% costs 0.1 extra bad conversations if you read them every evening, and saves you seven weeks. At 1,000 a day the small share really earns its keep, and nobody reads 1,000 chats in an evening anyway.

**So a small business should take a bigger share and read everything the same day.** This is for faults you can apologise for. If one mistake can move money or leak data, block it in code. A percentage only decides which customer gets it.

And if nobody acts, this is what each step costs:

^ Two example ramps, with a 2% fault that nobody fixes
| Step | AI conversations | Customers who get the fault | Rarest fault you'd have seen by now, at 95% |
|---|---|---|---|
| 50 a day: 22% for 2 weeks | 154 | 3 | 1.9% |
| then 50% for 1 week | 175 | 3.5 | 0.9% |
| then 100%, first week | 350 | 7 | 0.4% |
| 500 a day: 5% for 1 week | 175 | 3.5 | 1.7% |
| then 25% for 1 week | 875 | 17.5 | 0.3% |
| then 100%, first week | 3,500 | 70 | 0.07% |

The last column adds up the steps, so it only holds if the agent stays the same. Change the prompt, the model or a tool and the count starts again.

## When to stop early

One wrong payment or one leaked record: stop. No statistics needed.

For ordinary bad conversations you need a number, because a good agent has some too. If 1% of its conversations go wrong, there's only a 22% chance of 150 in a row without one. "Zero problems" would block nearly everyone.

The trap is looking every day. Say 5% bad is fine for you, and the agent really is at 5%. You keep a running total and pause when it's so high that a 5% agent would get there at most 5% of the time. That's the usual test, and it's meant for one look:

```bars False alarms within 150 AI conversations, for an agent that is exactly as good as you asked for
Look once, at 150 | 3.9 | 3.9%
Look every 50 | 7.2 | 7.2%
Look every 10 | 12.3 | 12.3%
Look after each one | 20.0 | 20%
```

Those are exact, and 20,000 simulated rollouts per row landed within half a point. If you get 10 AI conversations a day, "every 10" is every evening.

Here's a rule that already pays for the looking. Check it as often as you like and all the looks together give a false alarm 5% of the time:

^ Stop if you count this many bad ones. For "5% bad is fine", first 150 AI conversations. Shortened, the script prints every row
| Bad ones | Within the first |
|---|---|
| 3 | 9 |
| 4 | 17 |
| 5 | 27 |
| 6 | 37 |
| 8 | 60 |
| 10 | 86 |
| 12 | 112 |
| 15 | 150 |

I tested it on made-up agents, 20,000 rollouts each, looking after every conversation:

^ What the stop table does, simulated
| Really bad | It stops you by 150 | Half of those stops come by conversation | Bad conversations by then, on average |
|---|---|---|---|
| 5% (fine) | 5% | 33 | 7 |
| 10% | 66% | 59 | 8 |
| 15% | 98% | 34 | 6 |
| 20% | over 99.9% | 20 | 5 |

It's weak in the middle. An agent that's twice as bad as you wanted gets through a third of the time. So passing means "not terrible", and you still read what you find. A different "fine" rate needs a different table, and the script prints it.

Two counters, then. **The same fault three times: fix that fault. Too many bad ones of any kind: pause the rollout.** Calls already on the line are [a separate job](/notes/voice-agent-rollback-calls-in-progress).

### Don't put a percentage on one day

[Kustomer's guide](https://www.kustomer.com/resources/blog/cx-ops-playbook/) gives "an escalation rate above 25%" as an example of a pause trigger for the harder topics, reviewed daily. It doesn't say how many conversations that needs. So I took an agent that hands over 15% of its conversations, every day, never getting worse, and applied 25% to each day's number alone:

```bars Chance of at least one false pause in 14 days. Real rate 15%, pause above 25%
5 AI conversations a day | 92 | 92%
10 a day | 94 | 94%
20 a day | 62 | 62%
50 a day | 35 | 35%
100 a day | 4 | 4%
```

At 5 a day, two handovers is 40%. Use the running total and a count.

## Faults that 150 conversations can't show you

**Some faults keep a calendar.** Take 500 a day at 10%, with 5% of the week's traffic on Sundays, and a fault that hits 1 in 5 Sunday conversations. Start on Monday. By Friday you have about 298 conversations, and the simple maths says 95%. The real chance is zero, because Sunday hasn't happened. After the full week it's 97%. That's why 7 days is the floor. If you do something special at month end, stay small through one month end, or test that part separately.

**Some hit one group.** If a fault breaks 1 in 5 conversations for a group, you need 14 conversations from that group. The total depends on its size:

- Half your traffic: 29 AI conversations in total
- 1 in 10: 149
- 1 in 20: 299
- 1 in 50: 748

For a small group you care about, say callers in a second language, count its conversations separately. Or send that group more.

**Some never get noticed.** Everything above assumes somebody reads and spots it. If you wait for complaints, most of the table falls apart:

^ A 2% fault, by how many of the cases somebody notices
| Cases noticed | AI conversations for a 95% chance | Average number of customers hit before the first is noticed | Days, 50 a day at 25% |
|---|---|---|---|
| All | 149 | 1 | 12 |
| 4 in 5 | 186 | 1.3 | 15 |
| 1 in 2 | 299 | 2 | 24 |
| 1 in 20 | 2,995 | 20 | 240 |
| None | never | all of them | never |

I don't know what share of your customers complain, so the "1 in 20" is only an example. A polite wrong answer can easily be in the last row. When there are too many to read, [read a random sample](/notes/how-many-ai-agent-conversations-to-review-each-week) and treat the unread ones as unnoticed.

## Why 5% is awkward when you're small

5% of 20 is one call. If the split is random, 36% of your days have no AI call at all. At 50 a day, a week gives you anywhere from 11 to 24 (that covers 90% of weeks).

The dial isn't always the share, either. [Amazon Connect](https://docs.aws.amazon.com/connect/latest/adminguide/distribute-by-percentage.html) says of its random split that exact percentages "might or might not occur". On [Ada's email channel](https://docs.ada.cx/docs/channels/email/email-configuration/launch-controls) each person lands in an AI group or a human group, and the docs say they may keep that group when you change the percentage. **Count the conversations the agent really handled.**

You can also skip percentages: give the agent every call in a two-hour block and move the block each day, so mornings, evenings and the weekend all get a turn. Always giving it Tuesday afternoon teaches you about Tuesday afternoon.

## What the published advice gives you

I read these on 25 December 2026 and ran their numbers at two sizes. Alphabetical.

^ The last two columns are my calculation: chance that a 2% fault shows up at least once, if every AI conversation is read
| Guide | First live step | AI conversations at 50 a day | At 500 a day | Sees it, 50 a day | Sees it, 500 a day |
|---|---|---|---|---|---|
| [AssemblyAI](https://www.assemblyai.com/blog/voice-agent-launch-runbook) | 1 to 2% for a business day, then 10% for a full week with a weekend (counted here: the week) | 35 | 350 | 50% | 99.9% |
| [CallSphere](https://callsphere.ai/blog/ai-voice-agent-pilot-program-what-to-expect) | 10 to 20% for two weeks | 70 to 140 | 700 to 1,400 | 75 to 94% | over 99.9% |
| [Decagon](https://decagon.ai/glossary/what-is-canary-deployment) | 1 to 5%, usually 24 to 72 hours | 0.5 to 7.5 | 5 to 75 | 1 to 14% | 10 to 78% |
| [Future AGI](https://futureagi.com/blog/agent-rollout-strategies-2026/) | 1 to 5% for 24 to 72 hours | 0.5 to 7.5 | 5 to 75 | 1 to 14% | 10 to 78% |
| [Kustomer](https://www.kustomer.com/resources/blog/cx-ops-playbook/) | 5 to 10%, typically two to three weeks | 35 to 105 | 350 to 1,050 | 50 to 88% | 99.9% or more |
| [The Neural Base](https://theneuralbase.com/ai-for-customer-support/learn/intermediate/rollout-pattern/) | 5 to 10%, decide after 500 to 1,000 | takes 100 to 400 days | takes 10 to 40 days | over 99.9% | over 99.9% |
| [TestMu AI](https://www.testmuai.com/blog/voice-agent-production-readiness-checklist/) | 5% until 299 calls with no critical failure | takes 120 days | takes 12 days | 99.8% | 99.8% |

None of this makes them wrong. Most don't say what volume they have in mind, and hours can be plenty at 100,000 chats a day. CallSphere wants at least 500 calls over the whole pilot, and AssemblyAI tells you to gate on conversation counts. AssemblyAI and Future AGI also run a shadow stage first, where no customer hears the agent. I left that out. Those two and Decagon describe swapping a new version in for an old one, so a brand new agent has less to compare against. TestMu AI has the closest thing to this page: the same 149 and 299, worked out in days for 2,400 calls a day. I didn't find a version for 50.

[Arize](https://arize.com/glossary/canary-evaluation-ai-systems/) says low-traffic systems often can't run a meaningful canary. The same page says a small one still catches crashes, obviously broken behaviour and guardrail violations, just not a small quality gain. I agree, and a bigger share with a person reading gets you more out of it.

## Run it with your numbers

[ai-agent-rollout-days.py](/notes/ai-agent-rollout-days.py) is one file, only Python needed, and it sends nothing anywhere.

```bash run it
python3 ai-agent-rollout-days.py plan --volume 50 --share 5
python3 ai-agent-rollout-days.py stop --normal 5 --count 150
```

```text output of the first one
50 conversations a day, 5% to the AI = 2.5 a day on average
Days with no AI conversation at all: 8%
Fault in 2% of AI conversations, 100% of cases noticed, read every 1 day(s)

                          AI conversations   days at this share
  95% sure to see it 1x             149             60
  95% sure to see it 3x             313            126

Bad conversations before you stop, on average, if one case is enough: 1.0
Share that does it in 7 days: 42.7%
Share that does it in 14 days: 21.4%
```

Add `--fault`, `--noticed` and `--read-every` for your own case. `check` tests the day counts and the stop rule against made-up rollouts. The daily 25% pause, the Sunday fault and the identical threes came from separate runs that aren't in the file.

## Where this is weak

- **Conversations aren't separate coin flips.** If the same person calls three times about the same thing, that's closer to one conversation. In a simulation where results came in identical threes, the stop table's false alarms went from 5% to 29%. Count callers when you can.
- **95% isn't certain.** One rollout in 20 misses the 2% fault. If you have ten different faults like that, expect to miss some.
- **It finds faults. It doesn't prove the agent beats what you had.** That takes far more conversations.
- All volumes, fault rates and agents here are made up. Only the guides are real.

## Quick answers

### Can I skip the 5% stage if I only get 20 calls a day?

Skip the 5%, keep the caution. At 5% you'd wait 150 days. At 54% it's two weeks, with about 11 calls a day, and one person can read those every evening.

### How long should I stay at 25% or 50%?

At least one more full week each. By then you're looking for rarer faults: 299 conversations for one that hits 1 in 100, counting earlier ones only if the agent hasn't changed.

### We've had a clean week at 5%. Is that enough?

At 1,000 a day it's about 350 conversations, so a 2% fault would almost surely have shown up. At 50 a day it's about 17, and a 2% fault stays hidden 70% of the time.

## Sources

- [AssemblyAI: The voice agent launch runbook, 3 December 2026](https://www.assemblyai.com/blog/voice-agent-launch-runbook)
- [Ada: Launch controls for email, updated 20 August 2026](https://docs.ada.cx/docs/channels/email/email-configuration/launch-controls)
- [Amazon Connect: Distribute by percentage, read 25 December 2026](https://docs.aws.amazon.com/connect/latest/adminguide/distribute-by-percentage.html)
- [Arize: What is canary evaluation, updated 14 August 2026](https://arize.com/glossary/canary-evaluation-ai-systems/)
- [CallSphere: Running an AI voice agent pilot program, 8 April 2026](https://callsphere.ai/blog/ai-voice-agent-pilot-program-what-to-expect)
- [Decagon: What is canary deployment, read 25 December 2026](https://decagon.ai/glossary/what-is-canary-deployment)
- [Future AGI: Agent rollout strategies in 2026, updated 20 May 2026](https://futureagi.com/blog/agent-rollout-strategies-2026/)
- [Kustomer: The CX ops playbook, updated 21 September 2026](https://www.kustomer.com/resources/blog/cx-ops-playbook/)
- [The Neural Base: Rollout pattern, April 2026](https://theneuralbase.com/ai-for-customer-support/learn/intermediate/rollout-pattern/)
- [TestMu AI: Voice agent production readiness checklist, 16 December 2026](https://www.testmuai.com/blog/voice-agent-production-readiness-checklist/)
