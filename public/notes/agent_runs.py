"""Keep an agent run apart from the page that watches it. Works with Starlette and FastAPI.

    RUNS = Runs()

    async def chat(request):
        RUNS.start(run_id, my_agent(...))                        # any async generator of text
        return RunResponse(RUNS, run_id, on_leave="finish")      # or on_leave="stop"

    async def come_back(request):                                # the user opens the chat again
        return RunResponse(RUNS, run_id)                         # replays, then follows

    async def stop_button(request):
        RUNS.stop(run_id)

Put @finish_once_started on async tools that write. A stop then waits for the tool
instead of cutting it in half. (A second stop doesn't wait, but the tool still finishes.)

If the agent crashes, the answer just ends. The error goes to the log and status() says
"failed". An unknown run_id is a KeyError, for example after a restart.

This lives in the memory of one process. A restart or deploy loses it, and a second
worker process can't see it. For that, keep the events in a database or use a job queue.
Check that a run belongs to the user before you show or stop it.
"""
import asyncio
import functools
import logging

from starlette.responses import StreamingResponse

_tools = set()  # asyncio only keeps weak references to tasks


def finish_once_started(tool):
    @functools.wraps(tool)
    async def safe(*args, **kwargs):
        task = asyncio.ensure_future(tool(*args, **kwargs))
        _tools.add(task)
        task.add_done_callback(_tools.discard)
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            if not task.done():
                await asyncio.wait([task])  # the stop waits here until the tool is done
            raise

    return safe


class _Run:
    def __init__(self):
        self.events, self.status, self.news, self.task = [], "running", asyncio.Event(), None

    def tell(self):
        self.news.set()
        self.news = asyncio.Event()

    def over(self, task):
        self.status = "stopped" if task.cancelled() else "failed" if task.exception() else "done"
        if self.status == "failed":
            logging.getLogger(__name__).error("agent run failed", exc_info=task.exception())
        self.tell()


class Runs:
    def __init__(self):
        self._runs = {}

    def start(self, run_id, agent):
        if run_id in self._runs:
            raise ValueError(f"run {run_id!r} was already started")  # a page reload isn't a new run
        run = self._runs[run_id] = _Run()

        async def drive():
            async for event in agent:
                run.events.append(event)
                run.tell()

        run.task = asyncio.create_task(drive())
        run.task.add_done_callback(run.over)

    async def watch(self, run_id):
        run, seen = self._runs[run_id], 0
        while True:
            news, over = run.news, run.status != "running"
            while seen < len(run.events):
                seen += 1
                yield run.events[seen - 1]
            if over:
                return
            await news.wait()

    def stop(self, run_id):
        self._runs[run_id].task.cancel()  # does nothing if the run is over

    def status(self, run_id):
        return self._runs[run_id].status

    def forget(self, run_id):
        """Call this some time after the run is over, or memory grows for ever."""
        if self._runs[run_id].status != "running":
            del self._runs[run_id]


class RunResponse(StreamingResponse):
    def __init__(self, runs, run_id, on_leave="finish", **kwargs):
        runs.status(run_id)  # unknown run: fail now, not after a 200 was sent
        super().__init__(runs.watch(run_id), **kwargs)
        self.runs, self.run_id, self.on_leave = runs, run_id, on_leave

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:  # the answer is complete, or the user left
            if self.on_leave == "stop":
                self.runs.stop(self.run_id)
