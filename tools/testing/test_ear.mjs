// The note finder of "Hear a real piano" (theme/assets/dr-ear.js) against GENERATED piano-like tones. No real piano was recorded.
//   node tools/testing/test_ear.mjs [--detail]
// Each tone has stretched overtones that die at their own speed, two or three slightly detuned strings, a hammer knock, room echo and
// background noise. The old note keeps ringing when the next one starts (as with a pedal), which is what a real melody does.
import fs from 'node:fs'; import vm from 'node:vm';
globalThis.window = undefined;
vm.runInThisContext(fs.readFileSync(new URL('../../theme/assets/dr-ear.js', import.meta.url), 'utf8'));
const Ear = globalThis.DR.Ear, SR = 48000, detail = process.argv.includes('--detail');
let seed = +(process.argv.find(a => a > 0 && a < 1e6) || 7); const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
function tone(out, at, m, vel, len) {
  const f0 = 440 * 2 ** ((m - 69) / 12) * 2 ** ((rnd() - .5) * 16 / 1200), B = 2 ** ((m - 88) / 12) * .0025 + .00012, strings = m < 45 ? 2 : 3, tilt = .95 + rnd() * .5 - vel * .35, body = Math.max(.35, 3 * 2 ** (-(m - 48) / 20));
  const n0 = Math.round(at * SR), n = Math.min(out.length - n0, Math.round(len * SR));
  for (let h = 1; h <= 14; h++) {
    const f = h * f0 * Math.sqrt(1 + B * h * h); if (f > 9000) break;
    // low strings radiate their first overtone badly; the hammer spot weakens every 8th one
    let a = h ** -tilt * (.6 + .8 * rnd()) * (h % 8 ? 1 : .25); if (h === 1 && m < 48) a *= .12 + (m - 33) / 15 * .5;
    const tau = body / (1 + .35 * (h - 1));
    for (let s = 0; s < strings; s++) { const df = f * 2 ** ((s - 1) * 1.1 / 1200), ph = rnd() * 6.28; for (let i = 0; i < n; i++) { const t = i / SR; out[n0 + i] += .12 * vel * a / strings * Math.sin(6.28318 * df * t + ph) * Math.exp(-t / tau) * Math.min(1, t / .003) * Math.min(1, (n - i) / 4800); } }   // the damper takes a tenth of a second
  }
  for (let i = 0; i < Math.min(n, 1200); i++) out[n0 + i] += .02 * vel * (rnd() - .5) * Math.exp(-i / 300);
}
function room(x, amount, noise) {
  const y = new Float32Array(x);
  for (const [d, g] of [[.011, .5], [.019, .42], [.031, .36], [.047, .3], [.071, .24], [.103, .18], [.149, .12], [.211, .08], [.307, .05]]) { const k = Math.round(d * SR); for (let i = k; i < y.length; i++) y[i] += amount * g * x[i - k]; }
  let p = 0; for (let i = 0; i < y.length; i++) { p = .97 * p + .03 * (rnd() - .5); y[i] += noise * (p * 8 + (rnd() - .5) * .35); } return y;
}
function run(notes, gap, vel, amount, noise, hold) {
  const x = new Float32Array(Math.round((notes.length * gap + 1.2) * SR)); notes.forEach((g, i) => [].concat(g).forEach(m => tone(x, .5 + i * gap, m, typeof vel === 'function' ? vel(i) : vel, hold)));
  const y = room(x, amount, noise), det = Ear.Detector(SR), got = []; for (let i = 0; i + Ear.HOP <= y.length; i += Ear.HOP) got.push(...det.push(y.subarray(i, i + Ear.HOP)));
  return got;
}
function score(notes, gap, got) {
  let right = 0, octave = 0, wrong = 0, missed = 0, lag = []; const used = new Set();
  notes.forEach((m, i) => { const t = .5 + i * gap, k = got.findIndex((g, j) => !used.has(j) && Math.abs(g.at - t) < .09); if (k < 0) { missed++; return; } used.add(k); lag.push(got[k].at - t); (globalThis.SS ||= []).push([got[k].s, got[k].tonal, got[k].m === m]); if (got[k].m === m) right++; else if ((got[k].m - m) % 12 === 0) octave++; else wrong++; });
  return { right, octave, wrong, missed, extra: got.length - used.size, lag };
}
const regs = { 'very low (A1 to B2)': [33, 47], 'low (C3 to B3)': [48, 59], 'middle (C4 to B4)': [60, 71], 'high (C5 to B5)': [72, 83], 'very high (C6 to C7)': [84, 96] };
const rooms = { 'quiet room': [.0, .0006], 'living room': [.5, .0025], 'echoing, noisy': [1, .008] };
let sum = { right: 0, octave: 0, wrong: 0, missed: 0, extra: 0, n: 0 }, lags = [], playing = { right: 0, n: 0, bad: 0 };
for (const [rn, [a, b]] of Object.entries(regs)) for (const [wn, [am, no]] of Object.entries(rooms)) {
  const notes = []; let m = a + Math.floor(rnd() * (b - a)); for (let i = 0; i < 40; i++) { let n; do n = a + Math.floor(rnd() * (b - a + 1)); while (n === m && rnd() < .8); m = n; notes.push(m); }
  const r = score(notes, .42, run(notes, .42, () => .35 + .65 * rnd(), am, no, 1.1));
  console.log(`${rn.padEnd(22)} ${wn.padEnd(15)} right ${r.right}/40  octave off ${r.octave}  wrong ${r.wrong}  missed ${r.missed}  extra ${r.extra}`);
  for (const k of ['right', 'octave', 'wrong', 'missed', 'extra']) sum[k] += r[k]; sum.n += 40; lags.push(...r.lag);
  if (a >= 48 && b <= 83) { playing.right += r.right + r.octave; playing.n += 40; playing.bad += r.wrong + r.extra; }
}
const med = a => a.sort((x, y) => x - y)[a.length >> 1];
console.log(`all: right ${sum.right}/${sum.n} (${(100 * sum.right / sum.n).toFixed(1)}%), octave off ${sum.octave}, wrong ${sum.wrong}, missed ${sum.missed}, extra ${sum.extra}`);
console.log(`C3 to B5, any octave counts (how the game scores): ${(100 * playing.right / playing.n).toFixed(1)}%, wrong or extra notes ${playing.bad}`);
console.log(`hammer to mark: ${(1000 * med(lags)).toFixed(0)} ms, then ${Ear.Detector(SR).lagMs.toFixed(0)} ms until the note is known (both taken off the timing)`);
// fast playing: eight notes a second
{ const notes = Array.from({ length: 40 }, () => 60 + Math.floor(rnd() * 20)), r = score(notes, .16, run(notes, .16, .7, .5, .0025, .3)); console.log(`fast, six notes a second: right ${r.right}/40, octave ${r.octave}, wrong ${r.wrong}, missed ${r.missed}, extra ${r.extra}`); sum.fast = r.right; }
// silence, talking-like noise bursts, knocks
{ const x = new Float32Array(SR * 6); for (let k = 0; k < 8; k++) for (let i = 0; i < 9000; i++) x[Math.round((.5 + k * .6) * SR) + i] += .08 * (rnd() - .5) * Math.exp(-i / 2500); const d = Ear.Detector(SR); let c = 0; for (let i = 0; i + Ear.HOP <= x.length; i += Ear.HOP) for (const g of d.push(x.subarray(i, i + Ear.HOP))) { c++; if (detail) console.log('knock', g.s.toFixed(2), g.tonal.toFixed(2)); } console.log('8 knocks without a tone: ' + c + ' heard as notes'); sum.knock = c; }
if (detail) { const q = globalThis.SS.map(v => v[0]).sort((a, b) => a - b); console.log('certainty of right notes: 1% ' + q[q.length / 100 | 0].toFixed(2) + ', 5% ' + q[q.length / 20 | 0].toFixed(2) + ', half ' + q[q.length >> 1].toFixed(2)); const z = globalThis.SS.map(v => v[1]).sort((a, b) => a - b); console.log('lines: 1% ' + z[z.length / 100 | 0].toFixed(2) + ', 5% ' + z[z.length / 20 | 0].toFixed(2)); }
// chords: measured so that the app can say honestly why they aren't scored by microphone
{ const chs = []; for (let i = 0; i < 40; i++) { const r = 48 + Math.floor(rnd() * 20); chs.push(rnd() < .5 ? [r, r + 4, r + 7] : [r, r + 7]); } const got = run(chs, .5, .7, .5, .0025, .6); let one = 0, none = 0, ghost = 0; chs.forEach((c, i) => { const h = got.filter(g => Math.abs(g.at - .5 - i * .5) < .1); if (!h.length) none++; else if (c.some(m => (m - h[0].m) % 12 === 0)) one++; else ghost++; });
  console.log(`40 chords: one of its notes named ${one}, a note that was not played ${ghost}, nothing ${none}; all notes 0. So chords are not scored by microphone.`); }
const good = playing.right / playing.n >= .97 && sum.right / sum.n >= .9; console.log(good ? 'EAR OK' : 'EAR TOO WEAK'); process.exitCode = good ? 0 : 1;
