import { NOTES } from '../story/lines.js';

// Subtitles the British way: black boxes, and a colour for each voice.
const INK = { OPERATOR: 'y', WOMAN: 'c', LEAH: 'c', 'RECORDED MESSAGE': 'g', NEIGHBOUR: 'g', CONTROL: 'g' };
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
export const mmss = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const times = n => (n === 1 ? 'once' : n === 2 ? 'twice' : `${n} times`);

export class UI {
  constructor(g) {
    this.g = g;
    const root = this.root = document.getElementById('ui');
    for (const k of ['todoBox', 'rec', 'dot', 'prompt', 'hang', 'lung', 'foot', 'over']) root.append(this[k] = el('div', k));
    this.foot.append(this.msg = el('div', 'msg'), this.replies = el('div', 'replies'), this.caps = el('div', 'caps'));
    this.caps.setAttribute('aria-live', 'polite');
    this.hang.append(el('kbd', '', 'H'), el('span', '', 'Hold to hang up'));
    this.subs = [];
    addEventListener('keydown', e => {
      if (e.target.tagName === 'INPUT') return;
      if (this.paper && ['KeyE', 'Escape', 'Enter', 'Space'].includes(e.code) && performance.now() - this.paper.at > 250) { e.stopImmediatePropagation(); this.shut(); }
    }, true);
  }

  // ── While playing ──────────────────────────────────────────────────────────
  say(who, text, secs) {
    if (!this.g.settings.captions) return;
    const p = el('p', who ? INK[who] ?? (who === this.g.name.toUpperCase() ? 'y' : 'w') : 'fx'), s = el('span');
    if (who) s.append(el('b', '', who + ' '));
    s.append(who ? text.replace(/ \.\.\. /g, ' … ') : text);
    p.append(s);
    this.caps.append(p);
    const sub = { p, t: secs };
    this.subs.push(sub);
    if (this.subs.length > 3) this.subs.shift().p.remove();
    return sub;
  }

  /** A short plain sentence: it's locked, it's stuck. */
  note1(t) { this.msg.textContent = t; this.msgT = 2.6; this.msg.classList.add('on'); }
  todo(t) { this.todoBox.textContent = t; this.todoT = 7; this.todoBox.classList.add('on'); }
  saved() { this.rec.textContent = 'Call recorded'; this.recT = 2.4; this.rec.classList.add('on'); }

  ask(options, cb) {
    this.replies.replaceChildren(...(options ?? []).map((t, i) => {
      const b = el('button', '', undefined);
      b.append(el('kbd', '', options.length === 1 && !this.g.input.touch ? 'E' : i + 1), el('span', '', t));
      b.onclick = () => cb(i);
      return b;
    }));
  }

  update(dt) {
    const { g } = this, p = g.player, f = g.over ? null : p?.grip ?? p?.focus;       // grip: {label, k} while your hands are busy
    for (const s of this.subs) if ((s.t -= dt) <= 0) s.p.remove();
    this.subs = this.subs.filter(s => s.t > 0);
    for (const [k, t] of [['msg', 'msgT'], ['todoBox', 'todoT'], ['rec', 'recT']]) if (this[t] > 0 && (this[t] -= dt) <= 0) this[k].classList.remove('on');
    const text = !f || this.paper ? '' : typeof f.label === 'function' ? f.label() : f.label ?? 'Use';
    if (text !== this.was) {
      this.was = text;
      this.prompt.replaceChildren(...(text ? [el('kbd', '', g.input.touch ? 'Use' : 'E'), el('span', '', text)] : []));
      this.dot.classList.toggle('on', !!text);
    }
    this.prompt.style.setProperty('--k', f?.k ?? (f?.hold ? p.press / f.hold : 0));
    this.hang.classList.toggle('on', !!g.onHang && !g.over);
    this.hang.style.setProperty('--k', (g.hanging ?? 0) / 1.2);
    const air = p?.holding || p?.tired > 0;
    this.lung.classList.toggle('on', !!air && !g.over);
    if (air) this.lung.style.setProperty('--k', p.breath);
  }

  clear() {
    this.subs.forEach(s => s.p.remove());
    this.subs = [];
    for (const k of ['msg', 'todoBox', 'rec']) this[k].classList.remove('on');
    this.replies.replaceChildren();
    this.prompt.replaceChildren(); this.was = ''; this.dot.classList.remove('on'); this.lung.classList.remove('on');
    this.shut();
    this.screen(null);
  }

  // ── Paper ──────────────────────────────────────────────────────────────────
  /** Hold something up and read it. Returns a condition: true once it is put down. */
  read(key) {
    const { g } = this, n = NOTES[key], me = (g.name ?? '').trim() || 'Caller', fill = s => s.replaceAll('{NAME}', me);
    this.shut();
    const o = el('div', 'paper'), b = el('button', 'put', 'Put it down');
    o.append(el('h2', '', fill(n.t)), el('pre', '', fill(n.b)), b);
    b.onclick = () => this.shut();
    this.root.append(o);
    this.paper = { o, at: performance.now() };
    g.audio.play('cloth', { bus: 'head', vol: 0.35 });
    if (g.player) { this.wasFrozen = g.player.frozen; g.player.frozen = true; g.player.look = false; }
    const mine = this.paper;
    return () => this.paper !== mine;
  }
  shut() {
    if (!this.paper) return;
    this.paper.o.remove();
    this.paper = null;
    const p = this.g.player;
    if (p) { p.frozen = this.wasFrozen; p.look = true; }
    this.g.input.end();
  }

  // ── Full screens ───────────────────────────────────────────────────────────
  screen(kind, ...kids) {
    this.over.className = 'over' + (kind ? ' on ' + kind : '');
    this.over.replaceChildren(...kids);
    (this.over.querySelector('[autofocus]') ?? this.over.querySelector('button:not(.quiet)'))?.focus({ preventScroll: true });
  }
  button(text, fn, cls = '') { const b = el('button', cls, text); b.type = 'button'; b.onclick = fn; return b; }

  /** Black, the chapter's name, the time. Resolves when it has been read. */
  async card(title, sub) {
    this.screen('card', el('h2', '', title), el('p', '', sub ?? ''));
    await new Promise(r => setTimeout(r, this.g.quick ? 0 : 3600));
    this.over.classList.add('gone');
    await new Promise(r => setTimeout(r, this.g.quick ? 0 : 900));
    this.screen(null);
  }

  /** Somebody is ringing. cb('answer' | 'decline'). */
  ring(decline, cb) {
    const row = el('div', 'calls');
    if (decline) row.append(this.button('Decline', () => cb('decline'), 'red'));
    const yes = this.button('Answer', () => cb('answer'), 'green');
    yes.setAttribute('autofocus', '');
    row.append(yes);
    this.screen('ringing', el('p', 'who', 'Emergency'), el('p', 'sub', 'mobile'), row);
  }

  /** What is your name? cb(name) */
  who(cb) {
    const f = el('form', 'form'), i = el('input'), l = el('label', '', 'Caller name');
    i.maxLength = 16; i.autocomplete = 'off'; i.spellcheck = false; i.id = 'who'; l.htmlFor = 'who'; i.setAttribute('autofocus', '');
    const b = el('button', '', 'Tell them'); b.type = 'submit';
    f.append(l, i, b);
    f.onsubmit = e => { e.preventDefault(); const n = i.value.replace(/\s+/g, ' ').trim(); if (!n) { i.focus(); return; } this.screen(null); cb(n); };
    this.screen('name', f);
    i.focus();
  }

  hold(on) {
    if (!on) { this.screen(null); return; }
    const { g } = this, t = el('p', 'clock'), n = Math.floor(g.stats.held), t0 = performance.now();
    const tick = () => { if (!t.isConnected) return; t.textContent = mmss(n + (performance.now() - t0) / 1000); setTimeout(tick, 250); };
    this.screen('held', el('h2', '', 'On hold'), el('p', '', `You have put the caller on hold ${times(g.stats.holds)}.`), t,
      this.button('Back to the call', () => g.unpause()), this.button('Options', () => this.options(() => this.hold(true)), 'quiet'), this.button('Hang up', () => g.quit(), 'quiet'));
    tick();
  }

  dead() {
    const { g } = this;
    this.screen('ended', el('h2', '', 'Call ended'), el('p', 'clock', mmss(g.stats.time)), this.button('Redial', () => { g.input.lock(); g.resume(); }), this.button('Leave it', () => g.quit(), 'quiet'));
  }

  options(back) {
    const { g } = this, s = g.settings, f = el('div', 'form opts');
    const row = (label, input) => { const l = el('label'); l.append(el('span', '', label), input); f.append(l); };
    const range = (label, k, min, max, step) => { const i = el('input'); Object.assign(i, { type: 'range', min, max, step, value: s[k] }); i.oninput = () => { s[k] = +i.value; g.apply(); }; row(label, i); };
    const tick = (label, k) => { const i = el('input'); i.type = 'checkbox'; i.checked = !!s[k]; i.onchange = () => { s[k] = k === 'bob' ? +i.checked : i.checked; g.apply(); }; row(label, i); };
    range('Volume', 'volume', 0, 1, 0.05); range('Brightness', 'bright', 0, 1, 0.05); range('Look speed', 'sens', 0.2, 3, 0.05);
    tick('Invert look', 'invert'); tick('Subtitles', 'captions'); tick('Head movement', 'bob'); tick('Reduce flashing', 'calm');
    const q = el('select');
    for (const [v, t] of [[360, 'Tape (360 lines)'], [480, 'Broadcast (480)'], [720, 'Sharp (720)'], [240, 'Fast (240)']]) { const o = el('option', '', t); o.value = v; o.selected = v === s.lines; q.append(o); }
    q.onchange = () => { s.lines = +q.value; g.apply(); };
    row('Picture', q);
    this.screen('sheet', el('h2', '', 'Options'), f, this.controls(), this.button('Done', back));
  }

  controls() {
    const d = el('dl', 'keys');
    for (const [k, t] of this.g.input.touch ? [['Left thumb', 'Move'], ['Right thumb', 'Look']] : [['W A S D', 'Move'], ['Mouse', 'Look'], ['Shift', 'Run (loud)'], ['C', 'Crouch (quiet)'], ['F', 'Phone light'], ['E', 'Use, hide, answer'], ['Q', 'Hold a hand over the phone'], ['Space', 'Hold your breath'], ['1 2 3', 'Reply'], ['Click', 'Swing'], ['Esc', 'Put them on hold']]) d.append(el('dt', '', k), el('dd', '', t));
    return d;
  }

  /** The first screen. ready: null while loading. */
  menu({ start, resume } = {}) {
    const { g } = this, col = el('div', 'col'), warn = el('p', 'warn', 'Wear headphones. This game shows violence, strangling, stalking, body horror and a death by neglect, with loud moments and flashing light. Options has a setting to reduce the flashing.');
    if (resume) col.append(this.button('Redial', resume));
    col.append(this.button(resume ? 'New call' : 'Pick up the phone', start, resume ? 'quiet' : ''), this.button('Options', () => this.options(() => this.menu({ start, resume })), 'quiet'));
    const h = el('h1');
    h.append('Stay on', el('br'), 'the line');
    this.screen('title', h, el('p', 'sub', 'A horror story. About an hour, best in one sitting.'), col, warn);
    if (g.endings.length) this.over.append(el('p', 'seen', `Calls closed: ${g.endings.length} of 4`));
  }

  /** The form that gets filled in about you. */
  review(rows, back) {
    const t = el('table');
    for (const [k, v] of rows) { const r = el('tr'); r.append(el('th', '', k), el('td', '', String(v))); t.append(r); }
    this.screen('sheet review', el('h2', '', 'Call review'), t, this.button('Close the call', back));
  }
}
