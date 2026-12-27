"""Train Cornerman's ear, the small transformer that runs in the browser.

It learns from the teacher's answers on about 56,000 sentences (see pool.py), many of
them half finished, so it can read a line while it's still being said.

python train.py tune    keep one line in ten back and check on those
python train.py         train on everything, score lines_test.txt, export ear.bin and ear.json
"""
import json, math, sys, time
import numpy as np, torch, torch.nn.functional as F
import net
from features import load, words

z = np.load("vectors.npz")
VOCAB = {w: i for i, w in enumerate(z["vocab"].tolist())}
VEC, T = z["vec"], net.T
ENDINGS = (("s", ""), ("es", ""), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"), ("ly", ""), ("er", ""), ("er", "e"))


def word_id(w):
    if w in VOCAB:
        return VOCAB[w]
    for end, rep in ENDINGS:  # try simpler forms before giving up
        if w.endswith(end) and w[: -len(end)] + rep in VOCAB:
            return VOCAB[w[: -len(end)] + rep]
    return 1


def pack(rows):
    a = np.zeros((len(rows), T), np.int32)
    for j, r in enumerate(rows):
        r = [word_id(w) for w in r][-T:]
        a[j, : len(r)] = r
    return a


@torch.no_grad()
def predict(m, x):
    m.eval()
    return m(torch.tensor(x, dtype=torch.long)).softmax(-1).numpy()


def fit(X, P, Z, ours, known, steps, bs=192, lr=2.5e-3, seed=0, copy=1.0, check=None):
    torch.manual_seed(seed)
    m = net.Ear(VEC, P.shape[1])
    slow, rest = [m.emb], [v for k, v in m.named_parameters() if k not in ("emb", "wide")]
    opt = torch.optim.AdamW([{"params": rest, "lr": lr, "weight_decay": 0.03}, {"params": slow, "lr": lr * 0.25, "weight_decay": 0.0}, {"params": [m.wide], "lr": lr * 4, "weight_decay": 0.01}])
    ema = {k: v.detach().clone() for k, v in m.named_parameters()}
    rng, t0 = np.random.default_rng(seed), time.time()
    X, P, Z = torch.tensor(X, dtype=torch.long), torch.tensor(P), torch.tensor(Z)
    has_z = (Z.abs().sum(1) > 0).float()
    to_z = torch.nn.Linear(net.D, Z.shape[1])  # only used while training
    opt.add_param_group({"params": to_z.parameters(), "lr": lr, "weight_decay": 0.0})
    sch = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min((s + 1) / (steps / 12), 0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * s / steps))))
    size = (X > 0).sum(1)
    lines = np.where(ours & known)[0]
    # sentences of similar length together: less padding, faster. Sales lines come up more often later on.
    groups = [np.array_split(ix[torch.argsort(size[ix] + torch.rand(len(ix))).numpy()], 6) for ix in (np.where(ours)[0], np.where(~ours)[0])]
    for s in range(steps):
        part = groups[0 if rng.random() < 0.45 + 0.4 * s / steps else 1][rng.integers(6)]
        i = part[rng.integers(len(part), size=bs)]
        i[: bs // 7] = lines[rng.integers(len(lines), size=bs // 7)]  # keep coming back to the labelled lines
        i = torch.tensor(i)
        x = X[i][:, : int(size[i].max())]
        x = torch.where((torch.rand(x.shape) < 0.04) & (x > 1), 1, x)
        m.train()
        z = m.encode(x, 0.1, 0.12)
        loss = -(P[i] * F.log_softmax(m.score(z, x, 0.25), -1)).sum(-1).mean()
        loss = loss + copy * ((1 - F.cosine_similarity(to_z(z), Z[i], dim=-1)) * has_z[i]).mean()
        opt.zero_grad(); loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        opt.step(); sch.step()
        with torch.no_grad():
            for k, v in m.named_parameters():
                ema[k].lerp_(v, 0.005)
        if s % 500 == 499:
            note = ""
            if check:
                live = {k: v.detach().clone() for k, v in m.named_parameters()}
                m.load_state_dict(ema); note = check(m); m.load_state_dict(live)
            print(f"  step {s + 1} loss {loss.item():.3f} {time.time() - t0:.0f}s {note}", flush=True)
    m.load_state_dict(ema)
    return m


def export(m, C, path="ear"):
    """One small file: 8-bit weights, one scale per row, plus a list of what's where."""
    p = {k: v.detach().numpy() for k, v in m.named_parameters()}
    blobs, index, at = [], {}, 0
    for k, v in p.items():
        if v.ndim == 2:
            s = np.abs(v).max(1, keepdims=True) / 127 + 1e-12
            q = np.clip(np.round(v / s), -127, 127).astype(np.int8).tobytes()
            pad = (-len(q)) % 4
            raw = s.astype("<f4").tobytes() + q + b"\0" * pad
            index[k] = {"shape": v.shape, "at": at, "int8": True}
        else:
            raw = v.astype("<f4").tobytes()
            index[k] = {"shape": v.shape, "at": at}
        blobs.append(raw)
        at += len(raw)
    open(path + ".bin", "wb").write(b"".join(blobs))
    json.dump({"layers": net.L, "width": net.D, "heads": net.H, "hidden": net.W, "slots": net.B, "longest": T, "labels": C,
               "weights": sum(int(np.prod(np.shape(v))) for v in p.values()), "index": index, "words": " ".join(z["vocab"].tolist())},
              open(path + ".json", "w"), separators=(",", ":"))
    print("exported", round(at / 1e6, 2), "MB")


def main():
    d = np.load("/tmp/pool.npz")
    tune = "tune" in sys.argv  # keep one line in ten back, to choose settings without looking at the test
    rows, P, Z, ours = d["rows"].tolist(), d["P"], d["Z"], d["ours"]
    C = list(dict.fromkeys(l for _, l in load("lines_train.txt")))
    known = np.arange(len(rows)) < len(load("lines_train.txt")) - len(d["dev"])
    dev, yd = d["dev"].tolist(), d["dev_y"]
    if not tune:  # settings are chosen, so the kept-back lines join in
        rows, n = rows + dev, len(dev)
        P = np.concatenate([P, 0.9 * np.eye(len(C), dtype=np.float32)[yd] + 0.1 / len(C)])
        Z, ours, known = np.concatenate([Z, np.zeros((n, Z.shape[1]), np.float32)]), np.concatenate([ours, np.ones(n, bool)]), np.concatenate([known, np.ones(n, bool)])
    xd = pack([r.split() for r in dev])
    check = (lambda m: f"kept-back lines {(predict(m, xd).argmax(1) == yd).mean():.3f}") if tune else None
    steps = next((int(a) for a in sys.argv if a.isdigit()), 5000)
    m = fit(pack([r.split() for r in rows]), P, Z, ours, known, steps, check=check)
    if tune:
        return
    te = load("lines_test.txt")
    gold = np.array([C.index(l) for _, l in te])
    right = int((predict(m, pack([words(t) for t, _ in te])).argmax(1) == gold).sum())
    print(f"test lines: {right} right, {len(gold) - right} wrong ({right / len(gold):.1%})")
    export(m, C)
    probe = ["We already have someone for that", "how much is it", "stop calling me", "I'd have to run it by my partner first", "nice weather today", "Is this a sales call?"]
    json.dump([{"text": t, "p": [round(float(v), 5) for v in predict(m, pack([words(t)]))[0]]} for t in probe], open("probe.json", "w"), indent=1)


if __name__ == "__main__":
    main()
