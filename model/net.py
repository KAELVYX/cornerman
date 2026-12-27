"""The ear: a small transformer written out by hand, so ear.js can repeat every step."""
import torch
import torch.nn as nn
import torch.nn.functional as F

L, D, H, W, T = 2, 128, 4, 256, 32  # layers, width, heads, hidden width, longest input
B = 8192  # slots for remembered phrases


def phrases(ids):
    """Every word and every pair of neighbours, each sent to one of B slots. ear.js does the same sum."""
    one = (ids * 7919) % B
    two = (ids[:, :-1] * 31337 + ids[:, 1:] * 101 + 17) % B
    on1, on2 = ids > 0, (ids[:, :-1] > 0) & (ids[:, 1:] > 0)
    return torch.cat([one, two], 1), torch.cat([on1, on2], 1)


class Ear(nn.Module):
    def __init__(self, vectors, labels):
        super().__init__()
        g = lambda *s: nn.Parameter(torch.randn(*s) / s[0] ** 0.5)
        o, z = lambda n: nn.Parameter(torch.ones(n)), lambda n: nn.Parameter(torch.zeros(n))
        self.emb = nn.Parameter(torch.tensor(vectors))
        self.inp, self.pos, self.pool = g(vectors.shape[1], D), nn.Parameter(torch.randn(T, D) * 0.02), z(D)
        for i in range(L):
            for n in "qkvo":
                setattr(self, f"{n}{i}", g(D, D))
            setattr(self, f"f{i}", g(D, W)); setattr(self, f"fb{i}", z(W))
            setattr(self, f"g{i}", g(W, D)); setattr(self, f"gb{i}", z(D))
            for n in "ab":
                setattr(self, f"n{n}{i}", o(D)); setattr(self, f"m{n}{i}", z(D))
        self.nz, self.mz = o(D), z(D)
        self.wide = nn.Parameter(torch.zeros(B, labels))
        self.w_sales, self.b_sales = nn.Parameter(torch.randn(D, labels) * 0.01), z(labels)

    def encode(self, ids, drop=0.0, noise=0.0):
        """ids: sentences x words. Gives back one vector per sentence."""
        P = lambda n: getattr(self, n)
        dp = lambda x: F.dropout(x, drop, self.training)
        b, n = ids.shape
        mask = ids > 0
        e = F.embedding(ids, self.emb)
        if self.training and noise:
            e = e + noise * torch.randn_like(e)
        x = dp(e @ self.inp + self.pos[:n])
        for i in range(L):
            h = F.layer_norm(x, (D,), P(f"na{i}"), P(f"ma{i}"), 1e-5)
            q, k, v = ((h @ P(f"{m}{i}")).view(b, n, H, D // H).transpose(1, 2) for m in "qkv")
            y = F.scaled_dot_product_attention(q, k, v, mask[:, None, None, :], dropout_p=drop / 2 if self.training else 0.0)
            x = x + dp(y.transpose(1, 2).reshape(b, n, D) @ P(f"o{i}"))
            h = F.layer_norm(x, (D,), P(f"nb{i}"), P(f"mb{i}"), 1e-5)
            x = x + dp(F.relu(h @ P(f"f{i}") + P(f"fb{i}")) @ P(f"g{i}") + P(f"gb{i}"))
        x = F.layer_norm(x, (D,), self.nz, self.mz, 1e-5)
        w = (x @ self.pool).masked_fill(~mask, -1e9).softmax(-1)
        return dp((w[..., None] * x).sum(1))

    def recall(self, ids, drop=0.0):
        """The second opinion: scores straight from the words and pairs it remembers."""
        at, on = phrases(ids)
        if self.training and drop:
            on = on & (torch.rand(on.shape) > drop)
        return (F.embedding(at, self.wide) * on[..., None]).sum(1) / (ids > 0).sum(1, keepdim=True).sqrt()

    def score(self, z, ids, drop=0.0):
        return z @ self.w_sales + self.b_sales + self.recall(ids, drop)

    def forward(self, ids, drop=0.0, noise=0.0):
        return self.score(self.encode(ids, drop, noise), ids)
