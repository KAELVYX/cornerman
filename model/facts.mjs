// node model/facts.mjs <teacher right> <teacher ms>  - measures the browser model and writes the numbers the page shows.
import { readFileSync, writeFileSync } from "node:fs";
import { Ear } from "../ear.js";
const read = f => readFileSync(new URL("../" + f, import.meta.url)), bin = read("ear.bin");
const ear = new Ear(JSON.parse(read("ear.json")), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength));
let was = "", right = 0, total = 0;
const wrong = [];
for (const line of read("model/lines_test.txt").toString().split("\n")) {
  if (line.startsWith("# ")) { was = line.slice(2); continue; }
  if (!line) continue;
  const { p } = ear.hear(line), i = p.indexOf(Math.max(...p));
  total++;
  if (ear.labels[i] === was) right++; else wrong.push({ text: line, heard: ear.labels[i], was, p: p[i] });
}
// the ones it was most sure about, one per true label, so the list isn't flattering
const seen = new Set(), misses = wrong.sort((a, b) => b.p - a.p).filter(m => !seen.has(m.was) && seen.add(m.was)).slice(0, 5).map(m => ({ ...m, p: +m.p.toFixed(2) }));
const [, , tRight, tMs] = process.argv;
writeFileSync(new URL("../facts.json", import.meta.url), JSON.stringify({ ear: { right, wrong: total - right }, teacher: { right: +tRight, wrong: total - tRight, ms: +tMs, weights: 95715087, mb: 383 }, pool: 56455, misses }, null, 1));
console.log(right, "of", total, misses);
