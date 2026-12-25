#!/usr/bin/env python3
"""A person takes over a chat while the bot is still writing. How often does the bot's reply get out?

    python3 takeover-simulator.py                             the chance, for made-up times
    python3 takeover-simulator.py --reply 8 --quiet 45 --lag 2       with your own seconds
    python3 takeover-simulator.py --race                      real processes, needs takeover_guard.py next to it

--reply   from the customer's message to the last moment the bot could still stop
--post    from that moment until the channel has the message
--quiet   from the bot's message to the customer's next one, on average
--lag     from the person taking over until your database knows
--notice  if a person is alerted by the customer's message: seconds until they step in, on average

Standard library only. Everything is made up: chats, model, person, channel. Nothing leaves this machine.
The race takes about two minutes. From https://narun.in/notes/bot-still-replies-after-human-takes-over-chat
"""
import argparse
import bisect
import math
import multiprocessing
import os
import random
import sqlite3
import tempfile
import threading
import time

# ---------------------------------------------------------------- the chance


def chance(reply, post, quiet, lag):
    """Person steps in at a random moment, whatever the bot is doing."""
    round_ = reply + post + quiet
    return (reply + post + min(lag, quiet)) / round_, (post + min(lag, reply + quiet)) / round_


def chance_alerted(reply, post, lag, notice):
    """Person is alerted by the customer's message and steps in after a random wait (exponential)."""
    out = lambda t: math.exp(-max(0, t) / notice)
    return 1 - out(reply + post), out(reply - lag) - out(reply + post)


def simulate(reply, post, quiet, lag, vary, rng, rounds=100_000, people=400_000):
    """One endless row of rounds, and people who step in at uniform moments of it."""
    now, plan = 0.0, []
    for _ in range(rounds):
        write = reply * (rng.lognormvariate(-0.18, 0.6) if vary else 1)         # mean 1
        silence = quiet * (rng.expovariate(1) if vary else 1)
        plan.append((now, now + write, now + write + post))
        now += write + post + silence
    begins = [begin for begin, _, _ in plan]
    start_only = last_check = 0
    for _ in range(people):
        person = rng.uniform(plan[50][0], plan[-50][0])
        known = person + lag
        near = plan[max(0, bisect.bisect(begins, person) - 1):bisect.bisect(begins, known)]
        start_only += any(begin < known and person < out for begin, check, out in near)
        last_check += any(check < known and person < out for begin, check, out in near)
    return start_only / people, last_check / people


def simulate_alerted(reply, post, lag, notice, rng, chats=400_000):
    waits = [rng.expovariate(1 / notice) for _ in range(chats)]
    return (sum(w < reply + post for w in waits) / chats,
            sum(w < reply + post and w + lag > reply for w in waits) / chats)


def show_chance(a):
    rng = random.Random(a.seed)
    pct = lambda pair: f"{pair[0]:7.1%} {pair[1]:7.1%}"
    print(f"message leaves in {a.post} s, customer quiet for {a.quiet} s, takeover known after {a.lag} s")
    print("share of takeovers where a bot message still arrives: check at the start | check before sending\n")
    print("reply    person steps in at a random moment         person alerted by the message")
    print("  (s)     formula         same     times vary       formula        simulated")
    for reply in ([a.reply] if a.reply else [3, 6, 10, 20]):
        print(f"{reply:5g} {pct(chance(reply, a.post, a.quiet, a.lag))}"
              f" {pct(simulate(reply, a.post, a.quiet, a.lag, False, rng))}"
              f" {pct(simulate(reply, a.post, a.quiet, a.lag, True, rng))} "
              f" {pct(chance_alerted(reply, a.post, a.lag, a.notice))}"
              f" {pct(simulate_alerted(reply, a.post, a.lag, a.notice, rng))}")


# ---------------------------------------------------------------- the race

WORKERS, CHATS, POST = 4, 200, 0.03          # processes, chats per cell, seconds one message needs to leave
SCENES = {
    "writing": "taken over while the model writes",
    "instant": "taken over in the 60 ms around the send",
    "bubbles": "three messages, taken over between them",
    "retry": "send times out, taken over before the retry",
    "back": "taken over and handed back while it writes",
    "tool": "taken over before or during a refund",
    "twice": "two workers, same message, no person",
}
DESIGNS = ["start", "last", "each", "guard"]


def plan_chat(scene, rng):
    """All times in seconds after the customer's message. The model is ten times faster than a real one."""
    write = rng.uniform(0.4, 0.8)
    take = {"writing": rng.uniform(0.05, write - 0.05), "instant": write + rng.uniform(-0.03, 0.03),
            "bubbles": write + rng.uniform(0.05, 0.6), "retry": write + rng.uniform(0.1, 0.35),
            "back": rng.uniform(0.05, 0.2), "tool": write + rng.uniform(-0.2, 0.25), "twice": None}[scene]
    return {"at": rng.uniform(0, 2), "write": write, "take": take,
            "back": 0.1 if scene == "back" else None}


class Channel:
    """Takes a message after POST/2 and answers after POST. No conditional send, no idempotency key."""

    def __init__(self):
        self.events = []                                         # (chat, what, time), one clock for all processes

    def log(self, chat, what):
        self.events.append((chat, what, time.monotonic()))

    def post(self, chat, lose_answer=False):
        time.sleep(POST / 2)
        self.log(chat, "bot message")
        time.sleep(POST / 2)
        if lose_answer:
            raise TimeoutError("the message went out, the answer got lost")


class Flag:
    """The usual design: one true/false per chat, read by the bot and set by the person."""

    def __init__(self, path):
        self.path, self.local = path, threading.local()

    def db(self):
        if not hasattr(self.local, "db"):
            self.local.db = sqlite3.connect(self.path, timeout=60, isolation_level=None)
        return self.local.db

    def human(self, chat):
        return self.db().execute("SELECT 1 FROM flag WHERE chat=?", (chat,)).fetchone() is not None

    def take_over(self, chat):
        self.db().execute("INSERT OR IGNORE INTO flag VALUES(?)", (chat,))

    def hand_back(self, chat):
        self.db().execute("DELETE FROM flag WHERE chat=?", (chat,))


def bot(design, scene, chat, plan, store, channel):
    """One customer message, handled by one worker."""
    guard = design == "guard"
    turn = store.start(chat) if guard else None
    if (turn is None) if guard else store.human(chat):
        return
    channel.log(chat, "reply started")
    time.sleep(plan["write"])                                    # the slow model

    def refund():
        channel.log(chat, "refund started")
        time.sleep(0.2)
        channel.log(chat, "refund done")
        return "refund paid"

    if scene == "tool":
        if guard:
            if store.act(chat, turn, "msg1/refund", refund)[0] == "blocked":
                return
        elif design == "each" and store.human(chat):
            return
        else:
            refund()
    for part in range(3 if scene == "bubbles" else 1):
        if part:
            time.sleep(0.25)
        for attempt in range(2):
            lose = scene == "retry" and attempt == 0
            try:
                if guard:
                    if store.send(chat, turn, f"msg1/{part}", lambda: channel.post(chat, lose))[0] == "blocked":
                        return
                else:
                    first = part == 0 and attempt == 0
                    if (design == "each" or design == "last" and first) and store.human(chat):
                        return
                    channel.post(chat, lose)
                break
            except TimeoutError:
                time.sleep(0.4)                                  # then a plain retry, as most HTTP clients do


def open_store(design, folder):
    path = os.path.join(folder, "chats.db")
    if design == "guard":
        from takeover_guard import Guard
        return Guard(path)
    return Flag(path)


def run_all(jobs):
    threads = [threading.Thread(target=job) for job in jobs]
    [t.start() for t in threads]
    [t.join() for t in threads]


def at(t0, seconds, work):
    def job():
        time.sleep(max(0, t0 + seconds - time.monotonic()))
        work()
    return job


def worker(number, design, scene, plans, folder, t0, results):
    store, channel = open_store(design, folder), Channel()
    mine = [(c, p) for c, p in enumerate(plans) if c % WORKERS == number or (scene == "twice" and (c + 1) % WORKERS == number)]
    run_all([at(t0, p["at"], lambda c=c, p=p: bot(design, scene, c, p, store, channel)) for c, p in mine])
    results.put(channel.events)


def person(design, plans, folder, t0, results):
    store, channel = open_store(design, folder), Channel()

    def take(chat, back):
        channel.log(chat, "pressed")
        store.take_over(chat, "sam") if design == "guard" else store.take_over(chat)
        channel.log(chat, "told")                                # "it's yours"
        if back:
            time.sleep(back)
            store.hand_back(chat)

    run_all([at(t0, p["at"] + p["take"], lambda c=c, p=p: take(c, p["back"])) for c, p in enumerate(plans) if p["take"]])
    results.put(channel.events)


def race(design, scene, seed):
    rng = random.Random(f"{seed}/{scene}")
    plans = [plan_chat(scene, rng) for _ in range(CHATS)]
    spawn = multiprocessing.get_context("spawn")
    with tempfile.TemporaryDirectory() as folder:
        if design != "guard":
            with sqlite3.connect(os.path.join(folder, "chats.db")) as db:
                db.execute("CREATE TABLE flag(chat INTEGER PRIMARY KEY)")
        open_store(design, folder)
        t0, results = time.monotonic() + 1.0, spawn.Queue()
        crew = [spawn.Process(target=worker, args=(n, design, scene, plans, folder, t0, results)) for n in range(WORKERS)]
        crew.append(spawn.Process(target=person, args=(design, plans, folder, t0, results)))
        [p.start() for p in crew]
        rows = sorted((e for _ in crew for e in results.get(timeout=60)), key=lambda e: e[2])
        [p.join() for p in crew]
    first = lambda word: {c: t for c, w, t in reversed(rows) if w == word}
    pressed, told, started = first("pressed"), first("told"), first("reply started")
    # only replies that had started before the press: those are the ones somebody expects to stop
    late = lambda what, since: len({c for c, w, t in rows if w == what and t > since.get(c, math.inf) and started[c] < pressed[c]})
    total = lambda what: sum(w == what for _, w, _ in rows)
    if scene == "twice":
        copies = [sum(c == chat and w == "bot message" for c, w, _ in rows) for chat in range(CHATS)]
        return f"{sum(n > 1 for n in copies):3} chats got it twice, {copies.count(0)} got nothing"
    text = f"after the press {late('bot message', pressed):3}   after \"it's yours\" {late('bot message', told):3}"
    if scene == "tool":
        text += f"   refunds started after it {late('refund started', told):3}, cut short {total('refund started') - total('refund done')}"
    return text


def show_race(a):
    print(f"{WORKERS} bot processes and 1 person process on one SQLite file, {CHATS} chats per line, seed {a.seed}")
    print("start: flag read when the customer's message arrives    last: and once more before the first send")
    print("each:  read before every send, retry and tool          guard: takeover_guard.py")
    for scene, title in SCENES.items():
        print(f"\n{title}")
        for design in DESIGNS:
            print(f"  {design:6}{race(design, scene, a.seed)}", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--reply", type=float)
    p.add_argument("--post", type=float, default=0.2)
    p.add_argument("--quiet", type=float, default=30)
    p.add_argument("--lag", type=float, default=0)
    p.add_argument("--notice", type=float, default=60)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--race", action="store_true")
    a = p.parse_args()
    if a.race and not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "takeover_guard.py")):
        p.error("put takeover_guard.py next to this file first")
    above_zero = [a.quiet, a.notice] + ([] if a.reply is None else [a.reply])
    if not (all(0 <= t <= 86400 for t in [a.post, a.lag]) and all(0 < t <= 86400 for t in above_zero)):
        p.error("times must be positive and at most a day (86400)")
    show_race(a) if a.race else show_chance(a)
