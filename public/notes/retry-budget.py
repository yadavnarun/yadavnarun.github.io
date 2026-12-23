"""You have a few seconds of silence to spend before a caller gives up. Spend it how?

Simulates LLM requests that sometimes hang before the first token, and compares
ways to split the same waiting budget. Two things decide the answer, so it runs both:
  - do hangs come alone, or in clusters (an incident)?
  - is a slow request slow by bad luck, or because of what's in it (long prompt)?
Real traffic is a mix of the last two, so there's a column in the middle.
Every rate below is made up: put in yours.

    python3 retry-budget.py        # about 30 seconds

Standard library only. From https://narun.in/notes/llm-failover-lost-tool-calls (MIT licence)
"""
import math
import random

BUDGET = 10.0           # seconds of silence before the turn counts as lost
MEDIAN, P95 = 0.7, 2.5  # time to first token when nothing is wrong
TURNS = 200_000
SIGMA = math.log(P95 / MEDIAN) / 1.645


def hang_rates(rng, clustered):
    """Hang probability for (main, backup) on this turn. Both worlds average 2%."""
    if not clustered:
        return 0.02, 0.02
    # The provider is mostly fine and sometimes really not. Incidents hit one endpoint at a time.
    return tuple(0.40 if rng.random() < 0.04 else 0.004 / 0.96 for _ in range(2))


def speed(luck):
    """luck is a normal random number. Bigger is slower."""
    return MEDIAN * math.exp(SIGMA * luck)


def in_turn(plan):
    """plan: list of (endpoint, timeout). Give up on one attempt, then start the next."""
    def play(request):
        waited = 0.0
        for sent, (where, timeout) in enumerate(plan, 1):
            t = request(where)
            if t <= timeout:
                return waited + t, sent
            waited += timeout
        return math.inf, len(plan)
    return play


def hedged(request, after=2.5):
    """Leave the first request open, start a second one elsewhere, take whichever talks first."""
    a = request(0)
    if a <= after:
        return a, 1
    best = min(a, after + request(1))
    return (best if best <= BUDGET else math.inf), 2


PLANS = {
    "1 x 10 s": in_turn([(0, 10)]),
    "2 x 5 s, same endpoint": in_turn([(0, 5)] * 2),
    "2 x 5 s, main then backup": in_turn([(0, 5), (1, 5)]),
    "5 x 2 s, same endpoint": in_turn([(0, 2)] * 5),
    "5 x 2 s, main and backup in turn": in_turn([(0, 2), (1, 2), (0, 2), (1, 2), (0, 2)]),
    "second request after 2.5 s": hedged,
}


def simulate(plan, clustered, shared):
    """shared: how much of a request's slowness comes back on the retry. 0 is a fresh draw, 1 is exactly as slow."""
    rng, waits, sent = random.Random(3), [], 0
    ours, fresh = math.sqrt(shared), math.sqrt(1 - shared)
    for _ in range(TURNS):
        hang, own = hang_rates(rng, clustered), rng.gauss(0, 1)

        def request(where):
            if rng.random() < hang[where]:
                return math.inf
            return speed(ours * own + fresh * rng.gauss(0, 1))

        wait, n = plan(request)
        waits.append(wait)
        sent += n
    waits.sort()
    return sum(w == math.inf for w in waits) / TURNS * 10_000, waits[int(TURNS * .99)], sent / TURNS


if __name__ == "__main__":
    for clustered in (False, True):
        print("\nhangs come in clusters" if clustered else "hangs are independent, 2% of requests")
        print(f"  {'':34}" + "".join(f"{title:^34}" for title in
                                     ("slow by bad luck", "30% comes back on a retry", "slow request stays slow")))
        print(f"  {'plan':34}" + f"{'lost/10,000':>12}{'p99 wait':>10}{'requests':>10}  " * 3)
        for name, plan in PLANS.items():
            cells = ""
            for shared in (0, .3, 1):
                lost, p99, sent = simulate(plan, clustered, shared)
                cells += f"{lost:12.1f}{'lost' if p99 == math.inf else f'{p99:.1f} s':>10}{sent:10.2f}  "
            print(f"  {name:34}{cells}")
