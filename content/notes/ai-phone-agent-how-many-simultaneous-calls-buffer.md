---
name: Calls at once for a phone agent
kind: Method
short: Common advice is your average plus 20%. At 5 calls at once that turns away 19% of callers. The table, the real number, and a script for your own call log.
metaTitle: AI Phone Agent: How Many Simultaneous Calls Do You Need?
metaDesc: Average plus 20% turns away 19% of callers at 5 calls at once. You need 11 lines, not 6. Table by size, redials, bursts, outbound and a free script.
h1: How many calls at once should your AI phone agent handle? Average plus 20% isn't enough for a small line
published: 2026-12-26
updated: 2026-12-26
order: 60
group: Engineering
services: voice-ai-agents, architecture-review, ai-automation
related: how-many-human-agents-after-ai-takes-calls, ai-voice-agent-uptime-sla-what-vendors-commit-to, voice-agent-rollback-calls-in-progress
---

Multiply the calls in your busiest hour by their length in minutes and divide by 60. That's your average number of calls at once, and you need a lot more lines than that. An average of 5 needs 11 lines to turn away under 1% of callers. The popular "add 20%" gives you 6, and turns away 19%. The 20% rule only gets reliably under 1% from an average of about 78.

## The 20% rule against the number you need

A "line" here is one call your setup can hold at the same time. Platforms call it concurrency.

^ Share of callers who find every line taken, if nobody waits and nobody redials. Calculated with Erlang B.
| Average calls at once | Lines with +20% | Turned away | Lines for under 1% | That's really |
|---|---|---|---|---|
| 1 | 2 | 20% | 5 | +400% |
| 2 | 3 | 21% | 7 | +250% |
| 3 | 4 | 21% | 8 | +167% |
| 5 | 6 | 19% | 11 | +120% |
| 10 | 12 | 12% | 18 | +80% |
| 20 | 24 | 6.6% | 30 | +50% |
| 40 | 48 | 3.0% | 53 | +32% |
| 80 | 96 | 0.94% | 96 | +20% |
| 100 | 120 | 0.57% | 117 | +17% |

So the rule fails small businesses and works for big call centres. Adding 30% gets you reliably under 1% from an average of about 42, and at 5 it still turns away 12%.

The advice is easy to find. ElevenLabs' [blog post](https://elevenlabs.io/blog/how-many-calls-can-an-ai-voice-agent-handle) from November 2026 says to add 20% to 30%, and its example is exactly this one: 5 calls on average, so 6 lines. [MyOperator](https://myoperator.com/blog/ai-voice-agent-concurrent-calls-capacity) says 20-30% too. [JustCall](https://justcall.io/blog/ai-voice-agent-concurrent-calls.html) uses the right formula, with two worked examples that match mine.

To be fair, some platforms put extra callers on hold or let you go over the limit for a while. Then 19% isn't lost, it's waiting. More on that below.

### Why a percentage doesn't work

Calls don't line up neatly. Some minutes nobody rings, then four people ring together. Those bumps grow roughly with the square root of the average, so a small line needs a much bigger share of headroom.

A better shortcut you can do on a phone: **average + 2.33 × the square root of the average, rounded up**. For 5 that's 10.2, so 11. It's the 99% setting in ElevenLabs' own [estimator docs](https://elevenlabs.io/docs/overview/administration/workspaces/concurrency-estimator), without the extra cushion they add when your numbers are rough. The blog post links to it, but its example doesn't use it. For averages from 2 to 40 it landed between 1 line too few and 3 too many.

## Get your average right first

^ Worked examples. Calls are in the busiest hour, not a daily average.
| Calls in the busiest hour | Minutes each | Average at once | +20% | Under 1% |
|---|---|---|---|---|
| 10 | 3 | 0.5 | 1 line, 33% turned away | 4 |
| 20 | 3 | 1 | 2 lines, 20% | 5 |
| 30 | 4 | 2 | 3 lines, 21% | 7 |
| 75 | 4 | 5 | 6 lines, 19% | 11 |
| 60 | 10 | 10 | 12 lines, 12% | 18 |
| 200 | 3 | 10 | 12 lines, 12% | 18 |
| 300 | 8 | 40 | 48 lines, 3% | 53 |

60 long calls and 200 short ones need the same lines. Only calls × minutes counts.

"Minutes" means from the moment the line is taken until it's free. Calls handed to a person can keep holding a line, and platforms count this differently. Plivo counts [every phone leg](https://www.plivo.com/docs/voice/concepts/account-limits), so a call forwarded to someone's mobile can take two. Amazon Connect [counts callers waiting in a queue](https://docs.aws.amazon.com/connect/latest/adminguide/amazon-connect-service-limits.html) but not external transfers. Ask yours.

For your own numbers, [phone-lines-needed.py](/notes/phone-lines-needed.py) is one file and only needs Python:

```bash run it
python3 phone-lines-needed.py plan --calls 75 --minutes 4 --outbound 5
```

```text output
75 calls an hour x 4 minutes / 60 = 5.00 calls at once on average

                        lines  turned away
average, no buffer          5          28%
average + 20%               6          19%
average + 30%               7          12%
1% turned away             11        0.83%

Your own outgoing calls keep 5 lines busy. Same limit, so:
  limit stays at 11   19% of callers turned away
  limit goes to 16    0.83%
```

## Find the real peak in your call log

Better than any formula: export your calls and count the overlaps. The script reads a CSV with a start time plus a length or an end time. I ran it on a [made-up log](/notes/made-up-agent-calls.csv) of five working days:

```bash run it
python3 phone-lines-needed.py log made-up-agent-calls.csv
```

```text output
2,347 calls, 4.0 minutes on average. Skipped: 0 unreadable, 0 with length 0.
Real peak:    14 calls at once, first at 2026-12-04 10:34:19, 5 seconds in total
Busiest hour: 2026-12-04 11:00, 5.63 calls at once on average

Sized from that hour:
                        lines  turned away
average, no buffer          6          24%
average + 20%               7          16%
average + 30%               8          10%
1% turned away             12        0.76%

The same log replayed with fewer lines (nobody redials):
     7 lines:   145 turned away, 6.2% of all calls
    12 lines:     4 turned away, 0.17% of all calls
    14 lines:     0 turned away, 0% of all calls

If that peak is the same as your current limit, the file is cut off: callers who
were turned away aren't in it. Run again with --limit to see how long you were full.
```

The peak was 14 and lasted 5 seconds. You don't have to buy 14. You do have to know that 7 loses 145 calls that week.

That last warning matters. If you have 10 lines and the log peaks at exactly 10, you've found your limit and not your demand. Some platforms don't log the refused call at all. Plivo says an API call refused at the limit leaves [no entry in your call logs](https://www.plivo.com/docs/voice/concepts/account-limits).

## People ring straight back

Erlang B assumes a caller who's turned away disappears. Real people hit redial. I simulated callers where 80% try again after 5 to 30 seconds, up to 5 tries. Those numbers are my guess, so change them.

^ Made-up callers, 300,000 per row. 80% of those turned away ring back.
| Average | Lines | Formula | Fails on first try | Attempts refused | Never gets through |
|---|---|---|---|---|---|
| 5 | 6 | 19% | 26% | 42% | 15% |
| 5 | 11 | 0.8% | 1.1% | 2.0% | 0.4% |
| 10 | 12 | 12% | 18% | 29% | 8.7% |
| 10 | 18 | 0.7% | 1.0% | 1.7% | 0.4% |
| 40 | 48 | 3.0% | 5.4% | 7.8% | 1.8% |
| 40 | 53 | 0.8% | 1.3% | 1.8% | 0.4% |

On a line that's too small, redials make it worse for everybody: 1 in 4 callers now fails on the first try, and 42% of all attempts bounce. With enough lines they barely matter. Also, count people and not attempts when you read a "failed calls" chart, because one annoyed caller can be five rows.

## Adverts, text campaigns and outages

Same business, 5 calls at once on a normal day, 4 minutes each. Then something makes extra people call. All three events are invented:

^ The hour after it starts, average of 1,500 made-up days. Extra calls arrive 10, 20 and 5 minutes after the start on average.
| What happened | Extra calls | 6 lines | 11 lines | Lines for under 1% |
|---|---|---|---|---|
| Nothing | 0 | 19% | 0.9% | 11 |
| Advert | 40 | 40% | 13% | 19 |
| Text campaign | 100 | 55% | 27% | 25 |
| Outage | 100 | 61% | 42% | 44 |

I wouldn't size for the outage row. Cheaper moves:

- **Spread your own texts.** If those 100 calls arrive evenly over two hours, the average goes from 5 to 8.3, and 16 lines are enough where 25 were needed before.
- **Hold instead of refuse.** With 11 lines and up to 3 minutes on hold, the advert cuts off 4% of callers where it turned away 13%. In the outage it's still 36%, so hold alone won't save you there.
- **Have something for the overflow:** a short message, a text back, or a number that rings a person.

The script does this too, with `--burst 40 --spread 10`. It sizes for the worst moment, so it asks for a few more lines than this table.

## Outgoing calls eat the same lines

On many platforms inbound and outbound share one limit. If your agent also makes calls, a campaign takes lines away from people ringing you. I simulated a dialler that starts the next call the second it's allowed to, with 5 inbound calls at once on average:

^ Made-up calls. The dialler keeps its lines busy all the time, which is the worst case.
| Limit | Dialler may use | Callers turned away |
|---|---|---|
| 11 | 0 | 0.8% |
| 11 | 3 | 7.1% |
| 11 | 5 | 19% |
| 11 | all 11 | 100% |
| 16 | 5 | 0.8% |

So size inbound first, then **add** the outbound lines on top. And cap the dialler. Retell has [reserved inbound concurrency](https://docs.retellai.com/deploy/concurrency) for this. ElevenLabs keeps batch calls to [50% of the workspace limit or 70% of the agent's](https://elevenlabs.io/docs/eleven-agents/phone-numbers/batch-calls), whichever is lower. A half-and-half split on 11 lines still gives you the 19% row.

## What the caller hears at the limit

It depends on the platform, and several don't say. This is what the official docs said on 25 December 2026. Alphabetical, no ranking.

^ Documented behaviour when the limit is reached. "Not stated" means I didn't find it on the linked page.
| Platform | What happens to the call | What the caller hears |
|---|---|---|
| [Amazon Connect](https://docs.aws.amazon.com/connect/latest/adminguide/amazon-connect-service-limits.html) | Over the active calls quota, there's no path for the call | A reorder tone, also called fast busy |
| [ElevenLabs Agents](https://elevenlabs.io/docs/eleven-agents/guides/call-queueing) | Queue on (default for new agents; works on Twilio and SIP trunk numbers): held up to 180 seconds unless you change it, then hung up. Queue off: rejected immediately | Hold audio while queued. For a rejection, not stated |
| [Exotel](https://developer.exotel.com/docs/faqs/voice-faqs) | "Queued or rejected" | A busy signal when rejected |
| [LiveKit Cloud](https://docs.livekit.io/deploy/admin/quotas-and-limits) | New operations fail until there's room again | Not stated |
| [Plivo](https://www.plivo.com/docs/voice/concepts/account-limits) | Rejected immediately, never queued. "No ring, no connection, no grace period" | Tone not stated |
| [Retell](https://docs.retellai.com/deploy/concurrency) | Waits about 40 seconds for a free slot, then goes to your fallback number. No fallback: the call ends | Not stated for the wait |
| [Telnyx SIP trunks](https://developers.telnyx.com/docs/voice/sip-trunking/configuration/concurrent-limits) | This page covers outbound: a SIP 403 error | Not stated |
| [Twilio](https://www.twilio.com/docs/api/errors/10004) | Error 10004. Inbound and outbound count together | Not stated |
| [Vapi](https://docs.vapi.ai/calls/call-concurrency) | You can't accept an inbound call until a slot is free. Its [queue guide](https://docs.vapi.ai/calls/call-queue-management) builds a waiting line in Twilio | Not stated |

You often have two or three of these in a row: the phone provider, the agent platform, and the speech models behind it. The smallest limit wins. There's often a separate cap on new calls per second too, and a burst can hit that one first.

The only way to be sure: set the limit to 1 on a test number, call it from two phones, and listen.

### If callers get held

^ Made-up callers who never hang up on their own. "Cut off" means no line got free in time.
| Average | Lines | Longest hold | Have to wait | Average wait if they get through | Cut off |
|---|---|---|---|---|---|
| 5 | 6 | 40 s | 29% | 19 s | 14% |
| 5 | 6 | 180 s | 46% | 79 s | 6.0% |
| 5 | 11 | 40 s | 1.3% | 17 s | 0.3% |
| 5 | 11 | 180 s | 1.5% | 39 s | 0.0% |

A hold queue turns "19% lost" into "almost half wait, and 6% still get cut off". Fewer lost calls, but you got an AI so people wouldn't be on hold.

## What to do with this

1. Take your busiest hour, not your average day. Calls × minutes ÷ 60.
2. Look up the lines for under 1%, or run the script. Pick 2% or 5% if a missed call is cheap for you.
3. Add the lines your outbound calls use.
4. Check every limit in the chain, and ask what counts as a call.
5. Decide what happens to caller number 12: hold, message, or a person.
6. Run the log after a month. The formula assumes your forecast is right. If you get 25% more calls than planned, 11 lines turn away 2.8% and not 0.8%.

This is about lines. If calls get passed on to people, that's a different sum: [how many people you still need](/notes/how-many-human-agents-after-ai-takes-calls). And when the platform itself is down, more lines don't help, so [check what the vendor commits to](/notes/ai-voice-agent-uptime-sla-what-vendors-commit-to).

## How I checked it

- **Published table.** I compared the script with an [Erlang B table](https://www.montana.edu/aolson/ee447/erlang-table.pdf) hosted by Montana State University: 1,188 values for 1 to 99 lines. No differences beyond rounding in the last digit. Row 100 has a typo in the PDF, so I skipped it.
- **Simulation.** [phone-lines-sim.py](/notes/phone-lines-sim.py) plays 300,000 made-up callers per case. For 5 calls on 6 lines it says 19.08% (give or take 0.22), and the formula says 19.18%. All seven cases agree within that margin. Making every call the same length, or mixing many short calls with a few very long ones, hardly changes it.
- **Log reader.** On 300 random logs the peak matched a second-by-second count every time.

Not covered: callers who hang up while on hold, and what any platform really does at its limit. I read their docs, I didn't test them.

## Quick answers

### How many calls can an AI phone agent take at the same time?

As many as the smallest limit in your setup allows: phone provider, agent platform or speech models. For what you need, take the calls in your busiest hour × minutes ÷ 60, then look up the lines for under 1% turned away. An average of 5 needs 11, and 10 needs 18.

### Is a 20% buffer enough for an AI voice agent?

Only for big phone lines. Average plus 20% turns away 19% of callers at 5 calls at once, 12% at 10 and 3% at 40. It gets reliably under 1% from an average of about 78.

## Sources

- [ElevenLabs blog: how many calls can an AI voice agent handle, 19 November 2026, updated 22 December 2026](https://elevenlabs.io/blog/how-many-calls-can-an-ai-voice-agent-handle)
- [ElevenLabs docs: concurrency estimator](https://elevenlabs.io/docs/overview/administration/workspaces/concurrency-estimator)
- [ElevenLabs docs: call queueing](https://elevenlabs.io/docs/eleven-agents/guides/call-queueing)
- [ElevenLabs docs: batch calls](https://elevenlabs.io/docs/eleven-agents/phone-numbers/batch-calls)
- [JustCall: AI voice agent concurrent calls, updated 2 December 2026](https://justcall.io/blog/ai-voice-agent-concurrent-calls.html)
- [MyOperator: AI voice agent concurrent calls, updated 10 October 2026](https://myoperator.com/blog/ai-voice-agent-concurrent-calls-capacity)
- [Erlang B traffic table by Dan Dexter, hosted by Montana State University](https://www.montana.edu/aolson/ee447/erlang-table.pdf)
- [Amazon Connect: service quotas](https://docs.aws.amazon.com/connect/latest/adminguide/amazon-connect-service-limits.html)
- [Exotel: Voice API FAQs](https://developer.exotel.com/docs/faqs/voice-faqs)
- [LiveKit: quotas and limits](https://docs.livekit.io/deploy/admin/quotas-and-limits)
- [Plivo: account and feature limits](https://www.plivo.com/docs/voice/concepts/account-limits)
- [Retell: concurrency and limits](https://docs.retellai.com/deploy/concurrency)
- [Telnyx: concurrent call limits](https://developers.telnyx.com/docs/voice/sip-trunking/configuration/concurrent-limits)
- [Twilio: error 10004, modified 9 June 2026](https://www.twilio.com/docs/api/errors/10004)
- [Vapi: call concurrency](https://docs.vapi.ai/calls/call-concurrency)
- [Vapi: call queue management](https://docs.vapi.ai/calls/call-queue-management)
