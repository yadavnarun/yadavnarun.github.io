# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "scikit-learn==1.10.0", "tokenizers==1.0.0", "safetensors", "huggingface-hub"]
# ///
"""Pick N conversations to turn into AI agent test cases.

Input: a .jsonl file, one conversation per line: {"id": "...", "text": "..."}
Remove names, numbers and other personal data first.

    uv run pick-tests.py conversations.jsonl 100 > picks.jsonl

Runs on your machine. The only download is a small public embedding model.
From https://narun.in/notes/ai-agent-test-cases (MIT licence)
"""
import json
import sys

import numpy as np
from huggingface_hub import snapshot_download
from safetensors.numpy import load_file
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import normalize
from tokenizers import Tokenizer

MODEL = "minishlab/potion-base-8M"


def embed(texts):
    """One vector per text: the average of its word-piece vectors."""
    folder = snapshot_download(MODEL, allow_patterns=["model.safetensors", "tokenizer.json"])
    table = next(v for v in load_file(f"{folder}/model.safetensors").values() if v.ndim == 2)
    encoded = Tokenizer.from_file(f"{folder}/tokenizer.json").compile().encode_batch(
        texts, add_special_tokens=False, padding=None, truncation=None)
    return normalize(np.stack([table[e.ids].mean(0) for e in encoded]).astype("float32"))


def pick(texts, n, seed=0):
    """Split the texts into n groups and return the most typical one from each."""
    x = embed(texts)
    x = PCA(min(32, *x.shape), random_state=seed).fit_transform(x)
    groups = KMeans(n, n_init=4, random_state=seed).fit(x)
    picks = []
    for g in range(n):
        members = np.where(groups.labels_ == g)[0]
        if len(members):
            nearest = ((x[members] - groups.cluster_centers_[g]) ** 2).sum(1).argmin()
            picks.append((int(members[nearest]), len(members)))
    return sorted(picks, key=lambda p: -p[1])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        rows = [r for r in map(json.loads, filter(str.strip, f)) if r["text"].strip()]
    want = int(sys.argv[2])
    if len(rows) <= want:
        sys.exit(f"Only {len(rows)} conversations. Use all of them.")
    for i, size in pick([r["text"] for r in rows], want):
        print(json.dumps({**rows[i], "group_size": size}, ensure_ascii=False))
