"""Recompute the famous "200 ms" from the published tables of Stivers et al. 2009 (PNAS).

Run:  python3 stivers-2009-turn-gaps.py     (standard library only, no network)

Numbers are typed in from the paper's supporting information:
  Table S3: mean, median, mode in ms.  Table S4: number of yes/no questions, and
  the share of answers with a nod or other visible part.  Table S6: how much
  faster the answers with a visible part were, in ms.
PDF: https://pure.mpg.de/rest/items/item_66202_24/component/file_68329/content
"""

# language: (n, mean, median, mode, share_visible, visible_faster_by)
ROWS = {
    "Akhoe Hai||om": (95, 423.16, 300, 200, 0.21, 430.43),
    "Danish": (196, 468.88, 300, 100, 0.37, 39.36),
    "Dutch": (224, 108.93, 100, 100, 0.41, 291.28),
    "English": (219, 236.07, 0, 0, 0.42, 281.88),
    "Italian": (181, 309.94, 200, 100, 0.60, 133.40),
    "Japanese": (247, 7.29, 0, 100, 0.54, 279.98),
    "Korean": (195, 182.56, 100, 0, 0.34, 208.57),
    "Lao": (163, 419.63, 300, 200, 0.27, 290.62),
    "Tzeltal": (216, 67.13, 0, 0, 0.26, 33.70),
    "Yeli-Dnye": (174, 71.26, 0, 0, 0.58, 63.54),
}

total = sum(r[0] for r in ROWS.values())
pooled = sum(r[0] * r[1] for r in ROWS.values()) / total

print(f"{'language':<14}{'n':>5}{'mean':>6}{'median':>8}{'mode':>6}{'voice only*':>13}")
for name, (n, mean, median, mode, share, faster) in ROWS.items():
    # mean = share * visible + (1 - share) * voice, and voice - visible = faster
    voice = mean + share * faster
    print(f"{name:<14}{n:>5}{mean:>6.0f}{median:>8}{mode:>6}{voice:>13.0f}")

print(f"\nquestions: {total}")
print(f"mean over all questions: {pooled:.1f} ms (the paper says 208)")
print("* my estimate of the mean without nods; the paper only shows it as a chart")
