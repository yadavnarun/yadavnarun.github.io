"""Two checks for a speech-to-text WebSocket that can go quiet without an error.

1. PING_WEBSOCKETS / PING_AIOHTTP: short ping deadlines, for a connection that's dead.
   send(): a limit on each websockets send, or a full buffer can hold the ping back for ever.
2. SpeechTimer: "speech went in, nothing came back", for one that's alive but stuck.

stt_liveness_test.py runs the websockets half and the timer against a fake server.
MIT licence.
"""
import asyncio

import aiohttp

# websockets.connect(url, **PING_WEBSOCKETS)   raises within about 5 to 7 s
PING_WEBSOCKETS = {"ping_interval": 2, "ping_timeout": 4, "close_timeout": 1}
# session.ws_connect(url, **PING_AIOHTTP)      gives up 6 s after the last message
PING_AIOHTTP = {"heartbeat": 4}


async def send(ws, data, limit=5.0):
    """ws.send(data) for a `websockets` connection, with a time limit."""
    try:
        await asyncio.wait_for(ws.send(data), limit)
    except asyncio.TimeoutError:
        ws.transport.abort()
        raise ConnectionError(f"speech-to-text server took no data for {limit:g} s") from None


async def messages(ws):
    """Loop over an aiohttp WebSocket, and raise when it dies.

    A plain `async for` hands you an ERROR message and then just ends.
    """
    async for msg in ws:
        if msg.type == aiohttp.WSMsgType.ERROR:
            raise ConnectionError("speech-to-text connection lost") from ws.exception()
        yield msg
    raise ConnectionError(f"speech-to-text connection closed, code {ws.close_code}")


class SpeechTimer:
    """True when the oldest speech that got no transcript is more than `limit` seconds old.

    limit       With interim transcripts on, a few seconds. With finals only, your longest
                sentence plus the time the final takes.
    min_speech  Ignore coughs and clicks with less voice than this, in seconds. A lone short
                "yes" is ignored too.
    """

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
