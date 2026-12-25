#!/usr/bin/env python3
"""approval-deadline-tests.py: tests for approval_deadline.py. Fake clock, made-up orders, no network.

    python approval-deadline-tests.py      (approval_deadline.py must be in the same folder)

Two race tests start real processes. The rest moves a fake clock. Takes a few seconds.
"""
import multiprocessing, os, sqlite3, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from approval_deadline import Desk

HOUR = 3600


class Clock:
    now = 1_000_000.0

    def __call__(self):
        return self.now


def click(path, id, approve, by, gate, out):
    desk = Desk(path, tell=print)
    gate.wait()
    out.put((by, desk.decide(id, approve, by)))


def work(path, id, gate, out):
    desk = Desk(path, tell=print)
    gate.wait()
    out.put(desk.run(id, lambda: {"refunded": 0}, lambda **a: "money sent"))


def race(target, jobs):
    ctx = multiprocessing.get_context("spawn")
    gate, out = ctx.Barrier(len(jobs)), ctx.Queue()
    all_ = [ctx.Process(target=target, args=(*job, gate, out)) for job in jobs]
    [p.start() for p in all_]
    [p.join(60) for p in all_]
    assert [p.exitcode for p in all_] == [0] * len(jobs), "a process crashed"
    return [out.get(timeout=10) for _ in all_]


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "a.db")
        self.clock, self.told, self.sent = Clock(), [], []
        self.world = {"refunded": 0, "status": "delivered"}
        self.desk = Desk(self.path, tell=self.told.append, clock=self.clock)

    def ask(self, ttl=HOUR):
        return self.desk.ask("refund_order", {"order": "A-100", "amount": 40}, self.facts(), ttl)

    def facts(self):
        return dict(self.world)

    def refund(self, **args):
        self.sent.append(args)
        return "sent"

    def go(self, id):
        return self.desk.run(id, self.facts, self.refund)

    # --- silence
    def test_nobody_answers(self):
        id = self.ask()
        self.assertEqual(self.go(id), ("waiting", None))
        self.clock.now += HOUR
        self.assertEqual(self.desk.sweep(), 1)
        self.assertEqual(self.go(id), ("expired", None))
        self.assertEqual((self.sent, [t["note"] for t in self.told]), ([], ["nobody answered in time"]))

    def test_expires_even_if_the_sweep_never_runs(self):
        id = self.ask()
        self.clock.now += 90 * 24 * HOUR
        self.assertEqual(self.desk.decide(id, True, "sam"), "expired")
        self.assertEqual((self.go(id), self.sent), (("expired", None), []))

    # --- the deadline itself
    def test_just_before_the_deadline_counts(self):
        id = self.ask()
        self.clock.now += HOUR - 0.001
        self.assertEqual(self.desk.decide(id, True, "sam"), "approved")
        self.clock.now += 0.002                       # the run may start a moment after the deadline
        self.assertEqual(self.go(id), ("done", "sent"))

    def test_exactly_at_the_deadline_is_too_late(self):
        id = self.ask()
        self.clock.now += HOUR
        self.assertEqual(self.desk.decide(id, True, "sam"), "expired")
        self.assertIsNone(self.desk.get(id)["decided_by"])

    def test_click_that_waited_for_the_lock_past_the_deadline(self):
        id = self.ask()
        real = sqlite3.connect
        test = self

        class SlowLock(sqlite3.Connection):           # somebody else holds the file for an hour
            def execute(self, sql, *a):
                result = super().execute(sql, *a)
                if sql.startswith("BEGIN"):
                    test.clock.now += HOUR
                return result
        sqlite3.connect = lambda *a, **k: real(*a, factory=SlowLock, **k)
        try:
            self.assertEqual(self.desk.decide(id, True, "sam"), "expired")
        finally:
            sqlite3.connect = real

    # --- two people, two workers
    def test_first_answer_wins(self):
        for first, second, state in ((True, False, "approved"), (False, True, "rejected")):
            id = self.ask()
            self.assertEqual(self.desk.decide(id, first, "sam"), state)
            self.assertEqual(self.desk.decide(id, second, "kim"), state)
            self.assertEqual(self.desk.get(id)["decided_by"], "sam")

    def test_race_approve_against_reject(self):
        desk = Desk(self.path, tell=print)
        for _ in range(5):
            id = desk.ask("refund_order", {}, {"refunded": 0}, HOUR)
            got = race(click, [(self.path, id, i % 2 == 0, f"p{i}") for i in range(4)])
            self.assertEqual(len({state for _, state in got}), 1, got)     # all four hear the same result
            winner = int(desk.get(id)["decided_by"][1])
            self.assertEqual(got[0][1], "approved" if winner % 2 == 0 else "rejected")

    def test_race_two_workers_run_it_once(self):
        desk = Desk(self.path, tell=print)
        for _ in range(5):
            id = desk.ask("refund_order", {}, {"refunded": 0}, HOUR)
            desk.decide(id, True, "sam")
            got = race(work, [(self.path, id)] * 4)
            self.assertEqual(got.count(("done", "money sent")), 1, got)

    # --- old facts, old arguments
    def test_changed_fact_stops_it(self):
        id = self.ask()
        self.desk.decide(id, True, "sam")
        self.world["refunded"] = 40
        self.assertEqual((self.go(id), self.sent), (("changed", None), []))
        self.assertEqual(self.go(id), ("changed", None))
        self.desk.sweep()
        self.assertEqual(self.told[0]["note"], "refunded: 0 -> 40")

    def test_facts_that_cant_be_read_stop_it(self):
        id = self.ask()
        self.desk.decide(id, True, "sam")
        self.assertEqual(self.desk.run(id, lambda: 1 / 0, self.refund), ("changed", None))
        self.assertEqual(self.sent, [])

    def test_facts_that_take_too_long_stop_it(self):
        id = self.ask()
        self.desk.decide(id, True, "sam")

        def slow():
            self.clock.now += 300
            return self.facts()
        self.assertEqual((self.desk.run(id, slow, self.refund), self.sent), (("changed", None), []))

    def test_runs_what_the_person_saw(self):
        args = {"order": "A-100", "amount": 40}
        id = self.desk.ask("refund_order", args, self.facts(), HOUR)
        args["amount"] = 4000
        self.desk.decide(id, True, "sam")
        self.go(id)
        self.assertEqual(self.sent, [{"order": "A-100", "amount": 40}])

    def test_yes_goes_stale_when_the_worker_was_down(self):
        id = self.ask()
        self.desk.decide(id, True, "sam")
        self.clock.now += 300
        self.assertEqual((self.go(id), self.sent), (("expired", None), []))

    # --- things that break
    def test_failed_action_is_unclear_and_never_retried(self):
        id = self.ask()
        self.desk.decide(id, True, "sam")

        def broken(**args):
            self.sent.append(args)
            raise TimeoutError("no answer from the payment API")
        with self.assertRaises(TimeoutError):
            self.desk.run(id, self.facts, broken)
        self.assertEqual(self.go(id), ("unclear", None))
        self.assertEqual(len(self.sent), 1)

    def test_worker_that_died_gets_reported(self):
        id = self.ask()
        self.desk.decide(id, True, "sam")
        self.assertEqual(self.desk.claim(id, self.facts), "go")
        self.clock.now += 300
        self.desk.sweep()
        self.assertEqual((self.told[0]["state"], self.go(id)), ("unclear", ("unclear", None)))

    def test_report_is_kept_until_it_got_through(self):
        self.ask(), self.ask()
        self.clock.now += HOUR
        calls = []

        def flaky(request):
            calls.append(request["id"])
            if len(calls) == 1:
                raise ConnectionError("chat is down")
        self.desk.tell = flaky
        with self.assertRaises(ConnectionError):
            self.desk.sweep()
        self.assertEqual((self.desk.sweep(), self.desk.sweep(), len(calls)), (1, 0, 3))

    def test_bad_input(self):
        for ttl in (0, -1, float("inf"), float("nan")):
            self.assertRaises(ValueError, self.ask, ttl)
        self.assertRaises(ValueError, self.desk.ask, "x", {}, {}, HOUR)
        self.assertRaises(TypeError, self.desk.decide, self.ask(), "no", "sam")
        self.assertRaises(KeyError, self.desk.decide, "nope", True, "sam")
        self.assertRaises(RuntimeError, self.desk.finish, self.ask(), True)


if __name__ == "__main__":
    unittest.main()
