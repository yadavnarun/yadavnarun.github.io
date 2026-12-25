"""Tests for chat-debounce.py. Put both files in one folder and run: python3 chat-debounce-test.py

All messages are made up. Nothing touches the network. Takes about 25 seconds.
The last part runs the same storm against a common recipe (list, wait, check, read, clear).
"""
import importlib.util, os, random, tempfile, threading, time
from collections import Counter

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("chat_debounce", os.path.join(here, "chat-debounce.py"))
cd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cd)


def rules(folder):
    def box(name):
        return cd.Inbox(os.path.join(folder, name), wait=5, cap=30, lease=60)

    b = box("restart")                               # the wait restarts, order is by send time
    assert b.add("1", "a", 100, "hey", now=0) and b.add("3", "a", 102, "for my order", now=3)
    assert not b.add("1", "a", 100, "hey", now=3.5)  # delivered twice
    assert b.add("2", "a", 101, "quick question", now=4)
    assert b.claim(now=8.9) is None
    d, chat, texts = b.claim(now=9)
    assert (chat, texts) == ("a", ["hey", "quick question", "for my order"])
    assert b.claim(now=9) is None                    # a second worker gets nothing
    assert b.add("4", "a", 110, "the blue one", now=10)
    assert not b.may_send(d, now=11)                 # cancelled: the draft is out of date
    assert b.claim(now=14.9) is None
    d, _, texts = b.claim(now=15)
    assert len(texts) == 4 and b.may_send(d, now=16)
    assert b.add("5", "a", 117, "thanks", now=16.5)  # too late for this reply, so it waits its turn
    assert b.claim(now=22) is None                   # never two replies at once in one chat
    b.sent(d)
    assert b.claim(now=22)[2] == ["thanks"] and not b.unsure(now=999)

    b = box("ids")                                   # Telegram numbers messages per chat
    assert b.add("1", "a", 0, "hey", now=0) and b.add("1", "b", 0, "hi", now=0)
    try:
        b.add("2", "a", 1, None, now=1)              # no text must be an error, never a silent "had it"
        raise SystemExit("a message without text was dropped")
    except cd.sqlite3.IntegrityError:
        pass

    b = box("cap")                                   # somebody who never stops typing
    for i in range(12):
        b.add(str(i), "a", i * 4, str(i), now=i * 4)
        job = b.claim(now=i * 4 + 3.9)
        if job:
            break
    assert i * 4 + 3.9 >= 30 and i == 7 and len(job[2]) == 8

    b = box("crash")                                 # a worker dies while writing
    b.add("1", "a", 0, "hey", now=0)
    dead = b.claim(now=5)[0]
    assert b.claim(now=64) is None
    d = b.claim(now=66)[0]
    assert not b.may_send(dead, now=67)              # it wakes up again: no second reply
    assert b.may_send(d, now=67)                     # and now this one dies around the send
    assert b.claim(now=500) is None and b.unsure(now=500) == [("a", d)]
    b.add("2", "a", 500, "hello?", now=500)
    assert b.claim(now=505)[2] == ["hello?"]         # the chat isn't blocked forever
    print("rules: ok")


def storm(add, work, seed, chats=30, each=12):
    """4 webhook threads deliver every message once or twice, 6 workers answer. Returns the replies."""
    rng, sent, lock, stop = random.Random(seed), [], threading.Lock(), threading.Event()
    count = Counter()
    todo = [[] for _ in range(4)]
    for c in range(chats):
        for i in range(each):
            for _ in range(rng.choice((1, 1, 2))):
                todo[c % 4].append((f"{c}-{i}", f"chat{c}", i))
    for part in todo:
        part.sort(key=lambda m: m[2])

    def web(part, r):
        for m in part:
            time.sleep(r.random() * 0.02)
            add(m[0], m[1], m[2], m[0])

    def write(chat, texts):
        with lock:
            count["written"] += 1
        time.sleep(random.random() * 0.05)
        return list(texts)

    def send(chat, reply):
        with lock:
            count["sent"] += 1
            sent.extend(reply)

    webs = [threading.Thread(target=web, args=(p, random.Random(seed + k))) for k, p in enumerate(todo)]
    crew = [threading.Thread(target=work, args=(write, send, stop)) for _ in range(6)]
    for t in webs + crew:
        t.start()
    for t in webs:
        t.join()
    time.sleep(1.5)
    stop.set()
    for t in crew:
        t.join()
    n = Counter(sent)
    return chats * each, sum(f"{c}-{i}" not in n for c in range(chats) for i in range(each)), \
        sum(v > 1 for v in n.values()), count["written"] - count["sent"]


def with_inbox(folder, seed):
    box = cd.Inbox(os.path.join(folder, f"storm{seed}"), wait=0.05, cap=0.3, lease=60)

    def work(write, send, stop):
        while not stop.is_set():
            cd.answer_one(box, write, send) or time.sleep(0.005)
    return storm(box.add, work, seed)


def with_recipe(seed):
    lists, last, jobs, seen = {}, {}, [], set()      # what the usual Redis keys would hold

    def add(id, chat, sent_at, body):
        if id in seen:                               # it does drop repeated deliveries
            return
        seen.add(id)
        lists.setdefault(chat, []).append(body)
        last[chat] = id
        jobs.append((time.time() + 0.05, chat, id))

    def work(write, send, stop):
        while not stop.is_set():
            try:
                due, chat, id = jobs.pop(0)
            except IndexError:
                time.sleep(0.005)
                continue
            time.sleep(max(0, due - time.time()))
            if last[chat] != id:                     # a newer message exists, leave it to that run
                continue
            texts = list(lists.get(chat, []))
            time.sleep(0.002)                        # one network round trip between read and clear
            lists[chat] = []
            if texts:
                send(chat, write(chat, texts))
    return storm(add, work, seed)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        rules(folder)
        for seed in range(3):
            total, lost, twice, redone = with_inbox(folder, seed)
            print(f"storm {seed}: {total} messages, {lost} lost, {twice} answered twice, {redone} drafts redone")
            assert (lost, twice) == (0, 0)
    for seed in range(3):
        total, lost, twice, _ = with_recipe(seed)
        print(f"same storm, read-then-clear recipe: {total} messages, {lost} lost, {twice} answered twice")
