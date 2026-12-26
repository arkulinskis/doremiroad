/* dr-rec.js: recordings (DR.Rec), their player (DR.Player) and "Play by feel" (DR.Feel).
   A recording is either NOTES (which key, when, how hard: tiny and exact) or SOUND (one microphone, 16 kHz, a WAV made here). Never
   a camera. Nothing starts without a click, nothing leaves the browser from this file.
   DR.Rec(host, {max: seconds, onChange(json)}) -> {keys(), mic() -> Promise, stop(), clear(), take() -> JSON, blob(), state(), destroy()}
   DR.Player(canvas, {kind, ev, url, onEnd}) -> {toggle(), stop(), playing(), destroy()}
   DR.pack(ev) / DR.unpack(list)  a short form of a notes recording that fits in a link
   DR.Feel(host, {task, onDone(json)}) -> {start(), destroy()} */
(function () {
  'use strict';
  var DR = window.DR = window.DR || {}, M = DR.Music;
  function clock() { return performance.now(); }
  function cssv(n, d) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || d; }

  /* ---------- a picture of a recording: notes as bars, sound as a wave ---------- */
  function paint(cv, ev, wave, ms, at) {
    var w = cv.clientWidth, h = cv.clientHeight, k = Math.min(2, window.devicePixelRatio || 1); if (!w || !h) return;
    if (cv.width !== Math.round(w * k)) { cv.width = Math.round(w * k); cv.height = Math.round(h * k); }
    var c = cv.getContext('2d'); c.setTransform(k, 0, 0, k, 0, 0); c.clearRect(0, 0, w, h);
    var gold = cssv('--dr-gold', '#e2b25a'), dim = 'rgba(232,212,168,.42)';
    if (ev) {
      var on = {}, bars = [], lo = 127, hi = 0;
      ev.forEach(function (e) { if (e[1]) { on[e[2]] = bars.length; bars.push([e[0], ms, e[2], e[3]]); lo = Math.min(lo, e[2]); hi = Math.max(hi, e[2]); } else if (on[e[2]] != null) { bars[on[e[2]]][1] = e[0]; delete on[e[2]]; } });
      if (hi - lo < 10) { lo -= 5; hi += 5; }
      bars.forEach(function (b) { var x = 4 + (w - 8) * b[0] / ms, x2 = 4 + (w - 8) * Math.min(b[1], ms) / ms; c.fillStyle = at != null && b[0] <= at ? gold : dim; c.globalAlpha = .45 + .55 * b[3] / 127; c.fillRect(x, 5 + (h - 14) * (hi - b[2]) / (hi - lo), Math.max(3, x2 - x - 1), 5); });
      c.globalAlpha = 1;
    } else if (wave) for (var i = 0; i < wave.length; i++) { var a = Math.max(1, wave[i] * (h - 8)), x0 = 4 + (w - 8) * i / wave.length; c.fillStyle = at != null && i / wave.length <= at / ms ? gold : dim; c.fillRect(x0, (h - a) / 2, Math.max(1, (w - 8) / wave.length - 1), a); }
    if (at != null) { c.fillStyle = '#f0e7d3'; c.fillRect(4 + (w - 8) * Math.min(1, at / ms), 2, 1.5, h - 4); }
  }
  function waveOf(x, n) { var out = [], s = Math.max(1, Math.floor(x.length / n)), top = 0.02; for (var i = 0; i < n; i++) { var m = 0; for (var j = i * s; j < Math.min(x.length, (i + 1) * s); j++) m = Math.max(m, Math.abs(x[j])); out.push(m); top = Math.max(top, m); } return out.map(function (v) { return v / top; }); }

  DR.Player = function (cv, o) {
    var on = false, raf = 0, t0 = 0, vs = [], audio = null, wave = null, ms = 1000, dead = false;
    if (o.ev) ms = Math.max(500, o.ev.length ? o.ev[o.ev.length - 1][0] : 0);
    function show(at) { if (!dead) paint(cv, o.ev, wave, ms, at); }
    if (o.url) {
      audio = new Audio(o.url); audio.preload = 'auto';
      fetch(o.url).then(function (r) { return r.arrayBuffer(); }).then(function (b) {
        var v = new DataView(b), n = Math.floor((b.byteLength - 44) / 2), x = new Float32Array(Math.max(0, n)); for (var i = 0; i < n; i++) x[i] = v.getInt16(44 + i * 2, true) / 32768;
        wave = waveOf(x, 160); ms = n / 16; show();
      }).catch(function () {});
      audio.onended = function () { stop(true); };
    }
    function stop(ended) {
      if (!on) return; on = false; cancelAnimationFrame(raf); vs.forEach(function (v) { try { v.release(); } catch (e) {} }); vs = [];
      if (audio) { audio.pause(); audio.currentTime = 0; } if (DR.Player.live === api) DR.Player.live = null; show(); if (o.onEnd) o.onEnd(!!ended);
    }
    function tick() { if (!on) return; var at = audio ? audio.currentTime * 1000 : clock() - t0; show(Math.max(0, at)); if (!audio && at > ms + 300) return stop(true); raf = requestAnimationFrame(tick); }
    function play() {
      if (DR.Player.live) DR.Player.live.stop();   // one recording at a time
      if (DR.Ear) DR.Ear.deafFor(ms / 1000 + 1);
      on = true; DR.Player.live = api;
      if (audio) { var p = audio.play(); if (p && p.catch) p.catch(function () { stop(); }); t0 = clock(); }
      else {
        var c = DR.Sound.init(); if (!c) return stop();
        var s = c.currentTime + 0.08, open = {}; t0 = clock() + 80;
        o.ev.forEach(function (e, i) { if (!e[1]) return; for (var j = i + 1, end = ms; j < o.ev.length; j++) if (o.ev[j][2] === e[2]) { end = o.ev[j][0]; break; } var v = DR.Sound.at(e[2], Math.max(.1, e[3] / 127), s + e[0] / 1000, Math.max(.08, (end - e[0]) / 1000)); if (v) vs.push(v); });
      }
      tick();
    }
    var api = { toggle: function () { if (on) stop(); else play(); return on; }, stop: function () { stop(); }, playing: function () { return on; }, redraw: function () { show(); }, destroy: function () { stop(); dead = true; if (audio) { audio.src = ''; audio = null; } } };
    requestAnimationFrame(function () { show(); });
    return api;
  };

  /* ---------- a notes recording small enough for a link: [gap/10ms, midi, length/10ms, velocity/8] per note ---------- */
  DR.pack = function (ev) {
    var out = [], last = 0;
    ev.forEach(function (e, i) { if (!e[1]) return; for (var j = i + 1, end = e[0] + 300; j < ev.length; j++) if (ev[j][2] === e[2]) { end = ev[j][0]; break; } var t = Math.round(e[0] / 10); out.push(t - last, e[2], Math.max(4, Math.round((end - e[0]) / 10)), Math.round(e[3] / 8)); last = t; });
    return out;
  };
  DR.unpack = function (a) {
    var ev = [], t = 0; if (!Array.isArray(a) || a.length % 4 || a.length > 1600) return null;
    for (var i = 0; i < a.length; i += 4) { var g = +a[i], m = +a[i + 1], d = +a[i + 2], v = +a[i + 3]; if (!(g >= 0 && g < 6000 && m >= 21 && m <= 108 && d > 0 && d < 6000 && v >= 0 && v <= 16)) return null; t += g; ev.push([t * 10, 1, m, Math.min(127, v * 8)], [(t + d) * 10, 0, m, 0]); }
    return ev.length ? ev.sort(function (x, y) { return x[0] - y[0] || x[1] - y[1]; }) : null;
  };

  /* ---------- the recorder ---------- */
  DR.wav = function (x, rate) {
    var b = new ArrayBuffer(44 + x.length * 2), v = new DataView(b), s = function (o, t) { for (var i = 0; i < t.length; i++) v.setUint8(o + i, t.charCodeAt(i)); };
    s(0, 'RIFF'); v.setUint32(4, 36 + x.length * 2, true); s(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); s(36, 'data'); v.setUint32(40, x.length * 2, true);
    for (var i = 0; i < x.length; i++) v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x[i])) * 32767, true);
    return new Blob([b], { type: 'audio/wav' });
  };
  DR.Rec = function (host, o) {
    var dead = false, max = (o.max || 60) * 1000, mode = '', t0 = 0, ev = [], got = null, kind = '', blob = null, ms = 0, timer = 0, mic = null, pcm = [], url = '', player = null, first = 0;
    var kb = DR.Keyboard(host.querySelector('[data-kb]'), { skin: o.skin || 'classic' }), cv = host.querySelector('canvas');
    function range() { var w = host.clientWidth, oct = w < 560 ? 1 : w < 900 ? 2 : 3, lo = oct === 3 ? 48 : 60; kb.setRange(lo, lo + 12 * oct); if (DR.Input.base !== lo) DR.Input.setBase(lo); }
    function tell(error) { if (o.onChange) o.onChange(JSON.stringify({ mode: mode, kind: kind, ms: ms, max: max, notes: kind === 'notes' ? got.filter(function (e) { return e[1]; }).length : 0, wait: mode === 'keys' && !first, error: error || '' })); }
    DR.Input.capture(true);
    var off = DR.Input.on(function (type, m, vel, src) {
      if (mode !== 'keys' || (type !== 'on' && type !== 'off')) return;
      if (!first) { if (type === 'off') return; first = t0 = clock(); tell(); }   // the clock starts with the first note, not with the click
      if (ev.length < 1600) ev.push([Math.round(clock() - t0), type === 'on' ? 1 : 0, m, Math.round((vel || 0) * 127)]);
    });
    function tick() { if (!mode) return; ms = first ? Math.min(max, clock() - t0) : 0; if (mode === 'keys') paint(cv, ev, null, Math.max(6000, ms), ms); else paint(cv, null, waveOf(new Float32Array(0), 1), 1000, null); tell(); if (ms >= max || ev.length >= 1600) stop(); }
    function begin(m) { clear(true); mode = m; ev = []; pcm = []; first = 0; timer = setInterval(tick, 200); tell(); }
    function stop() {
      if (!mode) return; clearInterval(timer); var was = mode; mode = '';
      if (was === 'keys') {
        DR.Input.releaseAll(); var held = {}; ev.forEach(function (e) { if (e[1]) held[e[2]] = 1; else delete held[e[2]]; });
        ms = first ? Math.min(max, clock() - t0) : 0; Object.keys(held).forEach(function (m) { ev.push([Math.round(ms), 0, +m, 0]); });
        if (ev.filter(function (e) { return e[1]; }).length < 4) { clear(true); return tell('Play at least four notes.'); }
        kind = 'notes'; got = ev; ms = ev[ev.length - 1][0];
      } else {
        var rate = mic.rate, n = pcm.reduce(function (a, x) { return a + x.length; }, 0), all = new Float32Array(n), at = 0; pcm.forEach(function (x) { all.set(x, at); at += x.length; }); micOff();
        var len = Math.min(Math.floor(n * 16000 / rate), max * 16), x = new Float32Array(len), step = rate / 16000, top = 0;
        for (var i = 0; i < len; i++) { var a = Math.floor(i * step), b = Math.max(a + 1, Math.floor((i + 1) * step)), s = 0; for (var j = a; j < b && j < n; j++) s += all[j]; x[i] = s / (b - a); top = Math.max(top, Math.abs(x[i])); }
        ms = len / 16; if (ms < 1000) { clear(true); return tell('Record at least one second.'); }
        if (top < 0.004) { clear(true); return tell('Nothing was heard. Check that the right microphone is picked in the browser.'); }
        if (top < 0.5) for (i = 0; i < len; i++) x[i] *= Math.min(6, 0.7 / top);
        kind = 'audio'; blob = DR.wav(x, 16000); url = URL.createObjectURL(blob);
      }
      player = DR.Player(cv, { ev: kind === 'notes' ? got : null, url: url, onEnd: function () { if (o.onEnd) o.onEnd(); } }); tell();
    }
    function micOff() { if (!mic) return; mic.node.onaudioprocess = null; mic.node.disconnect(); mic.src.disconnect(); mic.mute.disconnect(); mic.stream.getTracks().forEach(function (t) { t.stop(); }); mic = null; }
    function clear(quiet) { if (player) player.destroy(); player = null; if (url) URL.revokeObjectURL(url); url = ''; blob = null; got = null; kind = ''; ms = 0; micOff(); var c = cv.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, cv.width, cv.height); if (!quiet) tell(); }
    function size() { range(); if (player) player.redraw(); }
    window.addEventListener('resize', size); range();
    return {
      keys: function () { if (mode) return; begin('keys'); },
      mic: function () {
        if (mode) return;
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return tell('This browser has no microphone for web pages.');
        if (DR.Ear) DR.Ear.stop();
        clear(true);
        navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }).then(function (stream) {
          var c = DR.Sound.init(); if (!c || dead) { stream.getTracks().forEach(function (t) { t.stop(); }); return; }
          begin('mic'); first = t0 = clock();
          mic = { stream: stream, rate: c.sampleRate, src: c.createMediaStreamSource(stream), node: c.createScriptProcessor(4096, 1, 1), mute: c.createGain() }; mic.mute.gain.value = 0;
          mic.node.onaudioprocess = function (e) { if (mode === 'mic') { var x = new Float32Array(e.inputBuffer.getChannelData(0)); pcm.push(x); } };
          mic.src.connect(mic.node); mic.node.connect(mic.mute); mic.mute.connect(c.destination); tell();
        }, function (e) { tell(e && e.name === 'NotAllowedError' ? 'The browser blocked the microphone. Allow it for this page and try again.' : 'No microphone was found.'); });
      },
      stop: stop, clear: function () { if (mode) { clearInterval(timer); mode = ''; } clear(); },
      use: function (json) { var e = JSON.parse(json); clear(true); kind = 'notes'; got = e; ms = e[e.length - 1][0]; player = DR.Player(cv, { ev: got, onEnd: function () { if (o.onEnd) o.onEnd(); } }); tell(); },
      play: function () { return player ? player.toggle() : false; },
      take: function () { return JSON.stringify(kind === 'notes' ? { kind: kind, ev: got, ms: ms } : { kind: kind, ms: ms }); }, blob: function () { return blob; },
      destroy: function () { dead = true; clearInterval(timer); mode = ''; clear(true); off(); window.removeEventListener('resize', size); DR.Input.capture(false); kb.destroy(); }
    };
  };

  /* ---------- Play by feel ---------- */
  /* What was played, in numbers a person can check. Loudness only from keys that measure it (MIDI, the touch piano). */
  DR.measure = function (ev) {
    var on = ev.filter(function (e) { return e[1]; }), n = on.length, lens = [], gaps = [];
    on.forEach(function (e, i) { var j = ev.indexOf(e); for (var k = j + 1; k < ev.length; k++) if (ev[k][2] === e[2]) { lens.push(ev[k][0] - e[0]); break; } if (i) gaps.push(e[0] - on[i - 1][0]); });
    function avg(a) { return a.length ? a.reduce(function (x, y) { return x + y; }, 0) / a.length : 0; }
    var v = on.map(function (e) { return e[3]; }), third = Math.max(1, Math.floor(n / 3)), g = gaps.filter(function (x) { return x > 40; });
    return { n: n, loud: avg(v), first: avg(v.slice(0, third)), last: avg(v.slice(-third)), spread: Math.max.apply(null, v.concat([0])) - Math.min.apply(null, v.concat([127])), len: avg(lens), gap: avg(g), hold: g.length ? Math.min(1.5, avg(lens) / avg(g)) : 1,
      pace: g.length ? 60000 / avg(g) : 0, high: avg(on.map(function (e) { return e[2]; })), low3: on.filter(function (e) { return e[2] < 60; }).length / Math.max(1, n), vels: v, lens: lens };
  };
  DR.Feel = function (host, o) {
    var task = o.task, ev = [], t0 = 0, live = false, src = '', kb = DR.Keyboard(host.querySelector('[data-kb]'), { skin: o.skin || 'classic' }), cv = host.querySelector('canvas'), idle = 0;
    function range() { var w = host.clientWidth, oct = w < 560 ? 1 : 2; kb.setRange(60, 60 + 12 * oct); if (DR.Input.base !== 60) DR.Input.setBase(60); }
    function draw() {
      var w = cv.clientWidth, h = cv.clientHeight, k = Math.min(2, window.devicePixelRatio || 1); if (!w) return; cv.width = w * k; cv.height = h * k; var c = cv.getContext('2d'); c.scale(k, k);
      var on = ev.filter(function (e) { return e[1]; }), notes = task.notes || [], n = Math.max(notes.length, on.length, 6), sx = (w - 40) / n, by = task.by;
      // the picture that is asked for, as a pale shape behind what is played
      (task.shape || []).forEach(function (v, i) { c.fillStyle = 'rgba(226,178,90,.2)'; if (by === 'len') c.fillRect(20 + i * sx, h - 34 - 22, Math.max(6, sx * .92 * v), 22); else c.fillRect(20 + i * sx + sx * .15, h - 26 - (h - 44) * v, sx * .7, (h - 44) * v); });
      on.forEach(function (e, i) {
        if (i >= n) return; var j = ev.indexOf(e), end = live ? clock() - t0 : e[0] + 200; for (var q = j + 1; q < ev.length; q++) if (ev[q][2] === e[2]) { end = ev[q][0]; break; }
        c.fillStyle = '#e2b25a';
        if (by === 'len') c.fillRect(20 + i * sx, h - 34 - 16, Math.max(3, Math.min(sx * .95, sx * (end - e[0]) / 900)), 10);
        else { var y = (h - 44) * Math.max(.04, e[3] / 127); c.fillRect(20 + i * sx + sx * .28, h - 26 - y, sx * .44, y); }
      });
      c.fillStyle = '#c4bba6'; c.font = '600 12px Inter, sans-serif'; c.textAlign = 'center'; notes.forEach(function (m, i) { c.fillText(M.nameOf(m).replace(/\d/, ''), 20 + i * sx + sx / 2, h - 8); });
    }
    DR.Input.capture(true);
    var off = DR.Input.on(function (type, m, vel, s) {
      if (!live || (type !== 'on' && type !== 'off')) return;
      if (type === 'on') { if (!ev.length) t0 = clock(); src = src || s; }
      if (!ev.length && type === 'off') return;
      ev.push([Math.round(clock() - t0), type === 'on' ? 1 : 0, m, Math.round((vel || 0) * 127)]); draw(); mark();
      clearTimeout(idle); var want = (task.notes || []).length, n = ev.filter(function (e) { return e[1]; }).length;
      if (want && n >= want && type === 'off' || !want && n >= 48) idle = setTimeout(done, 500); else if (!want && n >= 4) idle = setTimeout(done, 3500);
    });
    function mark() { kb.unmark('target'); var n = ev.filter(function (e) { return e[1]; }).length, want = task.notes || []; if (live && want[n]) kb.mark([want[n]], 'target'); }
    function done() { if (!live) return; live = false; clearTimeout(idle); kb.unmark('target'); DR.Input.releaseAll(); if (o.onDone) o.onDone(JSON.stringify({ src: src, ev: ev, m: DR.measure(ev) })); }
    window.addEventListener('resize', draw); range(); requestAnimationFrame(draw);
    return {
      start: function (json) { if (json) task = JSON.parse(json); ev = []; src = ''; live = true; draw(); mark(); },
      show: function () { draw(); }, done: done, hear: function () {
        // the example: the asked shape, played
        var c = DR.Sound.init(); if (!c) return; var t = c.currentTime + .08; if (DR.Ear) DR.Ear.deafFor((task.notes || []).length * .6 + 1);
        (task.notes || []).forEach(function (m, i) { var v = (task.shape || [])[i] || .6; DR.Sound.at(m, task.by === 'len' ? .7 : v, t + i * .55, task.by === 'len' ? .5 * v : .5); });
      },
      destroy: function () { live = false; clearTimeout(idle); off(); window.removeEventListener('resize', draw); DR.Input.capture(false); kb.destroy(); }
    };
  };
})();
