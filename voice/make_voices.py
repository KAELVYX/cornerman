"""Speak the demo call with Kokoro (open, Apache 2.0) and time every word.

python make_voices.py <folder with kokoro-v1.0.onnx and voices-v1.0.bin>
Writes call.mp3 and call_timing.json.
"""
import json, subprocess, sys
import numpy as np, onnx, soundfile as sf
from pathlib import Path
from kokoro_onnx import Kokoro

src = Path(sys.argv[1])
timed = src / "kokoro-timed.onnx"
if not timed.exists():  # expose the per-sound durations the model already works out
    m = onnx.load(src / "kokoro-v1.0.onnx")
    m.graph.node.append(onnx.helper.make_node("Cast", ["/encoder/Clip_output_0"], ["duration"], to=onnx.TensorProto.INT64))
    m.graph.output.append(onnx.helper.make_tensor_value_info("duration", onnx.TensorProto.INT64, None))
    onnx.save(m, timed)
k = Kokoro(str(timed), str(src / "voices-v1.0.bin"))
SR = 24000
mix = lambda *vs: sum(w * k.get_voice_style(v) for v, w in vs)
VOICE = {"P": (mix(("af_heart", 0.75), ("af_bella", 0.25)), 1.04), "R": (mix(("am_michael", 0.6), ("am_fenrir", 0.4)), 1.06)}
lines = json.load(open("call.json"))


def bell(freqs, decay, n, seed=0):
    """A struck bell: a handful of partials that don't line up, each fading at its own speed."""
    x = np.arange(int(n * SR)) / SR
    rng = np.random.default_rng(seed)
    y = sum(a * np.sin(2 * np.pi * f * x + rng.random() * 6) * np.exp(-x * d) for f, a, d in zip(freqs, (1, 0.7, 0.55, 0.4, 0.3, 0.2), np.array((1, 1.4, 1.9, 2.8, 4, 6)) * decay))
    strike = rng.normal(size=len(x)) * np.exp(-x * 260) * 0.35
    return (y + strike) * np.minimum(1, x * 1200)


def ringing(secs=1.55):
    """An old telephone: a hammer between two small bells, about 20 strikes a second."""
    y = np.zeros(int((secs + 0.6) * SR))
    for i in range(int(secs * 21)):
        f = 1180 if i % 2 else 1475
        s = bell([f, f * 1.52, f * 2.41, f * 2.93, f * 4.2, f * 5.4], 9, 0.5, i) * (0.9 + 0.1 * (i % 3))
        a = int(i / 21 * SR)
        y[a : a + len(s)] += s[: len(y) - a]
    return y / np.abs(y).max() * 0.34


ding = bell([752, 1190, 1874, 2532, 3410, 4720], 2.1, 2.2)
sf.write("/tmp/ding.wav", (ding / np.abs(ding).max() * 0.7).astype("float32"), SR)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/ding.wav", "-ac", "1", "-b:a", "64k", "bell.mp3"], check=True)
RING = 2.2
parts, out = [np.zeros(int(RING * SR))], []
t = RING
for ln in lines:
    v, sp = VOICE[ln["who"]]
    a, sr, spoken = k.create_timed(ln["text"], voice=v, speed=sp, lang="en-us", sentence_pause=0.22, clause_pause=0.08)
    a = a / np.abs(a).max() * 0.85
    words = ln["text"].split()
    # group phonemes into words at the spaces
    groups, cur = [], []
    for s in spoken:
        if s.phoneme == " ":
            if cur:
                groups.append(cur)
            cur = []
        else:
            cur.append(s)
    if cur:
        groups.append(cur)
    for i, w in enumerate(words):  # "was a" is spoken as one sound, so split it back
        if len(groups) < len(words) and i < len(groups) and w == "a" and groups[i - 1][-1].phoneme == "ɐ" and len(groups[i - 1]) > 1:
            groups.insert(i, [groups[i - 1].pop()])
    if len(groups) != len(words):
        print("check:", ln["text"], len(groups), len(words), ["".join(p.phoneme for p in g) for g in groups])
    times = [[round(t + g[0].start, 3), round(t + g[-1].end, 3)] for g in groups]
    out.append({"who": ln["who"], "words": words, "t": times, "start": round(t, 3), "end": round(t + len(a) / sr, 3), "card": ln.get("card", False)})
    parts += [a, np.zeros(int(ln["gap"] * SR))]
    t += len(a) / sr + int(ln["gap"] * SR) / SR
# the prospect is on the far end of a phone line, the rep is close to us
full = np.concatenate(parts).astype("float32")
p, r = np.zeros_like(full), np.zeros_like(full)
for o in out:
    a, b = int(o["start"] * SR), int(o["end"] * SR)
    (p if o["who"] == "P" else r)[a:b] = full[a:b]
loud = np.array([np.sqrt((full[i : i + SR // 20] ** 2).mean()) for i in range(0, len(full), SR // 20)])
loud = np.clip(loud / np.percentile(loud[loud > 0.01], 92), 0, 1)
json.dump({"ring": 1.55, "length": round(t, 3), "lines": out, "loud": "".join(chr(48 + int(v * 9)) for v in loud)}, open("call_timing.json", "w"), indent=0)
rg = ringing()
p[: len(rg)] += rg.astype("float32")[: len(p)]
sf.write("/tmp/p.wav", p, SR)
sf.write("/tmp/r.wav", r, SR)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/p.wav", "-i", "/tmp/r.wav", "-filter_complex",
                "[0]highpass=f=280,lowpass=f=3600,acompressor=threshold=-18dB:ratio=3,volume=1.5[a];[1]highpass=f=80,acompressor=threshold=-18dB:ratio=2.2,volume=1.25[b];"
                "[a][b]amix=inputs=2:normalize=0,alimiter=limit=0.95[o]", "-map", "[o]", "-ac", "1", "-b:a", "72k", "call.mp3"], check=True)
print("length", round(t, 1), "s")
