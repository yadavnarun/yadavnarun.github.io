#!/usr/bin/env python3
"""How long until each Python WebSocket client notices that the other side went quiet?

Starts a fake speech-to-text server and ws_freeze_proxy.py on 127.0.0.1, streams noise
at 50 chunks a second through every client it can import, breaks the line, and waits.
Nothing leaves your machine. Takes about 100 seconds.

    python3 ws_freeze_measure.py            needs ws_freeze_proxy.py in the same folder
    python3 ws_freeze_measure.py --watch 30

Uses whatever is installed: websockets, aiohttp, openai, livekit-agents. aiohttp is
required, because the fake server runs on it. MIT licence.
"""
import argparse
import asyncio
import base64
import contextlib
import importlib.metadata
import json
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aiohttp
from aiohttp import web

from ws_freeze_proxy import FreezeProxy

logging.disable(logging.CRITICAL)
# Random bytes, because websockets compresses and a stream of zeros shrinks to nothing.
NOISE = os.urandom(200_000)


async def fake_stt(request):
    """Answers every half second of audio with a transcript, in a few dialects at once."""
    ws = web.WebSocketResponse(max_msg_size=2**20)
    await ws.prepare(request)
    audio = 0
    async for msg in ws:
        if msg.type == aiohttp.WSMsgType.TEXT:
            data = json.loads(msg.data)
            if data.get("type") == "session.create":
                await ws.send_json({"type": "session.created"})
            audio += len(base64.b64decode(data.get("audio", "")))
        elif msg.type == aiohttp.WSMsgType.BINARY:
            audio += len(msg.data)
        if audio >= 16000:
            audio = 0
            await ws.send_json({"type": "interim_transcript", "transcript": "hello"})
    return ws


class Run:
    """One client on one broken line. on_* are called by the client code below."""

    def __init__(self, proxy):
        self.proxy, self.heard, self.sent_after = proxy, 0, 0
        self.sending_since = self.blocked = None
        self.reader = self.sender = None  # (seconds after the freeze, what happened)

    def since(self):
        return time.monotonic() - self.proxy.frozen_at if self.proxy.frozen_at else -1.0

    async def pump(self, send, size=640):  # 640 bytes = 20 ms of 16 kHz mono PCM16
        start, n = time.monotonic(), 0
        try:
            while True:
                await asyncio.sleep(max(0, start + n * 0.02 - time.monotonic()))
                n += 1
                at = n * size % (len(NOISE) - size)
                self.sending_since = time.monotonic()
                await send(NOISE[at:at + size])
                self.sending_since = None
                if self.since() >= 0:
                    self.sent_after += 1
        except Exception as exc:
            self.sending_since = None
            self.sender = (self.since(), type(exc).__name__)

    async def listen(self, receive):
        try:
            await receive(self)
            self.reader = (self.since(), "loop ended, no exception")
        except Exception as exc:
            self.reader = (self.since(), type(exc).__name__)


def use_websockets(size=640, limit=None, **options):
    async def client(url, run):
        import websockets

        async def receive(run):
            async for _ in ws:
                run.heard += 1

        async def send(chunk):
            try:
                await asyncio.wait_for(ws.send(chunk), limit)
            except asyncio.TimeoutError:
                ws.transport.abort()
                raise

        ws = await websockets.connect(url, proxy=None, **options)
        await asyncio.gather(run.pump(send if limit else ws.send, size), run.listen(receive))
    return client


def use_aiohttp(**options):
    async def client(url, run):
        async def receive(run):
            async for msg in ws:  # the loop most people write
                if msg.type == aiohttp.WSMsgType.TEXT:
                    run.heard += 1

        async with aiohttp.ClientSession() as http:
            ws = await http.ws_connect(url, **options)
            await asyncio.gather(run.pump(ws.send_bytes), run.listen(receive))
    return client


async def use_openai(url, run):
    from openai import AsyncOpenAI

    async def receive(run):
        async for _ in conn:
            run.heard += 1

    async def send(chunk):
        await conn.input_audio_buffer.append(audio=base64.b64encode(chunk).decode())

    api = AsyncOpenAI(api_key="not-a-key", base_url=url.replace("ws://", "http://") + "/v1")
    async with api.realtime.connect(model="fake") as conn:
        await asyncio.gather(run.pump(send, 960), run.listen(receive))  # 24 kHz


async def use_livekit(url, run):
    from livekit import rtc
    from livekit.agents import APIConnectOptions, inference

    async def receive(run):
        async for _ in stream:
            run.heard += 1

    async def send(chunk):  # only puts the frame in a queue
        stream.push_frame(rtc.AudioFrame(chunk, 16000, 1, 320))

    async with aiohttp.ClientSession() as http:
        stt = inference.STT("deepgram/nova-3", base_url=url, api_key="not-a-key",
                            api_secret="not-a-secret" * 4, http_session=http)
        stream = stt.stream(conn_options=APIConnectOptions(max_retry=0))
        await asyncio.gather(run.pump(send), run.listen(receive))


# name, modules it needs, client, seconds of working line before the break
CLIENTS = [
    ("websockets, defaults, early break", "websockets", use_websockets(), 2),
    ("websockets, defaults, late break", "websockets", use_websockets(), 19),
    ("websockets, ping 2 / 4 s, close 1 s", "websockets",
     use_websockets(ping_interval=2, ping_timeout=4, close_timeout=1), 5),
    ("websockets, defaults, stereo", "websockets", use_websockets(1280), 2),
    ("websockets, stereo, 5 s send limit", "websockets", use_websockets(1280, 5), 2),
    ("aiohttp, defaults", "aiohttp", use_aiohttp(), 5),
    ("aiohttp, heartbeat=30", "aiohttp", use_aiohttp(heartbeat=30), 5),
    ("aiohttp, heartbeat=4", "aiohttp", use_aiohttp(heartbeat=4), 5),
    ("openai SDK realtime", "openai websockets", use_openai, 2),
    ("livekit inference.STT", "livekit.agents", use_livekit, 5),
]


async def one(name, client, mode, after, server_port, watch):
    proxy = FreezeProxy("127.0.0.1", server_port, mode, after)
    url = f"ws://127.0.0.1:{await proxy.start()}"
    run = Run(proxy)
    task = asyncio.create_task(client(url, run))
    heard = 0
    while run.since() < watch and not (run.reader and run.sender) and not task.done():
        await asyncio.sleep(0.05)
        if run.since() < 0:
            heard = run.heard
        if run.sending_since and time.monotonic() - run.sending_since > 1 and not run.blocked:
            run.blocked = run.since()
    if task.done() and task.exception():
        run.reader = (run.since(), "SETUP " + repr(task.exception()))
    if run.reader:
        told = f"{run.reader[0]:5.0f} s  {run.reader[1]}"
    else:
        told = f"nothing in {watch:.0f} s"
    note = f", send() stuck from {run.blocked:.0f} s" if run.blocked else ""
    print(f"{mode:5}{name:36}{heard:3} heard before  {told:38}{run.sent_after:6} sends accepted{note}",
          flush=True)
    proxy.server.close()
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError, Exception):
        await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), 12)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--watch", type=float, default=90, help="seconds to wait after the break")
    watch = ap.parse_args().watch
    found = []
    for package in ("websockets", "aiohttp", "openai", "livekit-agents"):
        with contextlib.suppress(importlib.metadata.PackageNotFoundError):
            found.append(f"{package} {importlib.metadata.version(package)}")
    print("Python", sys.version.split()[0], "|", ", ".join(found))

    app = web.Application()
    app.router.add_get("/{tail:.*}", fake_stt)
    runner = web.AppRunner(app, shutdown_timeout=0.1)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]

    jobs = []
    for mode in ("dead", "full", "deaf"):
        for name, module, client, after in CLIENTS:
            try:
                for m in module.split():
                    __import__(m)
            except ImportError:
                continue
            jobs.append(one(name, client, mode, after, port, watch))
    await asyncio.gather(*jobs)
    await asyncio.wait_for(runner.cleanup(), 5)


if __name__ == "__main__":
    asyncio.run(main())
