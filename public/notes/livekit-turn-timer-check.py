#!/usr/bin/env python3
"""Do LiveKit's silence waits add up or overlap? Time its own code and see.

    uv run --python 3.12 --with livekit-agents==1.9.7 livekit-turn-timer-check.py

Feeds made-up voice events (no audio) into the class that ends turns in LiveKit Agents
and measures when it does. The turn model is replaced by a fixed answer. Needs no account
and makes no calls. Takes under 10 seconds. It pokes at internals, so expect it to break
on other versions.
"""
import asyncio
import time

from livekit.agents import AgentSession, __version__, llm, stt, vad
from livekit.agents.voice import turn
from livekit.agents.voice.audio_recognition import AudioRecognition
from livekit.agents.voice.endpointing import create_endpointing

FRAME = 0.032  # the Silero model reports every 32 ms
VAD, STT = vad.VADEventType, stt.SpeechEventType


class FixedModel:
    """Stands in for the turn detector. Same methods, always the same probability."""
    model = provider = "fixed"
    is_fallback, prediction_timeout = False, 1.0

    def __init__(self, probability): self.probability = probability
    def stream(self, **_): return self
    async def unlikely_threshold(self, _): return 0.25
    async def backchannel_threshold(self, _): return None
    async def supports_language(self, _): return True
    async def aclose(self): pass

    def predict(self, chat_ctx=None):
        answer = asyncio.get_running_loop().create_future()
        answer.set_result(turn.TurnDetectionEvent(
            type="eot_prediction", end_of_turn_probability=self.probability,
            last_speaking_time=time.time()))
        return answer

    def _nothing(self, *_, **__): pass
    cancel_inference = flush = push_audio = end_input = _nothing
    on_start_of_agent_speech = on_end_of_agent_speech = _nothing
    on_start_of_user_speech = on_end_of_user_speech = _nothing


class Hooks:
    interruption_by_audio_activity_enabled = True
    def __init__(self): self.ended = asyncio.Event()
    def retrieve_chat_ctx(self): return llm.ChatContext.empty()

    def on_end_of_turn(self, _):
        self.at = time.time()
        self.ended.set()
        return True

    def __getattr__(self, name):
        if name.startswith("on_"):
            return lambda *_, **__: None
        raise AttributeError(name)


def event(kind, silence=0.0, **more):
    return vad.VADEvent(type=kind, samples_index=0, timestamp=0, speech_duration=1.0,
                        silence_duration=silence, frames=[], **more)


def build(mode):
    options = turn._resolve_endpointing(None, turn_detection=mode)  # LiveKit's own defaults
    hooks = Hooks()
    rec = AudioRecognition(AgentSession(), hooks=hooks, endpointing=create_endpointing(options),
                           stt=None, vad=None, interruption_detection=None, turn_detection=mode)
    if isinstance(mode, FixedModel):
        rec._turn_detector_stream = mode
    return rec, hooks, options


async def vad_case(mode, vad_silence):
    rec, hooks, options = build(mode)
    await rec._on_vad_event(event(VAD.START_OF_SPEECH))
    await rec._on_vad_event(event(VAD.INFERENCE_DONE, raw_accumulated_speech=1.0))
    quiet_since, silence = time.time(), 0.0
    while silence < vad_silence:
        silence += FRAME
        await asyncio.sleep(max(0, quiet_since + silence - time.time()))
        await rec._on_vad_event(event(VAD.INFERENCE_DONE, raw_accumulated_silence=silence))
    await rec._on_vad_event(event(VAD.END_OF_SPEECH, silence))
    await asyncio.wait_for(hooks.ended.wait(), 8)
    return hooks.at - quiet_since, options


async def stt_case(sends_time):
    rec, hooks, options = build("stt")
    quiet_since = rec._last_speaking_time = time.time()
    rec._speaking = True
    await asyncio.sleep(0.5)
    rec._process_stt_event(stt.SpeechEvent(
        type=STT.END_OF_SPEECH, speech_end_time=quiet_since if sends_time else None))
    await asyncio.wait_for(hooks.ended.wait(), 8)
    return hooks.at - quiet_since, options


async def main():
    session = AgentSession()
    print("livekit-agents", __version__)
    print("AgentSession() with nothing set: VAD", session.vad.min_silence_duration,
          "min_delay", session.options.endpointing["min_delay"],
          "max_delay", session.options.endpointing["max_delay"])
    cases = [
        ("VAD 0.25, model says done", vad_case(FixedModel(0.9), 0.25)),
        ("VAD 0.25, model says not done", vad_case(FixedModel(0.05), 0.25)),
        ("VAD 0.25, turn_detection='vad'", vad_case("vad", 0.25)),
        ("VAD 0.55, turn_detection='vad'", vad_case("vad", 0.55)),
        ("STT signal at 0.50, no end time", stt_case(False)),
        ("STT signal at 0.50, with end time", stt_case(True)),
    ]
    print(f"\n{'':36}min   max   turn ended after")
    for name, case in cases:
        took, options = await case
        print(f"{name:36}{options['min_delay']:<6}{options['max_delay']:<6}{took:.2f} s")


if __name__ == "__main__":
    asyncio.run(main())
