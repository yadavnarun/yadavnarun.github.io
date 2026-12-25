---
name: The line that went quiet
kind: Debugging
short: How long each WebSocket client takes to notice that speech-to-text stopped answering, and the two checks that catch it.
metaTitle: Voice Agent Stops Hearing the Caller Mid-Call, No Error
metaDesc: Your voice agent goes deaf mid-call and logs nothing. I timed how long Python and Node WebSocket clients take to notice, and tested two checks.
h1: Why your voice agent stops hearing the caller mid-call, with no error
published: 2026-12-25
updated: 2026-12-25
order: 41
group: Engineering
services: voice-ai-agents, architecture-review
related: voice-agent-call-drops-after-exact-seconds, asyncio-event-loop-blocked, llm-stream-cut-off-no-error
---

Your speech-to-text WebSocket went quiet without closing, and most clients don't treat that as an error. Either the connection is dead, or it's alive and the provider stopped transcribing. Dead: plain aiohttp and Node never noticed in my 90 second tests, and Python `websockets` took 31 to 48 seconds or never. Alive but stuck: nothing I tested noticed. You need a short ping deadline and a "speech heard, no transcript" timer.

This one is about a call that stays up while the agent goes deaf. If the call itself ends, look up the second it died in [the call drop table](/notes/voice-agent-call-drops-after-exact-seconds).

## How long each client takes to notice

I put a small proxy between each client and a fake speech server on my laptop. After a few good seconds it breaks the line in one of three ways, and never closes anything:

```diagram Three ways to go quiet
              your audio            pings              transcripts
swallowed     read, thrown away     no answer          none
blocked       not even read         no answer          none
stuck         arrives fine          answered           none
```

Swallowed and blocked are both dead lines. In the second one your send buffer also fills up. Stuck is a healthy connection to something that no longer transcribes.

^ Seconds from the break until the client's read loop ended or raised. "Never" means nothing in 90 seconds. Fake server, made-up audio, 50 chunks a second.
| Client | Swallowed | Blocked | Stuck |
|---|---|---|---|
| aiohttp 3.14.5, defaults | never | never, `send` hangs from about 37 | never |
| aiohttp, `heartbeat=30` | 46 to 47 | 46 to 47 | never |
| aiohttp, `heartbeat=4` | 6 | 6 | never |
| LiveKit Agents 1.9.7, `inference.STT` | 6 | 6 | never |
| Node 24.15 built-in `WebSocket` | never | never | never |
| Node `ws` 8.23.4, defaults | never | never | never |
| Node `ws`, my ping check every 3 s | 4 | 4 | never |
| OpenAI Python SDK 3.76.1, realtime | 48 | never, `send` hangs from 12 | never |
| `websockets` 17.4, defaults | 31 to 48 | 31 or **never** | never |
| `websockets`, ping 2 s, timeout 4 s, close 1 s | 6 | 6 | never |

The whole right column is "never". A pong only says the other machine is there. It says nothing about whether anyone is transcribing.

Your logs won't help much either. In the swallowed case plain aiohttp accepted 4,500 more sends in those 90 seconds, and `websockets` took 1,901 before it complained. "Audio sent" keeps counting up the whole time.

### Three things I didn't expect

**`websockets` needs longer than 40 seconds.** The docs say it [pings every 20 seconds and waits 20 more](https://websockets.readthedocs.io/en/stable/topics/keepalive.html). Then it tries to say goodbye and waits for `close_timeout`, 10 seconds by default. So it's 30 to 50 after the break, depending on when the last ping went out.

**And sometimes its ping timeout does nothing.** If the server stops reading, your audio fills the send buffer. When the deadline passes, the library tries to [write a close message into that full buffer](https://github.com/python-websockets/websockets/blob/17.4/src/websockets/asyncio/connection.py#L919) and waits there with no time limit. I looked inside at 75 seconds: state `CLOSING`, and the keepalive task was still waiting. With 16 kHz audio it hung when the line broke 2 seconds in, and got away at 31 seconds when it broke 19 seconds in, because the buffer wasn't full yet. How much fits depends on your system. An [older report of `send()` never returning](https://github.com/python-websockets/websockets/issues/1563) was closed as fixed in 14.2. This way of getting there still works on 17.4.

**aiohttp notices and doesn't tell you.** When its heartbeat fails, you get one message of type `ERROR` and the loop ends. No exception. If your loop only looks at `TEXT`, it just finishes as if the call was over.

## Check 1: is the line dead?

Set a short ping deadline, and put a limit on every send.

```python the ping deadline
# websockets: raises within about 5 to 7 seconds
ws = await websockets.connect(url, ping_interval=2, ping_timeout=4, close_timeout=1)

# aiohttp: gives up 6 seconds after the last message (heartbeat, plus half of it)
ws = await session.ws_connect(url, heartbeat=4)
```

```python websockets also needs this, for the full buffer
async def send(ws, data, limit=5.0):
    try:
        await asyncio.wait_for(ws.send(data), limit)
    except asyncio.TimeoutError:
        ws.transport.abort()
        raise ConnectionError(f"speech-to-text server took no data for {limit:g} s") from None
```

Even the short ping hung when I filled a small buffer very fast. With the send limit it gave up after 8 seconds.

```python and aiohttp needs this, for the silent ending
async for msg in ws:
    if msg.type == aiohttp.WSMsgType.ERROR:
        raise ConnectionError("speech-to-text connection lost") from ws.exception()
    ...
```

Don't use a plain "no message for 5 seconds" timeout. A caller who's looking for their card is quiet too. Pings work because [the other side must answer them](https://www.rfc-editor.org/rfc/rfc6455#section-5.5.2) even when nobody talks.

In Node, `ws` leaves pinging to you, and its README [has the pattern](https://github.com/websockets/ws/blob/8.23.4/README.md#how-to-detect-and-close-broken-connections). Copy the server example, with a shorter interval. The client example only waits for pings from the other side, so it kills a healthy line if your provider doesn't send any. The built-in `WebSocket` has no ping method, so there you need the second check, or a ping message in the provider's own protocol if it has one.

**The cost of a short deadline:** if your own code [blocks the event loop](/notes/asyncio-event-loop-blocked), you can kill a healthy line. On a quiet connection, LiveKit's 6 second check gave up in six out of six tries where I blocked the loop for 5 or 7 seconds, and never at 3. aiohttp with `heartbeat=4` died even at 3 seconds if a ping had just gone out. `websockets` survived all nine blocks, but I doubt I ever hit it with a ping in flight.

## Check 2: did speech go in and nothing come out?

You already have a voice detector (VAD) running for turn-taking. Use it. If it heard speech and no transcript came back in 4 seconds, the line is stuck.

```python the whole timer
class SpeechTimer:
    def __init__(self, limit=4.0, min_speech=0.5):
        self.limit, self.min_speech = limit, min_speech
        self.since, self.voiced = None, 0.0

    def audio(self, is_speech, seconds, now):
        """Call for every chunk you send, silence too. now = time.monotonic()."""
        if is_speech:
            if self.since is None:
                self.since = now
            self.voiced += seconds
        if self.since is None or now - self.since < self.limit:
            return False
        alarm = self.voiced >= self.min_speech
        self.reset()
        return alarm

    def transcript(self, text):
        """Call for every transcript, interim or final."""
        if text.strip():
            self.reset()

    def reset(self):
        self.since, self.voiced = None, 0.0
```

The clock starts at the *oldest* speech without an answer. If you count from the last time they spoke, a caller who says "hello? hello?" every two seconds keeps resetting it, and that's exactly what people do when nobody answers.

4 seconds assumes you have interim transcripts on. If you only get finals, use your longest normal sentence plus the time a final takes, or it'll go off in the middle of a long story.

### What to do when it goes off

Noise fools voice detectors, so one alarm isn't proof. Replaying the audio is a decent test:

1. Open a new connection and send the unanswered audio again.
2. If a transcript comes back, the old line was stuck. Carry on. The caller only noticed a pause.
3. If the new line is silent too, stop reconnecting. It's noise, or the provider is down. Ask the caller to repeat, or switch provider.

I ran both checks against the fake server. A "sentence" is a loud square wave, and noise is a softer one that fools my detector and never gets a transcript.

```text python3 stt_liveness_test.py
healthy line                   4 of  4 sentences heard
caller silent for 24 s         0 of  0 sentences heard
one cough                      0 of  0 sentences heard
noise, no words                0 of  0 sentences heard
    7 s: speech but no transcript, reconnected and replayed
    11 s: still nothing on a new line, so ask the caller or switch provider
dead at 5 s                    4 of  4 sentences heard
    11 s: connection dead, reconnected and replayed
dead at 5 s, timer only        4 of  4 sentences heard
    10 s: speech but no transcript, reconnected and replayed
dead at 5 s, checks off        1 of  4 sentences heard
stuck at 5 s                   4 of  4 sentences heard
    10 s: speech but no transcript, reconnected and replayed
stuck at 5 s, checks off       1 of  4 sentences heard
stuck at 5 s, hello? hello?   10 of 10 sentences heard
    10 s: speech but no transcript, reconnected and replayed
OK
```

If you only have time for one, take the timer. It catches a dead line too, once the caller speaks, and the ping check finds it even while they're silent. Keep the send limit either way: a `send` that hangs would hold up the timer as well.

## What LiveKit and Pipecat already do

**LiveKit Agents 1.9.7.** The dead line is handled in most of its streaming speech-to-text plugins since [1.8.10](https://github.com/livekit/agents/pull/8123): it pings after 2 quiet seconds and [raises after 6](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/types.py#L153). I ran that. The rest I read:

- The stuck line has an event, `user_transcription_timeout`. You have to [set `transcription_timeout`](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/voice/agent_session.py#L449) yourself, because it's `None` by default. It [only emits the event](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/voice/agent_activity.py#L3017), so reconnecting is your job.
- It counts from the end of speech, and [new speech cancels it](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/voice/audio_recognition.py#L1573). By my reading, "hello? hello?" keeps pushing it back.
- OpenAI Realtime sessions still [read the socket with no limit](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/llm/_realtime/openai.py#L1216). [Issue 9404](https://github.com/livekit/agents/issues/9404) measured no error after 60 seconds. A fix was open when I looked.

**Pipecat 1.19.0.** I only read this one.

- It's built on `websockets`, and the nine speech-to-text services I opened don't change the ping settings. It [shortens the close wait to 2 seconds](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/services/websocket_service.py#L97), so I'd expect 22 to 42 seconds on a dead line. It also [limits each send to 5 seconds](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/services/websocket_service.py#L102), which covers the full buffer.
- AWS Transcribe is the exception: [pings are switched off](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/services/aws/stt.py#L454-L455). [Issue 6327](https://github.com/pipecat-ai/pipecat/issues/6327) explains what that does. It was open when I looked.
- For the stuck line there's [`on_user_turn_stop_timeout`](https://docs.pipecat.ai/api-reference/server/utilities/turn-management/turn-events), after [5 seconds by default](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/turns/user_turn_controller.py#L154). The docs say such a turn often has no transcript, from a cough or noise. It ends the turn. I saw nothing there that reconnects.

## Who measured this first

The dead-line half was already done well for LiveKit. [Issue 7900](https://github.com/livekit/agents/issues/7900) timed four speech plugins in October 2026: three never noticed in 75 seconds and Deepgram's took 45.4. [Rehan Sanjay Venkatesan](https://github.com/Rehansanjay/livekit-stt-halfopen) took that probe to the other streaming plugins, and reran it in December: all 13 that could be measured raise in about 6 seconds on 1.9.6. They also [pointed out from the code](https://community.livekit.io/t/measured-7-of-18-tts-plugins-never-notice-a-dead-connection-on-1-9-6-so-fallbackadapter-never-switches/2828) that a server which still answers pings would get past the fix. The last cell of my LiveKit row is that case, measured.

And the stuck line does happen:

- One team [saw it with Deepgram, AssemblyAI and Sarvam](https://community.livekit.io/t/streaming-stt-websockets-silently-stall-mid-session-multiple-providers-should-agents-have-built-in-stt-liveness-recovery/1790) and says a timer like check 2, plus recovery, took abandoned calls in one deployment from about 23% to single digits. The post says the socket "looks half-open", so I can't tell which kind theirs was.
- A [Gemini Live user](https://discuss.ai.google.dev/t/gemini-3-5-transcribe-live-sessions-stay-connected-but-silently-stop-returning-transcripts/180230) had sends succeeding, nothing coming back, and a restart of that one session fixing it. Their SDK version uses `websockets` with default pings, so I think a dead line would have raised at some point. That points to stuck.

## Break your own agent

[ws_freeze_proxy.py](/notes/ws_freeze_proxy.py) is the proxy, one file, standard library. Point your agent's speech-to-text URL at it, talk, and see what happens after 20 seconds. Do it on a test setup, and run it once per mode.

```bash the three modes are dead (swallowed), full (blocked) and deaf (stuck)
$ python3 ws_freeze_proxy.py --to your-stt-host:443 --tls --mode deaf --after 20
ws://127.0.0.1:8900 -> your-stt-host:443, deaf 20 s after each connect
```

If your agent says nothing and logs nothing, you've found it. The other files: [ws_freeze_measure.py](/notes/ws_freeze_measure.py) and [ws_freeze_node.mjs](/notes/ws_freeze_node.mjs) make the table, [stt_liveness.py](/notes/stt_liveness.py) has both checks, and [stt_liveness_test.py](/notes/stt_liveness_test.py) tests them with `websockets`.

## What I didn't check

- **No real provider.** Everything ran on one Mac against a fake server. I tried the proxy's `--tls` with a local certificate only. Real providers may not like 4 seconds of audio arriving at once.
- **No real network loss.** When packets vanish, your system also gives up at some point. On Linux that's [about 15 minutes or more](https://docs.kernel.org/networking/ip-sysctl.html) with default settings, so don't wait for it.
- **4 seconds and 0.5 seconds are my picks.** Log how long your transcripts normally take, and set the limit well above that. A single "yes" of 0.4 seconds never sets the timer off, so a caller who only gives one-word answers can sit on a stuck line unnoticed. A lower `min_speech` catches that, and more coughs too.
- **Not every deaf agent is this.** Muted audio, a wrong sample rate or a stuck turn detector look the same to the caller. The timer won't catch muted audio (there's no speech to hear) or a stuck turn detector (the transcripts still arrive). If it goes off and a new line doesn't help, check the sample rate.

## Sources

- [livekit/agents issue 7900: STT and silently dropped WebSockets](https://github.com/livekit/agents/issues/7900)
- [livekit/agents pull 8123: detect stalled STT connections](https://github.com/livekit/agents/pull/8123)
- [livekit/agents issue 9404: OpenAI Realtime and GPT-Live](https://github.com/livekit/agents/issues/9404)
- [livekit-stt-halfopen: all plugins measured](https://github.com/Rehansanjay/livekit-stt-halfopen)
- [LiveKit community: streaming STT silently stalls](https://community.livekit.io/t/streaming-stt-websockets-silently-stall-mid-session-multiple-providers-should-agents-have-built-in-stt-liveness-recovery/1790)
- [Google AI forum: Gemini Live stops returning transcripts](https://discuss.ai.google.dev/t/gemini-3-5-transcribe-live-sessions-stay-connected-but-silently-stop-returning-transcripts/180230)
- [Pipecat 1.19.0: websocket_service.py](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/services/websocket_service.py)
- [Pipecat issue 6327: AWS Transcribe keepalive](https://github.com/pipecat-ai/pipecat/issues/6327)
- [websockets: keepalive and latency](https://websockets.readthedocs.io/en/stable/topics/keepalive.html)
- [aiohttp: ws_connect reference](https://docs.aiohttp.org/en/stable/client_reference.html)
- [RFC 6455: the WebSocket protocol](https://www.rfc-editor.org/rfc/rfc6455)
- [Linux kernel: tcp_retries2](https://docs.kernel.org/networking/ip-sysctl.html)
