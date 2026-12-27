"""Pick the words the browser model knows and shrink their pretrained vectors.

Source vectors: spaCy's en_core_web_md (MIT). 300 numbers per word become 64
with PCA, for the most common English words plus every word in our own lines.
"""
import numpy as np
import spacy
from wordfreq import top_n_list

from features import load, words

KEEP, DIM = 12000, 64
nlp = spacy.load("en_core_web_md", exclude=["parser", "ner", "tagger", "lemmatizer", "attribute_ruler", "tok2vec"])
special = ["<pad>", "<unk>", "?", "0", "'s"]
own = {w for t, _ in load("lines_train.txt") for w in words(t)}
vocab = list(special)
seen = set(vocab)
for w in top_n_list("en", 40000) + sorted(own):
    if w in seen or not w.isalpha() or not w.isascii():
        continue
    if nlp.vocab[w].has_vector and (len(vocab) < KEEP or w in own):
        vocab.append(w)
        seen.add(w)
raw = np.stack([nlp.vocab[w].vector if nlp.vocab[w].has_vector else np.zeros(300) for w in vocab]).astype("float32")
raw[5:] /= np.linalg.norm(raw[5:], axis=1, keepdims=True)
mean = raw[5:].mean(0)
_, s, vt = np.linalg.svd(raw[5:] - mean, full_matrices=False)
vec = (raw - mean) @ vt[:DIM].T
vec /= vec[5:].std()
rng = np.random.default_rng(0)
vec[0] = 0
vec[1] = 0
vec[2:5] = rng.normal(size=(3, DIM))
np.savez("vectors.npz", vocab=np.array(vocab), vec=vec.astype("float32"))
print(len(vocab), "words, variance kept", round(float((s[:DIM] ** 2).sum() / (s**2).sum()), 3))
