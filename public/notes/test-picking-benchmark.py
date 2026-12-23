# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "scikit-learn==1.10.0", "tokenizers==1.0.0", "safetensors", "huggingface-hub"]
# ///
"""How many issue types does a small test set cover, depending on how you pick it?

Data: ABCD v1.1 (ASAPP Research, MIT licence), abcd_v1.1.json.gz from
https://github.com/asappresearch/abcd/tree/master/data

    uv run test-picking-benchmark.py abcd_v1.1.json.gz [rounds, default 100]

Issue labels are only used for scoring, never for picking.
From https://narun.in/notes/ai-agent-test-cases (MIT licence)
"""
import collections
import gzip
import json
import sys

import numpy as np
from huggingface_hub import snapshot_download
from safetensors.numpy import load_file
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import normalize
from tokenizers import Tokenizer

if len(sys.argv) < 2:
    sys.exit(__doc__)
ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 100
POOL, SIZES = 3000, (25, 50, 100, 200)

with gzip.open(sys.argv[1], "rt", encoding="utf-8") as f:
    chats = [c for split in json.load(f).values() for c in split]
texts = [" ".join(t for who, t in c["original"] if who in ("customer", "agent")) for c in chats]
narrow = np.array([f"{c['scenario']['flow']}/{c['scenario']['subflow']}" for c in chats])
# Broad labels: product and shop questions are numbered (boots_how_2, policy_3).
# Merge each family into one, close to the 55 intents in the ABCD paper.
broad = np.array([l.split("_")[0] + "/" + l.split("/")[1].split("_")[0]
                  if l.startswith(("single_item_query", "storewide_query")) else l for l in narrow])

folder = snapshot_download("minishlab/potion-base-8M", allow_patterns=["model.safetensors", "tokenizer.json"])
table = next(v for v in load_file(f"{folder}/model.safetensors").values() if v.ndim == 2)
encoded = Tokenizer.from_file(f"{folder}/tokenizer.json").compile().encode_batch(
    texts, add_special_tokens=False, padding=None, truncation=None)
vectors = normalize(np.stack([table[e.ids].mean(0) for e in encoded]).astype("float32"))

scores = collections.defaultdict(list)


def score(method, n, picks, pool):
    for name, labels in (("narrow", narrow), ("broad", broad)):
        scores[name, n, method].append(len(set(labels[pool][picks])))


for seed in range(ROUNDS):
    rng = np.random.default_rng(seed)
    pool = rng.choice(len(chats), POOL, replace=False)
    x = PCA(32, random_state=seed).fit_transform(vectors[pool])

    for _ in range(50):
        order = rng.permutation(POOL)
        for n in SIZES:
            score("random", n, order[:n], pool)

    # HDBSCAN: the most typical chat of each dense group, biggest groups first,
    # topped up with random chats that fit no group.
    y = HDBSCAN(min_cluster_size=5, min_samples=3, cluster_selection_method="leaf", copy=True).fit(x).labels_
    loose = np.where(y < 0)[0]
    rng.shuffle(loose)
    centres = []
    for g, _ in collections.Counter(y[y >= 0]).most_common():
        members = np.where(y == g)[0]
        centres.append(members[((x[members] - x[members].mean(0)) ** 2).sum(1).argmin()])
    scores["groups found"].append(len(centres))
    scores["chats in no group"].append((y < 0).mean())
    for n in SIZES:
        chosen = centres[:int(n * 0.8)]
        score("hdbscan", n, [*chosen, *loose[:n - len(chosen)]], pool)
        # k-means: ask for exactly n groups, take the most typical chat of each.
        km = KMeans(n, n_init=1, random_state=seed).fit(x)
        picks = []
        for g in range(n):
            members = np.where(km.labels_ == g)[0]
            if len(members):
                picks.append(members[((x[members] - km.cluster_centers_[g]) ** 2).sum(1).argmin()])
        score("kmeans", n, picks, pool)

for name, labels in (("narrow", narrow), ("broad", broad)):
    print(f"\n{name}: issue types covered, out of {len(set(labels))}\ntests  random  hdbscan  kmeans")
    for n in SIZES:
        print(f"{n:5}" + "".join(f"{np.mean(scores[name, n, m]):8.1f}" for m in ("random", "hdbscan", "kmeans")))
print(f"\nHDBSCAN groups found: {np.mean(scores['groups found']):.0f} per round, "
      f"chats in no group: {np.mean(scores['chats in no group']):.0%}")
