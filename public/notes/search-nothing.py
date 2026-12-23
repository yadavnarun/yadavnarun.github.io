# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "onnxruntime", "tokenizers", "huggingface-hub"]
# ///
"""Can a search say "nothing found"? Three ways to decide, on queries none of them were tuned on.

    git clone https://github.com/yadavnarun/scrollback
    uv run search-nothing.py scrollback/backend

The library is 73 short saves from Scrollback's own test set. The 80 queries below
were written after its cut-off had been chosen. Every cut-off here is picked on the old
queries and scored on the new ones. Downloads about 1.1 GB of models the first time,
then takes about two minutes on a laptop CPU.
From https://narun.in/notes/search-that-says-nothing (MIT licence)
"""
import sys
import time

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

ANSWERED = [  # (query, words from the titles that answer it)
    ("turning my first frame into a good cover", ["first frame is also"]),
    ("how long should a youtube title be", ["YouTube titles"]),
    ("what goes in a three sentence sales email", ["Cold emails"]),
    ("is winning product hunt worth it", ["Product Hunt"]),
    ("did tweeting every day bring customers", ["building in public"]),
    ("camera settings for streaks of traffic", ["Light trails"]),
    ("splitting audio and picture in a documentary", ["L-cuts", "J-cuts"]),
    ("vectorscope line for faces", ["skin tones"]),
    ("what does a LUT actually do", ["LUTs"]),
    ("adding whoosh sounds under transitions", ["Sound design"]),
    ("how do I know my starter is ready to bake with", ["Sourdough"]),
    ("salting meat the night before", ["Dry-brine"]),
    ("why do oil and vinegar separate", ["Vinaigrette"]),
    ("does creatine do anything for thinking", ["Creatine"]),
    ("how much cash to keep for emergencies", ["emergency fund"]),
    ("backing up a sqlite database that is in use", ["SQLite in production"]),
    ("which AI coding tool should I pay for", ["Cursor vs Copilot"]),
    ("instructions for a customer service chatbot", ["support bot"]),
    ("jump around a file without the mouse", ["Vim motions", "editor shortcuts"]),
    ("animals that change colour but can't see it", ["Cuttlefish"]),
    ("work in 25 minute blocks", ["Pomodoro"]),
    ("flying a tiny drone through a waterfall", ["FPV"]),
    ("add subtitles automatically on my phone", ["Auto captions"]),
    ("teach a seven year old to save", ["three jars"]),
    ("my espresso is bitter", ["Grind size"]),
    ("film look with blue shadows and orange skin", ["Teal and orange"]),
    ("speed up then slow down on the beat", ["Speed ramps"]),
    ("overhead shot of someone cooking", ["Overhead food"]),
    ("is a message queue necessary for a small app", ["don't need a queue", "SKIP LOCKED"]),
    ("why does the sky turn red in the evening", ["sky is blue"]),
    ("cancel subscriptions and run everything from one file", ["SQLite file"]),
    ("I can't stick to big goals", ["2-minute rule", "Habit stacking"]),
    ("black backgrounds hurt my eyes in apps", ["Dark mode"]),
    ("how many years for 8 percent to double", ["rule of 72", "72 का नियम"]),
    ("better pictures without buying a camera", ["phone photo"]),
    ("what makes a mechanical movement tick", ["mechanical watch"]),
    ("हर महीने पैसे कैसे बचाएं", ["Paise bachane", "emergency fund"]),
    ("धीमी गति का वीडियो बनाने के लिए कैमरा सेटिंग", ["स्लो मोशन", "120 fps", "240 fps"]),
    ("पहला ग्राहक कहाँ से लाऊं", ["100 ग्राहक", "first 1,000 users", "first 100 users", "Cold emails"]),
    ("चक्रवृद्धि ब्याज कैसे काम करता है", ["चक्रवृद्धि", "rule of 72"]),
]
FAR = [  # nothing in the library is even close
    "how to unclog a kitchen sink", "best tyres for a road bike", "renew an indian passport",
    "train times from paris to lyon", "how to tune a guitar", "symptoms of a vitamin d deficiency",
    "rust borrow checker error", "planting tomatoes on a balcony", "cheap flights to vietnam",
    "how to fold a fitted sheet", "terraform state lock", "who won the 2011 cricket world cup",
    "learning to swim as an adult", "how to file a tax return", "dog won't stop barking",
    "assembling a wardrobe alone", "chess openings for beginners", "how to remove candle wax from fabric",
    "बच्चे का नाम कैसे चुनें", "कार की बैटरी कैसे बदलें",
]
NEAR = [  # the library covers the subject, but nothing in it answers the question
    "where to get a watch battery replaced", "is octopus safe to eat raw", "gluten free pasta brands",
    "coffee machine leaking water", "how to delete a reddit account", "drone licence rules",
    "can you freeze steak twice", "download old instagram stories", "postgres won't start after upgrade",
    "blue light glasses for sleep", "photo printing shops near me", "best microphone for a podcast",
    "stock market holidays this year", "how to become a youtube partner", "cuttlefish lifespan in captivity",
    "how to whip cream by hand", "export chat history from a chatbot", "vim won't quit",
    "म्यूचुअल फंड से पैसा कैसे निकालें", "रील डिलीट हो गई, वापस कैसे लाएं",
]


class Model:
    def __init__(self, repo, weights, length):
        self.tok = Tokenizer.from_file(hf_hub_download(repo, "tokenizer.json"))
        self.tok.enable_truncation(length)
        self.tok.enable_padding(pad_id=1, pad_token="<pad>")
        self.net = ort.InferenceSession(hf_hub_download(repo, weights), providers=["CPUExecutionProvider"])
        self.names = {i.name for i in self.net.get_inputs()}

    def run(self, texts):
        enc = self.tok.encode_batch(texts)
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        return self.net.run(None, {k: v for k, v in feed.items() if k in self.names})[0], mask


def library(backend):
    sys.path[:0] = [backend, f"{backend}/scripts"]
    import app.sample_content as sample
    import eval_retrieval_data as extra
    docs = [(d[0], d[3] if isinstance(d[3], str) else "") for d in extra.EXTRA]
    for item in sample.ITEMS:
        texts = [x for x in item if isinstance(x, str)] if isinstance(item, tuple) else []
        title = next((t for t in texts if t in extra.S.values()), None)
        if title:
            docs.append((title, max(texts, key=lambda t: len(t) if " " in t else 0)))
    return docs, extra


def auc(yes, no):
    """Chance that a query with an answer scores higher than one without."""
    return ((yes[:, None] > no).mean() + (yes[:, None] >= no).mean()) / 2


def main():
    docs, extra = library(sys.argv[1])
    embedder = Model("Xenova/multilingual-e5-large", "onnx/model_quantized.onnx", 512)
    reranker = Model("onnx-community/bge-reranker-v2-m3-ONNX", "onnx/model_int8.onnx", 512)
    clock = {"embed": [], "rerank": []}

    def embed(texts):
        out = []
        for i in range(0, len(texts), 16):
            hidden, mask = embedder.run(texts[i:i + 16])
            v = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        return np.concatenate(out)

    passages = embed([f"passage: {t}. {s}" for t, s in docs])

    def score(queries):
        """For each query: the 16 nearest saves with their cosine and cross-encoder scores."""
        rows = []
        for text in queries:
            start = time.perf_counter()
            sims = passages @ embed([f"query: {text}"])[0]
            clock["embed"].append(time.perf_counter() - start)
            top = np.argsort(-sims)[:16]
            start = time.perf_counter()
            logits = reranker.run([(text, f"{docs[i][0]}. {docs[i][1]}"[:1500]) for i in top])[0][:, 0]
            clock["rerank"].append(time.perf_counter() - start)
            rows.append((top, sims[top], logits))
        return rows

    old = score([q for q, _ in extra.QUERIES]), score(extra.NO_ANSWER), [a for _, a in extra.QUERIES]
    new = score([q for q, _ in ANSWERED]), score(FAR + NEAR), [a for _, a in ANSWERED]
    cos, logit = (np.concatenate([row[k] for row in old[0] + old[1]]) for k in (1, 2))
    signals = {
        "cosine": lambda c, r: c,
        "cross-encoder": lambda c, r: r,
        "both added up": lambda c, r: (c - cos.mean()) / cos.std() + (r - logit.mean()) / logit.std(),
    }

    def is_hit(i, wanted):
        return any(w in docs[i][0] for w in wanted)

    def measure(data, signal, cut):
        """How many got a right answer in the top 5, how many correctly came back empty."""
        found = sum(any(is_hit(i, wanted) for i in top[signal(c, r) >= cut][:5])
                    for (top, c, r), wanted in zip(data[0], data[2]))
        return found, sum(not (signal(c, r) >= cut).any() for _, c, r in data[1])

    def show(name, data, signal, cut):
        found, empty = measure(data, signal, cut)
        a, n = len(data[0]), len(data[1])
        print(f"  {name:32} answered {found:2} of {a} ({found / a:4.0%})   correctly empty {empty:2} of {n} ({empty / n:4.0%})")

    print(f"{len(docs)} saves. Old queries: {len(old[0])} with an answer, {len(old[1])} without. New: {len(new[0])} and {len(new[1])}.")
    print("\ncut-off picked on the old queries, scored on the new ones")
    show("always show the nearest 5", new, signals["cosine"], -1)

    def pick(signal, share=.5):
        """The cut-off with the fewest mistakes on the old queries, if this share of searches has no answer."""
        def right(cut):
            found, empty = measure(old, signal, cut)
            return round((1 - share) * found / len(old[0]) + share * empty / len(old[1]), 9)
        return max(np.unique(np.concatenate([signal(c, r) for _, c, r in old[0] + old[1]])), key=lambda x: (right(x), x))

    best = {}
    for name, signal in signals.items():
        cut = pick(signal)
        show(f"{name} at least {cut:.2f}", new, signal, cut)
        best[name] = [np.array([signal(c, r).max() for _, c, r in part]) for part in new[:2]]
    show("shipped: cross-encoder, -6", new, signals["cross-encoder"], -6)
    print(f"  time per query: embed {np.median(clock['embed']) * 1000:.0f} ms, rerank 16 {np.median(clock['rerank']) * 1000:.0f} ms")

    print("\nno cut-off: chance that a query with an answer scores higher than one without (AUC, new queries)")
    far = len(FAR)
    for name, (yes, no) in best.items():
        print(f"  {name:16} {auc(yes, no):.3f}   far off {auc(yes, no[:far]):.3f}   near misses {auc(yes, no[far:]):.3f}")
    rng = np.random.default_rng(0)
    pick_again = [(rng.integers(0, len(new[0]), len(new[0])), rng.integers(0, len(new[1]), len(new[1]))) for _ in range(4000)]
    for name in ("cross-encoder", "both added up"):
        gap = [auc(best[name][0][i], best[name][1][j]) - auc(best["cosine"][0][i], best["cosine"][1][j]) for i, j in pick_again]
        print(f"  {name} minus cosine: 95% of resamples between {np.percentile(gap, 2.5):+.3f} and {np.percentile(gap, 97.5):+.3f}")
    first = [np.mean([is_hit(top[np.argmax(signal(c, r))], w) for (top, c, r), w in zip(new[0], new[2])]) for signal in signals.values()]
    print("  right save in first place:", ", ".join(f"{n} {f:.0%}" for n, f in zip(signals, first)))

    print("\nwrong results per 100 searches, if this share of your searches has no answer. Cut-off picked for that share")
    for share in (.05, .10, .20, .50):
        line, wrong = f"  {share:4.0%}: always show {100 * share:4.1f}", {}
        for name in ("cosine", "cross-encoder"):
            signal, cut = signals[name], pick(signals[name], share)
            missed = np.array([not measure((new[0][i:i + 1], [], new[2][i:i + 1]), signal, cut)[0] for i in range(len(new[0]))])
            shown = np.array([(signal(c, r) >= cut).any() for _, c, r in new[1]])
            found, empty = measure(new, signal, cut)
            line += f"   {name} at {cut:.2f}: {100 * ((1 - share) * missed.mean() + share * shown.mean()):4.1f} ({found} answered, {empty} empty)"
            wrong[name] = [100 * ((1 - share) * missed[i].mean() + share * shown[j].mean()) for i, j in pick_again]
        gap = np.percentile(np.subtract(wrong["cosine"], wrong["cross-encoder"]), [2.5, 97.5])
        print(line + f"   cosine minus cross-encoder: {gap[0]:+.0f} to {gap[1]:+.0f}")

    print("\ncross-encoder at -5.5, reading only the nearest few saves")
    for k in (1, 2, 4, 16):
        near = [[(t[:k], c[:k], r[:k]) for t, c, r in part] for part in new[:2]] + [new[2]]
        show(f"nearest {k}", near, signals["cross-encoder"], -5.5)

    print("\nother cosine cut-offs, new queries")
    for cut in (.80, .82, .84, .86):
        show(f"cosine at least {cut:.2f}", new, signals["cosine"], cut)

    print("\nwrongly answered, with the save that did it")
    for label, k, cut in (("cosine 0.82", 1, .82), ("cross-encoder -6", 2, -6)):
        for query, row in zip(FAR + NEAR, new[1]):
            if row[k].max() >= cut:
                print(f"  {label}: {query!r} -> {docs[row[0][row[k].argmax()]][0]!r} ({row[k].max():.2f})")


if __name__ == "__main__":
    main()
