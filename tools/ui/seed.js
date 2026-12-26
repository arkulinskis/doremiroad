/* Screenshots of member pages: a fresh teacher (new address every run) with an open studio, four students who joined with a
   nickname and some practice behind them, one piece of the teacher's own, and a recital. Resolves to window.SEED (full addresses
   for the pages with an id). The students' practice is made up here and only exists in the test database.
   call(name, ...args) runs a server function from the page: also used by the other scripts in this folder. */
(async function () {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 40000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $$ = (s) => Array.from(document.querySelectorAll(s));
  function type(input, value) {
    input.focus(); input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  const button = (re, root) => $$((root || '') + ' button').find((b) => re.test(b.textContent) && b.offsetParent !== null);
  async function go(hash) {
    window.UI_READY = false;
    if (location.hash === hash) window.dispatchEvent(new Event('hashchange')); else location.hash = hash;
    await until(() => window.UI_READY, hash); await sleep(300);
  }
  window.call = window.call || function (name, ...args) {
    const mod = Sk.sysmodules.mp$subscript(new Sk.builtin.str('anvil.server'));
    const fn = mod.tp$getattr(new Sk.builtin.str('call'));
    return Sk.misceval.asyncToPromise(() => Sk.misceval.callsimOrSuspendArray(fn, [name, ...args].map((x) => Sk.ffi.toPy(x)))).then((r) => Sk.ffi.toJs(r));
  };
  const iso = (d) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const day = (ago) => iso(new Date(Date.now() - ago * 864e5));
  const log = (mins) => { const o = {}; mins.forEach((m, i) => { if (m) o[day(i)] = { s: m * 60, r: Math.ceil(m / 4), c: [] }; }); return o; };
  try {
    const email = 'shots' + Date.now() + Math.random().toString(36).slice(2, 6) + '@example.com', pw = 'Hb-' + Math.random().toString(36).slice(2) + '-Kq7';
    await go('#auth/signup');
    await until(() => $$('.au-card input').length >= 3, 'sign-up');
    const inputs = $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]');
    type(inputs[0], 'Sam Rivera'); type(inputs[1], email); type(inputs[2], pw);
    const tick = $$('.au-card input[type=checkbox]')[0]; if (tick && !tick.checked) tick.click();
    button(/Create account/, '.anvil-role-btn-block').click();
    await until(() => location.hash.length > 1 && !/^#auth/.test(location.hash) && window.UI_READY, 'the first page after sign-up', 60000);
    let h = await call('studio_save', "Ms. Rivera's studio", day(0));
    if (!h.ok) throw new Error('studio: ' + h.error);
    const code = h.studio.code;
    const p = await call('piece_save', null, { title: 'Morning Walk', r: 'C5 E5 G5 E5 | F5 A5 G5:2 | E5 G5 C5+E5 D5 | C5:4', l: 'C3+E3+G3:4 | F3+A3+C4:4 | G3+B3:4 | C3+G3:4', bpm: 92 }, true, true);
    if (!p.ok) throw new Error('piece: ' + p.error);
    const rc = await call('recital_save', null, { title: 'Winter recital', date: day(-9), ends: day(-23), intro: 'Five months of work in twenty minutes. Thank you for listening.' });
    if (!rc.ok) throw new Error('recital: ' + rc.error);
    // sign out, let four students join as guests, sign in again
    await go('#landing');
    (await until(() => button(/^Sign out$/), 'the sign-out button')).click();
    await until(() => !button(/^Sign out$/), 'signed out'); await sleep(600);
    const kids = [
      ['Mia', { log: log([11, 18, 0, 20, 15, 0, 12]), hard: { 'ode-to-joy': { r6: '11011', r4: '0101' } }, songs: { 'ode-to-joy': { learn: 3, practice: 2 } }, levels: { 'ivory-1': { stars: 3, best: 98, score: 1200, clears: 2 } } }],
      ['Theo', { log: log([0, 0, 0, 0, 0, 0, 0, 0, 0, 14]), songs: { 'jingle-bells': { learn: 2 } } }],
      ['Anouk', { log: log([26, 0, 18, 30, 0, 22, 25]), songs: { 'ode-to-joy': { learn: 3, practice: 3, right: 3, left: 2 } }, hard: { 'ode-to-joy': { l3: '0111' } } }],
      ['Little Bear', { log: log([5, 6, 0, 5, 0, 7, 0]), songs: { 'jingle-bells': { learn: 3, practice: 1 } } }]];
    let token = '';
    for (const [nick, prog] of kids) {
      const r = await call('join', code, nick, prog, day(0));
      if (!r.ok && /full/.test(r.error)) break;   // payments on: a free studio has room for three
      if (!r.ok) throw new Error(nick + ': ' + r.error);
      if (nick === 'Mia') token = r.token;
    }
    const ev = [];
    [76, 76, 77, 79, 79, 77, 76, 74, 72, 72, 74, 76, 76, 74, 74].forEach((m, i) => { ev.push([i * 420, 1, m, 80 + (i % 4) * 8], [i * 420 + 360, 0, m, 0]); });
    const d1 = await call('diary_send', token, 'Bar 6 is still hard', 'Ode to Joy, right hand', 'notes', ev, null);
    if (!d1.ok) throw new Error('diary: ' + d1.error);
    const play = rc.recitals[0].play;
    for (const [nick, piece] of [['Mia', 's:ode-to-joy'], ['Anouk', 's:jingle-bells']]) {
      const r = await call('recital_send', play, nick, piece, 'notes', ev, null);
      if (!r.ok) throw new Error('recital: ' + r.error);
    }
    await go('#auth');
    await until(() => $$('.au-card input[type=password]').length, 'sign-in form'); await sleep(400);
    type($$('.au-card input[type=email]')[0], email); type($$('.au-card input[type=password]')[0], pw);
    button(/Sign in/, '.anvil-role-btn-block').click();
    await until(() => !/^#auth/.test(location.hash) && window.UI_READY, 'signed in again', 60000);
    h = await call('studio_home', day(0));
    await call('studio_assign', h.students.find((s) => s.nick === 'Mia').id, ['s:ode-to-joy:left'], 0, 0, 6, 'Count out loud', day(0));
    const mine = await call('recitals_mine');
    for (const x of mine.recitals[0].items) await call('recital_item', x.id, 'show');
    await go('#studio');
    window.SEED = { studio: '#studio', recital: '#recital', listen: '#recital/listen/' + rc.recitals[0].listen, play: '#recital/play/' + play, piece: '#piece/' + p.key,
      join: '#join/' + code, email: email, pw: pw, code: code, token: token };
    return window.SEED;
  } catch (e) {
    return { error: String(e && e.message || e), stack: String(e && e.stack || '').slice(0, 300) };
  }
})();
