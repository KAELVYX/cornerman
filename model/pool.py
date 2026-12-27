"""Make the practice pool the small model learns from, and have the teacher label it.

python pool.py     writes /tmp/pool.npz
"""
import csv, glob, json, re
import numpy as np
import teacher
from features import load, words

tr = load("lines_train.txt")
C = list(dict.fromkeys(l for _, l in tr))
rows, y = [words(t) for t, _ in tr], np.array([C.index(l) for _, l in tr])
split = np.random.default_rng(11).permutation(len(rows))
dev, use = split[: len(rows) // 10], split[len(rows) // 10 :]  # one line in ten is kept back for tuning
rows_t, y_t = [rows[i] for i in use], y[use]
m = teacher.fit(rows_t, y_t, len(C), epochs=5)
test = load("lines_test.txt")
gold = np.array([C.index(l) for _, l in test])
q = teacher.proba(m, [words(t) for t, _ in test])
print("teacher on the kept-back lines:", round(float((teacher.proba(m, [rows[i] for i in dev]).argmax(1) == y[dev]).mean()), 3), flush=True)
print("teacher on the test lines:", int((q.argmax(1) == gold).sum()), "of", len(gold), flush=True)

rng = np.random.default_rng(0)
z = np.load("vectors.npz")
V = {w: i for i, w in enumerate(z["vocab"].tolist())}
U = z["vec"] / (np.linalg.norm(z["vec"], axis=1, keepdims=True) + 1e-6)
near = {}


def swap(w):
    """A word with a similar meaning, from the word vectors."""
    if w not in V or V[w] < 5:
        return w
    if w not in near:
        s = U @ U[V[w]]
        near[w] = [z["vocab"][i] for i in np.argsort(-s)[1:7] if s[i] > 0.62] or [w]
    return near[w][rng.integers(len(near[w]))]


OPEN = [w.split() for w in ("yeah|yeah no|look|listen|okay|um|uh|well|honestly|right|hi|hey|sorry|i mean|to be honest|okay so|thanks but|hmm|see|"
        "the thing is|oh|no|yes|alright|so|and|but|you know|ha okay|fair enough but|i hear you but|sounds nice but|appreciate it but|more than that but").split("|")]
CLOSE = [w.split() for w in "thanks|okay|you know|to be honest|sorry|right now|mate|at the moment|really|so|yeah|thank you|i think|if that is okay|for now".split("|")]
chat = [r for r, l in zip(rows_t, y_t) if C[l] == "chat"]
pool, own = [], []
for r, l in zip(rows_t, y_t):
    pool.append(r); own.append(l)
for r in rows_t:  # every half-heard version of every line
    for k in range(1, len(r)):
        if k > 1 or rng.random() < 0.2:
            pool.append(r[:k]); own.append(-1)
n_var = 18000
for i in rng.integers(len(rows_t), size=n_var):
    r = list(rows_t[i])
    if rng.random() < 0.75:
        r = [str(swap(w)) if rng.random() < 0.22 else w for w in r]
    if rng.random() < 0.12 and len(r) > 4:
        del r[rng.integers(len(r))]
    if rng.random() < 0.35:
        r = OPEN[rng.integers(len(OPEN))] + r
    if rng.random() < 0.2:
        r = r + CLOSE[rng.integers(len(CLOSE))]
    if rng.random() < 0.10:
        r = [w for w in chat[rng.integers(len(chat))] if w != "?"] + r
    if rng.random() < 0.10 and len(r) > 5:
        r = r[: rng.integers(3, len(r))]
    pool.append(r); own.append(-1)
n_in = len(pool)
# ordinary sentences from open datasets, so it learns what NOT to react to
d = json.load(open("data/clinc/oos-eval/data/data_full.json"))
other = [t for t, _ in d["train"] + d["oos_train"]] + [r["text"] for r in csv.DictReader(open("data/PolyAI-LDN/task-specific-datasets/banking_data/train.csv"))]
other = [other[i] for i in rng.permutation(len(other))[:7000]]
# real spoken back-and-forth (Taskmaster), cut into sentences
talk = set()
for f in ("TM-1-2019/woz-dialogs.json", "TM-1-2019/self-dialogs.json"):
    for d in json.load(open("data/google-research-datasets/Taskmaster/" + f))[:5200]:
        for u in d["utterances"]:
            for s in re.split(r"(?<=[.?!])\s+", u["text"]):
                if 2 <= len(s.split()) <= 18:
                    talk.add(s.strip())
talk = sorted(talk)
print(len(talk), "spoken sentences to choose from", flush=True)
other += [talk[i] for i in rng.permutation(len(talk))[:21000]]
for t in other:
    pool.append(words(t)); own.append(-1)
pool, own = [p[:30] or ["?"] for p in pool], np.array(own)
P, Z = teacher.study(m, pool)
k = C.index("chat")
out = np.arange(len(pool)) >= n_in
unsure = out & ((P.max(1) < 0.85) | (P.argmax(1) == k))
P[unsure] = 0.35 * P[unsure] + 0.05 * (1 / len(C))
P[unsure, k] += 1 - P[unsure].sum(1)
full = own >= 0
P[full] = 0.4 * P[full] + 0.6 * np.eye(len(C), dtype=np.float32)[own[full]]
# squeeze the teacher's 768 numbers per sentence down to 128, so the small model can copy those too
Z = Z.astype(np.float32)
mean = Z.mean(0)
_, _, vt = np.linalg.svd(Z[rng.permutation(len(Z))[:8000]] - mean, full_matrices=False)
Z = (Z - mean) @ vt[:128].T
Z /= np.linalg.norm(Z, axis=1, keepdims=True)
np.savez("/tmp/pool.npz", rows=np.array([" ".join(p) for p in pool]), P=P.astype("float32"), Z=Z.astype("float32"), ours=np.arange(len(pool)) < n_in,
         dev=np.array([" ".join(rows[i]) for i in dev]), dev_y=y[dev], teacher=np.array([int((q.argmax(1) == gold).sum()), len(gold)]))
print(len(pool), "examples,", n_in, "about sales,", int(unsure.sum()), "marked as nothing to react to")
