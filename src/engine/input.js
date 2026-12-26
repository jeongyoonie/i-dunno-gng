// Keyboard and mouse, with free-cursor looking when pointer lock is refused, and thumbs on touch screens.
const KEYS = {
  fwd: ['KeyW', 'ArrowUp'], back: ['KeyS', 'ArrowDown'], left: ['KeyA', 'ArrowLeft'], right: ['KeyD', 'ArrowRight'],
  run: ['ShiftLeft', 'ShiftRight'], crouch: ['ControlLeft', 'KeyC'], light: ['KeyF'], use: ['KeyE', 'Enter'], cover: ['KeyQ'], breath: ['Space'],
  swing: ['Mouse0', 'KeyR'], hang: ['KeyH'], pause: ['Escape', 'KeyP'], r1: ['Digit1', 'Numpad1'], r2: ['Digit2', 'Numpad2'], r3: ['Digit3', 'Numpad3'],
};
const TOUCH = [['use', 'Use'], ['light', 'Light'], ['cover', 'Cover'], ['breath', 'Breath'], ['run', 'Run'], ['crouch', 'Low'], ['swing', 'Hit'], ['hang', 'Hang up']];

export class Input {
  constructor(el) {
    this.el = el;
    this.down = new Set(); this.edge = new Set();
    this.dx = this.dy = 0;
    this.stick = [0, 0];
    this.enabled = false;      // true while the player has control and no menu is up
    this.free = false;         // pointer lock was refused: the cursor turns you, and keeps turning you at the edges
    this.touch = matchMedia('(pointer: coarse)').matches && !matchMedia('(pointer: fine)').matches;
    const press = c => { if (!this.down.has(c)) this.edge.add(c); this.down.add(c); };
    addEventListener('keydown', e => {
      if (e.target.tagName === 'INPUT') return;
      if (['Space', 'ArrowUp', 'ArrowDown', 'Tab'].includes(e.code) || (e.ctrlKey && /Key[WASDFCHQE]/.test(e.code))) e.preventDefault();
      press(e.code);
    });
    addEventListener('keyup', e => this.down.delete(e.code));
    addEventListener('blur', () => this.down.clear());
    addEventListener('mousedown', e => { if (e.target === el || this.locked) press('Mouse' + e.button); });
    addEventListener('mouseup', e => this.down.delete('Mouse' + e.button));
    addEventListener('mousemove', e => {
      this.cx = e.clientX / innerWidth;
      if (this.locked || (this.free && this.enabled)) { this.dx += e.movementX; this.dy += e.movementY; }
    });
    addEventListener('contextmenu', e => e.preventDefault());
    el.addEventListener('click', () => this.enabled && this.lock());
    document.addEventListener('pointerlockchange', () => { if (this.locked) this.had = true; else this.onunlock?.(); });
    if (this.touch) this.thumbs();
  }

  get locked() { return document.pointerLockElement === this.el; }

  lock() {
    if (this.touch || this.free || this.locked) return;
    // Refused for good (a sandboxed frame), or only for the second after Esc? If it ever worked, ask again.
    const no = () => { if (this.had) setTimeout(() => this.enabled && this.lock(), 700); else this.free = true; };
    try { const p = this.el.requestPointerLock(); if (p?.catch) p.catch(no); else document.addEventListener('pointerlockerror', no, { once: true }); } catch { no(); }
  }

  unlock() { if (this.locked) document.exitPointerLock(); }

  held(a) { return KEYS[a].some(c => this.down.has(c)); }
  hit(a) { return KEYS[a].some(c => this.edge.has(c)); }
  /** Which reply was picked this frame: 0, 1, 2 or -1. A single reply also takes E. */
  reply(n) { return ['r1', 'r2', 'r3'].slice(0, n).findIndex(a => this.hit(a)) + (n === 1 && this.hit('use') ? 1 : 0); }

  axis() {
    const x = this.held('right') - this.held('left') + this.stick[0], y = this.held('fwd') - this.held('back') + this.stick[1], l = Math.hypot(x, y);
    return l > 1 ? [x / l, y / l] : [x, y];
  }

  end() {
    this.edge.clear();
    this.dx = this.dy = 0;
    if (this.free && this.enabled && this.cx !== undefined) this.dx = (Math.max(0, this.cx - 0.93) - Math.max(0, 0.07 - this.cx)) * 260;
  }

  thumbs() {
    const box = this.box = document.createElement('div');
    box.id = 'thumbs';
    box.innerHTML = TOUCH.map(([a, t]) => `<button data-a="${a}">${t}</button>`).join('') + '<button data-a="pause" class="hold">Hold</button>';
    document.body.append(box);
    for (const b of box.children) {
      const c = KEYS[b.dataset.a][0], toggle = ['run', 'crouch'].includes(b.dataset.a);
      b.addEventListener('pointerdown', e => {
        e.preventDefault();
        if (toggle && this.down.has(c)) { this.down.delete(c); b.classList.remove('on'); return; }
        this.edge.add(c); this.down.add(c); b.classList.add('on');
      });
      const up = () => { if (!toggle) { this.down.delete(c); b.classList.remove('on'); } };
      b.addEventListener('pointerup', up); b.addEventListener('pointercancel', up);
    }
    const live = new Map();
    this.el.addEventListener('pointerdown', e => live.set(e.pointerId, { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, move: e.clientX < innerWidth * 0.42 }));
    addEventListener('pointermove', e => {
      const p = live.get(e.pointerId);
      if (!p) return;
      if (p.move) this.stick = [(e.clientX - p.x0) / 55, (p.y0 - e.clientY) / 55].map(n => Math.max(-1, Math.min(1, n)));
      else { this.dx += (e.clientX - p.x) * 2.4; this.dy += (e.clientY - p.y) * 2.4; }
      p.x = e.clientX; p.y = e.clientY;
    });
    const end = e => { if (live.get(e.pointerId)?.move) this.stick = [0, 0]; live.delete(e.pointerId); };
    addEventListener('pointerup', end); addEventListener('pointercancel', end);
  }
}
