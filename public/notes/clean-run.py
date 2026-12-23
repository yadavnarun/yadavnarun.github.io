"""What does "0 failures in N runs" tell you about an AI agent?

    python3 clean-run.py            # the tables from the article
    python3 clean-run.py 0.03 25    # your failure rate, your number of runs

Standard library only, about ten seconds.
From https://narun.in/notes/how-many-eval-runs (MIT licence)
"""
import functools
import math
import random
import sys


def p_clean(rate, runs):
    """Chance that a bug with this failure rate stays hidden for all runs."""
    return (1 - rate) ** runs


def upper_bound(runs, confidence=0.95):
    """Highest failure rate that still fits a clean sweep (exact, one-sided)."""
    return 1 - (1 - confidence) ** (1 / runs)


def runs_to_see_one(rate, chance):
    """Runs needed to see the bug at least once with this probability."""
    return math.ceil(math.log(1 - chance) / math.log(1 - rate))


def runs_per_arm(before, after, power_z=0.8416, alpha_z=1.96):
    """Runs per version to show before -> after (two-sided 5%, 80% power)."""
    mean = (before + after) / 2
    top = alpha_z * math.sqrt(2 * mean * (1 - mean)) + power_z * math.sqrt(
        before * (1 - before) + after * (1 - after))
    return math.ceil((top / (before - after)) ** 2)


def p_clean_repeated(rate, prompts, repeats, rho):
    """Same bug, but repeats of one prompt behave alike.

    Each prompt gets its own failure rate from a beta distribution with this
    average. rho = 0: every run is a fresh draw. rho near 1: repeats are copies.
    """
    if rho == 0:
        return p_clean(rate, prompts * repeats)
    a, b = rate * (1 - rho) / rho, (1 - rate) * (1 - rho) / rho
    one = math.lgamma(b + repeats) - math.lgamma(b) + math.lgamma(a + b) - math.lgamma(a + b + repeats)
    return math.exp(one * prompts)


@functools.lru_cache(None)
def mcnemar(only_old, only_new):
    """Exact two-sided p-value. Count only the cases where the versions disagree."""
    n, k = only_old + only_new, min(only_old, only_new)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def binom(n, p):
    """Probabilities of 0..n hits."""
    a, b, base = math.log(p), math.log1p(-p), math.lgamma(n + 1)
    return [math.exp(base - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * a + (n - k) * b) for k in range(n + 1)]


def paired_power(pairs, fixed, broken, alpha=.05):
    """Chance that McNemar's test sees the difference.

    fixed: share of cases only the old version fails. broken: only the new one.
    """
    power, odds = 0.0, fixed / (fixed + broken)
    for n, chance in enumerate(binom(pairs, fixed + broken)):
        if chance < 1e-9 or n < 5:  # so few disagreements can never be enough
            continue
        wins = binom(n, odds) if odds < 1 else [0.0] * n + [1.0]
        power += chance * sum(w for k, w in enumerate(wins) if k > n / 2 and mcnemar(k, n - k) <= alpha)
    return power


def pairs_needed(before, after, overlap, alpha=.05):
    """Pairs for 80% power. overlap 0: failures land on unrelated cases. 1: every new failure is also an old one."""
    both = before * after + overlap * (after - before * after)
    low, high = 100, 3000
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (low, mid) if paired_power(mid, before - both, after - both, alpha) >= .8 else (mid, high)
    return high


def power_two_groups(before, after, n):
    """Exact power of the pooled z-test and of Fisher's test, n runs per version."""
    a, b, z_power, fisher = binom(n, before), binom(n, after), 0.0, 0.0
    logs = [math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) for k in range(n + 1)]
    cache = {}
    for x, px in enumerate(a):
        for y, py in enumerate(b):
            if px * py < 1e-8:
                continue
            m = (x + y) / (2 * n)
            z_power += px * py * (abs(x - y) / n > 1.96 * math.sqrt(2 * m * (1 - m) / n))
            if x + y not in cache:
                w = [logs[i] + logs[x + y - i] for i in range(x + y + 1)]
                top = max(w)
                w = [math.exp(v - top) for v in w]
                cache[x + y] = [v / sum(w) for v in w]
            w = cache[x + y]
            fisher += px * py * (sum(v for v in w if v <= w[x] * (1 + 1e-7)) <= .05)
    return z_power, fisher


def fixed_test(bad, fine, error=.05):
    """Smallest one-version test that tells bad from fine with these error rates."""
    n = 1
    while True:
        good, broken, tail, limit = binom(n, fine), binom(n, bad), 1.0, 0
        while tail > error:  # call it bad at `limit` failures or more
            tail -= good[limit]
            limit += 1
        if sum(broken[:limit]) <= error:
            return n, limit
        n += 1


def b_beats_a(results, bet=1 / 3, alpha=0.05):
    """Is B better than A? Look after every case and stop when it says so.

    results: (a_passed, b_passed) per case, one conversation each, in the order you ran them.
    You start with 1 coin and bet a third of it on B each time the versions disagree. If B isn't better,
    the chance of ever reaching 20 coins is at most 5%, however often you look.
    """
    wealth = 1.0
    for n, (a, b) in enumerate(results, 1):
        if a != b:
            wealth *= 1 + bet if b else 1 - bet
        if wealth >= 1 / alpha:
            return n  # B is better, safe to stop here
    return None  # not shown, which doesn't mean equal


def disagreements(only_old, only_new, cases, rng):
    """Yields (case number, B won) for each case where the versions disagree."""
    n, share = 0, only_old + only_new
    while True:
        n += math.ceil(math.log(1 - rng.random()) / math.log(1 - share))
        if n > cases:
            return
        yield n, rng.random() < only_old / share


def betting_run(only_old, only_new, cases, rng, bet=1 / 3, alpha=0.05):
    """b_beats_a on simulated cases, skipping the ones where the versions agree."""
    wealth = 1.0
    for n, won in disagreements(only_old, only_new, cases, rng):
        wealth *= 1 + bet if won else 1 - bet
        if wealth >= 1 / alpha:
            return n
    return None


def peeking_run(share, cases, rng):
    """First case at which someone who checks McNemar's p after every case would announce a winner."""
    wins = losses = 0
    for n, won in disagreements(share / 2, share / 2, cases, rng):
        wins, losses = wins + won, losses + (not won)
        if mcnemar(wins, losses) <= .05:
            return n
    return None


def sprt(true_rate, bad=0.03, fine=0.005, miss=0.05, false_alarm=0.05, rng=random, repeats=1, rho=0.3):
    """Wald's sequential test: stop as soon as the evidence is clear.

    repeats > 1 breaks it on purpose: that many runs in a row share one prompt and behave alike.
    """
    high, low = math.log((1 - miss) / false_alarm), math.log(miss / (1 - false_alarm))
    score, runs, rate = 0.0, 0, true_rate
    while low < score < high:
        if repeats > 1 and runs % repeats == 0:
            rate = rng.betavariate(true_rate * (1 - rho) / rho, (1 - true_rate) * (1 - rho) / rho)
        runs += 1
        failed = rng.random() < rate
        score += math.log(bad / fine) if failed else math.log((1 - bad) / (1 - fine))
    return runs, score >= high


def main():
    if len(sys.argv) == 3:
        rate, runs = float(sys.argv[1]), int(sys.argv[2])
        print(f"A {rate:.1%} bug stays hidden in {runs} runs {p_clean(rate, runs):.0%} of the time.")
        print(f"{runs} clean runs only rule out rates above {upper_bound(runs):.1%} (95% confidence).")
        print(f"To see it once: {runs_to_see_one(rate, .8)} runs for 80%, {runs_to_see_one(rate, .95)} for 95%.")
        print(f"To show you halved it: {runs_per_arm(rate, rate / 2)} runs of each version.")
        return

    print("clean runs   rules out rates above   a 3% bug hides")
    for n in (3, 5, 10, 25, 50, 100, 300):
        print(f"{n:10}   {upper_bound(n):21.1%}   {p_clean(.03, n):16.2%}")

    print("\nfailure rate   runs to see it once (80% / 95%)   runs per version to show it halved")
    for r in (.10, .05, .03, .01):
        print(f"{r:12.1%}   {runs_to_see_one(r, .8):14} / {runs_to_see_one(r, .95):<14}   {runs_per_arm(r, r / 2):18}")

    print("\n25 runs of a 3% bug, chance of a clean sweep")
    for prompts, repeats in ((25, 1), (5, 5), (1, 25)):
        cells = "   ".join(f"rho {rho}: {p_clean_repeated(.03, prompts, repeats, rho):4.0%}" for rho in (0, .3, .74))
        print(f"  {prompts:2} prompts x {repeats:2} repeats   {cells}")

    print("\nold fails 12 that new passes, new fails 6 that old passes: p =", round(mcnemar(12, 6), 2))
    print("pairs to show 3% -> 1.5%, failures on unrelated cases:", pairs_needed(.03, .015, 0),
          "| every new failure is also an old one:", pairs_needed(.03, .015, 1))
    z, fisher = power_two_groups(.03, .015, runs_per_arm(.03, .015))
    print(f"exact power of the 3% row: {z:.0%} with the z-test, {fisher:.0%} with Fisher's test")

    rng = random.Random(7)
    print("\nstop-early test, 3% (bad) against 0.5% (fine), 20,000 simulated sessions each")
    for name, rate in (("bug is there", .03), ("bug is halved", .015), ("bug is gone", .005)):
        out = [sprt(rate, rng=rng) for _ in range(20000)]
        runs = sorted(r for r, _ in out)
        print(f"  {name}: median {runs[10000]} runs, 90% done by {runs[18000]}, called bad {sum(b for _, b in out) / 20000:.1%}")
    for repeats in (5, 25):
        hits = sum(sprt(.03, rng=rng, repeats=repeats)[1] for _ in range(20000))
        print(f"  bug is there, but {repeats} runs per prompt (alike at 0.3): called bad {hits / 20000:.0%}")
    n, limit = fixed_test(.03, .005)
    print(f"  the same question with a fixed size: {n} runs, call it bad at {limit} failures or more")

    print("\nis B better than A? 3% -> 1.5%, looking after every case, 10,000 simulated comparisons each")
    for name, both in (("failures on unrelated cases", .03 * .015), ("every new failure is also an old one", .015)):
        done = sorted(betting_run(.03 - both, .015 - both, 20000, rng) or 10 ** 9 for _ in range(10000))
        fixed = pairs_needed(.03, .015, 0 if both < .01 else 1, alpha=.10)  # .10 two-sided = .05 one-sided
        print(f"  {name}: half are done by {done[5000]} cases, 80% by {done[8000]}   (fixed size, one-sided: {fixed})")
    share = 2 * .03 * .97
    wrong = sum(betting_run(share / 2, share / 2, 5000, rng) is not None for _ in range(10000))
    print(f"  no real difference, 5,000 cases: the betting test says B is better {wrong / 10000:.1%} of the time")
    first = [peeking_run(share, 5000, rng) or 10 ** 9 for _ in range(10000)]
    print("  no real difference, checking McNemar's p after every case instead: false winner by "
          + ", ".join(f"{n} cases {sum(x <= n for x in first) / 10000:.0%}" for n in (500, 1500, 5000)))


if __name__ == "__main__":
    main()
