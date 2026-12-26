/* dr-piece.js: "Bring your piece" (DR.Piece, DR.PieceEditor). A MIDI or MusicXML file is read here, in the browser: the file itself
   never leaves it, only the notes do, as text, when the player saves.
   DR.Piece.open(file)           -> Promise(JSON {title, parts: [{name, count, lo, hi, avg}], right, left} or {error})
   DR.Piece.hands(right, left)   -> JSON {r: [[beats, [midi...]]...], l: [...], bpm, bar, pickup, notes: [what was changed]}. left: a part
                                    number, -1 = no left hand, "split" = one part cut at middle C
   DR.Piece.text(line, bar, pickup) -> the app's own small format ("C4 D4:2 | C4+E4:4"); DR.Piece.fromText(seq) -> [[beats, notes]...]
   DR.PieceEditor(host, {r, l, bpm, bar, pickup, onChange}) -> {data(), problems(), destroy(), stop()}
   Every file is untrusted: a size limit before reading, a limit on what a zip may grow to, no XML entities, numbers checked. */
(function (root) {
  'use strict';
  var DR = root.DR = root.DR || {}, M = DR.Music, P = DR.Piece = { parts: [], title: '' };
  var MAX_FILE = 1000000, MAX_XML = 8000000, MAX_NOTES = 700, MAX_BEATS = 480, GRID = 24;
  var NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'G#', 'A', 'Bb', 'B'];
  P.MAX_CHORD = 5; P.MAX_SPAN = 14;
  function Bad(text) { var e = new Error(text); e.plain = true; return e; }
  function clean(s, n) { return String(s || '').replace(/[\u0000-\u001f<>]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n); }
  function q(x) { return Math.round(x * GRID) / GRID; }
  function r4(v) { return Math.round(v * 10000) / 10000; }

  // ------------------------------------------------------------------ MIDI
  P.midi = function (B) {
    var p = 0;
    function u8() { if (p >= B.length) throw Bad('This MIDI file ends in the middle.'); return B[p++]; }
    function u16() { return u8() << 8 | u8(); }
    function u32() { return u16() * 65536 + u16(); }
    function tag() { return String.fromCharCode(u8(), u8(), u8(), u8()); }
    function vlq() { var v = 0, n = 0, b; do { b = u8(); v = v * 128 + (b & 127); if (++n > 4) throw Bad('This MIDI file is damaged.'); } while (b & 128); return v; }
    if (tag() !== 'MThd') throw Bad('This is not a MIDI file.');
    var hl = u32(), at = p; u16(); var tracks = Math.min(64, u16()), div = u16(); p = at + hl;
    if (div & 0x8000 || !div) throw Bad('This MIDI file counts in film frames, not beats. Export it again from a music program.');
    var tempo = 0, tempos = 0, bar = 0, bars = 0, out = [], title = '', events = 0;
    for (var tr = 0; tr < tracks && p + 8 <= B.length; tr++) {
      var id = tag(), len = u32(), end = Math.min(B.length, p + len);
      if (id !== 'MTrk') { p = end; tr--; if (len === 0) break; continue; }
      var tick = 0, run = 0, name = '', on = {}, chans = {}, done = false;
      while (p < end && !done) {
        if (++events > 400000) throw Bad('This MIDI file has too many events.');
        tick += vlq(); var st = u8();
        if (st < 0x80) { if (!run) throw Bad('This MIDI file is damaged.'); p--; st = run; } else if (st < 0xf0) run = st;
        var hi = st & 0xf0, ch = st & 15;
        if (st === 0xff) {
          var type = u8(), n = vlq(), s = p; p += n; if (p > end) throw Bad('This MIDI file is damaged.');
          var text = ''; if (type === 3 && n < 200) for (var i = s; i < s + n; i++) text += String.fromCharCode(B[i]);
          if (type === 3) { name = name || clean(text, 40); if (!title && tr === 0) title = clean(text, 60); }
          else if (type === 0x51 && n === 3) { if (!tempo) tempo = 60000000 / ((B[s] << 16 | B[s + 1] << 8 | B[s + 2]) || 500000); tempos++; }
          else if (type === 0x58 && n >= 2) { if (!bar && B[s]) bar = B[s] * 4 / Math.pow(2, Math.min(6, B[s + 1])); bars++; }
          else if (type === 0x2f) done = true;
        } else if (st === 0xf0 || st === 0xf7) p += vlq();
        else if (hi === 0xc0 || hi === 0xd0) u8();
        else {
          var a = u8(), v = u8(), k = ch + ':' + a;
          if (hi === 0x90 && v > 0) { if (on[k]) on[k].t1 = tick; (chans[ch] = chans[ch] || []).push(on[k] = { m: a, t0: tick, t1: 0 }); }
          else if ((hi === 0x80 || hi === 0x90) && on[k]) { on[k].t1 = tick; delete on[k]; }
        }
      }
      p = end;
      Object.keys(chans).forEach(function (c) {
        if (+c === 9) return;   // drums
        var many = Object.keys(chans).length > 1, list = chans[c].filter(function (x) { return x.t1 > x.t0; });
        list.forEach(function (x) { x.t0 /= div; x.t1 /= div; });
        if (list.length > 1) out.push({ name: (name || 'Track ' + (tr + 1)) + (many ? ', channel ' + (+c + 1) : ''), list: list });
      });
    }
    var said = [];
    if (tempos > 1) said.push('The tempo changes in the file; the app keeps the first one.');
    if (bars > 1) said.push('The time signature changes in the file; the bars follow the first one.');
    return { title: title, parts: out, bpm: tempo || 100, bar: bar || 4, pickup: 0, said: said };
  };

  // ------------------------------------------------------------------ MusicXML: a small reader of our own (no entities, nothing is loaded)
  P.xml = function (text) {
    if (text.length > MAX_XML) throw Bad('This file is too large.');
    if (/<!ENTITY/i.test(text)) throw Bad('This file has XML entities, which Doremi Road does not read. Export it again from your music program.');
    text = text.replace(/<!--[\s\S]*?-->/g, '').replace(/<\?[\s\S]*?\?>/g, '').replace(/<!DOCTYPE[^>\[]*(\[[^\]]*\])?[^>]*>/i, '');
    var re = /<(\/?)([A-Za-z][\w:.-]*)((?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|'[^']*'))*)\s*(\/?)>|([^<]+)|</g, m, top = { t: '', a: {}, k: [], s: '' }, stack = [top], n = 0;
    while ((m = re.exec(text))) {
      var cur = stack[stack.length - 1];
      if (m[5] != null) { if (m[5].trim()) cur.s += plain(m[5]); continue; }
      if (!m[2]) throw Bad('This file is not valid MusicXML.');
      if (m[1]) { if (cur.t !== m[2]) throw Bad('This file is not valid MusicXML.'); stack.pop(); continue; }
      if (++n > 900000 || stack.length > 60) throw Bad('This file is too large.');
      var e = { t: m[2], a: {}, k: [], s: '' };
      m[3].replace(/([\w:.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g, function (_, key, x, y) { e.a[key] = plain(x == null ? y : x); return ''; });
      cur.k.push(e); if (!m[4]) stack.push(e);
    }
    if (stack.length !== 1) throw Bad('This file is not valid MusicXML.');
    return top;
  };
  function plain(s) { return s.replace(/&(amp|lt|gt|quot|apos|#\d{1,6}|#x[\da-fA-F]{1,5});/g, function (_, c) { return { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" }[c] || String.fromCodePoint(Math.min(0x10ffff, c[1] === 'x' ? parseInt(c.slice(2), 16) : +c.slice(1))); }); }
  function kid(e, t) { for (var i = 0; e && i < e.k.length; i++) if (e.k[i].t === t) return e.k[i]; return null; }
  function val(e, t) { var c = kid(e, t); return c ? c.s.trim() : ''; }
  P.musicxml = function (text) {
    var doc = P.xml(text), score = kid(doc, 'score-partwise');
    if (!score) throw Bad(kid(doc, 'score-timewise') ? 'This file is written bar by bar ("timewise"). Export it as a normal MusicXML file.' : 'This is not a MusicXML score.');
    var names = {}, out = [], title = val(kid(score, 'work'), 'work-title') || val(score, 'movement-title');
    (kid(score, 'part-list') || { k: [] }).k.forEach(function (p) { if (p.t === 'score-part') names[p.a.id] = clean(val(p, 'part-name'), 40); });
    var STEP = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }, bpm = 0, bar = 0, pickup = 0, times = 0, repeats = false, grace = false, shift = false;
    score.k.filter(function (x) { return x.t === 'part'; }).forEach(function (part, pi) {
      var div = 1, at = 0, staves = {}, tied = {}, nbar = 0;
      part.k.forEach(function (ms) {
        if (ms.t !== 'measure') return;
        var start = at, far = at, last = at;
        ms.k.forEach(function (e) {
          var dur = Math.max(0, Math.min(64, (+val(e, 'duration') || 0) / div));
          if (e.t === 'attributes') {
            div = +val(e, 'divisions') || div;
            var tm = kid(e, 'time'), b = +val(tm, 'beats'), bt = +val(tm, 'beat-type');
            if (b && bt) { if (!bar) bar = b * 4 / bt; if (!pi) times++; }
            if (kid(e, 'transpose')) shift = true;
          } else if (e.t === 'direction' || e.t === 'sound') { var s = e.t === 'sound' ? e : kid(e, 'sound'); if (s && +s.a.tempo && !bpm) bpm = +s.a.tempo; }
          else if (e.t === 'barline' && kid(e, 'repeat')) repeats = true;
          else if (e.t === 'backup') at = Math.max(start, at - dur);
          else if (e.t === 'forward') at += dur;
          else if (e.t === 'note' && kid(e, 'grace')) grace = true;
          else if (e.t === 'note') {
            var chord = !!kid(e, 'chord'), t0 = chord ? last : at, pitch = kid(e, 'pitch'), staff = val(e, 'staff') || '1';
            if (pitch && dur > 0) {
              var m = (+val(pitch, 'octave') + 1) * 12 + (STEP[val(pitch, 'step')] || 0) + Math.round(+val(pitch, 'alter') || 0), k = staff + ':' + m;
              var ties = e.k.filter(function (x) { return x.t === 'tie'; }).map(function (x) { return x.a.type; });
              if (ties.indexOf('stop') >= 0 && tied[k] && Math.abs(tied[k].t1 - t0) < 0.01) tied[k].t1 = t0 + dur;
              else (staves[staff] = staves[staff] || []).push(tied[k] = { m: m, t0: t0, t1: t0 + dur });
              if (ties.indexOf('start') < 0) delete tied[k];
            }
            if (!chord) { last = at; at += dur; }
          }
          far = Math.max(far, at);
        });
        if (!pi && nbar === 0 && bar && far - start < bar - 0.01) pickup = far - start;
        nbar++; at = far;
      });
      var vs = Object.keys(staves).sort();
      vs.forEach(function (v) { if (staves[v].length > 1) out.push({ name: (names[part.a.id] || 'Part ' + (pi + 1)) + (vs.length > 1 ? (v === '1' ? ', upper staff' : v === '2' ? ', lower staff' : ', staff ' + clean(v, 3)) : ''), list: staves[v] }); });
    });
    var said = [];
    if (repeats) said.push('Repeats are played once.');
    if (times > 1) said.push('The time signature changes in the file; the bars follow the first one.');
    if (grace) said.push('Grace notes are left out.');
    if (shift) said.push('A part is written for a transposing instrument: check that it sounds right.');
    return { title: clean(title, 60), parts: out, bpm: bpm || 90, bar: bar || 4, pickup: pickup, said: said };
  };

  // ------------------------------------------------------------------ .mxl: a zip with one score in it
  P.unzip = function (bytes) {
    var v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength), end = -1, files = {};
    for (var i = bytes.length - 22; i >= 0 && i > bytes.length - 66000; i--) if (v.getUint32(i, true) === 0x06054b50) { end = i; break; }
    if (end < 0) return Promise.reject(Bad('This .mxl file is damaged.'));
    try {
      var n = Math.min(200, v.getUint16(end + 10, true)), p = v.getUint32(end + 16, true);
      for (var f = 0; f < n && v.getUint32(p, true) === 0x02014b50; f++) {
        var nl = v.getUint16(p + 28, true), name = ''; for (var c = 0; c < nl; c++) name += String.fromCharCode(bytes[p + 46 + c]);
        files['$' + name] = { how: v.getUint16(p + 10, true), size: v.getUint32(p + 20, true), at: v.getUint32(p + 42, true) };
        p += 46 + nl + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
      }
    } catch (e) { return Promise.reject(Bad('This .mxl file is damaged.')); }
    function read(name) {
      var z = files['$' + name]; if (!z) return Promise.reject(Bad('There is no score in this .mxl file.'));
      var raw;
      try { var from = z.at + 30 + v.getUint16(z.at + 26, true) + v.getUint16(z.at + 28, true); raw = bytes.subarray(from, from + z.size); } catch (e) { return Promise.reject(Bad('This .mxl file is damaged.')); }
      if (z.how === 0) return Promise.resolve(new root.TextDecoder().decode(raw));
      if (z.how !== 8 || !root.DecompressionStream) return Promise.reject(Bad('This browser can\'t open .mxl files. Export the score as .musicxml instead.'));
      var rd = new root.Blob([raw]).stream().pipeThrough(new root.DecompressionStream('deflate-raw')).getReader(), got = [], total = 0;
      return (function more() {
        return rd.read().then(function (r) {
          if (r.done) { var all = new Uint8Array(total), o = 0; got.forEach(function (g) { all.set(g, o); o += g.length; }); return new root.TextDecoder().decode(all); }
          total += r.value.length; if (total > MAX_XML) { rd.cancel(); throw Bad('This file is too large.'); }
          got.push(r.value); return more();
        });
      })();
    }
    var first = Object.keys(files).map(function (k) { return k.slice(1); }).filter(function (k) { return /\.(xml|musicxml)$/i.test(k) && !/^META-INF/i.test(k); })[0];
    if (!files['$META-INF/container.xml']) return read(first);
    return read('META-INF/container.xml').then(function (t) { var m = /full-path\s*=\s*["']([^"']+)["']/.exec(t); return read(m && files['$' + m[1]] ? m[1] : first); });
  };

  // ------------------------------------------------------------------ one part -> one hand
  /* Everything that starts together becomes one chord, and a note lasts until the next one in the same hand starts: the game asks
     for keys at a moment, so a held note under a moving one keeps its start and loses its length. */
  P.line = function (list) {
    var on = {}, cut = false, out = [], t = 0;
    list.forEach(function (n) { var k = q(n.t0).toFixed(4), c = on[k] = on[k] || { t: q(n.t0), end: 0, notes: [] }; if (c.notes.indexOf(n.m) < 0) c.notes.push(n.m); c.end = Math.max(c.end, q(n.t1), c.t + 1 / GRID); });
    Object.keys(on).map(function (k) { return on[k]; }).sort(function (a, b) { return a.t - b.t; }).forEach(function (c, i, all) {
      var next = all[i + 1], end = next ? Math.min(c.end, next.t) : c.end;
      if (next && c.end - next.t > 0.1) cut = true;
      if (next && next.t - end < 0.13) end = next.t;   // a tiny gap between two notes is touch, not a rest
      if (c.t - t > 0.001) out.push([r4(c.t - t), []]);
      out.push([r4(end - c.t), c.notes.sort(function (a, b) { return a - b; })]); t = end;
    });
    return { line: out, cut: cut };
  };
  P.beats = function (line) { return line.reduce(function (a, e) { return a + e[0]; }, 0); };
  // [[beats, notes]...] -> "C4 D4:2 | ...". A note over a bar line stops at the line (the rest of it is silence).
  P.text = function (line, bar, pickup) {
    var bars = [[]], room = pickup > 0.001 ? pickup : bar, b = 0;
    function put(d, notes) {
      while (d > 0.001) {
        if (room < 0.001) { bars.push([]); b++; room = bar; }
        var n = Math.min(d, room), name = notes.length ? notes.map(function (m) { return NAMES[m % 12] + (Math.floor(m / 12) - 1); }).join('+') : 'r';
        bars[b].push(Math.abs(n - 1) < 0.001 ? name : name + ':' + r4(n)); d -= n; room -= n; notes = [];
      }
    }
    line.forEach(function (e) { put(e[0], e[1]); });
    return bars.map(function (x) { return x.join(' '); }).filter(Boolean).join(' | ');
  };
  P.fromText = function (seq) {
    var p = M.parseSeq(seq || ''), out = [], t = 0; if (!p) return out;
    p[0].forEach(function (e) { if (e.t - t > 0.001) out.push([r4(e.t - t), []]); out.push([r4(e.d), e.notes.slice()]); t = e.t + e.d; });
    if (p[1] - t > 0.001) out.push([r4(p[1] - t), []]);
    return out;
  };
  P.barOf = function (t, bar, pickup) { return pickup > 0.001 ? (t < pickup - 0.001 ? 0 : 1 + Math.floor((t - pickup + 0.001) / bar)) : 1 + Math.floor((t + 0.001) / bar); };
  // What one hand can't do. The app refuses these instead of thinning a chord behind the player's back.
  P.problems = function (line, hand, bar, pickup) {
    var out = [], t = 0, n = 0;
    line.forEach(function (e, i) {
      var k = e[1], where = 'Bar ' + P.barOf(t, bar, pickup) + ', ' + hand + ' hand: ', why = '';
      if (k.length > P.MAX_CHORD) why = k.length + ' notes at once, one hand has five fingers.';
      else if (k.length && k[k.length - 1] - k[0] > P.MAX_SPAN) why = 'these keys are too far apart for one hand (a ninth is the most).';
      else if (k.length && (k[0] < 24 || k[k.length - 1] > 103)) why = 'this note is outside the keys the app shows.';
      if (why) out.push({ i: i, hand: hand, text: where + why });
      n += k.length; t += e[0];
    });
    if (n > MAX_NOTES || t > MAX_BEATS) out.push({ i: -1, hand: hand, text: 'The ' + hand + ' hand has ' + n + ' notes over ' + Math.round(t) + ' beats. The most is ' + MAX_NOTES + ' notes and ' + MAX_BEATS + ' beats: bring one section.' });
    return out;
  };

  P.bytes = function (bytes, name) {
    var z = bytes[0] === 0x50 && bytes[1] === 0x4b, mid = String.fromCharCode(bytes[0], bytes[1], bytes[2], bytes[3]) === 'MThd', pic = bytes[0] === 0x25 && bytes[1] === 0x50 || bytes[0] === 0xff && bytes[1] === 0xd8 || bytes[0] === 0x89 && bytes[1] === 0x50;
    if (pic) return Promise.reject(Bad('This is a PDF or a picture. The app doesn\'t read notes from pictures: too many come out wrong. Export MIDI or MusicXML from your notation program, or write the piece in the editor below.'));
    var go = mid ? Promise.resolve().then(function () { return P.midi(bytes); }) : z ? P.unzip(bytes).then(P.musicxml) : Promise.resolve().then(function () { return P.musicxml(decode(bytes)); });
    return go.then(function (r) {
      if (!r.parts.length) throw Bad('No notes were found in this file.');
      P.parts = r.parts.slice(0, 40); P.info = r; P.title = r.title || clean(String(name || '').replace(/\.[a-z]+$/i, '').replace(/[_-]+/g, ' '), 60);
      var info = P.parts.map(function (p, i) { var s = 0, lo = 127, hi = 0; p.list.forEach(function (n) { s += n.m; lo = Math.min(lo, n.m); hi = Math.max(hi, n.m); }); return { name: p.name || 'Part ' + (i + 1), count: p.list.length, lo: M.nameOf(lo), hi: M.nameOf(hi), avg: s / p.list.length }; });
      // the first two parts with real content are the usual piano layout: the higher one is the right hand
      var a = 0, b = info.length > 1 ? 1 : -1; if (b > 0 && info[b].avg > info[a].avg) { a = 1; b = 0; }
      if (b < 0 && M.parseNote(info[0].lo) < 55 && M.parseNote(info[0].hi) > 64) b = 'split';
      return JSON.stringify({ title: P.title, parts: info, right: a, left: b });
    });
  };
  function decode(b) { var u = b[0] === 0xff && b[1] === 0xfe ? 'utf-16le' : b[0] === 0xfe && b[1] === 0xff ? 'utf-16be' : 'utf-8'; return new root.TextDecoder(u).decode(b); }
  P.open = function (file) {
    if (!file || file.size > MAX_FILE) return Promise.resolve(JSON.stringify({ error: 'This file is larger than 1 MB. One piece is usually far smaller: export just that piece.' }));
    return new root.Response(file).arrayBuffer().then(function (b) { return P.bytes(new Uint8Array(b), file.name); })
      .catch(function (e) { if (!e.plain && root.console) root.console.warn(e); return JSON.stringify({ error: e.plain ? e.message : 'This file can\'t be read. Doremi Road opens MIDI and MusicXML files.' }); });
  };
  P.openInput = function (input) { return input.files && input.files.length ? P.open(input.files[0]) : Promise.resolve(''); };
  P.hands = function (right, left) {
    try {
      var info = P.info, said = info.said.slice(), rl = P.parts[right].list, ll = left === 'split' ? null : left >= 0 ? P.parts[left].list : [];
      if (left === 'split') { ll = rl.filter(function (n) { return n.m < 60; }); rl = rl.filter(function (n) { return n.m >= 60; }); said.push('The part was cut at middle C: notes below it went to the left hand. Check that a hand can play them.'); }
      if (!rl.length) throw Bad('The right hand has no notes with this choice.');
      var a = P.line(rl), b = P.line(ll);
      if (a.cut || b.cut) said.push('Where one voice holds a note while another moves, the held note is shorter here. Every key is still asked for at the right moment.');
      if (P.parts.length > 2 || (left !== 'split' && P.parts.length > 1 && left < 0)) said.push('Only the parts you picked are used.');
      return JSON.stringify({ r: a.line, l: b.line, bpm: Math.round(Math.max(30, Math.min(220, info.bpm))), bar: Math.max(1, Math.min(12, q(info.bar))), pickup: q(info.pickup), notes: said });
    } catch (e) { return JSON.stringify({ error: e.plain ? e.message : 'This part can\'t be read.' }); }
  };

  // ------------------------------------------------------------------ the editor: two hands on one roll, notes come from the piano
  var NS = 'http://www.w3.org/2000/svg', LEN = [[0.25, '1/4'], [0.5, '1/2'], [0.75, '3/4'], [1, '1'], [1.5, '1 1/2'], [2, '2'], [3, '3'], [4, '4']];
  function svg(tag, a) { var e = document.createElementNS(NS, tag); for (var k in a) e.setAttribute(k, a[k]); return e; }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  DR.PieceEditor = function (host, o) {
    var D = { r: (o.r || []).map(copy), l: (o.l || []).map(copy) }, bar = o.bar || 4, pickup = o.pickup || 0, bpm = o.bpm || 90, hand = 'r', sel = { r: D.r.length - 1, l: D.l.length - 1 }, len = 1, chord = false, past = [], playing = null, raf = 0;
    function copy(e) { return [e[0], e[1].slice()]; }
    var box = el('div', 'drp-ed'), roll = el('div', 'drp-roll'), info = el('p', 'drp-info'), tools = el('div', 'drp-tools'), keys = el('div', 'drp-keys');
    info.setAttribute('role', 'status'); roll.setAttribute('role', 'group'); roll.setAttribute('aria-label', 'The notes of the piece');
    var hands = seg('Hand', [['r', 'Right hand'], ['l', 'Left hand']], function (v) { hand = v; range(); draw(true); }), lens = seg('Length in beats', LEN.map(function (x) { return [String(x[0]), x[1]]; }), function (v) { len = +v; if (D[hand][sel[hand]] && past.length && chord) return draw(); draw(); });
    var acts = el('div', 'drp-acts');
    var bC = btn('Chord', 'Add the next keys to the note you picked', function () { chord = !chord; draw(); }), bL = btn('Set length', 'Give the picked note the length above', function () { edit(function (e) { e[0] = len; }); }), bR = btn('Rest', 'Add a rest', function () { add([]); }),
      bD = btn('Delete', 'Delete the picked note', drop), bU = btn('Undo', 'Undo', undo), bP = btn('▶ Listen', 'Listen to both hands', listen);
    bC.setAttribute('aria-pressed', 'false');
    tools.append(hands, lens, acts); box.append(tools, roll, info, keys); host.appendChild(box);
    var kb = DR.Keyboard(keys, { skin: 'classic' });
    function seg(name, items, fn) { var w = el('div', 'drp-seg'); w.setAttribute('role', 'group'); w.setAttribute('aria-label', name); w.appendChild(el('span', 'drp-cap', name)); items.forEach(function (it) { var b = el('button', '', it[1]); b.type = 'button'; b.dataset.v = it[0]; b.onclick = function () { fn(it[0]); }; w.appendChild(b); }); return w; }
    function btn(t, tip, fn) { var b = el('button', 'drp-btn', t); b.type = 'button'; b.title = tip; b.onclick = fn; acts.appendChild(b); return b; }
    function range() { var c = hand === 'r' ? 60 : 36, w = host.clientWidth, oct = w < 520 ? 1 : w < 820 ? 2 : 3; var lo = oct === 3 ? 48 - (hand === 'l' ? 12 : 0) : c; kb.setRange(lo, lo + 12 * oct - 1 + (oct < 3 ? 1 : 0)); if (DR.Input.base !== lo) DR.Input.setBase(lo); }
    function save() { past.push(JSON.stringify([D, sel])); if (past.length > 80) past.shift(); }
    function undo() { if (!past.length) return; var x = JSON.parse(past.pop()); D = x[0]; sel = x[1]; changed(); }
    function edit(fn) { var e = D[hand][sel[hand]]; if (!e) return; save(); fn(e); changed(); }
    function drop() { var L = D[hand]; if (!L[sel[hand]]) return; save(); L.splice(sel[hand], 1); sel[hand] = Math.min(sel[hand], L.length - 1); changed(); }
    function add(notes) { var L = D[hand]; if (P.beats(L) + len > MAX_BEATS) { say('That is the longest piece the app takes.'); return; } save(); L.splice(sel[hand] + 1, 0, [len, notes]); sel[hand]++; changed(); }
    function key(m) {
      if (playing) return;
      var e = D[hand][sel[hand]];
      if (chord && e && e[1].length) { save(); var i = e[1].indexOf(m); if (i >= 0) { if (e[1].length > 1) e[1].splice(i, 1); } else { e[1].push(m); e[1].sort(function (a, b) { return a - b; }); } changed(); }
      else add([m]);
    }
    function say(t) { info.textContent = t; }
    function changed() { draw(true); if (o.onChange) o.onChange(); }
    function problems() { return P.problems(D.r, 'right', bar, pickup).concat(P.problems(D.l, 'left', bar, pickup)); }
    function draw(follow) {
      hands.querySelectorAll('button').forEach(function (b) { b.classList.toggle('on', b.dataset.v === hand); b.setAttribute('aria-pressed', b.dataset.v === hand); });
      lens.querySelectorAll('button').forEach(function (b) { b.classList.toggle('on', +b.dataset.v === len); b.setAttribute('aria-pressed', +b.dataset.v === len); });
      bC.classList.toggle('on', chord); bC.setAttribute('aria-pressed', String(chord)); bU.disabled = !past.length;
      var all = [], bad = {}; D.r.concat(D.l).forEach(function (e) { all = all.concat(e[1]); }); problems().forEach(function (p) { bad[p.hand[0] + p.i] = 1; });
      var lo = Math.min.apply(null, all.concat([55])) - 2, hi = Math.max.apply(null, all.concat([72])) + 2, H = 230, row = (H - 24) / (hi - lo + 1), X = 30, total = Math.max(P.beats(D.r), P.beats(D.l)), W = Math.max(roll.clientWidth - 4, total * X + 90), had = roll.scrollLeft;
      var s = svg('svg', { width: W, height: H, viewBox: '0 0 ' + W + ' ' + H, 'class': 'drp-svg' }), y = function (m) { return 4 + (hi - m) * row; };
      for (var m = lo; m <= hi; m++) if (!M.isBlack(m)) s.appendChild(svg('rect', { x: 0, y: y(m), width: W, height: row, 'class': M.mod(m, 12) === 0 ? 'c' : 'w' }));
      for (var b = pickup > 0.001 ? pickup : 0, n = 1; b <= total + bar; b += bar, n++) { s.appendChild(svg('line', { x1: 8 + b * X, x2: 8 + b * X, y1: 0, y2: H - 18, 'class': 'bar' })); if (X * bar > 60 || n % 2) { var tx = svg('text', { x: 12 + b * X, y: H - 5 }); tx.textContent = n; s.appendChild(tx); } }
      ['l', 'r'].forEach(function (h) {
        var t = 0;
        D[h].forEach(function (e, i) {
          var g = svg('g', { 'class': 'ev ' + h + (h === hand && i === sel[h] ? ' on' : '') + (e[1].length ? '' : ' rest') + (bad[h + i] ? ' bad' : ''), 'data-h': h, 'data-i': i, role: 'button', tabindex: h === hand && i === sel[h] ? 0 : -1,
            'aria-label': (h === 'r' ? 'Right' : 'Left') + ' hand, bar ' + P.barOf(t, bar, pickup) + ': ' + (e[1].length ? e[1].map(function (m) { return M.nameOf(m); }).join(' and ') : 'rest') + ', ' + e[0] + (e[0] === 1 ? ' beat' : ' beats') });
          var x = 8 + t * X, w = Math.max(4, e[0] * X - 2);
          if (e[1].length) e[1].forEach(function (m) { g.appendChild(svg('rect', { x: x, y: y(m) - 1, width: w, height: row + 2, rx: 3 })); });
          else g.appendChild(svg('rect', { x: x, y: h === 'r' ? 4 : H - 30, width: w, height: 7, rx: 3 }));
          s.appendChild(g); t += e[0];
        });
        if (h === hand) { var at = 0; for (var i = 0; i <= sel[h] && i < D[h].length; i++) at += D[h][i][0]; s.appendChild(svg('line', { x1: 8 + at * X, x2: 8 + at * X, y1: 0, y2: H - 18, 'class': 'cur' })); if (follow) had = Math.max(0, Math.min(had, 8 + at * X - 40), 8 + at * X - roll.clientWidth + 80); }
      });
      roll.innerHTML = ''; roll.appendChild(s); roll.scrollLeft = had;
      var pr = problems(); info.classList.toggle('bad', !!pr.length);
      if (!playing) say(pr.length ? pr[0].text + (pr.length > 1 ? ' And ' + (pr.length - 1) + ' more.' : '') : !D.r.length && !D.l.length ? 'Pick a hand and a length, then play the notes one by one.' : 'Press keys to add notes after the gold line. ' + (hand === 'r' ? 'Right' : 'Left') + ' hand: ' + D[hand].filter(function (e) { return e[1].length; }).length + ' notes, ' + r4(P.beats(D[hand])) + ' beats.');
    }
    function listen() {
      if (playing) return stop();
      var len = DR.Sound.preview(P.text(D.r, bar, pickup), bpm, 0, P.text(D.l, bar, pickup));
      if (!len) return;
      playing = setTimeout(stop, len * 1000 + 200); bP.textContent = '■ Stop'; say('Playing both hands.');
    }
    function stop() { if (!playing) return; clearTimeout(playing); playing = null; DR.Sound.stopPreview(); bP.textContent = '▶ Listen'; draw(); }
    roll.addEventListener('click', function (e) { var g = e.target.closest('.ev'); if (!g) return; hand = g.dataset.h; sel[hand] = +g.dataset.i; range(); draw(); var ev = D[hand][sel[hand]]; if (ev[1].length) DR.Sound.play([ev[1]], { gap: 0.4 }); var f = roll.querySelector('.ev.on'); if (f) f.focus({ preventScroll: true }); });
    roll.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (d) { sel[hand] = Math.max(0, Math.min(D[hand].length - 1, sel[hand] + d)); draw(true); }
      else if (e.key === 'Delete' || e.key === 'Backspace') drop();
      else if (e.key === 'z' && (e.ctrlKey || e.metaKey)) undo();
      else return;
      e.preventDefault(); var f = roll.querySelector('.ev.on'); if (f) f.focus({ preventScroll: true });
    });
    DR.Input.capture(true);
    var off = DR.Input.on(function (type, m) { if (type === 'on') key(m); });
    function onSize() { range(); draw(); }
    window.addEventListener('resize', onSize);
    range(); draw(true);
    return {
      data: function () { return JSON.stringify({ r: P.text(D.r, bar, pickup), l: D.l.some(function (e) { return e[1].length; }) ? P.text(D.l, bar, pickup) : '', problems: problems().map(function (p) { return p.text; }), count: D.r.filter(function (e) { return e[1].length; }).length }); },
      load: function (json) { var x = JSON.parse(json); save(); D = { r: x.r, l: x.l }; bar = x.bar; pickup = x.pickup; bpm = x.bpm; sel = { r: x.r.length - 1, l: x.l.length - 1 }; hand = 'r'; sel.r = 0; draw(true); },
      bpm: function (v) { bpm = Math.max(30, Math.min(220, +v || 90)); }, setBar: function (v) { bar = +v || 4; draw(); },
      stop: stop, destroy: function () { stop(); off(); window.removeEventListener('resize', onSize); DR.Input.capture(false); kb.destroy(); box.remove(); }
    };
  };
})(typeof window !== 'undefined' ? window : globalThis);
