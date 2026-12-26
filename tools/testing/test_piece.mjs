// "Bring your piece" (theme/assets/dr-piece.js): real MIDI and MusicXML bytes built here, plus files that try to cause trouble.
//   node tools/testing/test_piece.mjs
import fs from 'node:fs'; import vm from 'node:vm'; import zlib from 'node:zlib';
globalThis.window = undefined;
for (const f of ['dr-music.js', 'dr-piece.js']) vm.runInThisContext(fs.readFileSync(new URL('../../theme/assets/' + f, import.meta.url), 'utf8'));
const { Piece: P, Music: M } = globalThis.DR; let bad = 0;
const ok = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) bad++; };
const fails = async (b, re, m) => { try { await P.bytes(b, 'x.mid'); ok(false, m + ' (was accepted)'); } catch (e) { ok(e.plain && re.test(e.message), m + ': ' + e.message); } };
const enc = s => new TextEncoder().encode(s), B = (...a) => Uint8Array.from(a.flat(9));
const vl = n => { const o = [n & 127]; while (n >>= 7) o.unshift(n & 127 | 128); return o; }, u32 = n => [n >>> 24, n >> 16 & 255, n >> 8 & 255, n & 255];
const trk = ev => { const d = [...ev.flat(9), 0, 0xff, 0x2f, 0]; return [...enc('MTrk'), ...u32(d.length), ...d]; }, mid = (...t) => B([...enc('MThd')], u32(6), 0, 1, 0, t.length, 0, 96, t);
const seq = (list, ch = 0) => { const e = []; list.forEach(([m, t, d]) => { [].concat(m).forEach(x => { e.push([t * 96, 0x90 | ch, x, 80], [(t + d) * 96, 0x80 | ch, x, 0]); }); }); e.sort((a, b) => a[0] - b[0] || a[1] - b[1]); let at = 0; return e.map(([t, s, m, v]) => { const o = [...vl(t - at), s, m, v]; at = t; return o; }); };
const right = seq([[[60, 64], 0, 1], [62, 1, .5], [64, 1.5, .5], [65, 2, 1], [67, 4, 2]]), left = seq([[48, 0, 2], [43, 2, 2], [[48, 55], 4, 2]]);
let r = JSON.parse(await P.bytes(mid(trk([[0, 0xff, 0x51, 3, 7, 0xa1, 0x20], [0, 0xff, 0x58, 4, 3, 2, 24, 8]]), trk(left), trk(right)), 'little_march.mid'));
ok(r.title === 'little march' && r.parts.length === 2 && r.right === 1 && r.left === 0, 'MIDI: two tracks, the higher one is the right hand');
let h = JSON.parse(P.hands(1, 0)); const T = l => P.text(l, h.bar, h.pickup);
ok(h.bpm === 120 && h.bar === 3, 'tempo and time signature read');
ok(T(h.r) === 'C4+E4 D4:0.5 E4:0.5 F4 | r G4:2', 'right hand with a chord: ' + T(h.r));
ok(T(h.l) === 'C3:2 G2 | r C3+G3:2', 'left hand, a note over the bar line stops at the line: ' + T(h.l));
ok(JSON.stringify(P.fromText(T(h.r))) === JSON.stringify([[1, [60, 64]], [.5, [62]], [.5, [64]], [1, [65]], [1, []], [2, [67]]]), 'text -> notes -> the same notes');
ok(M.parseSeq(T(h.r)) && M.parseSeq(T(h.l)), 'the game reads it');
r = JSON.parse(await P.bytes(mid(trk(seq([[[48, 72], 0, 1], [[50, 74], 1, 1], [[52, 76], 2, 2]]))), 'one.mid'));
ok(r.left === 'split', 'one part over the whole keyboard: offers to cut at middle C'); h = JSON.parse(P.hands(0, 'split')); ok(h.r.length === 3 && h.l.length === 3 && h.notes.length === 1, 'cut at middle C, and it says so');
ok(P.problems([[1, [36, 40, 43, 48, 52, 55]], [1, [48, 64]], [1, [60]]], 'left', 4, 0).length === 2, 'six notes at once and a tenth are refused, with bar and hand');
ok(P.problems(Array.from({ length: 800 }, () => [.5, [60]]), 'right', 4, 0).length === 1, 'too long is refused');
const note = (s, o, d, x = '') => `<note>${x.includes('chord') ? '<chord/>' : ''}<pitch><step>${s}</step><octave>${o}</octave></pitch><duration>${d}</duration>${x.replace('chord', '')}</note>`;
const xml = body => `<?xml version="1.0"?><!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd"><score-partwise><work><work-title>Two &amp; Two</work-title></work><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1">${body}</part></score-partwise>`;
const piano = xml(`<measure number="0"><attributes><divisions>2</divisions><time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves></attributes><sound tempo="84"/>${note('G', 4, 2, '<staff>1</staff>')}</measure><measure number="1">${note('C', 5, 4, '<tie type="start"/><staff>1</staff>')}${note('E', 5, 4, '<staff>1</staff>')}<backup><duration>8</duration></backup>${note('C', 3, 8, '<staff>2</staff>')}${note('G', 3, 8, 'chord<staff>2</staff>')}</measure><measure number="2">${note('C', 5, 8, '<staff>1</staff>')}<backup><duration>8</duration></backup>${note('F', 2, 8, '<staff>2</staff>')}</measure>`);
r = JSON.parse(await P.bytes(enc(piano), 'x.musicxml')); h = JSON.parse(P.hands(r.right, r.left));
ok(r.title === 'Two & Two' && r.parts[0].name === 'Piano, upper staff' && h.bpm === 84, 'MusicXML: title, two staves, tempo');
ok(h.pickup === 1 && T(h.r) === 'G4 | C5:2 E5:2 | C5:4' && T(h.l) === 'r | C3+G3:4 | F2:4', 'pickup bar kept, both hands line up: ' + T(h.r) + '  //  ' + T(h.l));
{ // the same score zipped (.mxl)
  const data = zlib.deflateRawSync(enc(piano)), name = enc('score.xml'), le = (n, k) => Array.from({ length: k }, (_, i) => n >>> 8 * i & 255), loc = B(le(0x04034b50, 4), 20, 0, 0, 0, 8, 0, le(0, 8), le(data.length, 4), le(enc(piano).length, 4), le(name.length, 2), 0, 0, [...name], [...data]);
  const cen = B(le(0x02014b50, 4), 20, 0, 20, 0, 0, 0, 8, 0, le(0, 8), le(data.length, 4), le(enc(piano).length, 4), le(name.length, 2), le(0, 12), le(0, 4), [...name]), eocd = B(le(0x06054b50, 4), 0, 0, 0, 0, 1, 0, 1, 0, le(cen.length, 4), le(loc.length, 4), 0, 0);
  r = JSON.parse(await P.bytes(B([...loc], [...cen], [...eocd]), 'x.mxl')); ok(r.parts.length === 2, '.mxl opens');
  const bomb = zlib.deflateRawSync(Buffer.alloc(9e6, 32)), l2 = B(le(0x04034b50, 4), 20, 0, 0, 0, 8, 0, le(0, 8), le(bomb.length, 4), le(9e6, 4), le(name.length, 2), 0, 0, [...name], [...bomb]), c2 = B(le(0x02014b50, 4), 20, 0, 20, 0, 0, 0, 8, 0, le(0, 8), le(bomb.length, 4), le(9e6, 4), le(name.length, 2), le(0, 12), le(0, 4), [...name]);
  await fails(B([...l2], [...c2], le(0x06054b50, 4), 0, 0, 0, 0, 1, 0, 1, 0, le(c2.length, 4), le(l2.length, 4), 0, 0), /too large/, 'a zip that grows is stopped');
}
await fails(enc('<!DOCTYPE a [<!ENTITY x "y">]><score-partwise/>'), /entities/, 'XML entities refused');
await fails(enc('<score-partwise><part>'), /valid/, 'broken XML refused'); await fails(enc('hello'), /not a MusicXML|valid/, 'plain text refused');
await fails(enc('%PDF-1.7 ....'), /PDF or a picture/, 'a PDF is refused honestly'); await fails(mid(trk(right)).slice(0, 40), /./, 'a cut MIDI file is refused');
await fails(B([...enc('MThd')], u32(6), 0, 1, 0, 1, 0xe7, 40), /film frames/, 'SMPTE time refused');
ok(JSON.parse(await P.open({ size: 2e6 })).error.includes('1 MB'), 'over 1 MB is refused before it is read');
console.log(bad ? bad + ' FAILED' : 'ALL OK'); process.exitCode = bad ? 1 : 0;
