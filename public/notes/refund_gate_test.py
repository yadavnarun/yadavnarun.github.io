"""Test for refund_gate.py: python3 refund_gate_test.py   (both files in one folder, a minute or two)

Everything is made up: orders, amounts and the "bank", which is a second SQLite file on your disk.
No network, no real payment provider. Every result is counted from the bank's own list of payments.
"""
import contextlib
import multiprocessing as mp
import os
import random
import signal
import sqlite3
import sys
import tempfile
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from refund_gate import RefundGate

CAPS = {"USD": {"each": 5000, "day": 20000}}  # 50.00 per refund, 200.00 per day
EACH, ROUNDS = 5, 30
FAILED = []


def sql(path, query, args=()):
    with contextlib.closing(sqlite3.connect(path, timeout=30)) as db, db:
        return db.execute(query, args).fetchall()


class Bank:
    """Fake provider. It pays whatever it is asked to, once per key, and forgets keys after 24 hours."""

    def __init__(self, path, mode="ok", delay=0.0, clock=time.time):
        self.path, self.mode, self.delay, self.clock = path, mode, delay, clock
        sql(path, "CREATE TABLE IF NOT EXISTS paid (key TEXT, order_id TEXT, amount INTEGER, currency TEXT, at REAL)")

    def refund(self, key, order_id, amount, currency):
        time.sleep(self.delay)
        if self.mode == "die before paying":
            os.kill(os.getpid(), signal.SIGKILL)
        if self.mode == "refuse":
            return "failed"
        if self.mode == "timeout, not paid":
            raise TimeoutError
        now = self.clock()
        sql(self.path, "INSERT INTO paid SELECT ?, ?, ?, ?, ? WHERE NOT EXISTS "
                       "(SELECT 1 FROM paid WHERE key = ? AND at > ?)",
            (key, order_id, amount, currency, now, key, now - 86400))
        if self.mode == "die after paying":
            os.kill(os.getpid(), signal.SIGKILL)
        if self.mode == "timeout, paid":
            raise TimeoutError
        return "accepted"

    def find(self, key):
        if self.mode == "down":
            raise ConnectionError
        return "accepted" if sql(self.path, "SELECT 1 FROM paid WHERE key = ?", (key,)) else None

    def total(self, currency="USD"):
        return sql(self.path, "SELECT COALESCE(SUM(amount), 0) FROM paid WHERE currency = ?", (currency,))[0][0]


class CheckThenPay:
    """The version most people write first: read today's total, pay, write it down."""
    lock = contextlib.nullcontext()
    begin = None

    def __init__(self, path, bank):
        self.path, self.bank = path, bank
        with contextlib.closing(sqlite3.connect(path, timeout=30)) as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("CREATE TABLE IF NOT EXISTS log (order_id TEXT, amount INTEGER)")

    def request(self, key, order_id, amount):
        with self.lock, contextlib.closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db:
            if self.begin:
                db.execute(self.begin)
            total, = db.execute("SELECT COALESCE(SUM(amount), 0) FROM log").fetchone()
            if amount > CAPS["USD"]["each"] or total + amount > CAPS["USD"]["day"]:
                return "no"
            self.bank.refund(key, order_id, amount, "USD")
            db.execute("INSERT INTO log VALUES (?, ?)", (order_id, amount))
            if self.begin:
                db.execute("COMMIT")
        return "accepted"


class InTransaction(CheckThenPay):
    begin = "BEGIN"


class WithProcessLock(CheckThenPay):
    lock = threading.Lock()


def make(kind, folder, **bank):
    bank = Bank(os.path.join(folder, "bank.db"), **bank)
    if kind is RefundGate:
        return RefundGate(os.path.join(folder, "gate.db"), bank, CAPS)
    return kind(os.path.join(folder, "log.db"), bank)


def worker(kind, root, me, barrier, pause):
    for r in range(ROUNDS):
        tool = make(kind, os.path.join(root, str(r)), delay=0.02)  # the bank needs 0.02 s to answer
        barrier.wait()
        for i in range(EACH):
            time.sleep(random.uniform(0, pause))
            with contextlib.suppress(sqlite3.OperationalError):
                tool.request(f"{me}-{i}", f"order-{me}-{i}", 5000)


def race(kind, processes, workers, pause):
    """Every worker asks for 5 refunds of 50.00, all for different orders. The cap allows 4 in total."""
    with tempfile.TemporaryDirectory() as root:
        for r in range(ROUNDS):
            os.mkdir(os.path.join(root, str(r)))
            tool = make(kind, os.path.join(root, str(r)))
            if kind is RefundGate:
                for w in range(workers):
                    for i in range(EACH):
                        tool.add_order(f"order-{w}-{i}", "USD", 5000)
        lib = mp.get_context("spawn") if processes else threading
        barrier = lib.Barrier(workers)
        make_worker = lib.Process if processes else threading.Thread
        jobs = [make_worker(target=worker, args=(kind, root, w, barrier, pause)) for w in range(workers)]
        [j.start() for j in jobs]
        [j.join() for j in jobs]
        paid, missing = [], 0
        for r in range(ROUNDS):
            bank = Bank(os.path.join(root, str(r), "bank.db"))
            paid.append(bank.total())
            book, table = ("gate.db", "refunds WHERE state = 'accepted'") if kind is RefundGate else ("log.db", "log")
            logged, = sql(os.path.join(root, str(r), book), f"SELECT COALESCE(SUM(amount), 0) FROM {table}")[0]
            missing += logged != paid[-1]
        return paid, missing


def check(name, got, want):
    ok = got == want
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f"\n       got  {got}\n       want {want}"))
    if not ok:
        FAILED.append(name)


@contextlib.contextmanager
def setup(orders, mode="ok", start=1_800_000_000.0, **options):
    """A gate with a fake bank and a clock you can turn."""
    now = [start]
    with tempfile.TemporaryDirectory() as folder:
        bank = Bank(os.path.join(folder, "bank.db"), mode, clock=lambda: now[0])
        options.setdefault("caps", CAPS)
        gate = RefundGate(os.path.join(folder, "gate.db"), bank, clock=lambda: now[0], **options)
        for order_id, currency, paid in orders:
            gate.add_order(order_id, currency, paid)
        yield gate, bank, now


def orders(n, paid=5000, currency="USD"):
    return [(f"o{i}", currency, paid) for i in range(n)]


def one_request(kind, folder, mode, order_id):
    make(kind, folder, mode=mode).request(order_id, order_id, 5000)


def crash(kind, mode):
    """Kill the process during a refund, four times. Then restart, recover, and use up the day."""
    with tempfile.TemporaryDirectory() as folder:
        tool = make(kind, folder)
        names = [f"o{i}" for i in range(12)]
        if kind is RefundGate:
            [tool.add_order(n, "USD", 5000) for n in names]
        for name in names[:4]:
            p = mp.get_context("spawn").Process(target=one_request, args=(kind, folder, mode, name))
            p.start()
            p.join()
            assert p.exitcode == -signal.SIGKILL
        before = tool.bank.total() if kind is not RefundGate else tool.provider.total()
        if kind is RefundGate:
            tool.recover(older_than=0)
        for name in names[4:]:
            tool.request(name, name, 5000)
        return before, Bank(os.path.join(folder, "bank.db")).total()


def busy(folder, me):
    gate = make(RefundGate, folder, delay=0.005)
    for i in range(1000):
        gate.request(f"{me}-{i}", f"big-{me}", 100)


def random_kills(repeats=15):
    """Kill 4 busy workers at a random moment, recover, compare the two books."""
    over = differ = left_open = 0
    for n in range(repeats):
        with tempfile.TemporaryDirectory() as folder:
            gate = make(RefundGate, folder)
            jobs = [mp.get_context("spawn").Process(target=busy, args=(folder, w)) for w in range(4)]
            [gate.add_order(f"big-{w}", "USD", 1_000_000) for w in range(4)]
            [j.start() for j in jobs]
            while gate.provider.total() == 0:
                time.sleep(0.005)
            for j in jobs:
                time.sleep(random.uniform(0, 0.012))
                j.kill()
            [j.join() for j in jobs]
            book = os.path.join(folder, "gate.db")
            left_open += sql(book, "SELECT COUNT(*) FROM refunds WHERE state = 'open'")[0][0]
            gate.recover(older_than=0)
            for i in range(250):
                gate.request(f"after-{i}", "big-0", 100)
            over += gate.provider.total() != CAPS["USD"]["day"]
            differ += sorted(sql(book, "SELECT key, amount FROM refunds WHERE state = 'accepted'")) != sorted(
                sql(gate.provider.path, "SELECT key, amount FROM paid"))
    return over, differ, left_open


def main():
    print(f"1. Refunds of 50.00, daily cap 200.00, 5 refunds per worker, {ROUNDS} rounds each")
    print(f"   {'':36}{'over the cap':>12}{'paid, median':>14}{'worst':>9}{'books wrong':>13}")
    runs = [(name, kind, 8, processes, 0) for name, kind in (
        ("check, then pay", CheckThenPay), ("same, inside BEGIN ... COMMIT", InTransaction),
        ("same, with a lock in the process", WithProcessLock), ("the gate", RefundGate)) for processes in (False, True)]
    runs += [(name, kind, 2, False, pause) for name, kind in (("check, then pay", CheckThenPay), ("the gate", RefundGate))
             for pause in (0, 0.2)]
    for name, kind, workers, processes, pause in runs:
        paid, missing = race(kind, processes, workers, pause)
        over = sum(p > CAPS["USD"]["day"] for p in paid)
        where = f"{workers} {'processes' if processes else 'threads'}" + (", random pauses" if pause else "")
        print(f"   {name:36}{over:>3} of {ROUNDS}{sorted(paid)[ROUNDS // 2] / 100:>16.2f}{max(paid) / 100:>9.2f}"
              f"{missing:>7} of {ROUNDS}  {where}")
        if kind is RefundGate and (set(paid) != {20000} or missing):
            FAILED.append("race")

    print("\n2. Crashes (SIGKILL)")
    for mode in ("die before paying", "die after paying"):
        for kind in (CheckThenPay, RefundGate):
            before, after = crash(kind, mode)
            print(f"  {'':5}{mode}: {kind.__name__} paid {before / 100:.2f} during the crashes, {after / 100:.2f} in the end")
            if kind is RefundGate:
                check("  the gate ends the day at exactly 200.00", after, 20000)
    over, differ, left_open = random_kills()
    check(f"15 random kills, {left_open} refunds left open by them: the day ends at exactly 200.00, books match", (over, differ), (0, 0))
    check("  (the kills did hit refunds in progress)", left_open > 0, True)

    print("\n3. The provider says no, or says nothing")
    with setup(orders(6), "refuse") as (gate, bank, now):
        check("four refusals", [gate.request(f"k{i}", f"o{i}", 5000) for i in range(4)], ["failed"] * 4)
        bank.mode = "ok"
        check("  they give their room back", [gate.request(f"n{i}", f"o{i}", 5000) for i in range(5)],
              ["accepted"] * 4 + ["no: over the daily total"])
        check("  a refund that fails days later does too", (gate.settle("n0", "failed"), gate.request("z", "o5", 5000)),
              ("failed", "accepted"))
    for mode, paid in (("timeout, paid", 5000), ("timeout, not paid", 0)):
        with setup(orders(6), mode) as (gate, bank, now):
            answers = [gate.request("k0", "o0", 5000) for _ in range(5)]
            check(f"{mode}: asked 5 times with one key", (answers, bank.total()), (["open"] * 5, paid))
            [gate.request(f"k{i}", f"o{i}", 5000) for i in (1, 2, 3)]
            check("  four open refunds use up the day", gate.request("k4", "o4", 5000), "no: over the daily total")
            bank.mode = "ok"
            now[0] += 120
            check("  recover closes them, each paid once", (gate.recover(), gate.request("k0", "o0", 5000), bank.total()),
                  ([], "accepted", 20000))
    with setup(orders(6), "timeout, not paid") as (gate, bank, now):
        gate.request("k0", "o0", 5000)
        bank.mode = "ok"
        now[0] += 25 * 3600
        check("open for 25 hours: not sent again, handed to a person", (gate.recover(), bank.total()), (["k0"], 0))
        [gate.request(f"n{i}", f"o{i}", 5000) for i in (1, 2, 3)]
        check("  and it still takes up room", gate.request("n4", "o4", 5000), "no: over the daily total")
        check("  until the person closes it", (gate.settle("k0", "failed"), gate.request("n4", "o4", 5000)),
              ("failed", "accepted"))
    with setup(orders(2), "timeout, paid") as (gate, bank, now):
        gate.request("k0", "o0", 5000)
        bank.mode = "down"  # find() raises
        now[0] += 120
        check("provider down during recover: stays open", (gate.recover(), gate.request("k0", "o0", 5000)), ([], "open"))
    with setup(orders(2), "timeout, not paid") as (gate, bank, now):
        gate.request("k0", "o0", 5000)
        bank.mode, bank.find = "ok", lambda key: "waiting"
        now[0] += 120
        check("held for approval at the provider: stays open, not sent again",
              (gate.recover(), gate.request("k0", "o0", 5000), bank.total()), ([], "open", 0))

    print("\n4. One order, many partial refunds")
    with setup([("o", "USD", 10000)]) as (gate, bank, now):
        answers = in_threads(lambda i: gate.request(f"k{i}", "o", 3000))
        check("8 at once of 30.00 on a 100.00 order: 3 paid", (answers.count("accepted"), bank.total()), (3, 9000))
        check("  10.01 more is refused, 10.00 is fine", (gate.request("a", "o", 1001), gate.request("b", "o", 1000)),
              ("no: more than is left on the order", "accepted"))
    with setup(orders(1)) as (gate, bank, now):
        in_threads(lambda i: gate.request("same key", "o0", 5000))
        check("8 at once with the same key: paid once", bank.total(), 5000)
        check("  that key with another amount", gate.request("same key", "o0", 100), "no: this key was used for another refund")

    print("\n5. Midnight")
    late = datetime(2026, 12, 31, 23, 59, tzinfo=ZoneInfo("Asia/Kolkata")).timestamp()
    for tz, want in (("Asia/Kolkata", 40000), ("UTC", 20000), (None, 20000)):
        with setup(orders(12), start=late, tz=tz) as (gate, bank, now):
            [gate.request(f"a{i}", f"o{i}", 5000) for i in range(6)]
            now[0] += 120
            [gate.request(f"b{i}", f"o{i + 6}", 5000) for i in range(6)]
            check(f"23:59 and 00:01 in Kolkata, {tz or 'last 24 hours'}: {want / 100:.2f} paid in 2 minutes", bank.total(), want)
    with setup(orders(12), "timeout, not paid", start=late, tz="Asia/Kolkata") as (gate, bank, now):
        [gate.request(f"a{i}", f"o{i}", 5000) for i in range(4)]
        bank.mode = "ok"
        now[0] += 120
        first = gate.request("b", "o6", 5000)
        gate.recover()
        check("open at midnight, paid after it: counts for the new day", (first, gate.request("c", "o7", 5000), bank.total()),
              ("no: over the daily total",) * 2 + (20000,))

    with setup(orders(6)) as (gate, bank, now):
        [gate.request(f"k{i}", f"o{i}", 5000) for i in range(4)]
        now[0] += 23 * 3600
        first = gate.request("a", "o4", 5000)
        now[0] += 2 * 3600
        check("a full day: no room after 23 hours, room again after 25", (first, gate.request("b", "o4", 5000)),
              ("no: over the daily total", "accepted"))

    print("\n6. Currencies and odd input")
    caps = {**CAPS, "JPY": {"each": 5000, "day": 20000}}
    with setup(orders(9) + [(f"j{i}", "JPY", 5000) for i in range(9)] + [("e", "EUR", 5000)], caps=caps) as (gate, bank, now):
        [gate.request(f"{o}{i}", f"{o}{i}", 5000) for i in range(9) for o in "oj"]
        check("each currency has its own cap", (bank.total("USD"), bank.total("JPY")), (20000, 20000))
        check("no cap set means no refund", gate.request("e", "e", 100), "no: no cap set for EUR")
    with setup(orders(9), max_count=3) as (gate, bank, now):
        check("a count limit: 3 a day", [gate.request(f"k{i}", f"o{i}", 1) for i in range(4)],
              ["accepted"] * 3 + ["no: too many refunds today"])
    with setup([("o", "USD", 100000)]) as (gate, bank, now):
        bad = [0, -100, 10.5, "100", True, None, float("nan"), 5001, 10 ** 30]
        check("bad amounts and an unknown order are refused",
              all(gate.request(f"k{i}", "o", a).startswith("no: ") for i, a in enumerate(bad))
              and gate.request("x", "nope", 100) == "no: unknown order" and bank.total() == 0, True)

    with setup(orders(1)) as (gate, bank, now):
        with contextlib.suppress(sqlite3.IntegrityError):
            gate.request(None, "o0", 5000)
        check("no key, no refund", bank.total(), 0)

    print("\n" + (f"{len(FAILED)} FAILED: {FAILED}" if FAILED else "All gate checks passed. The other versions fail on purpose."))
    return bool(FAILED)


def in_threads(ask, n=8):
    answers, barrier = [], threading.Barrier(n)

    def run(i):
        barrier.wait()
        answers.append(ask(i))
    jobs = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    [j.start() for j in jobs]
    [j.join() for j in jobs]
    return answers


if __name__ == "__main__":
    sys.exit(main())
