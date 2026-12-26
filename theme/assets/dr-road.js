/* Doremi Road in 3D (three.js through ND.stage, nd-stage.js). Loaded with defer; nothing here runs during a level.
   DR.Road3D.hero(host, json, {onDone})   the title screen: a keyboard whose notes build the road to the citadel.
        json = {title, notes: [midi], words: [syllable or ""]}. Before three.js is there (and without WebGL) the same tune is
        played on flat keys, which are real buttons and stay reachable with Tab.
   DR.Road3D.realm(host, json, {onPick})  the map: every cleared province stands up in the player's banner colour.
        json = {ts: [{key, name, emoji, color, x, y, open, conq, mast, stars: [per level]}], current, selected, banner} */
(function () {
  'use strict';
  var DR = window.DR = window.DR || {}, M = DR.Music;
  var GOLD = '#e2b25a', NAVY = '#0c1020';
  function black(m) { return [1, 3, 6, 8, 10].indexOf(((m % 12) + 12) % 12) >= 0; }

  function roundBox(T, w, h, d, r) {
    var s = new T.Shape(), x = w / 2 - r, z = d / 2 - r;
    s.absarc(x, z, r, 0, Math.PI / 2); s.absarc(-x, z, r, Math.PI / 2, Math.PI); s.absarc(-x, -z, r, Math.PI, Math.PI * 1.5); s.absarc(x, -z, r, Math.PI * 1.5, Math.PI * 2);
    var b = Math.min(0.06, h / 4), g = new T.ExtrudeGeometry(s, { depth: h - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelOffset: -b, bevelSegments: 2, curveSegments: 4 });
    g.rotateX(-Math.PI / 2); g.translate(0, b, 0);   // stands on y = 0, top at y = h
    return g;
  }
  function textTexture(T, w, h, paint) {
    var c = document.createElement('canvas'); c.width = w; c.height = h; paint(c.getContext('2d'), w, h);
    var t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; return t;
  }
  function lights(T, scene, sky, power) {
    scene.add(new T.HemisphereLight(sky || 0xcfd6f5, 0x2a2230, power || 1.35));
    var moon = new T.DirectionalLight(0xfff3dd, 2.2); moon.position.set(-8, 14, 9); scene.add(moon);
    var rim = new T.DirectionalLight(0xffc874, 1.1); rim.position.set(10, 6, -12); scene.add(rim);
  }

  /* ---------- the title screen ---------- */
  function hero(host, json, o) {
    var D = JSON.parse(json), tune = D.notes, at = 0, dead = false, view = null, stage = null, small = host.clientWidth < 700;
    var lo = small ? 60 : 48, hi = 72, base0 = DR.Input.base;
    var ui = document.createElement('div'); ui.className = 'drn-ui';
    var hint = document.createElement('p'); hint.className = 'drn-hint'; hint.setAttribute('aria-live', 'polite');
    var again = document.createElement('button'); again.type = 'button'; again.className = 'drn-again'; again.textContent = 'Play it again'; again.hidden = true;
    var flat = document.createElement('div'); flat.className = 'drn-keys'; flat.setAttribute('role', 'group'); flat.setAttribute('aria-label', 'Piano keys');
    var btns = {};
    for (var m = 60; m <= 72; m++) if (!black(m)) (function (m) {
      var b = document.createElement('button'); b.type = 'button'; b.textContent = M.nameOf(m).replace(/\d/, ''); b.setAttribute('aria-label', 'Key ' + M.nameOf(m));
      b.addEventListener('pointerdown', function (e) { e.preventDefault(); DR.Input.noteOn(m, 0.8, 'mouse'); });
      ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (n) { b.addEventListener(n, function () { DR.Input.noteOff(m, 'mouse'); }); });
      b.addEventListener('click', function (e) { if (e.detail === 0) { DR.Input.noteOn(m, 0.8, 'mouse'); setTimeout(function () { DR.Input.noteOff(m, 'mouse'); }, 350); } });
      btns[m] = b; flat.appendChild(b);
    })(m);
    ui.append(hint, again, flat); host.appendChild(ui);
    again.onclick = function () { at = 0; if (view) view.reset(); tell(); };

    function tell() {
      Object.keys(btns).forEach(function (k) { btns[k].classList.toggle('next', at < tune.length && +k === tune[at]); });
      again.hidden = at < tune.length;
      host.classList.toggle('drn-done', at >= tune.length);
      if (at >= tune.length) { hint.innerHTML = '<b>' + DR.esc(D.title) + '.</b> You built the road. It goes on from here.'; return; }
      var k = DR.Input.keyFor(tune[at]), name = M.nameOf(tune[at]).replace(/\d/, '');
      hint.innerHTML = (at ? '' : 'Press the glowing key. ') + '<b>' + name + '</b>' + (k && !DR.touchUI() ? ' <kbd>' + DR.esc(k) + '</kbd>' : '') + (D.words && D.words[at] ? ' <i>' + DR.esc(D.words[at]) + '</i>' : '');
      if (view) view.next(tune[at]);
    }
    DR.Input.capture(true); DR.Input.setBase(lo);
    var off = DR.Input.on(function (type, m) {
      if (dead) return;
      if (type === 'on') {
        var good = at < tune.length && m % 12 === tune[at] % 12;
        if (view) view.press(m, true, good ? at : -1);
        if (good) { at++; tell(); if (at === tune.length && o && o.onDone) o.onDone(); }
      } else if (type === 'off') { if (view) view.press(m, false, -1); }
      if (stage) stage.redraw();
    });
    tell();

    if (window.ND) stage = ND.stage(host, { fov: 40, camera: [0, 6, 18], look: [0, 2, 0], build: function (ctx) { view = scene(ctx); tell(); return view.api; } });

    function scene(ctx) {
      var T = ctx.THREE, S = ctx.scene, cam = ctx.camera, still = ctx.still, N = tune.length, white = [], keys = {}, nW = 0, m, pend = null;
      lights(T, S);
      var warm = new T.PointLight(0xffc268, 0, 60, 1.4); S.add(warm);
      // keyboard: a tilted instrument at the start of the road
      var kb = new T.Group(); S.add(kb);
      for (m = lo; m <= hi; m++) if (!black(m)) nW++;
      var gw = roundBox(T, 0.95, 0.5, 4.3, 0.07), gb = roundBox(T, 0.56, 0.55, 2.6, 0.07);
      var i = 0;
      for (m = lo; m <= hi; m++) {
        var bl = black(m), mat = new T.MeshStandardMaterial({ color: bl ? 0x15151d : 0xf4ecd9, roughness: bl ? 0.35 : 0.42, metalness: 0.02, emissive: 0xff9a1f, emissiveIntensity: 0 });
        var k = new T.Mesh(bl ? gb : gw, mat), x = (bl ? i : i + 0.5) - nW / 2;
        k.position.set(x, bl ? 0.42 : 0, bl ? -0.85 : 0); k.userData = { m: m, y: k.position.y, on: 0, glow: 0, col: mat.color.clone(), hot: new T.Color(bl ? 0xb8893a : 0xffc34d) };
        kb.add(k); keys[m] = k; ctx.pickables.push(k); if (!bl) { white.push(k); i++; }
      }
      white.forEach(function (k) {
        var mm = k.userData.m, tex = textTexture(T, 96, 96, function (c) { c.fillStyle = '#6d5a34'; c.font = '600 54px Inter, sans-serif'; c.textAlign = 'center'; c.fillText(M.nameOf(mm).replace(/\d/, ''), 48, 66); });
        var p = new T.Mesh(new T.PlaneGeometry(0.62, 0.62), new T.MeshBasicMaterial({ map: tex, transparent: true })); p.rotation.x = -Math.PI / 2; p.position.set(0, 0.512, 1.6); k.add(p);
      });
      var wood = new T.MeshStandardMaterial({ color: 0x3a2417, roughness: 0.55 }), trim = new T.MeshStandardMaterial({ color: 0xb8893a, roughness: 0.35, metalness: 0.6 });
      function part(g, mt, x, y, z) { var q = new T.Mesh(g, mt); q.position.set(x, y, z); kb.add(q); return q; }
      part(roundBox(T, nW + 1.5, 0.5, 5.2, 0.2), wood, 0, -0.55, 0);
      part(roundBox(T, 0.6, 1.05, 5.2, 0.12), wood, -nW / 2 - 0.42, -0.5, 0); part(roundBox(T, 0.6, 1.05, 5.2, 0.12), wood, nW / 2 + 0.42, -0.5, 0);
      part(roundBox(T, nW + 1.5, 1.5, 0.45, 0.12), wood, 0, -0.5, -2.45); part(new T.BoxGeometry(nW + 0.9, 0.05, 0.08), trim, 0, 0.98, -2.2);
      kb.rotation.x = 0.36; kb.position.set(0, 0.2, 0);

      // the land: dark hills left and right of the road, mountains far away
      var seg = small ? 40 : 64, land = new T.PlaneGeometry(150, 128, seg, seg), P = land.attributes.position, R = DR.Art.rng('land');
      function road(z) { var t = Math.max(0, -z - 4); return Math.sin(t * 0.13) * Math.min(7, t * 0.16); }
      for (i = 0; i < P.count; i++) {
        var lx = P.getX(i), lz = -P.getY(i) - 28, dist = Math.max(0, Math.abs(lx - road(lz)) - 4.2);
        P.setZ(i, -1.5 + Math.min(7.5, dist * 0.2) * (0.55 + 0.45 * Math.sin(lx * 0.33 + lz * 0.21) * Math.cos(lz * 0.17)) + R() * 0.35 * Math.min(1, dist));
      }
      land.rotateX(-Math.PI / 2); land.translate(0, 0, -28); land.computeVertexNormals();
      S.add(new T.Mesh(land, new T.MeshStandardMaterial({ color: 0x131c40, roughness: 0.95, flatShading: true })));
      var peak = new T.ConeGeometry(1, 1, 5), pm = new T.InstancedMesh(peak, new T.MeshStandardMaterial({ color: 0x1c2752, roughness: 1, flatShading: true }), 18), tm = new T.Object3D();
      for (i = 0; i < 18; i++) { var s = 7 + R() * 9; tm.position.set(-68 + i * 8 + R() * 3, s / 2 - 3, -84 - R() * 8); tm.scale.set(s * 0.85, s, s * 0.7); tm.rotation.y = R() * 3; tm.updateMatrix(); pm.setMatrixAt(i, tm.matrix); }
      S.add(pm);
      var st = [], sr = DR.Art.rng('stars'); for (i = 0; i < 260; i++) st.push((sr() - 0.5) * 220, 6 + sr() * 75, -100);
      var sg = new T.BufferGeometry(); sg.setAttribute('position', new T.Float32BufferAttribute(st, 3));
      S.add(new T.Points(sg, new T.PointsMaterial({ color: 0xf5ecd6, size: 1.7, sizeAttenuation: false, transparent: true, opacity: 0.75 })));

      // the road: one slab per note, waiting under the ground until its note is played
      var slabs = [], step = 46 / N, slabG = roundBox(T, 5, 0.6, step - 0.35, 0.25), posts = new T.InstancedMesh(new T.CylinderGeometry(0.07, 0.1, 1.5, 6), new T.MeshStandardMaterial({ color: 0x4a3a22 }), N * 2),
        bulbs = new T.InstancedMesh(new T.SphereGeometry(0.24, 10, 8), new T.MeshBasicMaterial({ color: 0xffffff }), N * 2), dark = new T.Color(0x3a3d52), lit = new T.Color(0xffd37a), col = new T.Color();
      for (i = 0; i < N; i++) {
        var z = -5.5 - i * step - step / 2, ghost = new T.Mesh(slabG, new T.MeshStandardMaterial({ color: 0x2a3566, roughness: 0.8, emissive: 0xe2a03a, emissiveIntensity: 0 }));
        ghost.position.set(road(z), -1.25, z); ghost.rotation.y = Math.atan2(road(z - 1) - road(z + 1), -2) + Math.PI; ghost.rotation.y = Math.atan((road(z - 1) - road(z + 1)) / 2) * -1;
        S.add(ghost); slabs.push({ mesh: ghost, k: 0, to: 0, z: z });
      }
      function lamps() {
        slabs.forEach(function (sl, i) {
          [-1, 1].forEach(function (d, j) {
            var y = -1.2 + sl.k * 0.75, c = Math.cos(sl.mesh.rotation.y), sn = Math.sin(sl.mesh.rotation.y);
            tm.rotation.set(0, 0, 0); tm.scale.set(1, 1, 1); tm.position.set(sl.mesh.position.x + d * 3 * c, y + 0.55, sl.z - d * 3 * sn); tm.updateMatrix(); posts.setMatrixAt(i * 2 + j, tm.matrix);
            tm.position.y = y + 1.45; tm.scale.setScalar(0.8 + sl.k * 0.5); tm.updateMatrix(); bulbs.setMatrixAt(i * 2 + j, tm.matrix); bulbs.setColorAt(i * 2 + j, col.copy(dark).lerp(lit, sl.k));
          });
        });
        posts.instanceMatrix.needsUpdate = bulbs.instanceMatrix.needsUpdate = true; if (bulbs.instanceColor) bulbs.instanceColor.needsUpdate = true;
      }
      posts.frustumCulled = bulbs.frustumCulled = false; S.add(posts); S.add(bulbs);

      // the citadel of the Realm of Harmony
      var fort = new T.Group(), stone = new T.MeshStandardMaterial({ color: 0x8890c0, roughness: 0.85, flatShading: true }), roof = new T.MeshStandardMaterial({ color: 0xc8434e, roughness: 0.6, flatShading: true }),
        win = new T.MeshBasicMaterial({ color: 0x2b3156 });
      function tower(x, z, r, h) {
        var a = new T.Mesh(new T.CylinderGeometry(r * 0.92, r, h, 9), stone), b = new T.Mesh(new T.ConeGeometry(r * 1.3, r * 2.3, 9), roof), w = new T.Mesh(new T.BoxGeometry(r * 0.4, r * 0.8, 0.2), win);
        a.position.set(x, h / 2, z); b.position.set(x, h + r * 1.1, z); w.position.set(x, h * 0.74, z + r * 0.94); fort.add(a, b, w);
      }
      tower(0, 0, 1.7, 9); tower(-3.6, 1, 1.2, 6); tower(3.6, 1, 1.2, 6.6); tower(-6.2, 1.6, 0.95, 4.4); tower(6.2, 1.6, 0.95, 4);
      var wall = new T.Mesh(new T.BoxGeometry(12.5, 2.8, 1.4), stone); wall.position.set(0, 1.4, 1.8); fort.add(wall);
      var gate = new T.Mesh(new T.BoxGeometry(1.7, 2, 0.2), win); gate.position.set(0, 1, 2.6); fort.add(gate);
      var fz = -5.5 - 46 - 6; fort.position.set(road(fz + 4), -0.6, fz); fort.scale.setScalar(small ? 1.05 : 0.82); S.add(fort); warm.position.set(fort.position.x, 7, fz + 9);
      var orb = new T.Mesh(new T.SphereGeometry(0.28, 12, 10), new T.MeshBasicMaterial({ color: 0xffe0a0 })); orb.visible = false; S.add(orb);
      var fly = null, want = -1, fin = 0, w3 = new T.Vector3();

      function press(m, on, i) {
        var k = keys[m] || keys[60 + m % 12]; if (k) k.userData.on = on ? 1 : 0;
        if (i >= 0 && slabs[i]) {
          if (still) slabs[i].to = 1;
          else { if (fly) slabs[fly.i].to = 1; k.getWorldPosition(w3); fly = { i: i, t: 0, a: w3.clone() }; }
        }
      }
      function frame(t, dt) {
        var q = still ? 1 : 1 - Math.exp(-dt * 16), q2 = still ? 1 : 1 - Math.exp(-dt * 7), moved = false;
        for (var mm in keys) {
          var k = keys[mm], u = k.userData, y = u.y - u.on * 0.2;
          k.position.y += (y - k.position.y) * q; k.rotation.x += (u.on * 0.035 - k.rotation.x) * q;
          var g = u.on ? 0.55 : +mm === want ? (still ? 0.6 : 0.5 + 0.2 * Math.sin(t * 4)) : 0; u.glow += (Math.min(1, g * 1.7) - u.glow) * q; k.material.color.copy(u.col).lerp(u.hot, u.glow); k.material.emissiveIntensity = u.glow * 0.16;
        }
        if (fly) {
          fly.t += dt * 3.4; var sl = slabs[fly.i], e = Math.min(1, fly.t);
          orb.visible = true; orb.position.set(fly.a.x + (sl.mesh.position.x - fly.a.x) * e, fly.a.y + (0 - fly.a.y) * e + Math.sin(e * Math.PI) * 2.6, fly.a.z + (sl.z - fly.a.z) * e);
          if (e >= 1) { sl.to = 1; fly = null; orb.visible = false; }
        }
        slabs.forEach(function (sl) {
          if (Math.abs(sl.to - sl.k) < 0.002 && sl.set) return;
          sl.set = true; sl.k += (sl.to - sl.k) * q2; moved = true;
          sl.mesh.position.y = -1.25 + sl.k * 0.85; sl.mesh.material.emissiveIntensity = sl.k * 0.12; sl.mesh.material.color.set(0x2a3566).lerp(col.set(0xf0b84e), sl.k);
        });
        if (moved) lamps();
        var end = slabs[N - 1].to; fin += (end - fin) * (still ? 1 : 1 - Math.exp(-dt * 2.5));
        warm.intensity = fin * 420; win.color.set(0x2b3156).lerp(col.set(0xffcf70), fin);
      }
      function resize(w, h) {
        // the keyboard's front edge sits near the bottom, the horizon just under the title; the width decides the distance
        var asp = w / h, tanV = Math.tan(20 * Math.PI / 180), need = (nW + 2.1) / Math.min(1, small ? 1 : Math.max(0.62, 1.15 / asp + 0.1)), d = Math.max(small ? 10 : 18.5, need / (2 * tanV * asp)), hor = small ? -0.04 : -0.04, front = small ? -0.88 : -0.9;
        var pitch = Math.atan(hor * tanV), low = Math.atan(-front * tanV) + pitch;
        cam.position.set(0, Math.tan(low) * d - 0.6, d + 2); cam.rotation.set(pitch, 0, 0); cam.far = 260; cam.updateProjectionMatrix();
      }
      return { press: press, next: function (m) { want = m; }, reset: function () { slabs.forEach(function (sl) { sl.to = 0; }); if (stage) stage.redraw(); }, api: { frame: frame, resize: resize },
        hit: function (e) {
          var b = host.getBoundingClientRect(), r = pend || (pend = new T.Raycaster()); r.setFromCamera(new T.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), cam);
          var x = r.intersectObjects(ctx.pickables, false)[0]; return x ? { m: x.object.userData.m, v: Math.max(0.45, Math.min(1, 0.65 + x.object.worldToLocal(x.point.clone()).z * 0.12)) } : null;
        } };
    }
    // tap and drag across the 3D keys: straight to the sound, the picture follows
    var fingers = {};
    function down(e) {
      if (!view || !host.classList.contains('nd-on') || e.target.closest('a,button,input')) return;
      var h = view.hit(e); if (!h) return;
      e.preventDefault(); fingers[e.pointerId] = h.m; try { host.setPointerCapture(e.pointerId); } catch (x) {} DR.Input.noteOn(h.m, h.v, 'mouse');
    }
    function move(e) {
      if (!(e.pointerId in fingers)) { if (view && e.pointerType === 'mouse' && host.classList.contains('nd-on')) host.style.cursor = !e.target.closest('a,button') && view.hit(e) ? 'pointer' : ''; return; }
      var h = view.hit(e); if (!h || h.m === fingers[e.pointerId]) return;
      DR.Input.noteOff(fingers[e.pointerId], 'mouse'); fingers[e.pointerId] = h.m; DR.Input.noteOn(h.m, h.v, 'mouse');
    }
    function up(e) { if (e.pointerId in fingers) { DR.Input.noteOff(fingers[e.pointerId], 'mouse'); delete fingers[e.pointerId]; } }
    host.addEventListener('pointerdown', down); host.addEventListener('pointermove', move); host.addEventListener('pointerup', up); host.addEventListener('pointercancel', up);
    return { stop: function () {
      if (dead) return; dead = true; off(); DR.Input.capture(false); DR.Input.setBase(base0); if (stage) stage.dispose(); ui.remove();
      host.removeEventListener('pointerdown', down); host.removeEventListener('pointermove', move); host.removeEventListener('pointerup', up); host.removeEventListener('pointercancel', up);
    }, handle: function () { return stage; } };
  }

  /* ---------- the map ---------- */
  var seen = null;   // stars per level the last time the map was drawn in this tab: what is new rises in front of you
  function realm(host, json, o) {
    var D = JSON.parse(json), sel = D.selected, view = null, U = 1 / 46;
    var now = {}; D.ts.forEach(function (t) { t.stars.forEach(function (s, i) { now[t.key + i] = s; }); });
    var old = seen || now; seen = now;
    function X(t) { return (t.x * 10 - 500) * U; } function Z(t) { return (t.y * 6.8 - 325) * U; }
    var stage = ND.stage(host, { fov: 34, camera: [0, 17, 15], look: [0, 0, 0.6], build: function (ctx) {
      var T = ctx.THREE, S = ctx.scene, cam = ctx.camera, isles = {}, rise = [], mats = {}, pin, target = new T.Vector3(), aim = new T.Vector3(), halfW = 11;
      lights(T, S, 0xe4e9ff, 1.9);
      function mat(c, rough) { var k = c + (rough || ''); return mats[k] || (mats[k] = new T.MeshStandardMaterial({ color: new T.Color(c), roughness: rough || 0.82, flatShading: false })); }
      var sea = new T.Mesh(new T.PlaneGeometry(90, 70), new T.MeshBasicMaterial({ color: 0x101936 })); sea.rotation.x = -Math.PI / 2; sea.position.y = -0.02; S.add(sea);
      // a chart's grid on the water
      var gp = []; for (var g = -40; g <= 40; g += 2.2) gp.push(g, 0, -30, g, 0, 30, -40, 0, g * 0.75, 40, 0, g * 0.75);
      var gg = new T.BufferGeometry(); gg.setAttribute('position', new T.Float32BufferAttribute(gp, 3)); S.add(new T.LineSegments(gg, new T.LineBasicMaterial({ color: 0x1b2650 })));
      var R = DR.Art.rng('realm'), up = new T.Object3D();
      D.ts.forEach(function (t) {
        var G = new T.Group(), out = DR.Art.outline(74, t.key).map(function (p) { return [p[0] * U, p[1] * U]; }), n = t.stars.length || 1, r2 = DR.Art.rng('prov:' + t.key), a0 = r2() * Math.PI * 2;
        G.position.set(X(t), 0, Z(t)); G.userData = { key: t.key, lift: 0 }; S.add(G); isles[t.key] = G;
        var polar = out.map(function (p) { return [Math.atan2(p[1], p[0]), Math.hypot(p[0], p[1])]; }).sort(function (a, b) { return a[0] - b[0]; });
        function rad(a) { a = Math.atan2(Math.sin(a), Math.cos(a)); for (var i = 0; i < polar.length; i++) if (polar[i][0] >= a) { var q = polar[i], p = polar[(i + polar.length - 1) % polar.length], w = i ? (a - p[0]) / (q[0] - p[0] || 1) : 0.5; return p[1] + (q[1] - p[1]) * w; } return polar[0][1]; }
        function solid(pts, h, m, bevel) {
          var s = new T.Shape(); pts.forEach(function (p, i) { if (i) s.lineTo(p[0], -p[1]); else s.moveTo(p[0], -p[1]); });
          var ge = new T.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false }); ge.rotateX(-Math.PI / 2); var me = new T.Mesh(ge, m); me.scale.y = h; me.userData.key = t.key; ctx.pickables.push(me); G.add(me); return me;
        }
        var base = t.open ? DR.Art.mix(t.color, '#121830', 0.38) : '#2a3258';
        solid(out.map(function (p) { return [p[0] * 1.07, p[1] * 1.07]; }), 0.14, mat(t.open ? '#c9b286' : '#39426c', 0.95));
        t.stars.forEach(function (st, j) {
          var a1 = a0 + j / n * Math.PI * 2, a2 = a0 + (j + 1) / n * Math.PI * 2, mid = (a1 + a2) / 2, c = n > 1 ? [Math.cos(mid) * 0.05, Math.sin(mid) * 0.05] : [0, 0], pts = n > 1 ? [c] : [], gap = n > 1 ? 0.02 : 0;
          for (var i = 0; i <= 14; i++) { var a = a1 + gap + (a2 - a1 - 2 * gap) * i / 14, r = rad(a) * 0.985; pts.push([Math.cos(a) * r, Math.sin(a) * r]); }
          var low = t.open ? 0.3 : 0.2, h = st ? 0.5 + st * 0.17 : low, me = solid(pts, h, mat(st ? D.banner : base, st ? 0.6 : 0.88));
          if (st && !old[t.key + j] && !ctx.still) { me.scale.y = low; rise.push({ me: me, h: h, wait: 0.5 + rise.length * 0.25 }); }
        });
        mark(T, G, t, mat, R);
        if (t.conq) {
          var pole = new T.Mesh(new T.CylinderGeometry(0.035, 0.035, 1.9, 6), mat('#e8d9b8')); pole.position.set(0.9, 1.6, -0.3); G.add(pole);
          var fl = new T.Mesh(new T.BoxGeometry(0.85, 0.5, 0.05), mat(D.banner, 0.6)); fl.position.set(1.33, 2.25, -0.3); G.add(fl);
          if (t.mast) { var star = new T.Mesh(new T.SphereGeometry(0.13, 10, 8), mat(GOLD, 0.3)); star.position.set(0.9, 2.62, -0.3); G.add(star); }
        }
        var tex = textTexture(T, 512, 160, function (c, w) {
          c.textAlign = 'center'; c.lineJoin = 'round'; c.font = '600 46px Cinzel, serif'; var nm = t.name.toUpperCase(), fs = 46; while (c.measureText(nm).width > 490 && fs > 26) { fs -= 2; c.font = '600 ' + fs + 'px Cinzel, serif'; }
          c.lineWidth = 12; c.strokeStyle = '#090c18'; c.strokeText(nm, w / 2, 56); c.fillStyle = t.open ? '#f0e7d3' : '#a3a7bd'; c.fillText(nm, w / 2, 56);
          var done = t.stars.filter(Boolean).length, l = t.open ? done + ' / ' + t.stars.length + ' provinces' : 'locked'; c.font = '600 32px Inter, sans-serif'; c.lineWidth = 10; c.strokeText(l, w / 2, 108); c.fillStyle = t.conq ? GOLD : '#c4bba6'; c.fillText(l, w / 2, 108);
        });
        var sp = new T.Sprite(new T.SpriteMaterial({ map: tex, transparent: true, depthTest: false })); sp.scale.set(4.3, 1.34, 1); sp.position.set(0, 0.35, 2.25); sp.renderOrder = 5; G.add(sp);
      });
      // the road over the water: gold as far as you got
      var curve = new T.CatmullRomCurve3(D.ts.map(function (t) { return new T.Vector3(X(t), 0.06, Z(t)); }), false, 'catmullrom', 0.4), cur = Math.max(0, D.ts.findIndex(function (t) { return t.key === D.current; })),
        cnt = 150, dash = new T.InstancedMesh(new T.BoxGeometry(0.16, 0.08, 0.3), new T.MeshStandardMaterial({ roughness: 0.5 }), cnt), cc = new T.Color();
      for (var i = 0; i < cnt; i++) {
        var u = i / (cnt - 1), p = curve.getPoint(u), q = curve.getTangent(u); up.position.copy(p); up.lookAt(p.x + q.x, p.y, p.z + q.z); up.updateMatrix(); dash.setMatrixAt(i, up.matrix); dash.setColorAt(i, cc.set(u * (D.ts.length - 1) <= cur ? GOLD : '#59628f'));
      }
      dash.frustumCulled = false; S.add(dash);
      var here = isles[D.current];
      if (here) {
        pin = new T.Group(); var a = new T.Mesh(new T.ConeGeometry(0.3, 0.75, 16), mat(GOLD, 0.35)); a.rotation.x = Math.PI; var b = new T.Mesh(new T.SphereGeometry(0.33, 16, 12), mat(GOLD, 0.35)); b.position.y = 0.48; pin.add(a, b); pin.position.set(here.position.x - 0.95, 2.1, here.position.z - 0.35); S.add(pin);
      }
      var ring = new T.Mesh(new T.TorusGeometry(2.05, 0.045, 8, 60), new T.MeshBasicMaterial({ color: 0xf6d38a })); ring.rotation.x = Math.PI / 2; ring.scale.set(1.12, 0.88, 1); S.add(ring);
      function place(jump) {
        var G = isles[sel]; ring.visible = !!G; if (!G) return; ring.position.set(G.position.x, 0.1, G.position.z);
        aim.set(halfW < 8 ? Math.max(-10.9 + halfW, Math.min(10.9 - halfW, G.position.x)) : 0, 0, halfW < 8 ? G.position.z * 0.8 + 0.6 : 0.5); if (jump || ctx.still) target.copy(aim);
      }
      var dist = 24, dir = new T.Vector3(0, 0.86, 0.51);
      function camera() { cam.position.copy(target).addScaledVector(dir, dist); cam.lookAt(target); }
      view = { select: function (k) { sel = k; place(false); if (ctx.still) camera(); } };
      return {
        pick: function (ob) { if (o && o.onPick && ob.userData.key) o.onPick(ob.userData.key); },
        resize: function (w, h) { var asp = w / h, tv = Math.tan(17 * Math.PI / 180); halfW = w < 620 ? 5.4 : 11.4; dist = Math.max(halfW / (tv * asp), w < 620 ? 0 : 7.6 * 0.83 / tv); place(true); camera(); },
        frame: function (t, dt) {
          target.lerp(aim, ctx.still ? 1 : 1 - Math.exp(-dt * 6)); camera();
          for (var k in isles) { var G = isles[k], y = k === sel ? 0.22 : 0; G.position.y += (y - G.position.y) * (ctx.still ? 1 : 1 - Math.exp(-dt * 9)); }
          if (pin) pin.position.y = 2.1 + (ctx.still ? 0 : Math.sin(t * 2.2) * 0.12);
          rise.forEach(function (r) { if ((r.wait -= dt) > 0) return; r.me.scale.y += (r.h - r.me.scale.y) * (1 - Math.exp(-dt * 5)); });
        }
      };
    } });
    return { select: function (k) { sel = k; if (view) view.select(k); if (stage) stage.redraw(); }, stop: function () { if (stage) stage.dispose(); }, handle: function () { return stage; } };
  }
  /* One small landmark per territory, so the land is known by its shape and not only by its colour. */
  function mark(T, G, t, mat, R) {
    var open = t.open, c = function (hex) { return mat(open ? hex : '#3d4673', 0.85); };
    function add(ge, m, x, y, z, rx, rz) { var me = new T.Mesh(ge, m); me.position.set(x, y, z); me.rotation.set(rx || 0, 0, rz || 0); G.add(me); return me; }
    var y = 0.3 + (t.stars.filter(Boolean).length ? 0.5 : 0);
    if (t.key === 'ivory') { [0, 1, 2, 3, 4].forEach(function (i) { add(new T.BoxGeometry(0.2, 0.34, 0.75), c('#f4ecd9'), -0.46 + i * 0.23, y + 0.15, -0.35); }); [0, 1, 3].forEach(function (i) { add(new T.BoxGeometry(0.12, 0.2, 0.45), c('#15151d'), -0.35 + i * 0.23, y + 0.4, -0.48); }); }
    else if (t.key === 'sharpwood') [[-0.5, -0.4, 1.1], [0, -0.75, 1.4], [0.45, -0.3, 1], [-0.05, -0.1, 0.8]].forEach(function (p) { add(new T.ConeGeometry(0.28, p[2], 7), c('#2f6e4c'), p[0], y + p[2] / 2, p[1]); });
    else if (t.key === 'highlands') [[-0.45, -0.4, 1.2], [0.25, -0.55, 1.7], [0.6, -0.15, 0.9]].forEach(function (p) { add(new T.ConeGeometry(p[2] * 0.42, p[2], 5), c('#a6aed2'), p[0], y + p[2] / 2, p[1]); add(new T.ConeGeometry(p[2] * 0.15, p[2] * 0.36, 5), c('#ffffff'), p[0], y + p[2] * 0.83, p[1]); });
    else if (t.key === 'vale') [0.75, 0.52, 0.29].forEach(function (r, i) { add(new T.TorusGeometry(r, 0.09, 8, 24, Math.PI), c(['#e08a5c', '#f0c46a', '#f4ecd9'][i]), 0, y - 0.05, -0.4); });
    else if (t.key === 'marsh') [[-0.5, -0.3, 1], [-0.3, -0.6, 1.3], [0, -0.3, 1.1], [0.25, -0.55, 1.4], [0.5, -0.25, 0.9]].forEach(function (p) { add(new T.CylinderGeometry(0.03, 0.04, p[2], 5), c('#7fb8a8'), p[0], y + p[2] / 2, p[1]); add(new T.CapsuleGeometry(0.08, 0.24, 3, 8), c('#6b4a32'), p[0], y + p[2], p[1]); });
    else if (t.key === 'pass') [0, 1, 2, 3].forEach(function (i) { add(new T.BoxGeometry(0.3, 0.3 + i * 0.3, 0.6), c('#e6bd62'), -0.5 + i * 0.33, y + 0.15 + i * 0.15, -0.4); });
    else if (t.key === 'citadel') [[-0.5, 0.9], [0, 1.35], [0.5, 0.9]].forEach(function (p) { add(new T.CylinderGeometry(0.2, 0.23, p[1], 8), c('#d9d2ea'), p[0], y + p[1] / 2, -0.4); add(new T.ConeGeometry(0.29, 0.45, 8), c('#7b4f95'), p[0], y + p[1] + 0.22, -0.4); });
    else if (t.key === 'bayou') { add(new T.TorusGeometry(0.42, 0.11, 8, 20, Math.PI), c('#e2b25a'), 0.05, y + 0.45, -0.4, Math.PI); add(new T.CylinderGeometry(0.1, 0.1, 1.1, 8), c('#e2b25a'), -0.37, y + 0.95, -0.4); add(new T.ConeGeometry(0.32, 0.5, 12, 1, true), c('#f0c874'), 0.47, y + 0.65, -0.4, Math.PI); }
    else if (t.key === 'summit') { for (var i = 0; i < 12; i++) { var a = i / 12 * Math.PI * 2; add(new T.SphereGeometry(0.11, 8, 6), c(['#f0e7d3', '#d05e6a', '#e2b25a'][i % 3]), Math.cos(a) * 0.72, y + 0.75 + Math.sin(a) * 0.72, -0.4); } }
    else add(new T.ConeGeometry(0.4, 1, 6), c(t.color), 0, y + 0.5, -0.4);
  }
  DR.Road3D = { hero: hero, realm: realm };
})();
