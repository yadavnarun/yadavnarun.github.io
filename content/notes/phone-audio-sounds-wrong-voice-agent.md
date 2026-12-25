---
name: Phone audio that sounds wrong
kind: Debugging
short: Static, pops, chipmunk, slow, clicks, drift, harsh. What each one says about the bytes, and a script that tells you what format they really are.
metaTitle: Voice Agent Phone Audio: Static, Chipmunk, Pops, Clicks
metaDesc: Match the sound to the bug: wrong encoding, wrong rate, zero padding, or audioop.ratecv. Measured numbers, a format guesser and a stateful converter.
h1: Your voice agent's phone audio sounds wrong. Which bug is it?
published: 2026-12-25
updated: 2026-12-25
order: 22
group: Engineering
services: voice-ai-agents
related: voice-agent-call-drops-after-exact-seconds, voice-agent-sentence-splitter-test, voice-agent-latency-wrong-span, asyncio-event-loop-blocked, voice-agent-stops-hearing-caller-silent-websocket
---

Listen to the pauses. If they're as loud as the speech, the encoding is wrong, like PCM16 bytes played as mu-law. If the pauses are quiet but the voice is a chipmunk or a slow giant, the sample rate is wrong. Pops come from file headers or zero padding. Clicks and drift come from restarting the resampler on every chunk. Harsh "s" sounds point to downsampling without a filter, which is what `audioop.ratecv` does by default.

^ From the sound to the bug
| What you hear | Most likely cause | How to confirm |
|---|---|---|
| Loud static, pauses included | PCM16 played as mu-law, or the reverse | Run the guesser below on the bytes |
| Static that starts mid-call | An odd number of bytes got lost, so every PCM16 sample is now split wrong | Log `len(chunk) % 2` |
| Rough, too loud, but you can follow it | A-law played as mu-law | Silence is `0xD5` in the dump, not `0xFF` |
| One pop as a sentence starts | A WAV header went out as audio | The first bytes are `RIFF` |
| A pop where the bot stops talking | mu-law padded with `0x00` | Look for runs of zeros |
| Chipmunk | Samples played faster than they were made | Length is 1/2 or 1/3 of what it should be |
| Slow and deep | 24 kHz samples sent as 8 kHz, or stereo read as mono | Length is 3x, or 2x |
| A fine buzz or steady clicks | A resampler restarted on every chunk | Look for `None` as the state, or a resample call with no object behind it |
| Fine at first, then out of step with the recording | The same bug, losing or adding samples | Count samples per minute |
| Harsh, spitty "s" and "sh" | No low-pass filter before 8 kHz | Look for `ratecv` going down to 8000 |
| Dull, and nothing else wrong | Probably nothing. 8 kHz audio has no sound above 4 kHz | |
| Gaps and stutter | Late audio, a different problem | Check [what's blocking your event loop](/notes/asyncio-event-loop-blocked) |

I matched sounds to causes from the numbers below and from public bug reports, not from a listening test.

## What the wrong pairings do, in numbers

I pushed a synthetic voice through the common mistakes: 0.55 seconds of sound, 0.2 of pause, repeat. The level in the pauses is the useful column.

^ phone_audio_pairs.py, built-in voice. Levels are RMS in dB below full scale, so closer to 0 is louder.
| Bytes are | Read as | Length | Talking | Pauses |
|---|---|---|---|---|
| mu-law 8k | mu-law 8k, correct | 1x | -12.4 | -68.4 |
| PCM16 24k | mu-law 8k | **6x** | -7.6 | **-6.5** |
| PCM16 8k | mu-law 8k | 2x | -7.7 | **-6.8** |
| mu-law 8k, base64 twice | mu-law 8k | 1.33x | -27.4 | **-26.8** |
| A-law 8k | mu-law 8k | 1x | -11.5 | -33.8 |
| mu-law 8k | PCM16 8k | 0.5x | -4.9 | **-6.7** |
| PCM16, one byte off | PCM16 | 1x | -5.0 | -35.7 |
| PCM16, byte order swapped | PCM16 | 1x | -5.0 | -37.6 |
| mu-law 24k | mu-law 8k | **3x** | -12.3 | -73.9 |
| PCM16 8k | PCM16 24k | **0.33x** | -12.4 | -68.9 |
| PCM16 24k stereo | PCM16 24k mono | 2x | -12.3 | -75.9 |

The bottom three are rate bugs: the length changes, the levels don't. Everything between those and the first row is an encoding bug. A-law, "one byte off" and swapped bytes are the sneaky ones: the pauses get noisier without getting as loud as the voice.

PCM16 noise is loud in the pauses because a quiet PCM16 sample is `00 00` or `FF FF`. In mu-law, `0x00` is -32,124, the lowest value it has, and `0xFF` is zero. So room noise that flips between 0 and -1 becomes full-size jumps. If your text-to-speech gives perfect digital zeros in the pauses, you get a constant offset instead: silent, with a pop on each side.

I ran three macOS voices through it too. The pattern held, with one difference: "one byte off" and swapped bytes sat between -15 and -20 dB in the pauses, probably because their background noise is louder than mine.

Two smaller ones:

- **WAV header.** Python's 44-byte header read as mu-law is 5.5 ms of junk that peaks at 32,124. Twilio's docs [say to leave header bytes out](https://www.twilio.com/docs/voice/media-streams/websocket-messages).
- **Padding.** Fill short mu-law frames with `0xFF`, never `bytes(n)`. For A-law it's `0xD5`. AssemblyAI [has a good page on this](https://www.assemblyai.com/blog/mu-law-vs-a-law-text-to-speech-phone-calls).

## Ask the bytes what they are

Raw audio has no header, so everybody trusts a config value. The bytes do know, though. Decode them every possible way, and check in which version each sample is easiest to predict from the two before it. Speech moves smoothly when you decode it right and jumps around when you don't.

[phone_audio_guess.py](/notes/phone_audio_guess.py) does that with the standard library. Dump what you're about to send, or what you just received, and run it:

```text python3 phone_audio_guess.py dump.raw --seconds 6.1
48888 bytes -> mu-law (confidence: high)
    5.15 bits per byte  mu-law
    7.19 bits per byte  A-law
    7.83 bits per byte  PCM16 little-endian
    7.84 bits per byte  PCM16 little-endian, starts one byte late
    7.84 bits per byte  PCM16 big-endian
rate: 8014 samples per second of real time, closest standard rate 8000 Hz
```

Fewer bits means easier to predict. Random data costs 8. It also unwraps base64 and tells you if somebody did it twice, reads WAV headers, and spots MP3, Ogg and float32.

Then I tested it on a sentence I hadn't used while writing it. Eight macOS voices, random cuts, five encodings:

^ Right answers on the unseen sentence. PCM16 rows mix 8, 16 and 24 kHz.
| Bytes are | 20 ms | 100 ms | 500 ms and up |
|---|---|---|---|
| mu-law | 96 of 96 | 96 of 96 | 288 of 288 |
| A-law | 90 of 96 | 89 of 96 | 288 of 288 |
| PCM16 little-endian | 288 of 288 | 288 of 288 | 864 of 864 |
| PCM16, one byte off | 287 of 288 | 288 of 288 | 864 of 864 |
| PCM16 big-endian | 287 of 288 | 288 of 288 | 864 of 864 |

All 15 misses were marked "low" confidence. In 13 of them it said "no idea", and 2 mixed up the last two rows. 80 chunks of random bytes got 80 times "no idea". With noise 10 dB under the voice, one-second cuts still came out right 239 times out of 240. The cuts overlap and the voices are synthetic, so take this as "works well", not as an error rate.

Give it half a second of somebody talking. On silence it can only tell you which silence it sees. It also judges the file by one busy stretch of up to 16,000 bytes, so it won't notice a byte that went missing halfway through a long dump. For PCM16, an odd file size is the clue there.

**The rate isn't in the bytes.** The same samples are a normal voice at 24 kHz and a slow one at 8. You need a clock: count bytes, divide by the seconds the audio should last. `--seconds` does that. For a live stream, wall time works:

- 8,000 bytes per second is mu-law or A-law at 8 kHz
- 16,000 is PCM16 at 8 kHz
- 32,000 is PCM16 at 16 kHz
- 48,000 is PCM16 at 24 kHz

Text-to-speech often arrives faster than real time, so there you need the length of the finished sentence.

## What audioop.ratecv does to a voice

This one works, so nobody looks at it. The four public Twilio projects I link below all use `audioop.ratecv`, and it has two traps.

**Trap one: no filter.** 8 kHz audio can only hold sound up to 4 kHz. Anything higher has to be removed first, or it folds back down as a different sound. I read [the C code](https://github.com/python/cpython/blob/3.12/Modules/audioop.c): it draws straight lines between samples. From 24 to 8 kHz there's nothing to draw, so it keeps every third sample. The output was byte for byte `x[::3]`.

^ phone_audio_ratecv.py: tones from 24 kHz to 8 kHz. 0 dB means it came through at full volume, -120 is as low as the script measures.
| Tone in | Comes out at | ratecv | ratecv, weights 1, 1 | With a filter |
|---|---|---|---|---|
| 3,000 Hz | 3,000 Hz | 0.0 | -3.4 | 0.0 |
| 5,000 Hz | **3,000 Hz** | **0.0** | -6.0 | -82 |
| 7,000 Hz | **1,000 Hz** | **0.0** | -7.8 | -120 |
| 11,000 Hz | **3,000 Hz** | **0.0** | -9.5 | -120 |

The optional weights are a very weak filter. They take 3.4 dB off the speech you want and only 6 off the 5 kHz you don't. Going 24 to 16 to 8 doesn't help either: same bytes.

Tones are the worst case, so I did it with speech as well: two sentences, eight macOS voices, against a proper resampler (soxr). Over a whole clip the folded sound was 16 dB below the voice (median of 16 clips), which doesn't sound like much. But it sits in the "s" and "sh" sounds. In 15% of the 20 ms frames with sound in them (within 40 dB of the loudest), the folded part was **louder than the real part**. That's the median clip, and they ran from 8% to 28%. The sentence full of "s" sounds did worse than the other one. mu-law's own rounding noise was 37 dB down, for scale.

**Trap two: the state.** `ratecv` returns a pair, the audio and a state, and [the docs](https://docs.python.org/3.12/library/audioop.html#audioop.ratecv) say to pass the state to the next call. They don't say what happens if you pass `None` every time:

^ Error in length after one minute of audio
| Direction | Chunk | State kept | None every time |
|---|---|---|---|
| 8k to 16k | 160 samples (20 ms) | 0 | **-188 ms** |
| 8k to 24k | 160 samples (20 ms) | 0 | **-250 ms** |
| 24k to 8k | 480 samples (20 ms) | 0 | 0 |
| 24k to 8k | 500 samples | 0 | **+120 ms** |
| 24k to 8k | 1,024 samples | 0 | **+117 ms** |

The 480 row is why this bug hides. If your chunk divides by three, `None` is harmless. Test with neat 20 ms chunks and it's perfect. Then the real provider sends whatever size it likes.

You'll meet this in code you copy. gptme's voice package [had it, measured it and fixed it](https://github.com/gptme/gptme-contrib/issues/3511) on 20 December 2026. When I looked four days later, a [Gemini Live example](https://github.com/google-gemini/gemini-live-api-examples/blob/main/gemini-live-genai-python-sdk/twilio_handler.py) and a [Soniox demo](https://github.com/soniox/soniox_examples/blob/master/apps/soniox-voice-bot-demo/twilio/main.py) passed `None` on every chunk. An [Azure sample](https://github.com/Azure-Samples/call-center-voice-agent-accelerator/blob/main/server/app/providers/twilio/media_handler.py) keeps the state, and clears it when the caller interrupts, which is right.

## The obvious replacement clicks too

`audioop` is [gone from Python 3.13](https://docs.python.org/3/whatsnew/3.13.html). [audioop-lts](https://pypi.org/project/audioop-lts/) brings it back. I compared the source of `ratecv` and it's the same function, so you get the same two traps.

Switch to a real resampler and call it on each chunk, and you've fixed the folding and kept the other bug, because every call thinks the world is silent before and after its chunk:

^ Junk added around a pure tone, in dB relative to the tone. Median of 12 tones, 310 to 3,170 Hz. Lower is better.
| Method, 24k to 8k | 480-sample chunks | 500-sample chunks |
|---|---|---|
| `ratecv`, state kept | -88 | -88 |
| `ratecv`, `None` | -88 | **-21** |
| `scipy.signal.resample_poly` per chunk | **-31** | **-21** |
| `soxr.resample` per chunk | **-30** | **-21** |
| `soxr.ResampleStream`, one per call | -93 | -93 |
| My converter below, one per call | -87 | -87 |

These tones are all under 4 kHz, so `ratecv` looks great here. It's the previous table that sinks it.

The rule that covers all of it: **one resampler object per call and direction, created when the call starts.** If there's no object, there's no memory between chunks.

## A converter that keeps its state

First, see if you can skip converting. Twilio's stream is [always mu-law at 8 kHz](https://www.twilio.com/docs/voice/media-streams/websocket-messages), and some providers can produce that directly. OpenAI's Realtime types [list `audio/pcmu`](https://github.com/openai/openai-python/blob/main/src/openai/types/realtime/realtime_audio_formats.py) next to 24 kHz PCM. No conversion, no conversion bugs.

If you do need it, [phone_audio_convert.py](/notes/phone_audio_convert.py) is one file, standard library, Python 3.12 or newer:

```python one pair per call
from phone_audio_convert import PhoneOut, PhoneIn

out = PhoneOut(24000)            # bot to phone: PCM16 in, mu-law out
mic = PhoneIn(16000)             # phone to model: mu-law in, PCM16 out

ulaw = out.feed(pcm_chunk)       # any size, even an odd number of bytes
payload = base64.b64encode(ulaw).decode()

ulaw = out.flush()               # bot finished: send the last few samples
out.reset()                      # caller interrupted: forget the old sentence
```

It filters before it drops samples, remembers the end of the last chunk, and holds on to half a sample if a chunk ends in the middle of one. (`audioop.ratecv` raises "not a whole number of frames" there. If you "fix" that by cutting the last byte off, you've built the static that starts mid-call.)

I fed it two seconds of audio in random sizes from 1 to 3,000 bytes and got exactly the same bytes as in one go. Its mu-law tables match `audioop` for every possible value. The filter delays the sound by 2 ms.

If you'd rather use a library, `soxr.ResampleStream` is a good filter with a proper state. Just look at when it hands audio back: with its default quality and 20 ms chunks, 24 to 8 kHz, version 1.2.0 returned nothing for the first three chunks and then about 60 ms at once.

## Find it in five minutes

1. Dump the exact bytes, after base64 decoding, at each hop: from the provider, after your conversion, and what you send.
2. Run the guesser on each dump with `--seconds`. The first hop where the answer isn't what your config says is the bug.
3. If every hop is right and it still sounds bad, search your code for `ratecv`, `resample(` and `resample_poly(`. Check that each has a state that lives as long as the call.
4. Add a test: one clip through your converter in one piece and in random chunk sizes. The bytes must be equal.

## What I didn't check

- **The two sentences,** if you want to repeat it with macOS `say` at 24 kHz. For the folding: "Hello, this is Sasha from the service desk. She said the six o'clock slot is still free, so shall I switch your visit to Thursday?" For the folding and the guesser: "Your parcel left the warehouse this morning and should arrive before noon. Would you like a text when the driver is close?" Voices: Aman, Daniel, Karen, Moira, Rishi, Samantha, Tara, Tessa.
- I had no phone line in this. Everything is offline, on synthetic tones and synthetic voices. Real callers and real networks add their own mess.
- I didn't measure what folding or clicks do to speech recognition.
- The guesser knows five encodings plus float32 and the common containers. It doesn't know 24-bit PCM, G.722 or raw Opus. Audacity's raw import [guesses formats too](https://github.com/audacity/audacity/blob/release-3.7.1/src/import/FormatClassifier.cpp), from the spectrum, but mu-law and A-law aren't on that classifier's list.

The other two scripts print the tables: [phone_audio_pairs.py](/notes/phone_audio_pairs.py), which also takes your own WAV, and [phone_audio_ratecv.py](/notes/phone_audio_ratecv.py), which needs Python 3.12 or audioop-lts. Keep both next to the converter.

## Quick answers

### Why does my Twilio bot play only static?

Most likely you're sending PCM16 where Twilio expects mu-law at 8 kHz. PCM16 at 24 kHz sent that way is loud noise that lasts six times too long. Ask your provider for mu-law 8000, or convert before the base64 step.

### Is audioop.ratecv OK if I keep the state?

Going up from 8 kHz it keeps time, but it leaves mirrored copies of the voice above 4 kHz. On a 3,170 Hz tone the copy was only 6 dB down, going to 16 kHz. Going down to 8 kHz, the clicks and drift are gone but the folding stays, because it never filters. Use a resampler with a low-pass filter for that direction.

## Sources

- [Twilio docs: Media Streams WebSocket messages](https://www.twilio.com/docs/voice/media-streams/websocket-messages)
- [Python 3.12 docs: audioop.ratecv](https://docs.python.org/3.12/library/audioop.html#audioop.ratecv)
- [CPython 3.12 source: audioop.c](https://github.com/python/cpython/blob/3.12/Modules/audioop.c)
- [What's new in Python 3.13: removed modules](https://docs.python.org/3/whatsnew/3.13.html)
- [audioop-lts on PyPI](https://pypi.org/project/audioop-lts/)
- [gptme-contrib issue 3511: ratecv state dropped per chunk](https://github.com/gptme/gptme-contrib/issues/3511)
- [AssemblyAI: mu-law vs A-law](https://www.assemblyai.com/blog/mu-law-vs-a-law-text-to-speech-phone-calls)
- [OpenAI Python SDK: Realtime audio formats](https://github.com/openai/openai-python/blob/main/src/openai/types/realtime/realtime_audio_formats.py)
- [Audacity 3.7.1 source: FormatClassifier.cpp](https://github.com/audacity/audacity/blob/release-3.7.1/src/import/FormatClassifier.cpp)
