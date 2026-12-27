// The ear: a two-layer transformer plus a memory of short phrases, written out by hand. No libraries.
// It takes the words heard so far and says what kind of line they are.
// model/net.py is the same network in Python, and check.mjs proves both agree.

const SIMPLER = [["s", ""], ["es", ""], ["ed", ""], ["ed", "e"], ["ing", ""], ["ing", "e"], ["ly", ""], ["er", ""], ["er", "e"]];

/** Split text the way the model was trained: lower case, contractions opened up. */
export function words(text) {
  const t = text.toLowerCase().replace(/\u2019/g, "'")
    .replace(/\bcan't\b|\bcannot\b/g, "can not").replace(/\bwon't\b/g, "will not").replace(/n't\b/g, " not")
    .replace(/'m\b/g, " am").replace(/'re\b/g, " are").replace(/'ve\b/g, " have").replace(/'ll\b/g, " will").replace(/'d\b/g, " would")
    .replace(/'s\b/g, " 's").replace(/[0-9][0-9,.:]*/g, " 0 ");
  return t.match(/'s|[a-z]+|0|\?/g) || [];
}

export class Ear {
  constructor(info, buffer) {
    Object.assign(this, { L: info.layers, D: info.width, H: info.heads, F: info.hidden, T: info.longest, labels: info.labels, B: info.slots, size: buffer.byteLength, weights: info.weights });
    this.ids = new Map(info.words.split(" ").map((w, i) => [w, i]));
    this.w = {};
    for (const [name, { shape, at, int8 }] of Object.entries(info.index)) {
      const n = shape.reduce((a, b) => a * b, 1);
      if (!int8) { this.w[name] = new Float32Array(buffer, at, n); continue; }
      const [rows, cols] = shape, scale = new Float32Array(buffer, at, rows), q = new Int8Array(buffer, at + rows * 4, n), f = new Float32Array(n);
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) f[r * cols + c] = q[r * cols + c] * scale[r];
      this.w[name] = f;
    }
  }

  static async load(base = "") {
    const [a, b] = await Promise.all([fetch(base + "ear.json"), fetch(base + "ear.bin")]);
    if (!a.ok || !b.ok) throw new Error("The model didn't load");
    return new Ear(await a.json(), await b.arrayBuffer());
  }

  id(word) {
    let i = this.ids.get(word);
    if (i !== undefined) return i;
    for (const [end, rep] of SIMPLER) if (word.endsWith(end) && (i = this.ids.get(word.slice(0, -end.length) + rep)) !== undefined) return i;
    return 1; // a word it has never met
  }

  /** ids -> { p: chance of each label, v: the sentence as 128 numbers } */
  run(ids) {
    const { w, L, D, H, F } = this;
    ids = ids.slice(-this.T);
    const n = ids.length || 1, E = w.emb.length / this.ids.size, d = D / H;
    if (!ids.length) ids = [1];
    let x = new Float32Array(n * D);
    for (let i = 0; i < n; i++) {
      for (let e = 0; e < E; e++) {
        const a = w.emb[ids[i] * E + e];
        if (a) for (let k = 0; k < D; k++) x[i * D + k] += a * w.inp[e * D + k];
      }
      for (let k = 0; k < D; k++) x[i * D + k] += w.pos[i * D + k];
    }
    for (let l = 0; l < L; l++) {
      // every word looks at every other word
      let h = norm(x, w["na" + l], w["ma" + l], D);
      const q = mul(h, w["q" + l], D, D), k = mul(h, w["k" + l], D, D), v = mul(h, w["v" + l], D, D), y = new Float32Array(n * D), a = new Float32Array(n);
      for (let head = 0; head < H; head++) for (let i = 0; i < n; i++) {
        for (let j = 0; j < n; j++) {
          let s = 0;
          for (let c = head * d; c < head * d + d; c++) s += q[i * D + c] * k[j * D + c];
          a[j] = s / Math.sqrt(d);
        }
        softmax(a);
        for (let j = 0; j < n; j++) for (let c = head * d; c < head * d + d; c++) y[i * D + c] += a[j] * v[j * D + c];
      }
      add(x, mul(y, w["o" + l], D, D));
      // then each word is worked over on its own
      h = mul(norm(x, w["nb" + l], w["mb" + l], D), w["f" + l], D, F, w["fb" + l]);
      for (let i = 0; i < h.length; i++) if (h[i] < 0) h[i] = 0;
      add(x, mul(h, w["g" + l], F, D, w["gb" + l]));
    }
    x = norm(x, w.nz, w.mz, D);
    // weigh the words, add them up into one vector
    const at = new Float32Array(n), z = new Float32Array(D);
    for (let i = 0; i < n; i++) for (let c = 0; c < D; c++) at[i] += x[i * D + c] * w.pool[c];
    softmax(at);
    for (let i = 0; i < n; i++) for (let c = 0; c < D; c++) z[c] += at[i] * x[i * D + c];
    const score = mul(z, w.w_sales, D, this.labels.length, w.b_sales);
    this.recall(ids, score);
    return { p: softmax(score), v: z };
  }

  /** A second opinion from plain memory: every word and every pair of neighbours has 15 scores of its own. */
  recall(ids, score) {
    const n = this.labels.length, known = ids.filter(i => i > 0).length || 1;
    const take = slot => { for (let c = 0; c < n; c++) score[c] += this.w.wide[slot * n + c] / Math.sqrt(known); };
    ids.forEach((id, i) => {
      if (id > 0) take((id * 7919) % this.B);
      if (id > 0 && ids[i + 1] > 0) take((id * 31337 + ids[i + 1] * 101 + 17) % this.B);
    });
  }

  hear(text) { return this.run(words(text).map(w => this.id(w))); }

  /** What the sentence is about, whatever its label: its word vectors added up, rare words counting more. */
  gist(text) {
    const E = this.w.emb.length / this.ids.size, g = new Float32Array(E);
    // the word list runs from common to rare, so a word's place in it says how rare it is
    for (const i of words(text).map(w => this.id(w))) if (i > 4) for (let e = 0; e < E; e++) g[e] += this.w.emb[i * E + e] * Math.log(1 + i / 20);
    return g;
  }

  /** How much each word pushed the answer: hide it, and see how far the odds fall. */
  pull(text, label) {
    const list = text.split(/\s+/).filter(Boolean), at = this.labels.indexOf(label);
    const odds = t => { const p = Math.min(0.9999, this.hear(t).p[at]); return Math.log(p / (1 - p)); }, full = odds(text);
    return list.map((_, i) => full - odds(list.map((w, j) => j === i ? "zzz" : w).join(" ")));
  }
}

function mul(x, m, a, b, bias) {
  const n = x.length / a, y = new Float32Array(n * b);
  for (let i = 0; i < n; i++) {
    const row = i * b;
    for (let k = 0; k < a; k++) {
      const v = x[i * a + k], at = k * b;
      if (v) for (let j = 0; j < b; j++) y[row + j] += v * m[at + j];
    }
    if (bias) for (let j = 0; j < b; j++) y[row + j] += bias[j];
  }
  return y;
}
function norm(x, scale, shift, D) {
  const y = new Float32Array(x.length);
  for (let i = 0; i < x.length; i += D) {
    let mean = 0, v = 0;
    for (let k = 0; k < D; k++) mean += x[i + k];
    mean /= D;
    for (let k = 0; k < D; k++) v += (x[i + k] - mean) ** 2;
    const s = 1 / Math.sqrt(v / D + 1e-5);
    for (let k = 0; k < D; k++) y[i + k] = (x[i + k] - mean) * s * scale[k] + shift[k];
  }
  return y;
}
function add(x, y) { for (let i = 0; i < x.length; i++) x[i] += y[i]; }
function softmax(a) {
  let m = -Infinity, s = 0;
  for (const v of a) if (v > m) m = v;
  for (let i = 0; i < a.length; i++) s += a[i] = Math.exp(a[i] - m);
  for (let i = 0; i < a.length; i++) a[i] /= s;
  return a;
}
