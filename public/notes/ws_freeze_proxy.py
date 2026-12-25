#!/usr/bin/env python3
"""A WebSocket proxy that goes quiet on purpose, without closing anything.

Put it between your voice agent and its speech-to-text server. After --after seconds
it breaks in one of three ways:

  dead   both sockets stay open, everything is read and thrown away
         (nothing comes back, pings aren't answered, sends still succeed)
  full   both sockets stay open, nothing is read any more
         (like dead, but the send buffers fill up)
  deaf   your audio still goes through and pings are still answered,
         but every text or binary message from the server is thrown away

    python3 ws_freeze_proxy.py --to 127.0.0.1:9000 --mode deaf --after 10
    then point your client at ws://127.0.0.1:8900/whatever-path

Add --tls if the server you forward to needs wss. Your client still talks plain ws to
the proxy, so your API key crosses your own machine unencrypted. Listens on 127.0.0.1.

Python 3.9+, standard library only. MIT licence.
"""
import argparse
import asyncio
import contextlib
import ssl
import time

MAX_HEAD = 64 * 1024


class FreezeProxy:
    def __init__(self, host, port, mode, after, tls=False, log=None):
        self.host, self.port, self.mode, self.after = host, port, mode, after
        self.ssl = ssl.create_default_context() if tls else None
        self.log = log or (lambda text: None)
        self.frozen_at = None  # time.monotonic() of the last freeze

    async def start(self, listen=0):
        self.server = await asyncio.start_server(self._client, "127.0.0.1", listen)
        return self.server.sockets[0].getsockname()[1]

    async def _client(self, reader, writer):
        up_writer = None
        frozen = asyncio.Event()
        tasks = []
        try:
            head = await self._head(reader)
            # The server should see its own name, not ours.
            name = self.host if self.port in (80, 443) else f"{self.host}:{self.port}"
            lines = [
                b"Host: " + name.encode() if line.lower().startswith(b"host:") else line
                for line in head.split(b"\r\n")
            ]
            up_reader, up_writer = await asyncio.open_connection(
                self.host, self.port, ssl=self.ssl, server_hostname=self.host if self.ssl else None)
            up_writer.write(b"\r\n".join(lines))
            answer = await self._head(up_reader)
            writer.write(answer)
            self.log("connected: " + answer.split(b"\r\n")[0].decode("latin-1"))

            async def freeze():
                await asyncio.sleep(self.after)
                self.frozen_at = time.monotonic()
                frozen.set()
                self.log(f"now {self.mode}")

            timer = asyncio.create_task(freeze())
            back = self._frames if self.mode == "deaf" else self._bytes
            tasks = [asyncio.create_task(self._bytes(reader, up_writer, frozen)),
                     asyncio.create_task(back(up_reader, writer, frozen))]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            tasks.append(timer)
            self.log("one side closed the connection")
        except (OSError, ValueError, asyncio.IncompleteReadError) as exc:
            self.log(f"gave up: {exc!r}")
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            for w in (writer, up_writer):
                if w is not None:
                    with contextlib.suppress(Exception):
                        w.transport.abort()

    @staticmethod
    async def _head(reader):
        head = b""
        while not head.endswith(b"\r\n\r\n"):
            head += await reader.readexactly(1)
            if len(head) > MAX_HEAD:
                raise ValueError("HTTP header too long")
        return head

    async def _bytes(self, reader, writer, frozen):
        while True:
            if frozen.is_set() and self.mode == "full":
                await asyncio.Event().wait()  # stop reading, for ever
            data = await reader.read(65536)
            if not data:
                return
            if self.mode == "deaf" or not frozen.is_set():
                writer.write(data)
                await writer.drain()

    async def _frames(self, reader, writer, frozen):
        """Server to client, one WebSocket frame at a time. Control frames always pass."""
        while True:
            head = await reader.readexactly(2)
            opcode, size = head[0] & 0x0F, head[1] & 0x7F
            extra = {126: 2, 127: 8}.get(size, 0)
            if extra:
                more = await reader.readexactly(extra)
                head, size = head + more, int.from_bytes(more, "big")
            if head[1] & 0x80:  # servers don't mask, but the length would be 4 off
                size += 4
            passes = opcode >= 8 or not frozen.is_set()
            if passes:
                writer.write(head)
            while size:
                part = await reader.read(min(size, 65536))
                if not part:
                    return
                size -= len(part)
                if passes:
                    writer.write(part)
            await writer.drain()


async def main():
    ap = argparse.ArgumentParser(description="WebSocket proxy that goes quiet without closing.")
    ap.add_argument("--to", required=True, metavar="HOST:PORT")
    ap.add_argument("--mode", choices=["dead", "full", "deaf"], default="dead")
    ap.add_argument("--after", type=float, default=10, help="seconds after each connect")
    ap.add_argument("--listen", type=int, default=8900)
    ap.add_argument("--tls", action="store_true", help="use TLS towards the server")
    a = ap.parse_args()
    host, _, port = a.to.rpartition(":")
    t0 = time.monotonic()
    proxy = FreezeProxy(host, int(port), a.mode, a.after, a.tls,
                        lambda text: print(f"{time.monotonic() - t0:7.1f}s  {text}", flush=True))
    port = await proxy.start(a.listen)
    print(f"ws://127.0.0.1:{port} -> {a.to}, {a.mode} {a.after:g} s after each connect", flush=True)
    await proxy.server.serve_forever()


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
