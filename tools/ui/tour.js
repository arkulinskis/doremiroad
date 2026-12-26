/* Clicks through the studio features the way people use them. Run tools/ui/seed.js first (a signed-in teacher with students, a
   piece and a recital in window.SEED). Resolves to {ok, log}. Everything here happens in the test database only. */
(async function () {
  const log = [], sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 25000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(120); }
    const box = document.querySelector('.modal-content, .anvil-modal-content');
    throw new Error('timed out waiting for: ' + what + ' | on ' + location.hash + ' | dialog: ' + (box ? box.innerText.slice(0, 160).replace(/\s+/g, ' ') : 'none'));
  }
  const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s)), seen = (e) => e && e.offsetParent !== null;
  const text = () => ($('.ui-main') || document.body).innerText;
  const button = (re, root) => $$((root || '') + ' button, ' + (root || '') + ' a').find((b) => re.test(b.textContent.trim()) && seen(b));
  const dlg = () => $$('.modal-content, .anvil-modal-content').filter(seen).pop();
  const dbtn = (re) => { const d = dlg(); return d && Array.from(d.querySelectorAll('button')).find((b) => re.test(b.textContent.trim()) && seen(b)); };
  const click = async (re, root, ms) => { (await until(() => button(re, root), 'button ' + re, ms)).click(); await sleep(250); };
  const dclick = async (re, ms) => { (await until(() => dbtn(re), 'dialog button ' + re, ms)).click(); await sleep(500); };
  const gone = () => until(() => !dlg(), 'the dialog closed', 8000);
  function type(input, value) { input.focus(); input.value = value; input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true })); }
  const field = (re) => $$('label.ui-field, .ui-field').filter(seen).find((l) => re.test(l.innerText)).querySelector('input, textarea, select');
  async function go(hash) {
    window.UI_READY = false;
    if (location.hash === hash) window.dispatchEvent(new Event('hashchange')); else location.hash = hash;
    await until(() => window.UI_READY, hash); await sleep(500);
  }
  const key = async (code, ms) => { for (const t of ['keydown', 'keyup']) { window.dispatchEvent(new KeyboardEvent(t, { code: code, key: code.slice(-1).toLowerCase(), bubbles: true })); await sleep(ms || 70); } };
  async function step(name, fn) {
    if (window.TOUR && !new RegExp(window.TOUR).test(name)) return;
    log.push = function (x) { console.log('TOUR ' + x); return Array.prototype.push.call(log, x); };
    try { const r = await fn(); log.push('ok   ' + name + (r ? ': ' + r : '')); }
    catch (e) { log.push('BAD  ' + name + ': ' + (e && e.message || e)); const x = dlg(); if (x) { const b = x.parentElement.querySelector('.close'); if (b) b.click(); document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await sleep(600); } }
  }
  const tick = (re) => { const l = $$('.anvil-checkbox, .checkbox, label').filter(seen).find((x) => re.test(x.innerText) && x.querySelector('input[type=checkbox]')); const c = l.querySelector('input[type=checkbox]'); if (!c.checked) c.click(); };
  const D = DR.Stage.debug, SEED = window.SEED;
  const midi = () => {   // two tracks, 480 ticks a beat: C E G C over a C3+G3 chord, then G E C over G3
    const v = (n) => (n > 127 ? [0x80 | (n >> 7), n & 127] : [n]), str = (s) => s.split('').map((c) => c.charCodeAt(0));
    const trk = (b) => { b = b.concat([0, 255, 47, 0]); return str('MTrk').concat([0, 0, b.length >> 8, b.length & 255], b); };
    const line = (c, l) => l.flatMap((x) => { const a = [].concat(x[0]); return a.flatMap((m) => [0, 0x90 | c, m, 80]).concat(a.flatMap((m, i) => (i ? [0] : v(480 * x[1])).concat([0x80 | c, m, 0]))); });
    return new Uint8Array(str('MThd').concat([0, 0, 0, 6, 0, 1, 0, 2, 1, 224], trk([0, 255, 81, 3, 9, 39, 192].concat(line(0, [[72, 1], [76, 1], [79, 1], [84, 1], [79, 1], [76, 1], [72, 2]]))), trk(line(1, [[[48, 55], 4], [55, 4]]))));
  };
  try {
    await step('studio: give a student the suggested task', async () => {
      await go('#studio');
      const n = $$('button').filter((b) => /^Give it$/.test(b.textContent.trim())).length;
      await click(/^Give it$/); await sleep(1500);
      if (dlg()) await dclick(/^Give it$/);
      await until(() => $$('button').filter((b) => seen(b) && /^Give it$/.test(b.textContent.trim())).length < n || /Homework|Given/i.test(text()), 'the task given');
      return n + ' suggestions before';
    });
    await step('studio: choose something else, with a line', async () => {
      if (!button(/Choose something else/)) await click(/^More$/);
      await click(/Choose something else/);
      await until(() => dbtn(/^Give it$/), 'the task dialog');
      type(dlg().querySelector('input[type=text]'), 'Slowly, both hands');
      await dclick(/^Give it$/); await gone(); await sleep(900);
      await until(() => /Slowly, both hands|Homework/i.test(text()), 'the homework in the row');
    });
    await step('studio: private note', async () => {
      if (!button(/Save note/)) await click(/^More$/); const box = await until(() => $$('.ui-main textarea, .ui-main input[type=text]').find(seen), 'the note box'); type(box, 'Left wrist, ask about the recital');
      await click(/Save note/); await sleep(1200);
      const h = await call('studio_home', new Date().toISOString().slice(0, 10));
      if (!JSON.stringify(h).includes('Left wrist')) throw new Error('note not kept');
    });
    await step('piece from a MIDI file', async () => {
      await go('#piece/new');
      const t = new DataTransfer(); t.items.add(new File([midi()], 'small-waltz.mid', { type: 'audio/midi' }));
      const f = $('input[type=file]'); f.files = t.files; f.dispatchEvent(new Event('change', { bubbles: true })); await sleep(1500);
      const shapes = $$('.drp-svg .ev').length;
      if (shapes < 8) throw new Error('only ' + shapes + ' notes drawn: ' + text().slice(0, 300));
      type(field(/Name of the piece/), 'Small Waltz');
      await click(/Save the piece/);
      await until(() => /Tick|right to use/i.test(text()) || /^#piece\/(?!new)/.test(location.hash), 'an answer', 8000);
      if (/^#piece\/(?!new)/.test(location.hash)) throw new Error('saved without the rights tick');
      tick(/I may use this piece/); await click(/Save the piece/);
      await until(() => /^#piece\/(?!new)/.test(location.hash) && /Small Waltz/.test(text()), 'the piece page');
      return shapes + ' notes';
    });
    await step('a file that is not music is refused', async () => {
      await go('#piece/new');
      const t = new DataTransfer(); t.items.add(new File(['%PDF-1.4 hello'], 'score.pdf', { type: 'application/pdf' }));
      const f = $('input[type=file]'); f.files = t.files; f.dispatchEvent(new Event('change', { bubbles: true })); await sleep(900);
      const m = $$('.drp-page .anvil-role-msg-error, .anvil-role-msg-error').filter(seen).map((e) => e.innerText.trim()).join(' ');
      if (!m) throw new Error('no message'); return m;
    });
    await step('play a piece to the end, both hands', async () => {
      D.auto = true; D.timeScale = 5; D.miss = null; await go(SEED.piece.replace('#piece/', '#play/piece/') + '/both');
      await dclick(/Back to|Next/, 60000); await sleep(500); if (dlg()) await dclick(/Carry on/);
    });
    await step('a hard bar shows up after missing it, and the loop ends by itself', async () => {
      D.auto = true; D.timeScale = 5; D.miss = (e) => e.t > 6 && e.t < 9;
      let b = null;
      for (let i = 0; i < 3 && !b; i++) {
        await go('#songs'); await go('#play/song/ode-to-joy/practice');
        await until(() => dlg() && dbtn(/Try again|Play again/), 'the end of the run', 90000); await sleep(600);
        b = dbtn(/Loop/); if (!b) { await dclick(/Back to/); if (dlg()) await dclick(/Carry on/); }
      }
      if (!b) throw new Error('no loop offered after three runs');
      const offer = b.textContent.trim(); D.miss = null; b.click(); await sleep(600);
      if (dlg()) await dclick(/Carry on/);
      await until(() => location.hash.indexOf('#loop/') === 0, 'the loop page');
      await until(() => dlg() && /holds|Enough/.test(dlg().innerText), 'the loop ended', 120000);
      const end = dlg().innerText.replace(/\s+/g, ' ').slice(0, 150); await dclick(/Back to/); await sleep(400); if (dlg()) await dclick(/Carry on/);
      return offer + ' -> ' + end;
    });
    await step('two players: a score for each side', async () => {
      D.auto = true; D.timeScale = 5; await go('#songs'); await go('#bench/jingle-bells');
      await until(() => dlg() && /left|right/i.test(dlg().innerText), 'the result for two', 120000);
      const t = dlg().innerText.replace(/\s+/g, ' ').slice(0, 170); await dclick(/Back|Pick/); if (dlg()) await dclick(/Carry on/); return t;
    });
    D.auto = false; D.miss = null; D.timeScale = 1;
    await step('diary: record, keep, put it in the weekly link', async () => {
      await go('#diary'); await click(/Record the keys/); await sleep(400);
      for (const c of ['KeyZ', 'KeyC', 'KeyB', 'KeyC', 'KeyZ']) await key(c, 110);
      await click(/Stop/); await click(/Keep it on this device/); await sleep(700);
      tick(/In my weekly link/); await sleep(700);
      await go('#report'); await until(() => $$('.drr-play').some(seen), 'the recording in the report');
      const link = await until(() => { let u = ''; const o = navigator.clipboard; try { Object.defineProperty(navigator, 'clipboard', { value: { writeText: (x) => { window.__copied = x; return Promise.resolve(); } }, configurable: true }); Object.defineProperty(navigator, 'share', { value: undefined, configurable: true }); } catch (e) {} button(/Send to my teacher/).click(); u = window.__copied; return u; }, 'the weekly link', 5000);
      await go(link.slice(link.indexOf('#'))); await until(() => /Practice report/.test(text()) && $$('.drr-play').some(seen), 'the report opened from its link');
      return 'link of ' + link.length + ' characters';
    });
    await step('play by feel on a computer keyboard: no loud and soft score', async () => {
      await go('#feel'); await click(/^Start$/); await sleep(400);
      for (const c of ['KeyZ', 'KeyX', 'KeyC', 'KeyV', 'KeyB', 'KeyZ', 'KeyX', 'KeyC', 'KeyV', 'KeyB']) await key(c, 60);
      if (button(/That's it/)) await click(/That's it/); await sleep(900);
      const i = text().search(/keyboard|MIDI|touch/i); if (i < 0) throw new Error('nothing said: ' + text().slice(-400));
      return text().slice(Math.max(0, i - 60), i + 160).replace(/\s+/g, ' ');
    });
    await step('recital: record, send, take back', async () => {
      await go(SEED.play); type(field(/First name or nickname/), 'Leo');
      await click(/Record the keys/); await sleep(300); for (const c of ['KeyZ', 'KeyX', 'KeyC', 'KeyV']) await key(c, 120);
      await click(/Stop/); tick(/I'm a parent/); await click(/Send my piece/);
      await until(() => $$('.ui-main button').some((b) => seen(b) && /Take|Remove|Delete/.test(b.textContent)), 'the sent piece');
      await click(/Take|Remove|Delete/); await sleep(700); if (dlg()) await dclick(/Yes|Take|Remove|Delete|OK/); await sleep(900);
      const mine = await call('recitals_mine'); if (JSON.stringify(mine).includes('"Leo"')) throw new Error('still on the server');
    });
    await step('sign out, join as a student, homework arrives, leave', async () => {
      await go('#landing'); await click(/^Sign out$/); await until(() => button(/Begin the journey/), 'signed out'); await sleep(500);
      await go(SEED.join); type(field(/First name or nickname/), 'Noor'); tick(/I have seen/); await click(/^Join$/);
      await until(() => location.hash === '#mystudio' && /In the studio of/.test(text()), 'the student page');
      const bad = /Left wrist/.test(text()); if (bad) throw new Error("the teacher's note is visible");
      await click(/Leave the studio/); await sleep(500); if (dlg()) await dclick(/Leave|Yes|OK/);
      await until(() => !/In the studio of/.test(text()), 'left');
    });
    await step('a guest cannot read the studio or a private piece', async () => {
      const h = await call('studio_home', new Date().toISOString().slice(0, 10)).catch((e) => ({ err: 1 }));
      if (h && h.students && h.students.length) throw new Error('studio readable');
      await go(SEED.piece); if (/Morning Walk/.test(text())) throw new Error('piece readable');
      return text().trim().slice(0, 90).replace(/\s+/g, ' ');
    });
    return { ok: !log.some((l) => /^BAD/.test(l)), log: log };
  } catch (e) { log.push('STOPPED ' + (e && e.message || e)); return { ok: false, log: log }; } finally { D.auto = false; D.miss = null; D.timeScale = 1; }
})();
