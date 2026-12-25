---
name: Voice agent latency, measured right
kind: Debugging
short: Same calls, two stopwatches: the dashboard says 585 ms, the caller waited 877. Where the clock starts, and how to catch it.
metaTitle: How to Measure Voice Agent Latency From the Caller's Side
metaDesc: Voice agent dashboards often start the clock too late. Where to put it, four ways the number lies, and a caller-side test you can run.
h1: Your voice agent's latency dashboard starts the clock too late
published: 2026-12-23
updated: 2026-12-23
order: 5
group: Engineering
services: voice-ai-agents
related: 200ms-human-response-time-voice-ai-source, voice-agent-sentence-splitter-test, asyncio-event-loop-blocked, voice-agent-call-drops-after-exact-seconds, voice-agent-end-of-turn-defaults, opentelemetry-failed-to-detach-context-llm-streaming
---

Time your voice agent from the caller's side: last word out, first sound back. Then make the server's number match it. In the small simulation below, the dashboard says 585 ms at the median while the caller waits 877, on the same 30 calls. The dashboard starts its clock when the turn is handed to the LLM. By then the silence check and the speech-to-text have already used up a good part of the wait.

## Two clocks for one turn

```diagram One turn, two stopwatches
 caller talking ▓▓▓▓▓▓▓▓│
                        ├─ silence check ──┤
                        ├─ speech-to-text ─────┤
                        │                      │ LLM │ voice │
                        │                      │     │       ▼
 what the caller feels  ├─────────────────────────────────────┤  first sound
                                               │             │
 what my dashboard said                        ├─────────────┤
                                               ▲
                                        "turn released"
```

That one arrow is the whole problem. Voice code has a clean place where a turn starts: the moment the pipeline decides "the user is done" and calls the LLM. It's the obvious place for a timer, and I put mine there too. My dashboard ended up showing roughly half of what a caller felt.

## See it in 15 seconds

Here's the problem with no audio and no services, just delays and two stopwatches. 30 calls, four turns each:

^ voice-latency.py: the same 30 calls, seen from three places
| | Median | p95 |
|---|---|---|
| What the caller waited | 877 ms | 1,490 ms |
| Dashboard A, clock starts at turn release | 585 ms | 4,863 ms |
| Dashboard A without greetings | 510 ms | 1,076 ms |
| Dashboard B, clock starts when the caller stopped talking | 852 ms | 1,477 ms |

Dashboard A is wrong in both directions at once. The median looks great and the p95 looks like an outage. I set the ringing time and there are only four turns per call, so the size of that jump is my doing. The direction isn't.

## Four ways the number lies

1. **The clock starts at "turn released".** Everything before that is invisible, and that's where most tuning happens: silence window, transcript delay, turn detection.
2. **A stage that always takes 0 ms.** Same cause. If speech-to-text is timed from the release, and the release waits for the transcript, it reads zero forever. A stage that reads zero on every call is a broken stage.
3. **The greeting is in the chart.** It gets timed from the moment the call connects, ringing included. Count your samples: dashboard A has 150 for 120 turns, and that count is the easiest check you'll ever add.
4. **Hidden retries.** A watchdog that restarts speech-to-text when it goes quiet can fire on healthy turns, and the only sign is a bit of extra delay. Log every retry with the turn it belongs to, and chart the share of turns that had one.

## Where to put the clock

- **Start:** the end of the caller's last voiced audio. Voice detection only fires after some silence, so take its time and subtract that silence (`stop_secs` in Pipecat, for example).
- **End-of-turn wait:** from that point to the release. This is the silence window or the transcript, whichever is slower, so log both times.
- **LLM:** from the release to the first output.
- **Tools:** if that output is a tool call, the tool run plus the next LLM call get their own stage. Leave this out and your voice gets blamed for a slow database.
- **Voice:** from the first text meant for speaking to the first audible sound.
- **Two totals:** start to first sound, and start to first *useful* sound. "Let me check that for you" wins the first one without helping anybody. One system in [a benchmark from April](https://arxiv.org/abs/2604.04847) spoke after 3.9 seconds and gave the answer after 8.4.

With a streaming transcriber, the silence check and speech-to-text run at the same time, so you only pay for the slower one. (If yours waits for the silence and then uploads the clip, you pay for both.) That's worth knowing before you buy a faster transcriber. In [a November test of real agents](https://arxiv.org/abs/2611.19118) with streaming speech-to-text, it finished before the turn detector in over 99% of replies. Making it faster would have changed nothing.

The big frameworks now start the clock in the right place. Pipecat has a [user-bot latency observer](https://docs.pipecat.ai/server/utilities/observers/user-bot-latency-observer) and LiveKit reports [`e2e_latency`](https://docs.livekit.io/deploy/observability/data/). What they can't see is the trip to the caller and back. The same test put an independent listener on the other end:

^ What the framework said against what the listener waited, median
| | Reported | Heard | Missing |
|---|---|---|---|
| Pipecat, same machine | 2,371 ms | 2,616 ms | 9% |
| LiveKit Cloud | 2,417 ms | 3,090 ms | 22% |

Two more things from that paper. A tool call added about a second in every set-up, more than any difference between the frameworks. And one vendor's published 0.8 seconds was 2.4 at the listener's end. Neither number is a lie. They time different things, which is the whole point of this note.

## Don't look at latency on its own

You can always make this number better by interrupting people. Cut the silence window and the agent answers faster, and it also starts talking while somebody is thinking.

One [study on turn detection](https://arxiv.org/abs/2606.18094) shows the trade. The speech was picked to have lots of pauses, so read the direction and not the level:

^ Same recordings, two silence windows
| Silence window | Cut the speaker off early | Got the end right within 320 ms | Within 640 ms |
|---|---|---|---|
| 320 ms | 60% | 34% | 40% |
| 640 ms | 27% | 5% | 62% |

The longer window can hardly ever answer within 320 ms. Give it 640 and it's the better of the two, because it stopped interrupting.

So every latency chart needs a second line next to it: **how often did we cut someone off?** If you change the window and only show the first line, you'll fool yourself.

There are two ways to get both:

- **A model that listens to how something was said,** and not only to the silence after it. Test it on your own calls first. In that same study the authors' own model cut people off 5% of the time, and a popular open one did it slightly more often than plain silence.
- **Start the LLM early on a guess,** and throw the answer away if the person keeps talking. In [one benchmark](https://arxiv.org/abs/2606.13450) that saved 505 ms on average, and the authors put the extra work at about 28%.

While you're at it, test somebody saying "uh-huh" over your agent. In the November paper, two of the three systems stopped for nearly every one. In a few calls an "ok" said over the agent got registered as agreeing to the deal.

## A test caller that doesn't trust your server

You can't check the server's stopwatch with the server's stopwatch. So build a caller:

1. **Send audio like a phone does,** one 20 ms frame every 20 ms, silence included. Pushing the file in all at once hides the waiting.
2. **Fake the services, with delays you set.** If you know speech-to-text takes 300 ms and the LLM 400, you know what the total should be before you look at any chart.
3. **Let the caller keep its own time.** Clock starts at the last frame that has voice in it, stops at the first reply frame that isn't silence. Check your test clip for silence at the end. Mine had about a quarter of a second, so the caller's clock started late and hid part of the gap.
4. **Run it with several calls at once,** in a separate process from the server. Ten calls on one event loop find problems that one call never will.
5. **Match turn by turn.** Give each turn an id on both sides. Two medians can agree while half the turns are wrong.

These checks fail the run:

- The server's number *plus the network* is within 200 ms of the caller's for 95% of turns. Measure the network on its own first, with a fake agent that replies instantly. Without that step a correct server fails this check.
- The number of latency samples equals the number of turns.
- No stage reads zero on every turn. (If you start the LLM early, log when it really started, or this one fails for a good reason.)
- Speech-to-text retries stay under 2% of turns.
- The agent never starts while the test caller is in the middle of a pause.
- The p99 event loop delay stays under 50 ms. That one deserves [its own note](/notes/asyncio-event-loop-blocked).

These check the measurement, not the speed. When I fixed mine, the reported latency doubled and nothing had got slower. It had only become true.

## What this doesn't tell you

- The table comes from a simulation with made-up delays. It shows how the clock lies, not how fast voice agents are.
- A local test has no phone codec, no packet loss and no real network. A real call adds all of that, and the only way to know how much is to record one and measure the gap in the audio.
- The limits above are starting points. Set yours from your own calls.

[voice-latency.py](/notes/voice-latency.py) is the simulation. Standard library, one file.

## Quick answers

### What's a good response time for a voice agent?

People in normal conversation leave about 200 ms before answering a yes/no question, across [ten languages](https://www.pnas.org/doi/10.1073/pnas.0903616106). Voice agents today are usually well above that. At the other end, [a study with 54 people](https://arxiv.org/abs/2507.22352) tried 1.5, 4 and 6.5 seconds, and things got worse above 4. That was in VR with a talk button, so it isn't a phone call. I couldn't find good public data on the part in between, or on when callers hang up. If somebody quotes you a number for that, ask where it's from. Your own recordings are better: find where callers start talking over the bot or saying "hello?".

### Is the average good enough?

No. Averages hide the calls people hang up on. Use the median and p95, and p99 once you have a few thousand turns.

### Can I measure this on real calls?

Yes. Record both sides, find the end of the caller's speech and the start of the bot's, and take the gap. Do it for 50 calls and compare with your dashboard.

## Sources

- [Pipecat: UserBotLatencyObserver](https://docs.pipecat.ai/server/utilities/observers/user-bot-latency-observer)
- [LiveKit: observability data](https://docs.livekit.io/deploy/observability/data/)
- [Latency, speech recognition and turn-taking in voice agents: Pipecat, LiveKit and GPT-Live measured from outside, 2026](https://arxiv.org/abs/2611.19118)
- [Next-Turn: Duration-Aware Streaming Endpoint Detection, 2026](https://arxiv.org/abs/2606.18094)
- [Endpoint Anticipation, Interspeech 2026](https://arxiv.org/abs/2606.13450)
- [Maslych et al., Mitigating Response Delays in Free-Form Conversations, CUI 2025](https://arxiv.org/abs/2507.22352)
- [Stivers et al., Universals and cultural variation in turn-taking, PNAS 2009](https://www.pnas.org/doi/10.1073/pnas.0903616106)
