// Turns what the ear hears into a decision: is this an objection yet, and what's the line?
import { PLAYBOOK } from "./playbook.js";

const NUMBERS = "one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty sixty seventy eighty ninety hundred".split(" ");
const numbers = text => (text.toLowerCase().match(/[a-z]+|\d+/g) || []).filter(w => NUMBERS.includes(w) || /^\d+$/.test(w));
const WHEN = /\b((?:next |this )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|tomorrow|today)\b(?:\s+(morning|afternoon|evening))?(?:\s+(?:at|around|after)\s+([a-z0-9:]+(?:\s*(?:am|pm|thirty|fifteen))?))?/i;

/** Cut a list of words into sentences. A lone "Hmm." stays with what follows. */
export function sentences(list) {
  const out = [];
  let from = 0;
  list.forEach((w, i) => {
    if (i < list.length - 1 && (!/[.?!]$/.test(w) || i === from)) return;
    out.push(list.slice(from, i + 1).join(" "));
    from = i + 1;
  });
  return out;
}

export class Coach {
  constructor(ear) {
    this.ear = ear;
    this.vectors = new Map(); // line -> its examples, as the model sees them
    this.reset();
  }
  reset() { this.facts = {}; this.asked = ""; this.next = ""; this.last = ""; }

  /** The three strongest reads of what's been said so far, best first. */
  read(text) {
    const { p, v } = this.ear.hear(text);
    const ranked = this.ear.labels.map((id, i) => ({ id, name: PLAYBOOK[id].name, p: p[i] })).sort((a, b) => b.p - a.p);
    return { ranked, top: ranked[0], v };
  }

  /** Sure enough to speak up? Stricter while the sentence is still going. */
  calls(read, finished, count, text = "") {
    const { id, p } = read.top;
    if (id === "chat") return false;
    if (this.asked && count < 5 && numbers(text).length) return false; // "More than ninety" answers our question, it isn't an objection
    return finished ? p > 0.42 : count > 2 && p > 0.8;
  }

  /**
   * Work through everything said in one turn, a sentence at a time and a word at a time.
   * Returns the moments worth acting on: a new objection, or a better line for the same one.
   * If it's the objection the seller just answered, it stays quiet.
   */
  turn(sentences) {
    const moments = [];
    this.next = "";
    sentences.forEach((s, at) => {
      const list = s.split(" "), reads = list.map((_, i) => this.read(list.slice(0, i + 1).join(" ")));
      const k = reads.findIndex((r, i) => this.calls(r, i === list.length - 1, i + 1, list.slice(0, i + 1).join(" ")));
      if (k < 0) { this.note(s); return; }
      const id = reads[k].top.id, before = moments.at(-1);
      if (!before && id === this.last) { this.note(s); return; }
      const answer = this.answer(id, s);
      if (before?.id !== id) moments.push({ id, at, k, n: list.length, p: reads[k].top.p, says: [{ at, k, answer }] });
      else if (before.says.at(-1).answer.say !== answer.say) before.says.push({ at, k, answer });
    });
    if (moments.length) this.last = moments.at(-1).id;
    this.asked = this.next; // what the seller is about to ask, so the reply can be read in context
    return moments;
  }

  /** Pick the line whose examples sit closest to what was said, both in kind and in subject. */
  answer(id, text, skip = 0) {
    this.note(text);
    const when = this.when(text), place = t => ({ v: this.ear.hear(t.replace(/\?/g, "")).v, g: this.ear.gist(t) }), here = place(text);
    const scored = PLAYBOOK[id].lines.filter(l => !l.needs || when).map(line => {
      if (!this.vectors.has(line)) this.vectors.set(line, line.hear.map(place));
      return { line, s: Math.max(...this.vectors.get(line).map(u => cosine(u.v, here.v) + cosine(u.g, here.g))) + (line.needs ? 1 : 0) };
    }).sort((a, b) => b.s - a.s);
    if (!scored.length) return null;
    const say = this.fill(scored[skip % scored.length].line.say, when);
    this.next = /how many hours/i.test(say) ? "hours" : /how many|what do.* cost/i.test(say) ? "number" : "";
    return { say, tip: PLAYBOOK[id].tip, stop: !!PLAYBOOK[id].stop, choices: scored.length };
  }

  /** Remember numbers that answer the question we just asked. */
  note(text) {
    const near = text.toLowerCase().match(/([a-z]+|\d+)[- ]?(?:hours?|hrs?)\b/);
    const n = near ? numbers(near[1])[0] : this.asked === "hours" ? numbers(text).pop() : "";
    if (n) this.facts.hours = n;
  }
  when(text) {
    const m = text.replace(/[.,!?]/g, "").match(WHEN);
    if (!m) return "";
    const day = m[1].toLowerCase().replace(/(monday|tuesday|wednesday|thursday|friday|saturday|sunday)/, d => d[0].toUpperCase() + d.slice(1));
    const s = day + (m[2] ? " " + m[2].toLowerCase() : "") + (m[3] && !/^(the|my|this|that|work)/.test(m[3]) ? " at " + m[3].toLowerCase() : "");
    return s[0].toUpperCase() + s.slice(1);
  }
  fill(say, when) {
    const h = this.facts.hours, many = h && h !== "one" && h !== "1";
    return say.replace("{WHEN}", when).replace(/\{([^|}]+)\|([^}]+)\}/g, (_, a, b) => (many ? b.replace("HOURS", h) : a));
  }
}

function cosine(a, b) {
  let s = 0, x = 0, y = 0;
  for (let i = 0; i < a.length; i++) { s += a[i] * b[i]; x += a[i] ** 2; y += b[i] ** 2; }
  return s / (Math.sqrt(x * y) || 1);
}
