"""Roll back a voice agent: who is still talking to the bad version?

Simulates calls arriving at random. At minute 0 you roll back: new calls get the
good version, live calls stay on the bad one until they end or until you cut them.
Made-up traffic, so put in your own numbers. Standard library only, no network.

    python3 rollback-drain-sim.py
    python3 rollback-drain-sim.py --per-hour 300 --mean 6 --spread 1.2

--per-hour  calls per hour        --mean    average call length in minutes
--spread    how uneven call lengths are (sigma of a log-normal; 0 = all the same,
            1.2 = the most this script handles before it misses very long calls)
--runs      simulated rollbacks. Lower it if a busy line takes too long
"""
import argparse, math, random, statistics as st

p = argparse.ArgumentParser()
p.add_argument("--per-hour", type=float, default=100)
p.add_argument("--mean", type=float, default=5)
p.add_argument("--spread", type=float, default=0.8)
p.add_argument("--runs", type=int, default=4000)
p.add_argument("--seed", type=int, default=7)
a = p.parse_args()
if not (0 < a.per_hour < math.inf and 0 < a.mean < math.inf and 0 <= a.spread <= 1.2 and a.runs > 0):
    p.error("--per-hour, --mean and --runs must be above 0, --spread between 0 and 1.2")


def live_calls(rng, per_hour, mean, spread):
    """Minutes left on every call that is live at minute 0."""
    mu = math.log(mean) - spread ** 2 / 2          # keeps the average at `mean`
    left, t = [], -60 * mean                       # start long before the rollback
    while True:
        t += rng.expovariate(per_hour / 60)
        if t >= 0:
            return left
        end = t + rng.lognormvariate(mu, spread)
        if end > 0:
            left.append(end)


def simulate(mean):
    rng = random.Random(a.seed)
    return [live_calls(rng, a.per_hour, mean, a.spread) for _ in range(a.runs)]


def pct(xs, q):
    return sorted(xs)[int(q * (len(xs) - 1))]


avg = st.fmean
print(f"{a.per_hour:g} calls an hour, spread {a.spread:g}, {a.runs} simulated rollbacks\n")
print("1. Let them finish (drain, no limit)")
print("mean call  live at rollback  avg left/call  bad-agent minutes  last one ends: median   p95  still going after 60 min")
for mean in sorted({2, 5, 15, a.mean}):
    runs = simulate(mean)
    last = [max(r, default=0) for r in runs]
    left = [x for r in runs for x in r]
    print(f"{mean:6g} min  {avg(map(len, runs)):16.1f}  {avg(left or [0]):9.1f} min  "
          f"{avg(map(sum, runs)):17.0f}  {pct(last, .5):18.0f} min  {pct(last, .95):3.0f} min  {avg(x > 60 for x in last):19.0%}")

runs = simulate(a.mean)
print(f"\n2. Same rollback, {a.mean:g} min calls, but cut whatever is left after a limit")
print("limit        calls cut off  bad-agent minutes")
for limit in (0, 1, 2, 5, 10, 60, math.inf):
    cut = avg(sum(x > limit for x in r) for r in runs)
    bad = avg(sum(min(x, limit) for x in r) for r in runs)
    name = "hard stop" if limit == 0 else "no limit" if limit == math.inf else f"{limit:g} min"
    print(f"{name:<11}  {cut:13.2f}  {bad:17.1f}")

print("\n3. The rollback that missed the phone number (new calls still get the bad version)")
for minutes in (5, 15, 60):
    print(f"noticed after {minutes:2} min: {a.per_hour * minutes / 60:4.0f} more callers")

print(f"\nCheck by hand: live calls = calls per minute x mean length = {a.per_hour / 60 * a.mean:.1f}")
print(f"               time left  = mean x e^(spread^2) / 2 = {a.mean * math.exp(a.spread ** 2) / 2:.1f} min")
