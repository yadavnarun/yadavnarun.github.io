"""One task opens an MCP client, waits, and closes it. Any other task may call it or ask it to close.

    client = OwnedClient(lambda: Client("http://127.0.0.1:8000/mcp"))   # mcp 2.x
    session = await client.open()          # from any task
    await session.call_tool("echo", {"text": "hi"})
    await client.close()                   # from any task, in any order

Pass a function that returns something you could put after `async with`.
asyncio only, Python 3.10+, standard library only. Run with mcp 2.4.1 and anyio 4.16.0 on Python 3.12.
MIT licence.
"""
import asyncio


class OwnedClient:
    def __init__(self, make):
        self._make = make
        self._stop = asyncio.Event()
        self._task = None

    async def _own(self, ready):
        async with self._make() as client:      # enter and exit both happen in this task
            ready.set_result(client)
            await self._stop.wait()

    async def open(self):
        if self._task is not None:
            raise RuntimeError("already opened, make a new OwnedClient")
        ready = asyncio.get_running_loop().create_future()
        self._task = asyncio.create_task(self._own(ready), name="mcp-owner")
        try:
            await asyncio.wait({self._task, ready}, return_when=asyncio.FIRST_COMPLETED)
        except asyncio.CancelledError:          # your timeout fired while we were connecting
            self._task.cancel()
            await asyncio.wait({self._task})
            raise
        if self._task.done():
            self._task.result()                 # raises the real connection error
        return ready.result()

    async def close(self):
        """Safe to call twice. Raises if the connection had already failed. Let it finish before the program ends."""
        if self._task is None:
            return
        self._stop.set()
        await asyncio.wait({self._task})        # wait() doesn't cancel the owner if we get cancelled
        if not self._task.cancelled():
            self._task.result()
