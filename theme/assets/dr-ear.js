/* dr-ear.js: hear a real piano through the microphone (DR.Ear). Everything happens in this browser: no sound is kept or sent.
   DR.Ear.start({headphones}) -> Promise({ok} or {ok: false, error})   listens and sends notes to DR.Input as source 'mic'
   DR.Ear.stop() · DR.Ear.on · DR.Ear.lag (ms from the hammer to the moment the note is known; taken off the timing)
   DR.Ear.deafFor(seconds)   ignore the microphone while the app itself plays an example
   DR.Ear.Detector(sampleRate)   the note finder on its own: push(Float32Array of HOP samples) -> [{m, vel, at}] (tested in Node)
   How it works: a sudden rise in the spectrum is a hammer; the spectrum just after it minus the one just before it leaves the new
   note without the ringing of the old ones; the note whose overtones explain that difference best wins. ONE NOTE AT A TIME: with two
   or more keys down together it would guess, so the app doesn't score chords by microphone (tools/testing/test_ear.mjs has the numbers). */
(function (root) {
  'use strict';
  var DR = root.DR = root.DR || {};
  var N = 4096, HOP = 512, LOW = 33, HIGH = 96;

  function FFT(n) {
    var rev = new Uint32Array(n), cos = new Float32Array(n / 2), sin = new Float32Array(n / 2), bits = Math.log2(n), i, j;
    for (i = 0; i < n; i++) { var r = 0; for (j = 0; j < bits; j++) if (i & (1 << j)) r |= 1 << (bits - 1 - j); rev[i] = r; }
    for (i = 0; i < n / 2; i++) { cos[i] = Math.cos(2 * Math.PI * i / n); sin[i] = Math.sin(2 * Math.PI * i / n); }
    var re = new Float32Array(n), im = new Float32Array(n);
    return function (x, win, out) {
      for (var i = 0; i < n; i++) { re[rev[i]] = x[i] * win[i]; im[i] = 0; }
      for (var size = 2; size <= n; size *= 2) {
        var half = size / 2, st = n / size;
        for (var a = 0; a < n; a += size) for (var k = 0, t = 0; k < half; k++, t += st) {
          var p = a + k, q = p + half, tr = re[q] * cos[t] + im[q] * sin[t], ti = im[q] * cos[t] - re[q] * sin[t];
          re[q] = re[p] - tr; im[q] = im[p] - ti; re[p] += tr; im[p] += ti;
        }
      }
      for (i = 0; i < out.length; i++) out[i] = Math.sqrt(re[i] * re[i] + im[i] * im[i]);
    };
  }
  function hann(n) { var w = new Float32Array(n); for (var i = 0; i < n; i++) w[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (n - 1)); return w; }

  function Detector(sr, opt) {
    opt = opt || {};
    var small = 1024, fftS = FFT(small), winS = hann(small), fftL = FFT(N), winL = hann(N);
    var ring = new Float32Array(N * 3), spS = new Float32Array(small / 2), prev1 = new Float32Array(small / 2), prev2 = new Float32Array(small / 2), spL = new Float32Array(N / 2), before = new Float32Array(N / 2), diff = new Float32Array(N / 2);
    var t = 0, floor = 0.0005, flux = [], pend = null, lastOn = -1e9, last = 0, loud = 0, bufL = new Float32Array(N), bufS = new Float32Array(small);
    var WAIT = opt.wait || 6;    // hops between the hammer and the decision (64 ms at 48 kHz)
    function tail(back, n, out) { var end = ring.length - back; for (var i = 0; i < n; i++) out[i] = ring[end - n + i]; }
    function rms(back, n) { var s = 0, end = ring.length - back; for (var i = end - n; i < end; i++) s += ring[i] * ring[i]; return Math.sqrt(s / n); }
    // the height of the spectrum near a frequency
    function near(sp, f, tol) { var a = Math.max(1, Math.floor(f * (1 - tol) * N / sr)), b = Math.min(sp.length - 1, Math.ceil(f * (1 + tol) * N / sr)), v = 0; for (var i = a; i <= b; i++) if (sp[i] > v) v = sp[i]; return v; }
    function decide(sp) {
      var top = 0, i; for (i = 5; i < sp.length; i++) if (sp[i] > top) top = sp[i];
      if (!top) return null;
      // a knock or a voiceless noise spreads over the whole spectrum, a string sits in a few narrow lines
      var pw = 0, ln = 0, wide = 0, end = Math.min(sp.length - 2, Math.floor(6000 * N / sr));
      for (i = 3; i < end; i++) { var e = sp[i] * sp[i]; pw += e; if (sp[i] > 0.12 * top) { ln += e; wide++; } }
      var best = null, all = [], tonal = ln / pw - wide / 700;
      for (var m = LOW; m <= HIGH; m++) {
        var f0 = 440 * Math.pow(2, (m - 69) / 12), B = Math.pow(2, (m - 88) / 12) * 0.0025 + 0.00012, hit = 0, gap = 0, w = 0, H = Math.min(10, Math.floor(Math.min(5000, sr / 2.2) / f0)), first = 0;
        for (var h = 1; h <= H; h++) {
          var f = h * f0 * Math.sqrt(1 + B * h * h), wt = Math.pow(0.86, h - 1), a = Math.sqrt(near(sp, f, 0.011) / top), mid = h < H ? Math.sqrt(near(sp, f + f0 * 0.5, 0.009) / top) : 0;
          hit += wt * a; gap += wt * mid; w += wt; if (h === 1) first = a;
        }
        // overtones there, nothing halfway between them (that would be the octave below), and a fundamental unless the note is low
        var s = hit / Math.pow(w, 0.62) - 0.62 * gap / Math.pow(w, 0.62);
        if (m > 52) s *= 0.35 + 0.65 * Math.min(1, first * 2.2); else if (first < 0.12 && near(sp, 2 * f0, 0.011) / top < 0.1) s *= 0.6;
        all.push([m, s]); if (!best || s > best[1]) best = [m, s];
      }
      all.sort(function (x, y) { return y[1] - x[1]; });
      return { m: best[0], s: best[1], next: all[1][1], all: all, tonal: tonal };
    }
    var api = {
      loud: function () { return loud; },
      push: function (x) {
        var out = [], i;
        ring.copyWithin(0, x.length); ring.set(x, ring.length - x.length); t += x.length;
        tail(0, small, bufS); fftS(bufS, winS, spS);
        loud = rms(0, small);
        // how much louder each part of the spectrum got in the last 21 ms, on a log scale (so a soft note over a ringing one counts)
        var fl = 0, g = 400 / small, bins = Math.min(spS.length, Math.floor(9000 * small / sr));
        for (i = 1; i < bins; i++) { var v = Math.log(1 + g * spS[i] * 2.5), d = v - prev2[i]; if (d > 0) fl += d; prev2[i] = prev1[i]; prev1[i] = v; }
        fl /= bins;
        if (loud < floor * 1.5) floor += (loud - floor) * 0.02; else floor += (loud - floor) * 0.00004;
        floor = Math.max(0.0002, floor);
        var sorted = flux.slice().sort(function (x, y) { return x - y; }), mid = sorted.length ? sorted[sorted.length >> 1] : 0;
        var rise = fl > (opt.jump || 0.016) + 1.15 * mid && fl >= last && loud > Math.max(0.0022, floor * 2.2);
        last = fl; flux.push(fl); if (flux.length > 16) flux.shift();
        if (rise && !pend && t - lastOn > sr * 0.11) { pend = { at: t, n: 0, peak: 0 }; tail(HOP * 2, N, bufL); fftL(bufL, winL, before); }
        if (pend) {
          pend.peak = Math.max(pend.peak, loud);
          if (++pend.n > WAIT) {
            tail(0, N, bufL); fftL(bufL, winL, spL);
            for (i = 0; i < diff.length; i++) diff[i] = Math.max(0, spL[i] - 0.95 * before[i]);
            var r = decide(diff), p = pend, dE = 0, bE = 0; pend = null;
            for (i = 3; i < diff.length; i++) { dE += diff[i] * diff[i]; bE += before[i] * before[i]; }
            var gain = dE / (dE + bE);
            if (r && r.s > (opt.min || 0.58) && r.tonal > 0.7 && gain > 0.015 && r.s + Math.min(gain, 0.5) * 0.5 > 0.6) { lastOn = p.at; out.push({ gain: gain, m: r.m, vel: Math.max(0.2, Math.min(1, 0.95 + Math.log10(p.peak + 1e-5) * 0.45)), at: p.at / sr, s: r.s, tonal: r.tonal, next: r.next, all: opt.debug ? r.all.slice(0, 6) : null }); }
          }
        }
        return out;
      }
    };
    api.lagMs = (WAIT + 1.5) * HOP / sr * 1000;
    return api;
  }

  var E = DR.Ear = { on: false, lag: 80, error: '', level: 0, Detector: Detector, HOP: HOP, heard: null }, S = {};
  E.deafFor = function (sec) { E.deaf = Math.max(E.deaf || 0, Date.now() + sec * 1000); };
  E.available = function () { return !!(root.navigator && navigator.mediaDevices && navigator.mediaDevices.getUserMedia); };
  E.start = function (o) {
    o = o || {};
    E.stop();
    if (!E.available()) return Promise.resolve({ ok: false, error: 'This browser has no microphone for web pages.' });
    // the browser's voice clean-up would eat a piano's ringing, so it is switched off
    return navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }).then(function (stream) {
      var c = DR.Sound.init(); if (!c) { stream.getTracks().forEach(function (t) { t.stop(); }); return { ok: false, error: 'This browser can\'t use sound.' }; }
      S.stream = stream; S.src = c.createMediaStreamSource(stream); S.det = Detector(c.sampleRate);
      E.lag = S.det.lagMs + (c.baseLatency || 0) * 1000 + 10;
      var node = S.node = c.createScriptProcessor(HOP, 1, 1), mute = S.mute = c.createGain(); mute.gain.value = 0;
      node.onaudioprocess = function (ev) {
        if (!E.on) return;
        var x = ev.inputBuffer.getChannelData(0), got = S.det.push(x);
        E.level = S.det.loud();
        if (E.rec) E.rec(x, c.sampleRate);
        if (Date.now() < (E.deaf || 0)) return;
        got.forEach(function (g) {
          E.heard = g.m; DR.Input.noteOn(g.m, g.vel, 'mic');
          setTimeout(function () { if (DR.Input.held[g.m] === 'mic') DR.Input.noteOff(g.m, 'mic'); }, 220);
        });
      };
      S.src.connect(node); node.connect(mute); mute.connect(c.destination);
      E.on = true; E.headphones = !!o.headphones; DR.Sound.hush = !o.headphones; E.deafFor(0.4);
      stream.getAudioTracks()[0].addEventListener('ended', E.stop);
      DR.Input.setBase(DR.Input.base);   // the hint line under the keys changes
      return { ok: true };
    }, function (e) { return { ok: false, error: e && e.name === 'NotAllowedError' ? 'The browser blocked the microphone. Allow it for this page and try again.' : 'No microphone was found.' }; });
  };
  E.stop = function () {
    E.on = false; if (DR.Sound) DR.Sound.hush = false;
    if (S.node) { S.node.onaudioprocess = null; S.node.disconnect(); S.src.disconnect(); S.mute.disconnect(); }
    if (S.stream) S.stream.getTracks().forEach(function (t) { t.stop(); });
    S = {}; E.level = 0;
    if (DR.Input) DR.Input.setBase(DR.Input.base);
  };
})(typeof window !== 'undefined' ? window : globalThis);
