#!/usr/bin/env python3
"""Runs the two checks in stt_liveness.py against a fake speech-to-text server.

    python3 stt_liveness_test.py       needs: websockets, aiohttp, and stt_liveness.py and
                                       ws_freeze_proxy.py in the same folder. About 35 s.

The "caller" is made-up audio: a loud square wave is a voice, a softer one is noise that
fools the voice detector but holds no words. Everything stays on 127.0.0.1. MIT licence.
"""
import asyncio
import collections
import json
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import websockets

from stt_liveness import PING_WEBSOCKETS, SpeechTimer, send
from ws_freeze_proxy import FreezeProxy

logging.disable(logging.CRITICAL)
STEP = 0.02
VOICE, NOISE, QUIET = 3000, 1200, 0


def chunk(level):
    return (level.to_bytes(2, "little", signed=True) + (-level).to_bytes(2, "little", signed=True)) * 160


def level(pcm):
    return int.from_bytes(pcm[:2], "little", signed=True)


async def fake_stt(ws):
    """Interim after every 0.5 s of voice, final after 0.3 s without voice."""
    voiced = silent = 0
    async for pcm in ws:
        if level(pcm) >= VOICE:
            voiced, silent = voiced + 1, 0
            if voiced % 25 == 0:
                await ws.send(json.dumps({"text": f"{voiced * STEP:.1f} s of words"}))
        elif voiced:
            silent += 1
            if silent == 15:
                await ws.send(json.dumps({"text": f"{voiced * STEP:.1f} s of words", "final": True}))
                voiced = silent = 0


async def call(urls, script, checks="both"):
    """One phone call. urls[0] is used first, urls[1] after a reconnect.

    checks: "both", "timer" (no ping settings of ours) or "none".
    """
    t0, log, finals = time.monotonic(), [], []
    timer = SpeechTimer()
    recent = collections.deque(maxlen=int((timer.limit + 1) / STEP))  # unanswered audio
    options = PING_WEBSOCKETS if checks == "both" else {}
    misses = 0

    async def listen(ws):
        nonlocal misses
        async for raw in ws:
            msg = json.loads(raw)
            timer.transcript(msg["text"])
            misses = 0
            if msg.get("final"):
                finals.append(msg["text"])
                recent.clear()  # answered, so don't replay it

    async def connect(url):
        ws = await websockets.connect(url, proxy=None, **options)
        return ws, asyncio.create_task(listen(ws))

    async def replace(why):
        nonlocal ws, reader
        log.append(f"{time.monotonic() - t0:.0f} s: {why}, reconnected and replayed")
        reader.cancel()
        old, (ws, reader) = ws, await connect(urls[-1])
        asyncio.create_task(old.close())
        timer.reset()
        for pcm in recent:
            await send(ws, pcm)
        if any(level(pcm) >= 500 for pcm in recent):
            timer.audio(True, timer.min_speech, time.monotonic())  # the replay needs an answer too

    ws, reader = await connect(urls[0])
    n = 0
    for seconds, loud in script:
        for _ in range(int(seconds / STEP)):
            n += 1
            await asyncio.sleep(max(0, t0 + n * STEP - time.monotonic()))
            pcm = chunk(loud)
            recent.append(pcm)
            try:
                await send(ws, pcm)
            except (websockets.ConnectionClosed, ConnectionError):
                await replace("connection dead")
            # Stand-in for a real voice detector: anything above 500 is speech.
            if timer.audio(level(pcm) >= 500, STEP, time.monotonic()) and checks != "none":
                misses += 1
                if misses == 1:
                    await replace("speech but no transcript")
                elif misses == 2:
                    log.append(f"{time.monotonic() - t0:.0f} s: still nothing on a new line, "
                               "so ask the caller or switch provider")
    await asyncio.sleep(0.2)
    reader.cancel()
    await ws.close()
    return finals, log


async def main():
    async with websockets.serve(fake_stt, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        good = f"ws://127.0.0.1:{port}"

        async def broken(mode):
            proxy = FreezeProxy("127.0.0.1", port, mode, 5)
            return [f"ws://127.0.0.1:{await proxy.start()}", good]

        talk = [(2, VOICE), (4, QUIET)] * 4
        # Nobody waits politely. They say "hello?" again every two seconds.
        hello = [(2, VOICE), (4, QUIET)] + [(0.6, VOICE), (1.4, QUIET)] * 9
        cases = [
            ("healthy line", [good], talk, "both", 4),
            ("caller silent for 24 s", [good], [(24, QUIET)], "both", 0),
            ("one cough", [good], [(3, QUIET), (0.3, NOISE), (15, QUIET)], "both", 0),
            ("noise, no words", [good], [(3, QUIET), (2, NOISE), (15, QUIET)], "both", 0),
            ("dead at 5 s", await broken("dead"), talk, "both", 4),
            ("dead at 5 s, timer only", await broken("dead"), talk, "timer", 4),
            ("dead at 5 s, checks off", await broken("dead"), talk, "none", 1),
            ("stuck at 5 s", await broken("deaf"), talk, "both", 4),
            ("stuck at 5 s, checks off", await broken("deaf"), talk, "none", 1),
            ("stuck at 5 s, hello? hello?", await broken("deaf"), hello, "both", 10),
        ]
        results = await asyncio.gather(*(call(u, s, checks=c) for _, u, s, c, _ in cases))
        bad = 0
        for (name, _, script, _, want), (finals, log) in zip(cases, results):
            said = sum(1 for _, loud in script if loud == VOICE)
            bad += len(finals) != want
            print(f"{name:30}{len(finals):2} of {said:2} sentences heard", *log, sep="\n    " if log else "")
        print("FAILED" if bad else "OK")
        return bad


if __name__ == "__main__":
    sys.exit(1 if asyncio.run(main()) else 0)
