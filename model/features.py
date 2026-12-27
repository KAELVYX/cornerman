"""Shared text handling. text.js repeats exactly these steps in the browser."""
import re

CONTRACTIONS = {"'m": " am", "'re": " are", "'ve": " have", "'ll": " will", "'d": " would"}

def words(text):
    t = text.lower().replace("\u2019", "'")
    t = re.sub(r"\bcan't\b|\bcannot\b", "can not", t)
    t = re.sub(r"\bwon't\b", "will not", t)
    t = re.sub(r"n't\b", " not", t)
    for k, v in CONTRACTIONS.items():
        t = re.sub(k + r"\b", v, t)
    t = re.sub(r"'s\b", " 's", t)
    t = re.sub(r"[0-9][0-9,.:]*", " 0 ", t)
    return re.findall(r"'s|[a-z]+|0|\?", t)

def load(path):
    rows, label = [], None
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("# "):
            label = line[2:]
        elif line:
            rows.append((line, label))
    return rows
