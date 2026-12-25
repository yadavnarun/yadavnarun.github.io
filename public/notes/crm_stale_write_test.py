"""Tests for crm_stale_write.py. Put both files in one folder and run: python3 crm_stale_write_test.py"""
import contextlib
import io
import itertools
import math
import random
import threading
import unittest

import crm_stale_write as m


class Script:
    """A CRM that lets a person save at an exact step: r1 = just before the first read, w2 = just before the second write."""

    def __init__(self, record, edits, stamp=None):
        self.fields, self.version, self.edits = dict(record), 1, dict(edits)
        self.count, self.stamp, self.writes = {"r": 0, "w": 0}, stamp, []

    def _step(self, kind):
        self.count[kind] += 1
        for changes in self.edits.pop(f"{kind}{self.count[kind]}", []):
            self.fields.update(changes(dict(self.fields)))
            self.version += 1

    def _shown(self):
        return self.stamp(self.version) if self.stamp else self.version

    def read(self, _):
        self._step("r")
        return dict(self.fields), self._shown()

    def write(self, _, changes, version):
        self._step("w")
        if version != self._shown():
            raise m.Stale
        self.writes.append(changes)
        self.fields.update(changes)
        self.version += 1


def person(**changes):
    return lambda record: changes


class SafeWrite(unittest.TestCase):
    def test_quiet_record_is_written_once(self):
        crm = Script(m.START, {})
        self.assertEqual(m.safe_write(crm, 1, lambda r: {"status": "won"}), ("written", "status"))
        self.assertEqual(crm.writes, [{"status": "won"}])

    def test_sends_only_what_changed(self):
        crm = Script(m.START, {})
        m.safe_write(crm, 1, lambda r: {**r, "status": "won"})
        self.assertEqual(crm.writes, [{"status": "won"}])

    def test_new_field_and_none_are_sent(self):
        crm = Script(m.START, {})
        m.safe_write(crm, 1, lambda r: {"brand_new": None})
        self.assertEqual(crm.writes, [{"brand_new": None}])

    def test_unrelated_edit_gets_one_retry(self):
        crm = Script(m.START, {"w1": [person(phone="9")]})
        self.assertEqual(m.safe_write(crm, 1, lambda r: {"status": "won"})[0], "written")
        self.assertEqual((crm.fields["phone"], crm.fields["status"]), ("9", "won"))

    def test_same_field_goes_to_a_person(self):
        crm = Script(m.START, {"w1": [person(phone="9")]})
        out = m.safe_write(crm, 1, lambda r: {"phone": "1"})
        self.assertEqual(out, ("person", "also changed by someone else: phone"))
        self.assertEqual((crm.fields["phone"], crm.writes), ("9", []))

    def test_notes_from_both_are_kept(self):
        crm = Script(m.START, {"w1": [lambda r: {"notes": r["notes"] + m.PERSON_LINE}]})
        self.assertEqual(m.safe_write(crm, 1, m.add_note, can_merge=("notes",))[0], "written")
        self.assertEqual(crm.fields["notes"], m.START["notes"] + m.PERSON_LINE + m.AGENT_LINE)

    def test_person_typed_the_same_value(self):
        crm = Script(m.START, {"w1": [person(phone="1")]})
        self.assertEqual(m.safe_write(crm, 1, lambda r: {"phone": "1"})[0], "nothing")

    def test_two_conflicts_go_to_a_person(self):
        crm = Script(m.START, {"w1": [person(phone="8")], "w2": [person(phone="9")]})
        out = m.safe_write(crm, 1, lambda r: {"status": "won"})
        self.assertEqual(out[0], "person")
        self.assertEqual((crm.count, crm.writes), ({"r": 2, "w": 2}, []))

    def test_changed_and_changed_back_still_counts_as_stale(self):
        crm = Script(m.START, {"w1": [person(status="x"), person(status="new")]})
        self.assertEqual(m.safe_write(crm, 1, lambda r: {"status": "won"})[0], "written")
        self.assertEqual(crm.count["w"], 2)

    def test_decide_can_ask_and_can_do_nothing(self):
        self.assertEqual(m.safe_write(Script(m.START, {}), 1, lambda r: None)[0], "person")
        self.assertEqual(m.safe_write(Script(m.START, {}), 1, lambda r: {})[0], "nothing")

    def test_decide_cannot_edit_our_copy(self):
        def decide(record):
            record["status"] = "won"
            return record
        crm = Script(m.START, {})
        self.assertEqual(m.safe_write(crm, 1, decide)[0], "written")
        self.assertEqual(crm.fields["status"], "won")

    def test_decide_may_add_to_a_list_in_place(self):
        def decide(record):
            record["tags"].append("hot")
            return {"tags": record["tags"]}
        crm = Script({"tags": ["vip"]}, {})
        self.assertEqual(m.safe_write(crm, 1, decide)[0], "written")
        self.assertEqual(crm.fields["tags"], ["vip", "hot"])

    def test_other_errors_are_not_swallowed(self):
        class Down(Script):
            def write(self, *_):
                raise TimeoutError
        with self.assertRaises(TimeoutError):
            m.safe_write(Down(m.START, {}), 1, lambda r: {"status": "won"})

    def test_rerun_after_a_lost_answer_does_not_add_the_note_twice(self):
        class Lost(Script):
            def write(self, *a):
                super().write(*a)
                raise TimeoutError
        crm = Lost(m.START, {})
        with self.assertRaises(TimeoutError):
            m.safe_write(crm, 1, m.add_note, can_merge=("notes",))
        self.assertEqual(m.safe_write(crm, 1, m.add_note, can_merge=("notes",))[0], "nothing")
        self.assertEqual(crm.fields["notes"].count(m.AGENT_LINE), 1)

    def test_person_at_every_possible_step(self):
        """One or two saves by a person, at every step, in every made-up situation. Nothing may get lost."""
        steps, seen = ("r1", "w1", "r2", "w2"), 0
        for case, decide, edit, survived, sensible in m.CASES:
            places = [()] + [(s,) for s in steps] + list(itertools.combinations(steps, 2))
            for where in places:
                noise = lambda r: {"owner": r.get("owner", "") + "x"}
                for kinds in itertools.product((edit, noise), repeat=len(where)):
                    crm = Script(m.START, {s: [k] for s, k in zip(where, kinds)})
                    out = m.safe_write(crm, 1, decide, can_merge=("notes",))[0]
                    made = [k for s, k in zip(where, kinds) if s not in crm.edits]
                    with self.subTest(case=case, where=where, out=out):
                        # if the agent saw the person's phone number before it decided, replacing it is no race
                        seen_first = case == "same field" and where[:1] == ("r1",) and kinds[0] is edit
                        if edit in made and not seen_first:
                            self.assertTrue(survived(crm.fields))
                        self.assertTrue(sensible(crm.fields) or out == "person" and not crm.writes)
                    seen += 1
        self.assertGreater(seen, 100)

    def test_version_with_whole_seconds_misses_an_edit_in_the_same_second(self):
        """The limit of a timestamp check: two saves with one stamp look like one."""
        crm = Script(m.START, {"w1": [person(phone="9")]}, stamp=lambda version: "12:00:05")
        self.assertEqual(m.safe_write(crm, 1, lambda r: {"phone": "1"})[0], "written")
        self.assertEqual(crm.fields["phone"], "1")


class RealThreads(unittest.TestCase):
    def race(self, check):
        class Locked:
            def __init__(self):
                self.fields, self.version, self.lock = {"notes": ""}, 1, threading.Lock()

            def read(self, _):
                with self.lock:
                    return dict(self.fields), self.version

            def write(self, _, changes, version):
                with self.lock:
                    if check and version != self.version:
                        raise m.Stale
                    self.fields.update(changes)
                    self.version += 1

        crm, gate, written = Locked(), threading.Barrier(8), []

        def agent(n):
            line, first = f"<{n}>", [True]

            def decide(record):
                if first.pop() if first else False:
                    gate.wait(20)              # all eight have read before anybody writes
                return {"notes": record["notes"] + line}
            if m.safe_write(crm, 1, decide, can_merge=("notes",))[0] == "written":
                written.append(line)
        threads = [threading.Thread(target=agent, args=(n,)) for n in range(8)]
        [t.start() for t in threads]
        [t.join(30) for t in threads]
        return written, crm.fields["notes"]

    def test_every_reported_write_is_really_there(self):
        for _ in range(100):
            written, notes = self.race(check=True)
            self.assertGreaterEqual(len(written), 1)
            self.assertEqual(sorted(written), sorted(n + ">" for n in notes.split(">")[:-1]))

    def test_without_the_check_lines_disappear(self):
        written, notes = self.race(check=False)
        self.assertEqual(len(written), 8)
        self.assertLess(notes.count("<"), 8)


class Maths(unittest.TestCase):
    def test_default_numbers(self):
        x = m.rate()
        self.assertAlmostEqual(x["quiet"], 1 - math.exp(-2 * 30 / 28800), places=15)
        self.assertAlmostEqual(x["per_month"], 4.1623, places=3)
        x = m.rate(busy_share=0.05)            # 3 edits in 10 minutes, a 30-second gap
        self.assertAlmostEqual(x["busy"], 1 - math.exp(-0.15), places=12)
        self.assertAlmostEqual(x["per_month"], 17.8834, places=3)

    def test_edges(self):
        self.assertEqual(m.rate(edits=0)["per_month"], 0)
        self.assertEqual(m.rate(seconds=0)["at_least_one"], 0)
        self.assertEqual(m.rate(edits=1e4, seconds=86400, hours=0.1)["at_least_one"], 1)

    def test_formula_against_a_simulated_calendar(self):
        """Person edits at random times on a long timeline, with and without busy stretches."""
        rng = random.Random(3)
        for edits, period, gap in ((2, 28800, 30), (2, 28800, 600), (3, 600, 30)):
            length, times, t = period * 40000, [], 0.0
            while (t := t + rng.expovariate(edits / period)) < length:
                times.append(t)
            starts = sorted(rng.uniform(0, length - gap) for _ in range(200000))
            hits = i = 0
            for s in starts:
                while i < len(times) and times[i] < s:
                    i += 1
                hits += i < len(times) and times[i] < s + gap
            want = m.chance(edits, gap, period)
            self.assertLess(abs(hits / 200000 - want), 5 * math.sqrt(want / 200000) + want * 0.03)


class Simulation(unittest.TestCase):
    def test_table(self):
        t = m.compare(runs=2000)
        for (case, way), (lost, wrong, asked) in t.items():
            with self.subTest(case=case, way=way):
                if way == "whole record":
                    self.assertEqual(lost, 2000)
                if way == "version check, safe_write":
                    self.assertEqual((lost, wrong), (0, 0))
                if way == "read again, then write":
                    self.assertLess(lost + wrong, 60)
        self.assertEqual(t["different fields", "changed fields only"], (0, 0, 0))
        self.assertEqual(t["notes, both add a line", "changed fields only"][0], 2000)
        self.assertEqual(t["two fields that belong together", "changed fields only"][1], 2000)
        self.assertEqual(t["decision based on an old value", "changed fields only"][1], 2000)
        self.assertEqual(t["same field", "version check, resend"][0], 2000)

    def test_person_who_saves_after_the_agent_is_safe(self):
        for _, write in m.WAYS:
            crm = m.FakeCRM(m.START, [(500, person(phone="9"))])
            write(crm, lambda r: {"phone": "1"}, 30, 0.3)
            crm.wait(1000)
            self.assertEqual(crm.fields["phone"], "9")


class CommandLine(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            m.main(list(args))
        return out.getvalue()

    def test_output_and_limits(self):
        self.assertIn("4.2 of 2,000", self.run_cli("rate"))
        self.assertIn("10 runs per line", self.run_cli("compare", "--runs", "10"))
        for bad in (["rate", "--edits", "nan"], ["rate", "--seconds", "-1"], ["rate", "--busy-share", "5"],
                    ["compare", "--runs", "1e12"], ["rate", "--hours", "0"]):
            with self.assertRaises(SystemExit):
                self.run_cli(*bad)


if __name__ == "__main__":
    unittest.main()
