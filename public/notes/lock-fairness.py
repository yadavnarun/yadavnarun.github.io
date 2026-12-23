"""Four agents, one lock. What does each fairness rule do to everybody's waiting time?

    python3 lock-fairness.py

Three workers run long jobs. One runs many short ones. Every second is simulated,
so it finishes at once. Standard library only.
From https://narun.in/notes/coding-agents-one-laptop (MIT licence)
"""
import random
import statistics

LONG = [(20, [420])] * 6                 # (seconds of thinking, then heavy jobs in seconds)
SHORT = [(120, [15, 15, 15, 15])] * 8    # an edit: cut, caption, mix, check
WORKERS = {"render 1": LONG, "render 2": LONG, "render 3": LONG, "editor": SHORT}


def simulate(queue=False, backoff=0, batch=False, quick=0, poll=15, seed=0):
    """queue: the kernel hands the lock over in arrival order. Otherwise waiters poll and the first to look wins."""
    rng = random.Random(seed)
    state = {}
    for name, rounds in WORKERS.items():
        jobs = []                            # flat list of (thinking before it, seconds of work)
        for think, works in rounds:
            works = [sum(works)] if batch else works
            jobs += [(think if i == 0 else 1, w) for i, w in enumerate(works)]
        state[name] = {"jobs": jobs, "asks": jobs[0][0], "wait": 0, "since": None, "blocked": 0, "end": 0,
                       "phase": rng.randrange(poll)}
    holder, free_at, t, line = None, 0, 0, []
    while any(s["jobs"] for s in state.values()) or holder:
        if holder and t >= free_at:
            s = state[holder]
            s["blocked"], s["end"] = t + backoff, t
            s["asks"] = t + s["jobs"][0][0] if s["jobs"] else 0
            holder = None
        for name, s in state.items():
            if not s["jobs"] or s["since"] is not None or name == holder or t < s["asks"]:
                continue
            if s["jobs"][0][1] <= quick:     # small enough to run beside the heavy job
                s["end"] = t + s["jobs"].pop(0)[1]
                s["asks"] = s["end"] + s["jobs"][0][0] if s["jobs"] else 0
            else:
                s["since"] = t
                line.append(name)
        if not holder and line:
            if queue:
                ready = line[:1]
            else:                            # a new request looks at once, the others when they next wake up
                ready = [n for n in line if t >= state[n]["blocked"]
                         and (t == state[n]["since"] or (t + state[n]["phase"]) % poll == 0)]
            if ready:
                holder = ready[0] if queue else rng.choice(ready)
                line.remove(holder)
                s = state[holder]
                s["wait"] += t - s["since"]
                s["since"], free_at = None, t + s["jobs"].pop(0)[1]
        t += 1
    return {n: (s["wait"] / 60, s["end"] / 60) for n, s in state.items()}


RULES = [
    ("polling, no rules", dict()),
    ("polling + 60 s back-off", dict(backoff=60)),
    ("polling + back-off + batches", dict(backoff=60, batch=True)),
    ("kernel queue", dict(queue=True)),
    ("kernel queue + batches", dict(queue=True, batch=True)),
    ("kernel queue + quick lane", dict(queue=True, quick=45)),
]

if __name__ == "__main__":
    print(f"{'minutes spent waiting':30} {'editor':>7} {'render, mean':>13} {'render, worst':>14} {'all done at':>12}")
    for name, rules in RULES:
        runs = [simulate(seed=i, **rules) for i in range(200)]
        renders = [[r[n][0] for n in r if n != "editor"] for r in runs]
        print(f"{name:30} {statistics.mean(r['editor'][0] for r in runs):7.0f} "
              f"{statistics.mean(x for r in renders for x in r):13.0f} {statistics.mean(max(r) for r in renders):14.0f} "
              f"{statistics.mean(max(e for _, e in r.values()) for r in runs):12.0f}")
    print(f"\nthe editor needs the machine for {sum(sum(w) for _, w in SHORT) / 60:.0f} minutes, "
          f"the renders for {3 * sum(sum(w) for _, w in LONG) / 60:.0f}")
