---
name: End-of-turn defaults, all in one place
kind: Rules
short: How long LiveKit, Pipecat, OpenAI Realtime, Deepgram, Vapi and others wait by default before they decide the caller is done. Read from source, with the waits that add up kept apart from the ones that don't.
metaTitle: Voice Agent End-of-Turn Defaults: LiveKit, Pipecat, Vapi
metaDesc: Default silence and end-of-turn settings for nine voice stacks, read from source and API docs. What starts each clock, what adds up, and a replay script.
h1: How long each voice stack waits before it decides you're done talking
published: 2026-12-25
updated: 2026-12-25
order: 31
group: Engineering
services: voice-ai-agents
related: voice-agent-latency-wrong-span, 200ms-human-response-time-voice-ai-source, voice-agent-sentence-splitter-test, voice-agent-stops-hearing-caller-silent-websocket, whatsapp-bot-wait-time-multiple-messages
---

By default, OpenAI Realtime ends a turn after 500 ms of silence and Gemini Live after roughly 800 ms. LiveKit Agents 1.9.7 waits 0.3 seconds if its turn model says you're done and 2.5 if it doesn't. Pipecat 1.19.0 asks its model after 0.2 seconds and ends the turn anyway at about 3.2. Deepgram's famous 10 ms only closes a piece of transcript. ElevenLabs Agents and Retell don't document a number for their own turn decision.

These numbers measure different things, so there are two tables. Rows are alphabetical. I read everything on 25 December 2026. "Not documented" means I didn't find it in the official docs or API reference, and nothing more than that.

## Silence timers

These count quiet time and don't care what you said.

^ Settings where silence, or a fixed wait after the transcript, is the only input
| Stack | Setting | Default | Clock starts at | Stacks with | Source |
|---|---|---|---|---|---|
| Deepgram Nova | `endpointing` | 10 ms | Start of a pause, by its voice detector | Whatever ends the turn in your code | [API reference](https://developers.deepgram.com/reference/speech-to-text/listen-streaming), [docs](https://developers.deepgram.com/docs/endpointing) |
| Deepgram Nova | `utterance_end_ms` | Off. Minimum 1,000 ms | End time of the last finalized word | Runs next to `endpointing` | [Docs](https://developers.deepgram.com/docs/utterance-end) |
| Gemini Live | `silenceDurationMs` | "approximately 800ms" in the guide, no number in the API reference | Detected non-speech | Not documented | [Guide](https://ai.google.dev/gemini-api/docs/live-guide), [reference](https://ai.google.dev/api/live) |
| LiveKit Agents 1.9.7 | `min_silence_duration` (voice detector) | 0.25 s built in, 0.55 s in the Silero plugin | Detector stops hearing speech | Overlaps with `min_delay` | [vad.py line 64](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/inference/vad.py#L64), [plugin line 64](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-plugins/livekit-plugins-silero/livekit/plugins/silero/vad.py#L64) |
| LiveKit Agents 1.9.7 | `min_delay` | 0.3 s in a default session, 0.5 s without the audio turn model | End of speech, backdated | Overlaps with the voice detector | [turn.py lines 155 to 167](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/turn.py#L155-L167) |
| OpenAI Realtime, `server_vad` | `silence_duration_ms` | 500 ms | Silence | Not documented | [Python SDK 3.76.1, line 68](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/types/realtime/realtime_audio_input_turn_detection.py#L68) |
| Pipecat 1.19.0 | `VADParams.stop_secs` | 0.2 s | Detector stops hearing speech | Runs first, the rest comes after | [vad_analyzer.py line 27](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/audio/vad/vad_analyzer.py#L27) |
| Pipecat 1.19.0, speech timeout strategy (opt-in) | `user_speech_timeout` | 0.6 s | When `stop_secs` has passed | Adds to `stop_secs` | [strategy, line 52](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/turns/user_stop/speech_timeout_user_turn_stop_strategy.py#L52) |
| Retell | `responsiveness` | 1, which means no minimum wait | Caller stops | It's a floor on the whole response time. Retell's own turn decision has no documented timing | [Settings](https://docs.retellai.com/build/conversation-flow/global-setting) |
| Retell, custom transcription only | `endpointing_ms` | 1,000 ms for Deepgram and Azure, 1,500 for Soniox and AssemblyAI. Not documented for the presets | Not documented | Separate from `responsiveness` | [Transcription modes](https://docs.retellai.com/build/transcription-mode) |
| Vapi | `transcriptionEndpointingPlan` | 0.1 s after punctuation, 0.5 after a number, 1.5 after neither | The transcript | Transcript delay before, LLM and voice after | [API schema](https://api.vapi.ai/api-json), [guide](https://docs.vapi.ai/customization/voice-pipeline-configuration) |
| Vapi | `waitSeconds` | 0.4 s | The two docs disagree, see below | Comes after the turn has ended | Same two |

Vapi's plan only applies if the transcriber has no turn detection of its own and you haven't picked a smart endpointing plan.

## Models with a time limit

Here a model guesses whether you're finished. The big number is what happens when it keeps saying "not yet".

^ Settings where a model decides and a timer is the backstop
| Stack | Setting | Default | Clock starts at | Stacks with | Source |
|---|---|---|---|---|---|
| AssemblyAI streaming, `balanced` | `min_turn_silence`, `max_turn_silence` | First check at 128 ms, forced end at 1,280 | Silence | Same silence, not one after the other | [Turn detection](https://www.assemblyai.com/docs/streaming/turn-detection) |
| Deepgram Flux | `eot_threshold`, `eot_timeout_ms` | Confidence 0.7, forced end at 5,000 ms. Earliest end not documented | Silence, resets on new speech | Not documented | [Flux settings](https://developers.deepgram.com/docs/flux/configuration) |
| ElevenLabs Agents | `turn_eagerness` | `normal`. In seconds: not documented | Not documented | Not documented | [API schema](https://api.elevenlabs.io/openapi.json) |
| LiveKit Agents 1.9.7 | `max_delay` | 2.5 s in a default session, 3.0 s without the audio turn model | End of speech, backdated | Replaces `min_delay`, doesn't add | [turn.py lines 155 to 167](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/turn.py#L155-L167) |
| OpenAI Realtime, `semantic_vad` (opt-in) | `eagerness` | `auto`, same as `medium`: at most 4 s. Earliest end not documented | Not documented | Not documented | [Python SDK 3.76.1, lines 96 to 103](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/types/realtime/realtime_audio_input_turn_detection.py#L96-L103) |
| Pipecat 1.19.0, default strategy | `SmartTurnParams.stop_secs` | 3 s | When the voice detector's 0.2 s have passed | Adds to those 0.2 s | [base_smart_turn.py line 27](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/audio/turn/smart_turn/base_smart_turn.py#L27) |
| Vapi, with the LiveKit plan (opt-in) | `waitFunction` | `20 + 500 * sqrt(x) + 2500 * x^3`, so 20 to 3,020 ms | Not documented | LLM and voice after | [API schema](https://api.vapi.ai/api-json) |

Three traps in there:

- **Pipecat has two settings called `stop_secs`.** One is 0.2 and belongs to the voice detector, the other is 3 and belongs to the turn model.
- **ElevenLabs' `turn_timeout` of 7 seconds isn't this.** It's how long the agent waits for a reply before it speaks up again.
- **AssemblyAI's numbers move with `mode`.** `max_accuracy` checks at 512 ms, `min_latency` forces the end at 640, and speaker labels change both.

## Do the waits add up?

It depends on the framework. Two setups, both on plain silence with no turn model:

```diagram Two short waits in a row, two different answers
 LiveKit, Silero plugin 0.55 + min_delay 0.5       both clocks start at 0
 caller stops ├──── detector 0.55 ─────┤
              ├──── min_delay 0.5 ───┤
              └────────────────────────► turn ends at about 0.55

 Pipecat, stop_secs 0.2 + user_speech_timeout 0.6  second clock waits for the first
 caller stops ├─ 0.2 ─┤
                      ├──── timeout 0.6 ────┤
                      └─────────────────────► turn ends at 0.8
```

Add up LiveKit's numbers and you get 1.05 seconds, which is wrong. The code [subtracts the time that has already passed](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/audio_recognition.py#L1962-L1964), and [LiveKit's docs](https://docs.livekit.io/agents/logic/turns/tuning/) say the same: `max(VAD silence, min_delay)`. I didn't want to trust my reading, so I fed made-up voice events into the real class and timed it:

```text livekit-turn-timer-check.py, LiveKit Agents 1.9.7
livekit-agents 1.9.7
AgentSession() with nothing set: VAD 0.25 min_delay 0.3 max_delay 2.5

                                    min   max   turn ended after
VAD 0.25, model says done           0.3   2.5   0.30 s
VAD 0.25, model says not done       0.3   2.5   2.50 s
VAD 0.25, turn_detection='vad'      0.5   3.0   0.50 s
VAD 0.55, turn_detection='vad'      0.5   3.0   0.58 s
STT signal at 0.50, no end time     0.5   3.0   1.00 s
STT signal at 0.50, with end time   0.5   3.0   0.50 s
```

It's 0.58 and not 0.55 because the voice detector works in 32 ms steps. The last digit can move by one between runs. The turn model here is a stand-in with a fixed answer, so this shows the timers and says nothing about how good the model is.

Look at the last two lines. With `turn_detection="stt"`, the wait does add to the transcriber's own delay, unless the plugin also sends the time you stopped talking. Same setting, half a second apart.

Pipecat I only read, I didn't run it. Its [docs](https://docs.pipecat.ai/api-reference/server/utilities/turn-management/user-turn-strategies) give the same 0.8 seconds for that setup.

### One full setup, start to finish

Pipecat with nothing changed, plus its Deepgram Nova service. Zero is the moment the caller goes quiet:

1. **0.2 s:** the voice detector reports the stop. Only now does Smart Turn look at the audio.
2. **Model says done:** the turn ends as soon as the final transcript is in. If nothing is marked final, Pipecat goes ahead with the text it has [0.35 seconds](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/services/stt_latency.py#L45) after the caller stopped. That budget overlaps with the 0.2.
3. **Model says not done:** another 3 seconds have to pass, so 0.2 + 3.0 = 3.2 s. That sum is my reading of the code, not a measurement.
4. **Then** the LLM and the voice start. None of that is in this table, and your dashboard may not show the first three steps at all. I wrote about that in [the latency note](/notes/voice-agent-latency-wrong-span).

So one setup has two very different waits, and a single average hides both. Log them separately.

### Where Vapi's docs disagree

`waitSeconds` is 0.4 in both places. The API schema calls it a minimum that a slow pipeline already uses up. The guide draws it as a delay added after the voice is ready, 0.4 seconds on top. I can't run their backend, so time it on your own call before you count it. The schema also says `onNumberSeconds` "defaults to 0.4" and marks it as 0.5 a few lines later. The guide says 0.5.

## The wrapper changes the default

Same service, different number, depending on who calls it:

^ What you get if you set nothing. LiveKit 1.9.7 plugins and Pipecat 1.19.0 services from source, Retell and Vapi from their docs.
| Service | Called directly | LiveKit | Pipecat | Retell | Vapi |
|---|---|---|---|---|---|
| AssemblyAI | 128 / 1,280 ms | [100 / 100 ms](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-plugins/livekit-plugins-assemblyai/livekit/plugins/assemblyai/stt.py#L894-L909) with its default model | [Turn detection off](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/services/assemblyai/stt.py#L387-L390), Pipecat ends the turn | 1,500 ms, custom mode | 160 / 400 ms |
| Deepgram Nova `endpointing` | 10 ms | [25 ms](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-plugins/livekit-plugins-deepgram/livekit/plugins/deepgram/stt.py#L95) | Not sent, so Deepgram's 10 | 1,000 ms, custom mode | 10 ms |
| OpenAI Realtime | `server_vad`, 500 ms | [`semantic_vad`, medium](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/llm/_realtime/openai_utils.py#L36-L41) | Not sent, so OpenAI's own | Didn't check | Didn't check |

So "we use Deepgram" doesn't tell you the pause length, and neither does copying a number from the vendor's page into a different wrapper.

Examples in docs can also undo a default. LiveKit's recommended config uses the turn model and sets 0.5 and 3.0 by hand, which is slower than the 0.3 and 2.5 you'd get by leaving them out. Google's sample config sets `silence_duration_ms` to 100, and the same page later lists 100 to 200 ms as too low.

## Which pauses get cut off

[eot-default-replay.py](/notes/eot-default-replay.py) takes pauses in the middle of a sentence and checks them against the defaults. **The pauses below are made up.** I spread them so they cover the three groups from [a study of about 6,000 pauses in five languages](https://www.isca-archive.org/speechprosody_2002/campione02_speechprosody.html) (I only read the abstract): brief (under 200 ms), medium (200 to 1,000) and long (over 1,000). The long ones only showed up in spontaneous speech, and that's what most phone calls are.

```text python3 eot-default-replay.py
Pauses in seconds, made up

SILENCE TIMERS
                                  0.15   0.3   0.5   0.7   0.9   1.4   2.2   3.4   5.5
Deepgram Nova endpointing **       CUT   CUT   CUT   CUT   CUT   CUT   CUT   CUT   CUT
Gemini Live, 'approximately' 0.8     .     .     .     .   CUT   CUT   CUT   CUT   CUT
LiveKit, turn_detection='vad'        .     .   CUT   CUT   CUT   CUT   CUT   CUT   CUT
OpenAI Realtime, server_vad          .     .   CUT   CUT   CUT   CUT   CUT   CUT   CUT
Pipecat, speech timeout strategy     .     .     .   CUT   CUT   CUT   CUT   CUT   CUT
Vapi, ends in a number *             .     .   CUT   CUT   CUT   CUT   CUT   CUT   CUT
Vapi, no punctuation *               .     .     .     .     .     .   CUT   CUT   CUT
Vapi, punctuation *                CUT   CUT   CUT   CUT   CUT   CUT   CUT   CUT   CUT

MODEL PLUS A LIMIT
                                  0.15   0.3   0.5   0.7   0.9   1.4   2.2   3.4   5.5
AssemblyAI, balanced                 ?     ?     ?     ?     ?   CUT   CUT   CUT   CUT
Deepgram Flux                        ?     ?     ?     ?     ?     ?     ?     ?   CUT
LiveKit, default session             .     ?     ?     ?     ?     ?     ?   CUT   CUT
OpenAI Realtime, semantic_vad        ?     ?     ?     ?     ?     ?     ?     ?   CUT
Pipecat, default Smart Turn          .     ?     ?     ?     ?     ?     ?   CUT   CUT

.    turn stays open        CUT  turn ends, caller wasn't finished
?    depends on the model: cut if it wrongly says 'done'
*    clock starts at the transcript, so the real pause is a bit longer
**   closes a chunk of transcript. Only a cut-off if you treat it as the turn end
No number documented, so not here: ElevenLabs Agents, Retell
```

**This is no ranking.** A longer wait cuts fewer people off and makes everyone else wait longer. The question marks are where a model earns its place or doesn't, and only a test on your own calls can tell you.

One detail surprised me. You have to start talking again a bit before the timer runs out, because the voice detector needs a moment to believe you. Pipecat's needs [0.2 seconds](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/audio/vad/vad_analyzer.py#L26), so going by the code its 0.8 is safe only up to a pause of about 0.6. LiveKit's setting is 0.05. In a separate check with the same fake events, not part of the download, a 0.42 second pause survived its 0.5 second timer and 0.45 didn't. The script includes this for those two. For the others it isn't documented, so their rows may be slightly kind.

## What I'd do with this

1. **Write down every wait in your own stack:** voice detector, transcriber, turn model limit, extra delay. For each one, note which event starts it.
2. **Set the values yourself,** even if you like the defaults. LiveKit already has two sets of them, depending on the detector.
3. **Run your own pauses through the script.** `python3 eot-default-replay.py 0.4 0.75 1.2` works, and the settings are plain lists at the top.
4. **Raise the wait only where people need it.** Reading out a card or phone number has long gaps in it. AssemblyAI and LiveKit both document changing the values in the middle of a session.
5. **Don't aim for 200 ms.** That figure is about people answering yes/no questions, and [its source](/notes/200ms-human-response-time-voice-ai-source) doesn't say what it's usually quoted for.

## What I didn't check

- I ran LiveKit's timer code and my own script. Everything else is read from source or docs. No real calls, no audio, no turn models.
- With a transcriber connected, LiveKit and Pipecat also wait for text. A late transcript makes any of these numbers longer.
- I didn't look at what each stack does after a cut-off, when the caller keeps talking over the reply.
- LiveKit is the Python version. Its Node.js one uses milliseconds and I didn't read that source.
- These change often. Check the version before you trust a row.

[livekit-turn-timer-check.py](/notes/livekit-turn-timer-check.py) is the LiveKit check: `uv run --python 3.12 --with livekit-agents==1.9.7 livekit-turn-timer-check.py`.

## Quick answers

### Is Deepgram's 10 ms endpointing why my agent interrupts people?

Only if your code treats `speech_final` as the end of the turn. The 10 ms closes a piece of transcript. If a framework or a turn model sits on top, look at its wait first.

### What is LiveKit's default min_delay, 0.3 or 0.5?

Both. In Python 1.9.7 a session with nothing set uses the audio turn model and gets 0.3 and 2.5 seconds. If you switch to `"vad"` or `"stt"`, you get 0.5 and 3.0.

### How do I stop my voice agent from cutting callers off?

Find out which timer fired, then raise that one. With a silence timer, set it above the pauses your callers really make. With a turn model, check how often it wrongly says "done", because raising the time limit won't fix that.

## Sources

- [LiveKit Agents 1.9.7: turn.py](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/turn.py)
- [LiveKit Agents 1.9.7: audio_recognition.py](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-agents/livekit/agents/voice/audio_recognition.py)
- [LiveKit docs: turn-taking tuning](https://docs.livekit.io/agents/logic/turns/tuning/)
- [LiveKit docs: turn handling options](https://docs.livekit.io/reference/agents/turn-handling-options)
- [Pipecat 1.19.0: default strategies](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/turns/user_turn_strategies.py#L425-L433)
- [Pipecat 1.19.0: turn analyzer stop strategy](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/turns/user_stop/turn_analyzer_user_turn_stop_strategy.py)
- [Pipecat docs: user turn strategies](https://docs.pipecat.ai/api-reference/server/utilities/turn-management/user-turn-strategies)
- [OpenAI: voice activity detection guide](https://developers.openai.com/api/docs/guides/realtime-vad)
- [Google: Gemini Live guide](https://ai.google.dev/gemini-api/docs/live-guide)
- [Deepgram: endpointing](https://developers.deepgram.com/docs/endpointing)
- [Deepgram: Flux end-of-turn settings](https://developers.deepgram.com/docs/flux/configuration)
- [AssemblyAI: turn detection](https://www.assemblyai.com/docs/streaming/turn-detection)
- [ElevenLabs: conversation flow](https://elevenlabs.io/docs/eleven-agents/customization/conversation-flow)
- [Vapi: voice pipeline configuration](https://docs.vapi.ai/customization/voice-pipeline-configuration)
- [Retell: transcription modes](https://docs.retellai.com/build/transcription-mode)
- [Retell: create agent API](https://docs.retellai.com/api-references/create-agent)
- [Campione and Véronis, A large-scale multilingual study of silent pause duration, 2002](https://www.isca-archive.org/speechprosody_2002/campione02_speechprosody.html)
