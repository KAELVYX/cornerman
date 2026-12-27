"""Fine-tune a large pretrained encoder (RoBERTa base, first 8 layers) on the sales lines.

It's far too big for a web page (about 90 million weights). Its job is to label thousands of
half-finished and reworded sentences so the small browser model can learn from them.

The weights come from spaCy's en_core_web_trf release. pool.py does the training.
"""
import json, os, time
import numpy as np, torch, torch.nn as nn
from transformers import RobertaConfig, RobertaModel
from tokenizers import ByteLevelBPETokenizer

W = os.environ.get("TEACHER", "/tmp/roberta") + "/"  # the folder unpack_teacher.py wrote to
LAYERS = 8
bpe = json.load(open(W + "bpe.json"))
tok = ByteLevelBPETokenizer(bpe["vocab"], [tuple(m) for m in bpe["merges"]])


def text(ws):
    """The model never sees casing or commas, because live speech has neither."""
    return " " + " ".join(ws).replace(" 's", "'s").replace(" ?", "?")


def batch(rows, T=28):
    enc = [[0] + tok.encode(text(r)).ids[: T - 2] + [2] for r in rows]
    n = max(map(len, enc))
    x = torch.ones(len(enc), n, dtype=torch.long)
    for i, e in enumerate(enc):
        x[i, : len(e)] = torch.tensor(e)
    return x


class Teacher(nn.Module):
    def __init__(self, n):
        super().__init__()
        cfg = RobertaConfig(vocab_size=50265, max_position_embeddings=514, type_vocab_size=1, num_hidden_layers=LAYERS,
                            layer_norm_eps=1e-5, attn_implementation="sdpa")
        self.enc = RobertaModel(cfg, add_pooling_layer=False)
        raw, sd = torch.load(W + "roberta_raw.pt", weights_only=True), {}
        e = "curated_encoder.embeddings.inner."
        for a in ("word_embeddings", "token_type_embeddings", "position_embeddings"):
            sd[f"embeddings.{a}.weight"] = raw[e + a + ".weight"]
        for b in ("weight", "bias"):
            sd[f"embeddings.LayerNorm.{b}"] = raw[e + f"layer_norm.{b}"]
            for i in range(LAYERS):
                s, t = f"curated_encoder.layers.{i}.", f"encoder.layer.{i}."
                for name, part in zip(("query", "key", "value"), raw[s + f"mha.input.{b}"].chunk(3, 0)):
                    sd[t + f"attention.self.{name}.{b}"] = part
                sd[t + f"attention.output.dense.{b}"] = raw[s + f"mha.output.{b}"]
                sd[t + f"attention.output.LayerNorm.{b}"] = raw[s + f"attn_output_layernorm.{b}"]
                sd[t + f"intermediate.dense.{b}"] = raw[s + f"ffn.intermediate.{b}"]
                sd[t + f"output.dense.{b}"] = raw[s + f"ffn.output.{b}"]
                sd[t + f"output.LayerNorm.{b}"] = raw[s + f"ffn_output_layernorm.{b}"]
        miss = self.enc.load_state_dict(sd, strict=False)
        assert not miss.unexpected_keys and all("position_ids" in m or "token_type_ids" in m for m in miss.missing_keys), miss
        self.out = nn.Sequential(nn.Dropout(0.2), nn.Linear(768, n))

    def forward(self, x):
        m = (x != 1)
        h = self.enc(input_ids=x, attention_mask=m).last_hidden_state
        return self.out((h * m[..., None]).sum(1) / m.sum(1, keepdim=True))


def fit(rows, y, n, epochs=5, bs=32, lr=4e-5, seed=0):
    torch.manual_seed(seed)
    m = Teacher(n)
    for q in m.enc.embeddings.parameters():
        q.requires_grad = False
    head = list(m.out.parameters())
    body = [q for q in m.enc.encoder.parameters()]
    opt = torch.optim.AdamW([{"params": body, "lr": lr}, {"params": head, "lr": 1e-3}], weight_decay=0.01)
    steps = epochs * (len(rows) // bs + 1)
    sch = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min((s + 1) / (steps * 0.1), max(0.0, (steps - s) / (steps * 0.9))))
    rng, t0 = np.random.default_rng(seed), time.time()
    y = torch.tensor(y)
    for ep in range(epochs):
        m.train()
        for i in np.array_split(rng.permutation(len(rows)), len(rows) // bs + 1):
            loss = nn.functional.cross_entropy(m(batch([rows[j] for j in i])), y[i], label_smoothing=0.05)
            opt.zero_grad(); loss.backward()
            nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            opt.step(); sch.step()
        print(f"  epoch {ep + 1} loss {loss.item():.3f} {time.time() - t0:.0f}s", flush=True)
    return m.eval()


@torch.no_grad()
def study(m, rows, bs=256):
    """Scores for each sentence, plus the 768 numbers the teacher thinks of it as."""
    order = np.argsort([len(r) for r in rows])
    P, Z = np.zeros((len(rows), m.out[1].out_features), np.float32), np.zeros((len(rows), 768), np.float16)
    for i in range(0, len(rows), bs):
        j = order[i : i + bs]
        x = batch([rows[k] for k in j])
        mask = x != 1
        h = m.enc(input_ids=x, attention_mask=mask).last_hidden_state
        z = (h * mask[..., None]).sum(1) / mask.sum(1, keepdim=True)
        P[j], Z[j] = torch.softmax(m.out(z), -1).numpy(), z.numpy()
    return P, Z


def proba(m, rows):
    return study(m, rows)[0]
