// node check.mjs  - proves the browser model matches Python, scores it, and plays the whole call.
import { readFileSync } from "node:fs";
import { Ear } from "./ear.js";
import { Coach, sentences } from "./coach.js";
import { PLAYBOOK } from "./playbook.js";

const read = f => readFileSync(new URL(f, import.meta.url));
const bin = read("ear.bin"), ear = new Ear(JSON.parse(read("ear.json")), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength));
let bad = 0;
const ok = (pass, what) => { console.log((pass ? "ok    " : "FAIL  ") + what); if (!pass) bad++; };

// 1. same answers as Python
let gap = 0;
for (const { text, p } of JSON.parse(read("model/probe.json"))) ear.hear(text).p.forEach((v, i) => { gap = Math.max(gap, Math.abs(v - p[i])); });
ok(gap < 0.06, `matches the full-precision Python model (largest gap ${gap.toFixed(4)}, from 8-bit weights)`);

// 2. the record on lines it never trained on
let label = "", right = 0, total = 0;
const misses = [], per = {};
for (const line of read("model/lines_test.txt").toString().split("\n")) {
  if (line.startsWith("# ")) { label = line.slice(2); continue; }
  if (!line) continue;
  const { p } = ear.hear(line), i = p.indexOf(Math.max(...p)), heard = ear.labels[i];
  total++; per[label] ??= [0, 0]; per[label][1]++;
  if (heard === label) { right++; per[label][0]++; } else misses.push({ text: line, heard, was: label, p: p[i] });
}
ok(right / total > 0.8, `test lines: ${right} right, ${total - right} wrong (${(100 * right / total).toFixed(1)}%)`);
const t0 = performance.now();
for (let i = 0; i < 300; i++) ear.hear("we already have someone who does that for us");
console.log(`      ${((performance.now() - t0) / 300).toFixed(2)} ms a read, ${(bin.length / 1e6).toFixed(2)} MB`);

// 3. the call: every objection is caught, and the card ends on the line the seller says
const call = JSON.parse(read("audio/call.json")), coach = new Coach(ear);
call.lines.forEach((line, i) => {
  if (line.who !== "P") return;
  const said = line.words.join(" "), next = call.lines[i + 1], found = coach.turn(sentences(line.words));
  const seen = found.map(m => `${m.id}, word ${m.k + 1} of ${m.n}, ${(100 * m.p).toFixed(0)}%`).join(" then ") || "quiet";
  if (!next?.card) return ok(!found.length, `stays quiet on "${said}" (${seen})`);
  const says = found.at(-1)?.says.at(-1).answer.say;
  ok(found.length === 1 && says === next.words.join(" "), `"${said}" -> ${seen}${says === next.words.join(" ") ? "" : `\n        card ends on "${says}"`}`);
});

// 4. rules that matter
const say = (id, text) => new Coach(ear).answer(id, text).say;
ok(PLAYBOOK.stop_calling.lines.length === 1 && !/\?/.test(PLAYBOOK.stop_calling.lines[0].say), "never pitches after 'stop calling'");
for (const s of ["Stop calling me", "Take me off your list", "Do not call this number again", "Remove my number please"]) ok(coach.read(s).top.id === "stop_calling", `hears "${s}" as stop calling`);
for (const s of ["Nice weather today", "My dog is sleeping", "asdf qwer", "What a day", "I had pasta for lunch"]) { const r = coach.read(s); ok(!coach.calls(r, true, 9), `stays quiet on "${s}" (${r.top.id} ${(100 * r.top.p).toFixed(0)}%)`); }
ok(say("ready", "Okay, let's look at it. Tuesday morning?").startsWith("Tuesday morning it is"), "repeats back the day they gave");
for (const [id, { lines }] of Object.entries(PLAYBOOK)) for (const l of lines) for (const h of l.hear) {
  const got = coach.read(h).top.id;
  if (got !== id) console.log(`note  playbook example "${h}" is heard as ${got}, not ${id}`);
}
if (process.argv.includes("--misses")) { console.log(Object.entries(per).map(([k, [a, b]]) => `${k} ${a}/${b}`).join("  ")); misses.sort((a, b) => b.p - a.p).forEach(m => console.log(`${(100 * m.p).toFixed(0)}%  "${m.text}"  heard ${m.heard}, was ${m.was}`)); }
console.log(bad ? `\n${bad} failed` : "\nAll good");
process.exit(bad ? 1 : 0);
