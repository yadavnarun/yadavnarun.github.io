#!/usr/bin/env python3
"""Replay caller pauses against the default end-of-turn settings of voice stacks.

    python3 eot-default-replay.py                    made-up pauses
    python3 eot-default-replay.py 0.4 0.75 1.2       your own, in seconds

A pause here means silence in the MIDDLE of a turn, so any answer to it is a cut-off.
Defaults read on 25 December 2026: LiveKit Agents 1.9.7, Pipecat 1.19.0, the rest from
vendor docs. They change. Edit the lists below to try your own settings.

This is arithmetic, not a benchmark. No audio, no network, no models. It leaves out
transcript delay and noise. Python 3.9+, standard library only.
"""
import sys

MADE_UP_PAUSES = [0.15, 0.3, 0.5, 0.7, 0.9, 1.4, 2.2, 3.4, 5.5]


def overlap(vad, delay, restart):
    """Both waits start when the caller goes quiet (LiveKit). Longest one wins.
    New speech only stops the clock once the VAD has confirmed it, `restart` later."""
    return max(vad, max(vad, delay) - restart)


def chain(vad, delay, restart):
    """The second wait starts when the first one ends (Pipecat). They add up."""
    return max(vad, vad + delay - restart)


# name -> shortest pause that ends the turn, in seconds
TIMERS = {
    "Deepgram Nova endpointing **": 0.010,
    "Gemini Live, 'approximately' 0.8": 0.8,
    "LiveKit, turn_detection='vad'": overlap(0.25, 0.5, 0.05),
    "OpenAI Realtime, server_vad": 0.5,
    "Pipecat, speech timeout strategy": chain(0.2, 0.6, 0.2),
    "Vapi, ends in a number *": 0.5,
    "Vapi, no punctuation *": 1.5,
    "Vapi, punctuation *": 0.1,
}

# name -> (earliest end if the model says "done" or None if undocumented, hard limit)
MODELS = {
    "AssemblyAI, balanced": (0.128, 1.28),
    "Deepgram Flux": (None, 5.0),
    "LiveKit, default session": (overlap(0.25, 0.3, 0.05), overlap(0.25, 2.5, 0.05)),
    "OpenAI Realtime, semantic_vad": (None, 4.0),
    "Pipecat, default Smart Turn": (0.2, chain(0.2, 3.0, 0.2)),
}


def timer(pause, limit):
    return "CUT" if pause >= limit - 1e-9 else "."


def model(pause, limits):
    done, limit = limits
    if pause >= limit - 1e-9:
        return "CUT"
    return "?" if done is None or pause >= done - 1e-9 else "."


def table(title, rules, judge, pauses):
    width = max(map(len, [*TIMERS, *MODELS]))
    print(f"\n{title}")
    col = max(6, 2 + max(len(f"{p:g}") for p in pauses))
    print(" " * width + "".join(f"{p:>{col}g}" for p in pauses))
    for name in sorted(rules, key=str.lower):
        print(name.ljust(width) + "".join(f"{judge(p, rules[name]):>{col}}" for p in pauses))


def main(args):
    if len(args) > 20:
        sys.exit("20 pauses at most, please.")
    try:
        pauses = sorted({float(a) for a in args}) or MADE_UP_PAUSES
    except ValueError:
        sys.exit("Pauses are numbers in seconds, like: 0.4 0.75 1.2")
    if not all(0 < p <= 60 for p in pauses):  # also catches nan
        sys.exit("Each pause must be above 0 and at most 60 seconds.")
    print("Pauses in seconds" + (", yours" if args else ", made up"))
    table("SILENCE TIMERS", TIMERS, timer, pauses)
    table("MODEL PLUS A LIMIT", MODELS, model, pauses)
    print("\n.    turn stays open        CUT  turn ends, caller wasn't finished")
    print("?    depends on the model: cut if it wrongly says 'done'")
    print("*    clock starts at the transcript, so the real pause is a bit longer")
    print("**   closes a chunk of transcript. Only a cut-off if you treat it as the turn end")
    print("No number documented, so not here: ElevenLabs Agents, Retell")


if __name__ == "__main__":
    main(sys.argv[1:])
