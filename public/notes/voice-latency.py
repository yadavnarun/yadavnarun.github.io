"""Time a voice agent from two places: inside the server, and from the caller's ear.

Thirty fake phone calls run at once against a fake voice server. Speech-to-text,
the LLM and text-to-speech are just delays, so the only thing being tested is
the stopwatch. No audio, no network, about 20 seconds.

    python3 voice-latency.py

Standard library only. From https://narun.in/notes/voice-agent-latency-wrong-span (MIT licence)
"""
import asyncio
import math
import random
from time import perf_counter as now

FRAME = 0.02        # phones send 20 ms of audio at a time
STOP_SECS = 0.2     # silence needed before voice detection says "they stopped"
CALLS, TURNS = 30, 4


def delay(rng, median, p95):
    return rng.lognormvariate(math.log(median), math.log(p95 / median) / 1.645)


class Dashboard:
    def __init__(self):
        self.turns, self.stt, self.greetings = [], [], []


async def server(inbox, outbox, naive, honest, rng):
    """Answers one call and fills in both dashboards for the same turns."""
    connected = now()
    await asyncio.sleep(rng.uniform(1.5, 6))            # ringing until someone picks up
    await outbox.put("greeting")
    naive.greetings.append(now() - connected)           # the framework times this one too

    while True:
        frame = await inbox.get()
        if frame is None:
            return
        if frame != "speech":
            continue
        # The caller is talking. Wait for STOP_SECS of silence.
        last_voice = now()
        while now() - last_voice < STOP_SECS:
            if await inbox.get() == "speech":
                last_voice = now()
        vad_stop = now()
        # The final transcript turns up some time after the caller really stopped.
        spoken_until = vad_stop - STOP_SECS
        transcript_at = spoken_until + delay(rng, .30, .60)
        await asyncio.sleep(max(0, transcript_at - now()))
        heard = now()
        release = now()                                 # the turn is handed to the LLM here
        await asyncio.sleep(delay(rng, .40, .90))       # first token
        await asyncio.sleep(delay(rng, .12, .25))       # first audio
        await outbox.put("audio")
        audio = now()
        naive.turns.append(audio - release)
        naive.stt.append(max(0, heard - release))
        honest.turns.append(audio - spoken_until)
        honest.stt.append(heard - spoken_until)


async def caller(seed, naive, honest, truth):
    rng = random.Random(seed)
    up, down = asyncio.Queue(), asyncio.Queue()
    agent = asyncio.create_task(server(up, down, naive, honest, rng))
    await down.get()
    for _ in range(TURNS):
        for _ in range(int(rng.uniform(.6, 1.4) / FRAME)):
            up.put_nowait("speech")
            await asyncio.sleep(FRAME)
        stopped = now() - FRAME                         # when the last word was sent
        reply = asyncio.create_task(down.get())
        while not reply.done():                         # a phone line never stops sending
            up.put_nowait("silence")
            await asyncio.sleep(FRAME)
        truth.append(now() - stopped)
    up.put_nowait(None)
    await agent


def show(name, seconds):
    s = sorted(seconds)
    print(f"  {name:34} {len(s):4} samples   p50 {s[len(s) // 2] * 1000:5.0f} ms   p95 {s[int(len(s) * .95)] * 1000:5.0f} ms")


async def main():
    naive, honest, truth = Dashboard(), Dashboard(), []
    await asyncio.gather(*(caller(i, naive, honest, truth) for i in range(CALLS)))
    print("what the caller waits")
    show("last word -> first sound", truth)
    print("dashboard A: clock starts when the turn is released")
    show("turn latency, as reported", naive.turns + naive.greetings)
    show("same, greetings removed", naive.turns)
    show("speech-to-text stage", naive.stt)
    print("dashboard B: clock starts when the caller stopped talking")
    show("turn latency", honest.turns)
    show("speech-to-text stage", honest.stt)
    print(f"\nturns taken: {CALLS * TURNS}. Samples on dashboard A: {len(naive.turns + naive.greetings)}.")


if __name__ == "__main__":
    asyncio.run(main())
