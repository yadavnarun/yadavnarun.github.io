#!/usr/bin/env python3
"""Tests for takeover_guard.py: the rules one by one, a worker killed in the middle of a send, and two
races between processes. Put both files in one folder and run: python3 takeover-guard-test.py
Standard library only, made-up chats, nothing leaves this machine. Takes a few seconds."""
import asyncio
import multiprocessing
import os
import random
import signal
import sqlite3
import tempfile
import threading
import time

from takeover_guard import Guard, NotSent


def fails(error):
    def post():
        raise error
    return post


def owner(g, chat):
    with g._tx() as db:
        return g._chat(db, chat)


def rules(path):
    g = Guard(path)
    ok = lambda: "id-1"

    turn = g.start("a")
    assert g.send("a", turn, "m1", ok) == ("sent", "id-1")
    assert g.send("a", turn, "m1", ok)[0] == "blocked", "same message twice"
    assert g.send("b", g.start("b"), "m1", ok)[0] == "sent", "another chat may use the same key"

    assert g.take_over("a", "sam") == []
    assert g.start("a") is None
    assert g.send("a", turn, "m2", ok)[0] == "blocked", "a person has the chat"
    assert g.act("a", turn, "refund", ok)[0] == "blocked", "tools too"
    g.hand_back("a")
    assert g.send("a", turn, "m2", ok)[0] == "blocked", "old draft after the chat came back"
    new = g.start("a")
    g.hand_back("a")
    g.hand_back("a")
    assert g.start("a") == new, "handing back twice must not kill a draft"
    assert g.send("a", new, "m2", ok)[0] == "sent"

    turn = g.start("c")
    assert g.send("c", turn, "m1", fails(NotSent("busy"))) == ("not sent", None)
    assert g.send("c", turn, "m1", ok)[0] == "sent", "a refused message may be tried again"
    g.send("c", turn, "m2", fails(NotSent("busy")))
    g.take_over("c", "sam")
    assert g.send("c", turn, "m2", ok)[0] == "blocked", "but not after a takeover"

    for n, error in enumerate([TimeoutError("slow"), asyncio.CancelledError(), KeyboardInterrupt()]):
        chat = f"d{n}"
        turn = g.start(chat)
        try:
            g.send(chat, turn, "m1", fails(error))
            assert False, "the error must come through"
        except type(error):
            pass
        assert g.send(chat, turn, "m1", ok)[0] == "blocked", "may have gone out, so no second try"
        assert [row[:3] for row in g.take_over(chat, "sam")] == [("m1", "message", "unsure")]
        g.hand_back(chat)
        g.start(chat)
        assert g.take_over(chat, "sam") == [], "told once is enough"

    g.take_over("e", "sam")
    one = owner(g, "e")
    g.take_over("e", "sam")
    assert owner(g, "e") == one, "the same person again changes nothing"
    g.take_over("e", "kim")
    assert owner(g, "e")[0] == "kim"

    async def later():
        return "id-1"
    turn, coroutine = g.start("i"), later()
    try:
        g.send("i", turn, "m1", lambda: coroutine)
        assert False, "an async post() would leave after the claim is closed"
    except TypeError:
        coroutine.close()
    try:
        g.take_over("i", "bot")
        assert False, "a person called bot would change nothing"
    except ValueError:
        pass

    # somebody else reads the file for too long: this call fails, the next one works again
    g.local.db.execute("PRAGMA busy_timeout=100")
    reader = sqlite3.connect(path)
    rows = reader.execute("SELECT * FROM chat")
    rows.fetchone()
    try:
        g.start("new")
        assert False, "the reader should block this"
    except sqlite3.OperationalError:
        pass
    rows.close()
    reader.close()
    g.local.db.execute("PRAGMA busy_timeout=30000")
    assert g.start("new") == 1

    # a message that is leaving: the person waits. A slow tool: they are told and don't wait.
    turn, order = g.start("f"), []
    t = threading.Thread(target=lambda: g.send("f", turn, "m1", lambda: (time.sleep(0.3), order.append("out"))))
    t.start()
    time.sleep(0.1)
    assert g.take_over("f", "sam") == [] and order == ["out"], "told before the message was out"
    t.join()
    turn = g.start("h")
    t = threading.Thread(target=lambda: g.act("h", turn, "refund", lambda: (time.sleep(0.6), "paid")[1]))
    t.start()
    time.sleep(0.1)
    begin = time.monotonic()
    assert [row[:3] for row in g.take_over("h", "sam")] == [("refund", "action", "going")]
    assert time.monotonic() - begin < 0.4, "waited for a tool"
    t.join()
    assert g.steps("h") == [("refund", "action", "sent", "'paid'")], "the result is there to read"


def die_in_send(path):
    g = Guard(path)
    g.send("k", g.start("k"), "m1", lambda: os.kill(os.getpid(), signal.SIGKILL))


def killed(path, spawn):
    p = spawn.Process(target=die_in_send, args=(path,))
    p.start()
    p.join()
    assert p.exitcode == -signal.SIGKILL
    g = Guard(path)
    assert g.send("k", g.start("k"), "m1", lambda: 1)[0] == "blocked", "nobody knows if it went out"
    begin = time.monotonic()
    assert [row[:3] for row in g.take_over("k", "sam", wait=0.3)] == [("m1", "message", "going")]
    assert 0.2 < time.monotonic() - begin < 3, "waits, then gives up and says so"


def bot_storm(path, results, chats, go):
    g = Guard(path)
    turns = [g.start(f"s{c}") for c in range(chats)]
    out, order = [], list(range(chats))
    random.shuffle(order)
    go.wait()
    for part in range(3):
        for c in order:
            g.send(f"s{c}", turns[c], f"m{part}", lambda: (time.sleep(0.002), out.append((c, part, time.monotonic()))))
    results.put(out)


def storm(path, spawn, chats=60, bots=6):
    """Six workers send the same three messages in 60 chats while a person takes them all over."""
    g, results, go = Guard(path), spawn.Queue(), spawn.Barrier(bots + 1)
    crew = [spawn.Process(target=bot_storm, args=(path, results, chats, go)) for _ in range(bots)]
    [p.start() for p in crew]
    go.wait()
    told = {}
    for c in range(chats):
        time.sleep(0.005)
        assert g.take_over(f"s{c}", "sam") == []
        told[c] = time.monotonic()
    sent = [row for _ in crew for row in results.get(timeout=60)]
    [p.join() for p in crew]
    keys = [(c, part) for c, part, _ in sent]
    assert len(keys) == len(set(keys)), "a message went out twice"
    assert not [1 for c, _, at in sent if at > told[c]], "a message left after the person was told"
    return len(sent), chats * 3


if __name__ == "__main__":
    spawn = multiprocessing.get_context("spawn")
    with tempfile.TemporaryDirectory() as folder:
        rules(os.path.join(folder, "rules.db"))
        print("rules: ok")
        killed(os.path.join(folder, "killed.db"), spawn)
        print("worker killed in the middle of a send: ok")
        for n in range(3):
            sent, wanted = storm(os.path.join(folder, f"storm{n}.db"), spawn)
            print(f"storm {n}: {sent} of {wanted} messages left before the takeover, 0 twice, 0 after it")
