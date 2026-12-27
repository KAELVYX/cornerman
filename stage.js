// The ring: plays the call, moves the camera, and shows what the ear is hearing.
import { Ear } from "./ear.js";
import { Coach, sentences } from "./coach.js";
import { PLAYBOOK } from "./playbook.js";

const $ = id => document.getElementById(id), body = document.body, stage = $("stage");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const get = url => fetch(url).then(r => { if (!r.ok) throw new Error(url); return r.json(); });
const [layout, call, facts] = await Promise.all([get("img/layout.json"), get("audio/call.json"), get("facts.json")]);

/* ------------------------------------------------------------ sizes and pictures */
let sink = 0, view = "", vw = 0, vh = 0, iw = 0, ih = 0, small = false;
function resize() {
  vw = stage.clientWidth; vh = stage.clientHeight;
  small = matchMedia("(max-width: 760px), (max-aspect-ratio: 19/20)").matches;
  const next = vw / vh < 0.95 ? "tall" : "wide", L = layout[next];
  if (next !== view) {
    view = next;
    $("i-set").src = `img/set-${view}.webp`; $("i-body").src = `img/body-${view}.webp`;
    for (const p of ["handL", "handR", "mic"]) {
      const [x, y, w, h] = L[p];
      Object.assign($("i-" + p).style, { left: x + "%", top: y + "%", width: w + "%", height: h + "%" });
      $("i-" + p).src = `img/${p}-${view}.webp`;
    }
  }
  iw = Math.max(vw, vh * L.ratio); ih = iw / L.ratio;
  const s = stage.style;
  s.setProperty("--iw", iw + "px"); s.setProperty("--ih", ih + "px");
  s.setProperty("--ix", (vw - iw) / 2 + "px"); s.setProperty("--iy", vh - ih + "px");
  if (small) for (const v of ["--paint", "--indent", "--lineh", "--near"]) s.removeProperty(v);
  else { // the ring posts and ropes sit at fixed places in the picture, so the words make room for them
    const top = 58 + vh * 0.034, rope = vh - ih * 0.48, post = vh - ih * 0.6246;
    sink = Math.min(vh * 0.14, Math.max(0, top + vh * 0.21 - post));
    s.setProperty("--paint", Math.min(vw * 0.138, (rope + ih * 0.02 - vh * 0.095) / 1.64, (iw * 0.389 - vw * 0.042 - 24) / 2.75) + "px");
    s.setProperty("--indent", Math.max(vw * 0.042, iw * 0.111 - (iw - vw) / 2 + 12) + "px");
    s.setProperty("--lineh", post + sink + 8 - top + "px");
  }
  if (current) fit(current);
  placeCard(); fitSaid();
}

/* ------------------------------------------------------------ camera: one spring for each direction */
const cam = { x: 0, y: 0, z: 1, vx: 0, vy: 0, vz: 0, who: "" };
function framing(who) {
  if (!who) return { x: 0, y: 0, z: 1 };
  // on a phone the camera leans in when it's your side's turn to speak
  const tall = view === "tall", z = !tall ? 1.24 : who === "R" ? 1.34 : 1.12, room = (iw * z - vw) / 2 - 4;
  const want = tall ? iw * z * 0.168 : vw * 0.155;
  return { x: Math.min(want, Math.max(0, room)) * (who === "P" ? 1 : -1), y: !tall ? sink : who === "R" ? vh * 0.055 : 0, z };
}
const layers = [...document.querySelectorAll(".set, .front, .micro")], paint = document.querySelector(".paint"), speech = $("speech");
const hands = { P: $("i-handL"), R: $("i-handR") }, micro = $("i-mic");
let swing = 0, swingV = 0, hop = { P: 0, R: 0 }, lastFrame = 0;
function frame(now) {
  const dt = Math.min(0.033, (now - lastFrame) / 1000 || 0.016); lastFrame = now;
  tick();
  const to = framing(cam.who);
  for (const [k, v] of [["x", "vx"], ["y", "vy"], ["z", "vz"]]) {
    if (calm) { cam[k] = to[k]; continue; }
    cam[v] += (62 * (to[k] - cam[k]) - 14.2 * cam[v]) * dt; cam[k] += cam[v] * dt;
  }
  const at = `translate3d(${cam.x.toFixed(2)}px,${cam.y.toFixed(2)}px,0) scale(${cam.z.toFixed(4)})`;
  for (const l of layers) l.style.transform = at;
  paint.style.transform = at;
  if (current) speech.style.transform = `translate3d(${((cam.x - framing(currentWho).x) * (small ? 0.2 : 1)).toFixed(2)}px,0,0)`;
  // each handset hops while its side is talking, like a mouth
  const t = clock.now(), loud = playing() && t < call.length ? call.loud.charCodeAt(Math.floor(t * 20)) / 9 - 48 / 9 || 0 : 0;
  const bell = playing() && t < call.ring ? 1 : 0;
  for (const who of ["P", "R"]) {
    const aim = !calm && talking === who ? loud : 0;
    hop[who] += (aim - hop[who]) * Math.min(1, dt * (aim > hop[who] ? 34 : 15));
    const h = hop[who], shake = bell && who === "P" && !calm ? Math.sin(now / 11) : 0;
    hands[who].style.transform = `translate3d(${shake * 0.35}%,${-h * 6.5 - Math.abs(shake) * 2.4}%,0) rotate(${(who === "P" ? -1 : 1) * h * 1.5 + shake * 0.7}deg)`;
  }
  // the microphone hangs on its cable, so it lags behind the camera
  if (!calm) {
    swingV += (-30 * swing - 1.7 * swingV - cam.vx * 0.011 + (bell ? Math.sin(now / 21) * 5 : 0)) * dt; swing += swingV * dt;
    const lift = body.dataset.mode === "hero" ? 0 : view === "tall" ? -100 : -26 - sink / ih * 170;
    micro.style.transform = `translate3d(0,${(lifted += (lift - lifted) * Math.min(1, dt * 5)).toFixed(2)}%,0) rotate(${swing.toFixed(3)}deg)`;
  }
  requestAnimationFrame(frame);
}
let lifted = 0;

/* ------------------------------------------------------------ sound */
const audio = new Audio("audio/call.mp3"); audio.preload = "auto";
let ctx, ding, muted = false;
function wakeSound() {
  try {
    ctx ||= new (window.AudioContext || window.webkitAudioContext)(); ctx.resume?.();
    ding || fetch("audio/bell.mp3").then(r => r.arrayBuffer()).then(b => ctx.decodeAudioData(b, d => { ding = d; }, () => {})).catch(() => {});
  } catch { /* no sound here, the call still plays */ }
}
function ring(times = 1) {
  if (muted || !ctx || !ding || document.hidden) return;
  for (let i = 0; i < times; i++) {
    const s = ctx.createBufferSource(), g = ctx.createGain();
    s.buffer = ding; g.gain.value = 0.34; s.connect(g).connect(ctx.destination); s.start(ctx.currentTime + i * 0.24);
  }
}
// the clock follows the recording when it can, and runs by itself when it can't
const clock = {
  t: 0, on: false, solo: false, mark: 0,
  now() {
    if (!this.on) return this.t;
    const p = performance.now() / 1000;
    if (this.solo) return this.t + p - this.mark;
    if (audio.currentTime !== this.heard) { this.heard = audio.currentTime; this.at = p; }
    return this.heard + Math.min(0.2, p - this.at);
  },
  async play(t = this.t) {
    this.t = t; this.on = true; this.mark = this.at = performance.now() / 1000; this.solo = false; this.heard = t;
    try { audio.currentTime = t; audio.muted = muted; await audio.play(); }
    catch { if (this.on) { this.solo = true; this.t = t; this.mark = performance.now() / 1000; } }
  },
  pause() { this.t = this.now(); this.on = false; audio.pause(); },
};
const playing = () => clock.on && body.dataset.mode === "call";

/* ------------------------------------------------------------ the model, and the call cut into sentences */
let ear, coach, speed = 0;
const beats = []; // every sentence in the call: who, words, when each starts
for (const line of call.lines) {
  let from = 0;
  line.beats = sentences(line.words).map(text => {
    const n = text.split(" ").length, b = { line, who: line.who, text, words: line.words.slice(from, from + n), t: line.t.slice(from, from + n), reads: [] };
    b.start = b.t[0][0]; b.end = b.t.at(-1)[1]; from += n;
    beats.push(b);
    return b;
  });
}
const rounds = [];
function hearBeat(b) { // what the model makes of the sentence, word by word
  while (b.reads.length < b.words.length) b.reads.push(coach.read(b.words.slice(0, b.reads.length + 1).join(" ")));
}
function study() { // find the moments it speaks up, using the model itself
  coach.reset(); rounds.length = 0;
  call.lines.forEach((line, i) => {
    if (line.who !== "P") return;
    line.beats.forEach(hearBeat);
    const reply = call.lines[i + 1];
    for (const m of coach.turn(line.beats.map(b => b.text))) {
      if (!reply?.card) continue;
      const beat = line.beats[m.at];
      Object.assign(beat, { time: beat.t[m.k][1], pull: strongest(beat.text, m.id) });
      rounds.push({ n: rounds.length + 1, id: m.id, beat, k: m.k, time: beat.time, reply, says: m.says.map(s => ({ time: line.beats[s.at].t[s.k][1], answer: s.answer })) });
      for (const s of m.says.slice(1)) Object.assign(line.beats[s.at], { time: line.beats[s.at].t[s.k][1], pull: strongest(line.beats[s.at].text, m.id) });
    }
  });
}
function strongest(text, id) { // the words that swung it
  const pull = ear.pull(text, id), order = pull.map((v, i) => [v, i]).sort((a, b) => b[0] - a[0]);
  return new Set(order.filter(([v], n) => n < 3 && v > 0.25 && v > order[0][0] * 0.4).map(([, i]) => i));
}

/* ------------------------------------------------------------ big words on the wall */
let current = null, currentWho = "", currentBeat = null, talking = "";
function fit(el) { // the largest size that fills the space
  const W = el.clientWidth, H = el.clientHeight;
  let lo = 26, hi = small ? 92 : Math.min(176, vw * 0.112);
  el.classList.add("measure"); // the words' entrance would throw the measuring off
  for (let i = 0; i < 8; i++) {
    const mid = (lo + hi) / 2;
    el.style.fontSize = mid + "px";
    if (el.scrollHeight <= H + 2 && el.scrollWidth <= W + 1) lo = mid; else hi = mid;
  }
  el.style.fontSize = lo + "px"; el.classList.remove("measure");
}
function wall(beat) {
  if (current) { const old = current; old.classList.add("gone"); setTimeout(() => old.remove(), 200); }
  current = null; currentBeat = beat;
  if (!beat) return;
  const el = document.createElement("p");
  el.className = "line " + beat.who;
  beat.words.forEach((w, i) => {
    const s = document.createElement("span"), inner = document.createElement("i");
    s.className = "w"; inner.textContent = inner.dataset.w = w; s.append(inner); el.append(s, i < beat.words.length - 1 ? " " : "");
  });
  speech.append(el); current = el; currentWho = beat.who; fit(el);
}

/* ------------------------------------------------------------ the read: the top three, climbing as words arrive */
const rowOf = {};
for (const [id, { name }] of Object.entries(PLAYBOOK)) {
  const r = document.createElement("div"), p = document.createElement("p"), a = document.createElement("span"), b = document.createElement("span");
  r.className = "row"; a.textContent = name; p.append(a, b); r.append(p); r.pct = b; $("rows").append(r); rowOf[id] = r;
}
function showRead(read, called) {
  $("read").classList.toggle("show", !!read);
  if (!read) return;
  read.ranked.forEach((r, i) => {
    const el = rowOf[r.id];
    el.classList.toggle("in", i < (!small ? 3 : vh < 720 || called ? 1 : 2)); el.classList.toggle("first", i === 0); el.classList.toggle("called", i === 0 && !!called);
    el.style.setProperty("--rank", Math.min(i, 3)); el.style.setProperty("--p", r.p.toFixed(3));
    if (i < 3) el.pct.textContent = Math.round(r.p * 100) + "%";
  });
  $("readHead").textContent = called ? "That's an objection" : "Hearing";
  if (called && read.top.id === "ready") $("readHead").textContent = "That's a yes";
  if (called && ["asks_price", "asks_proof", "who_is_this"].includes(read.top.id)) $("readHead").textContent = "That's a question";
}

/* ------------------------------------------------------------ the card */
const card = $("card");
let cardKey = "";
function fillCard(id, answer, when) {
  $("cardName").textContent = PLAYBOOK[id].name;
  $("cardWhen").textContent = when;
  $("cardSay").replaceChildren(...answer.say.split(" ").flatMap(w => { const s = document.createElement("span"); s.textContent = w; return [s, " "]; }));
  $("cardTip").textContent = answer.tip;
  card.classList.toggle("many", answer.choices > 1);
  placeCard();
}
function placeCard() { // where the card goes while the line is being said
  if (small) { const h = card.offsetHeight, top = 78; card.style.setProperty("--ty", top - (vh - 44 - h) + "px"); card.style.setProperty("--tx", "0px"); card.style.setProperty("--ts", 1); return; }
  const s = Math.min(1.34, (vw * 0.5) / card.offsetWidth, (vh * 0.5) / Math.max(1, card.offsetHeight));
  const x = vw - vw * 0.042 - card.offsetWidth / 2, y = vh - vh * 0.095 - card.offsetHeight / 2;
  card.style.setProperty("--tx", vw * 0.665 - x + "px"); card.style.setProperty("--ty", Math.max(74 + card.offsetHeight * s / 2, vh * 0.325) - y + "px"); card.style.setProperty("--ts", s);
}
function setCard(state) { card.classList.toggle("held", state === "held"); card.classList.toggle("spoken", state === "spoken"); }

/* ------------------------------------------------------------ playing the call */
let seen = { k: -1, round: null };
function tick() {
  if (body.dataset.mode !== "call" || !ear) return;
  const t = clock.now();
  if (t >= call.length - 0.05) return finish();
  // who has the floor, a breath before they speak so the camera is there first
  let line = null;
  for (const l of call.lines) if (l.start - 0.34 <= t) line = l;
  const who = !line ? "P" : line.who;
  cam.who = who;
  talking = line && t >= line.start && t <= line.end ? line.who : "";
  const round = [...rounds].reverse().find(r => r.time <= t) || null, reading = line?.card && round?.reply === line;
  // words
  let beat = null;
  if (line && !line.card) for (const b of line.beats) if (b.start - 0.08 <= t) beat = b;
  if (beat !== currentBeat) { wall(beat); seen.k = -1; }
  if (beat) {
    let k = -1;
    beat.t.forEach(([a], i) => { if (a - 0.04 <= t) k = i; });
    if (k !== seen.k) {
      [...current.children].forEach((s, i) => s.classList.toggle("on", i <= k));
      seen.k = k;
    }
    const called = beat.time !== undefined && t >= beat.time;
    [...current.children].forEach((s, i) => s.classList.toggle("hit", called && i <= k && beat.pull.has(i)));
    showRead(beat.who === "P" && k >= 0 ? beat.reads[k] : null, called);
  } else showRead(null);
  // the card, and a better line for it if more is said
  const said = round ? round.says.filter(s => s.time <= t).length - 1 : 0, key = round ? round.n + said / 10 : 0;
  if (key !== seen.round) {
    const fresh = seen.round !== null && t - (round?.says[said].time ?? t) < 0.6, forward = fresh && round && said === 0 && key > seen.round;
    seen.round = key;
    if (round) {
      fillCard(round.id, round.says[said].answer, `Called on word ${round.k + 1} of ${round.beat.words.length}`);
      if (fresh && said > 0 && !calm) $("cardSay").animate([{ transform: "rotateX(-85deg)", opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 260, easing: "cubic-bezier(.2,1.3,.4,1)" });
      $("roundNo").textContent = "Round " + round.n;
      if (forward) { ring(round.id === "ready" ? 2 : 1); jolt(); $("roundNo").classList.remove("new"); void $("roundNo").offsetWidth; $("roundNo").classList.add("new"); }
    } else $("roundNo").textContent = "";
  }
  const alive = round && t < round.reply.end + 0.35;
  setCard(!alive ? "" : reading ? "spoken" : "held");
  if (reading) {
    const lit = line.t.filter(([a]) => a - 0.05 <= t).length;
    [...$("cardSay").children].forEach((s, i) => s.classList.toggle("lit", i < lit));
  }
  const s = Math.max(0, t - call.lines[0].start);
  $("clock").textContent = `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  for (const seg of rail) seg.el.style.setProperty("--done", Math.max(0, Math.min(1, (t - seg.from) / (seg.to - seg.from))).toFixed(4));
}
function jolt() { if (!calm) { cam.vy -= 210; cam.vz += 0.7; swingV += 26; } }

let rail = [];
function buildRail() {
  const cuts = [0, ...rounds.slice(1).map(r => call.lines[call.lines.indexOf(r.beat.line)].start - 0.4), call.length];
  rail = rounds.map((r, i) => ({ from: cuts[i], to: cuts[i + 1], r }));
  $("rail").replaceChildren(...rail.map((seg, i) => {
    const li = document.createElement("li"), b = document.createElement("button");
    b.setAttribute("aria-label", `Round ${i + 1}, ${PLAYBOOK[seg.r.id].name}`); li.style.setProperty("--len", (seg.to - seg.from).toFixed(2));
    b.onclick = () => { seen.round = null; clock.play(seg.from); paused(false); };
    li.append(b); seg.el = b; return li;
  }));
}

/* ------------------------------------------------------------ modes */
function mode(m) {
  if (body.dataset.mode === m) return;
  body.dataset.mode = m;
  if (m !== "call") { clock.pause(); wall(null); talking = ""; if (m !== "spar") { showRead(null); setCard(""); } }
}
function startCall() {
  if (!ear) { wantCall = true; return; }
  wakeSound(); seen = { k: -1, round: null }; showRead(null); setCard("");
  mode("call"); paused(false); clock.play(0); scrollTo({ top: 0, behavior: "instant" });
}
function finish() {
  ring(3); jolt(); mode("result"); cam.who = "";
  $("tally").replaceChildren(...rounds.map(r => { const li = document.createElement("li"), b = document.createElement("b"), s = document.createElement("span"); b.textContent = PLAYBOOK[r.id].name; s.textContent = `heard on word ${r.k + 1} of ${r.beat.words.length}`; li.append(b, s); return li; }));
}
function startSpar() {
  wakeSound(); mode("spar"); cam.who = "P"; showRead(null); setCard(""); cardKey = ""; coach?.reset();
  scrollTo({ top: 0, behavior: "instant" }); fitSaid();
  if (!small && matchMedia("(hover: hover)").matches) $("said").focus({ preventScroll: true });
  spar();
}

/* ------------------------------------------------------------ your turn */
const said = $("said");
function fitSaid() {
  if (body.dataset.mode !== "spar") return;
  const H = said.clientHeight, text = said.value;
  if (!text) { said.style.fontSize = (small ? Math.min(54, vw * 0.135) : Math.min(112, vw * 0.078)) + "px"; return; }
  let lo = 24, hi = small ? 74 : Math.min(150, vw * 0.1);
  for (let i = 0; i < 7; i++) { const mid = (lo + hi) / 2; said.style.fontSize = mid + "px"; if (said.scrollHeight <= H + 2) lo = mid; else hi = mid; }
  said.style.fontSize = lo + "px"; said.scrollTop = 0;
}
let settle = 0, skip = 0, spoken = null;
function spar(done = false) {
  if (!ear || body.dataset.mode !== "spar") return;
  fitSaid();
  const text = said.value.trim();
  clearTimeout(settle);
  if (!text) { showRead(null); setCard(""); cardKey = ""; return; }
  // like a live call: judge each sentence, and keep the strongest thing said
  const parts = text.match(/[^.?!]+[.?!]*/g).map(s => s.trim()).filter(s => /[a-z0-9]/i.test(s));
  if (!parts.length) return;
  const reads = parts.map(s => ({ s, r: coach.read(s), n: s.split(/\s+/).length }));
  const ended = /[.?!]$/.test(text) || done;
  const calls = reads.filter((x, i) => coach.calls(x.r, i < reads.length - 1 || ended, x.n, x.s));
  const stop = calls.find(x => x.r.top.id === "stop_calling"), best = stop || calls.at(-1), shown = best || reads.at(-1);
  showRead(shown.r, !!best);
  if (best) {
    const key = best.r.top.id + "|" + best.s;
    if (best.r.top.id !== cardKey.split("|")[0]) { skip = 0; ring(1); jolt(); setCard(""); void card.offsetWidth; }
    if (key !== cardKey) { spoken = best; fillCard(best.r.top.id, coach.answer(best.r.top.id, best.s, skip), Math.round(best.r.top.p * 100) + "% sure"); }
    cardKey = key; setCard("held");
  } else { setCard(""); cardKey = ""; }
  if (!ended) settle = setTimeout(() => spar(true), 650); // a pause counts as the end of the sentence
}
said.addEventListener("input", () => { said.value = said.value.replace(/\n/g, " "); spar(); });
said.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); spar(true); said.blur(); } });
said.addEventListener("focus", () => small && stage.classList.add("kb"));
said.addEventListener("blur", () => stage.classList.remove("kb"));
$("spar").addEventListener("submit", e => e.preventDefault());
$("other").onclick = () => { if (!spoken) return; skip++; const id = spoken.r.top.id; fillCard(id, coach.answer(id, spoken.s, skip), Math.round(spoken.r.top.p * 100) + "% sure"); };

const THROWS = ["We've got a guy who does that already.", "Honestly, that's more than I pay my accountant.", "We bought something like this last year and nobody used it.", "Can you just send me something to look at?",
  "I'm about to walk into a meeting.", "Would we be stuck with you for a year?", "How do I know this isn't a scam?", "I'd want my business partner to see it first.", "Take this number off your list.",
  "She doesn't work here anymore.", "What does something like this go for?", "Who else are you doing this for?", "We're doing just fine without it.", "Okay, let's look at it. Tuesday morning?"];
let nextThrow = 0, typing = 0;
$("throw").onclick = () => {
  const text = THROWS[nextThrow++ % THROWS.length], list = text.split(" ");
  clearInterval(typing); said.blur(); said.value = ""; coach?.reset(); spar();
  let i = 0;
  typing = setInterval(() => { said.value = list.slice(0, ++i).join(" "); if (i >= list.length) clearInterval(typing); spar(i >= list.length); }, calm ? 1 : 150);
};
// speaking: the browser turns speech into text, the model takes it from there
const Listener = window.SpeechRecognition || window.webkitSpeechRecognition;
let mic = null;
if (Listener) {
  const talk = $("talk"), stopTalk = () => { mic = null; talk.textContent = "Say it out loud"; talk.classList.remove("live"); };
  talk.hidden = false;
  talk.onclick = () => {
    if (mic) { mic.stop(); return; }
    clearInterval(typing); said.value = ""; spar();
    mic = new Listener(); mic.lang = "en-US"; mic.interimResults = true; mic.continuous = false;
    talk.textContent = "Listening"; talk.classList.add("live");
    mic.onresult = e => { said.value = [...e.results].map(r => r[0].transcript).join(" ").trim(); spar(e.results[e.results.length - 1].isFinal); };
    mic.onerror = e => { if (e.error === "not-allowed" || e.error === "service-not-allowed") { said.placeholder = "The microphone is blocked here, so type it instead"; fitSaid(); } stopTalk(); };
    mic.onend = () => { spar(true); stopTalk(); };
    try { mic.start(); } catch { stopTalk(); }
  };
}

/* ------------------------------------------------------------ buttons */
let wantCall = false;
$("play").onclick = $("again").onclick = $("toCall").onclick = startCall;
$("try").onclick = $("again2").onclick = $("toTry").onclick = startSpar;
$("home").onclick = e => { e.preventDefault(); mode("hero"); cam.who = ""; showRead(null); setCard(""); scrollTo({ top: 0, behavior: calm ? "auto" : "smooth" }); };
$("sound").onclick = () => { muted = !muted; audio.muted = muted; $("sound").querySelector("span").textContent = muted ? "Sound off" : "Sound on"; $("sound").classList.toggle("off", muted); $("sound").setAttribute("aria-pressed", String(!muted)); };
function paused(is) { $("pause").classList.toggle("off", is); $("pause").querySelector("span").textContent = is ? "Resume" : "Pause"; $("pause").setAttribute("aria-label", is ? "Resume" : "Pause"); }
$("pause").onclick = () => { if (clock.on) { clock.pause(); talking = ""; paused(true); } else { clock.play(); paused(false); } };
document.addEventListener("visibilitychange", () => { if (document.hidden && playing()) $("pause").click(); });

/* ------------------------------------------------------------ below the ring */
function drawFacts() {
  const rows = [
    ["Weight", [`${(ear.size / 1e6).toFixed(1)} MB`, "downloads with the page"], [`${Math.round(facts.teacher.mb)} MB`, "far too big for a phone"]],
    ["Muscle", [`${(ear.weights / 1e6).toFixed(1)} million`, "numbers it learned"], [`${Math.round(facts.teacher.weights / 1e6)} million`, "numbers it learned"]],
    ["Record", [`${facts.ear.right} right, ${facts.ear.wrong} wrong`, `on ${facts.ear.right + facts.ear.wrong} lines it never saw`], [`${facts.teacher.right} right, ${facts.teacher.wrong} wrong`, "on the same lines"]],
    ["Speed", [speed < 1 ? "Under 1 ms" : `${speed.toFixed(1)} ms`, "a read, measured on your device just now"], [`${Math.round(facts.teacher.ms)} ms`, "a read, on a 4-core server"]],
    ["Fights out of", ["Your browser", "what you type never leaves it"], ["A data centre", "so it stayed home"]],
  ];
  $("tapeRows").replaceChildren(...rows.map(([k, a, b]) => {
    const d = document.createElement("div"), dt = document.createElement("dt"); d.className = "fact"; dt.textContent = k; d.append(dt);
    for (const [big, sub] of [a, b]) { const dd = document.createElement("dd"), s = document.createElement("small"); dd.textContent = big; s.textContent = sub; dd.append(s); d.append(dd); }
    return d;
  }));
  $("poolSize").textContent = facts.pool.toLocaleString("en-US");
  $("missList").replaceChildren(...facts.misses.map(m => {
    const li = document.createElement("li"), q = document.createElement("q"), s = document.createElement("span");
    q.textContent = m.text; s.textContent = `Heard as "${PLAYBOOK[m.heard].name}". It was "${PLAYBOOK[m.was].name}".`; li.append(q, s); return li;
  }));
}

function drawRise() { // one real line from the call, and how sure the model was after each word
  const r = rounds.find(r => r.id === "have_provider") || rounds[0], at = ear.labels.indexOf(r.id), b = r.beat;
  const list = document.createElement("ol"), said = document.createElement("div"), cap = document.createElement("figcaption");
  said.className = "said"; said.setAttribute("aria-hidden", "true");
  b.words.forEach((w, i) => {
    const p = b.reads[i].ranked.find(x => x.id === r.id).p, li = document.createElement("li"), bar = document.createElement("i"), s = document.createElement("span");
    li.setAttribute("aria-label", `${w} ${Math.round(p * 100)}%`); li.style.setProperty("--p", p.toFixed(3)); li.classList.toggle("over", i >= r.k); li.append(bar); list.append(li); s.textContent = w; said.append(s);
  });
  cap.textContent = `How sure it was of "${PLAYBOOK[r.id].name}" after each word. Past the dashed line it speaks up.`;
  $("rise").replaceChildren(list, said, cap);
}

addEventListener("resize", resize);
resize(); requestAnimationFrame(frame);
document.fonts?.ready.then(resize);
try {
  ear = await Ear.load(); coach = new Coach(ear);
  const a = performance.now(); let n = 0;
  for (; n < 40; n++) ear.hear("we already have someone who does that for us");
  speed = (performance.now() - a) / n;
  study(); buildRail(); drawFacts(); drawRise();
  $("ready").textContent = "About a minute, with sound";
  if (wantCall) startCall(); else spar();
} catch (e) {
  console.error(e);
  $("ready").textContent = "The model didn't load. Check your connection and reload the page.";
}
window.cornerman = { clock, rounds, beats, coach, startCall, startSpar, get ear() { return ear; } };
