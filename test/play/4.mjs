// Chapter 4 as somebody plays it who is careful. o.units: how many people they stand down on the way, 0, 1 or 3.

/**
 * Lives in the page: goes for unit n, up behind their back, and holds on for so many seconds. → 'down', 'free' (let go), 'caught' or 'late'. Without n it goes to the point {x, z}. → 'there'
 * careful: crouched, never where a torch or a face is turned, lets them pass and waits near where they will stand, gets behind something when a torch finds them.
 * freeze: the same, but stands still for a second when a torch comes round. careless: upright, straight at them.
 */
export function stalk({ n, x, z, style = 'careful', hold = 12, secs = 240 }) {
  const dt = 1 / 30, { player: p, input: I, level: L } = G, wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), flat = (a, b) => Math.hypot(a.x - b.x, a.z - b.z), YAW = { n: Math.PI, s: 0, e: Math.PI / 2, w: -Math.PI / 2 };
  const u = n && L.actors.find(q => q.n === n), was = L.caught, crew = () => L.actors.filter(q => q.n && !q.down), sees = (q, x, z) => L.sees(q.headAt, { x, y: 0.92, z });
  const front = (x, z, at, yaw, torch) => { const dx = x - at.x, dz = z - at.z, d = Math.hypot(dx, dz), off = a => Math.abs(wrap(Math.atan2(dx, dz) - a)); return d < 13 && (off(torch) < 0.5 || (d < 4.5 && off(yaw) < 1) || (d < 2 && off(yaw) < 1.75)); };
  // where they look now, and where they are going to: whoever has watched them knows their rounds
  const risky = (x, z) => crew().some(q => { const s = q.path[q.at]; return (front(x, z, q.pos, q.yaw, Math.atan2(q.beam.x, q.beam.z)) && sees(q, x, z)) || (q.route && flat(q.pos, s) < 5 && front(x, z, s, YAW[s.look], YAW[s.look])); });
  /** Not where they look, as far as it matters yet. Looked up once for every spot. */
  const safe = () => { const m = new Map(); return (x, z) => { if (flat(p.pos, { x, z }) > 7) return true; const k = Math.round(x * 8) * 1e4 + Math.round(z * 8); if (!m.has(k)) m.set(k, !risky(x, z)); return m.get(k); }; };
  const hides = (x, z) => crew().every(q => flat(q.pos, { x, z }) > 15 || !sees(q, x, z));
  /** The nearest place round here that will do, and the way there. */
  const refuge = (at, r0, r1, ok, by) => { for (const q of [...Array(260)].map(() => { const a = Math.random() * 7, r = r0 + Math.random() * (r1 - r0); return { x: at.x + Math.cos(a) * r, z: at.z + Math.sin(a) * r }; }).filter(q => ok(q.x, q.z)).sort((a, b) => flat(a, p.pos) - flat(b, p.pos)).slice(0, 5)) { const way = L.path(p.pos, q, by); if (way && flat(way.at(-1), q) < 0.4) return way; } return null; };
  let end = '', way = null, mode = '', plan = 0, still = 0, scared = false, leg = -1;
  L.caught = q => { end ||= 'caught'; was(q); };
  const keys = (on, how = 'KeyC') => { for (const k of ['KeyW', 'KeyC', 'ShiftLeft', 'KeyE']) I.down.delete(k); if (on) I.down.add('KeyW'); if (style !== 'careless' && how) I.down.add(how); };
  const turn = (x, y, z) => { const e = G.view.cam.position, k = dt * 5, a = wrap(Math.atan2(e.x - x, e.z - z) - p.yaw), b = Math.atan2(y - e.y, Math.hypot(x - e.x, z - e.z)) - p.pitch; p.yaw += Math.max(-k, Math.min(k, a)); p.pitch += Math.max(-k, Math.min(k, b)); return Math.abs(a); };
  for (let t = 0; t < secs && !end; t += dt) {
    if (u && p.focus?.label === 'Use the cord' && flat(p.pos, u.pos) < 1.5) {
      keys(false); I.down.add('KeyE');
      let k = 0;
      for (; k < hold && !end && (k < 0.8 || p.grip); k += dt) { G.tick(dt); if (u.down) end = 'down'; }
      I.down.delete('KeyE');
      if (k < 0.9) continue;                     // they moved off in time
      for (k = 0; k < 0.6; k += dt) G.tick(dt);
      end ||= 'free';
      break;
    }
    if (!u && flat(p.pos, { x, z }) < 0.35) { end = 'there'; break; }
    const free = style === 'careless', here = !free && risky(p.pos.x, p.pos.z), stands = u && !u.route && !u.busy, now = free ? 'go' : here || crew().some(q => q.busy) ? 'flee' : !u || stands ? 'go' : 'wait';
    if (here && !scared && style === 'freeze') still = 1;
    scared = here;
    if ((still -= dt) > 0) { keys(false); G.tick(dt); continue; }
    if ((plan -= dt) <= 0) {
      plan = 0.3;
      const last = way?.at(-1), fresh = now !== mode || (now === 'wait' && leg !== u.at);
      mode = now; leg = u?.at;
      if (now === 'go') { const to = u ? { x: u.pos.x - Math.sin(u.yaw) * 1.05, z: u.pos.z - Math.cos(u.yaw) * 1.05 } : { x, z }; way = flat(p.pos, to) > 0.3 ? L.path(p.pos, to, free ? undefined : safe()) : null; }
      if (now === 'flee') { if (hides(p.pos.x, p.pos.z)) way = null; else if (fresh || !last || !hides(last.x, last.z)) way = refuge(p.pos, 0.5, 7, hides); }
      if (now === 'wait' && (fresh || (last && risky(last.x, last.z)))) {
        const s = u.path[u.at], walk = [u.pos, ...(L.path(u.pos, s) ?? []), u.path[(u.at + 1) % u.path.length]], clear = (x, z) => walk.every((q, i) => { const r = walk[i + 1] ?? q, l = flat(q, r) || 1, k = Math.max(0, Math.min(1, ((x - q.x) * (r.x - q.x) + (z - q.z) * (r.z - q.z)) / l / l)); return Math.hypot(q.x + (r.x - q.x) * k - x, q.z + (r.z - q.z) * k - z) > 1.7; });
        const ok = (x, z) => !risky(x, z) && clear(x, z) && !sees(u, x, z);
        way = refuge(s, 2, 7, ok, safe()) ?? (ok(p.pos.x, p.pos.z) ? null : refuge(p.pos, 0.5, 8, ok));
      }
    }
    while (way?.length > 1 && flat(p.pos, way[0]) < 0.25) way.shift();
    if (stands && mode === 'go' && flat(p.pos, u.pos) < 1.45) { keys(false); turn(u.headAt.x, u.headAt.y, u.headAt.z); } else if (way?.length && flat(p.pos, way[0]) > 0.12) keys(turn(way[0].x, p.eye.y, way[0].z) < 0.7, crew().some(q => q.sure) ? 'ShiftLeft' : here ? '' : 'KeyC'); else keys(false);
    G.tick(dt);
  }
  keys(false); I.down.delete('KeyC');
  L.caught = was;
  return end || 'late';
}

export default async (h, { shots, units = 1 } = {}) => {
  const pic = n => shots && h.shot('4_' + n), is = js => h.js(c => new Function('return ' + c)(), js);
  const putDown = async () => { await h.page.waitForTimeout(260); await h.page.keyboard.press('KeyE'); await h.run(0.2); };
  /** Until it works: whoever is caught is put back, and tries again. */
  const sneak = async o => {
    for (let go = 1; ; go++) {
      const e = await h.js(stalk, o);
      if (e !== 'caught') return e;
      if (go > 4) throw Error('caught five times on the way to ' + JSON.stringify(o));
      if (await h.run(20, 'G.over') < 0) throw Error('caught, and nothing comes of it');
      await h.page.waitForFunction(() => !G.over);
      if (await is("G.save.cp === 'arena'")) await h.use(/Open the door/);
    }
  };
  // the vehicles
  await h.run(3);
  await pic('underpass');
  await h.run(20, "G.lines.some(l => l.id === 'op_4_booth')");
  await h.walk(-1, 12.4);
  await pic('vehicles');
  if (!units) { await h.use(/Take the pass/); await pic('cab'); await h.use(/Read the screen/); await h.run(0.5); await putDown(); }
  // the booth
  await h.walk(4.2, 2.3);
  await h.run(2, "G.save.cp === 'booth'");
  await pic('booth');
  await h.use(/Look closer at 6/);
  await h.run(1.2);
  await pic('code');
  await h.press('KeyA');
  await h.run(1.5);
  await pic('camera_5');
  for (let i = 1; i < 4; i++) {
    await h.press('KeyE');
    await h.face(5.7, 1.5, 3.6);
    await h.run(0.8);
    if (i === 1) await pic('nobody');
    await h.use(/Look closer at 5/);
    await h.run(1.6);
    await pic('company_' + i);
  }
  await h.press('KeyE');
  for (const k of '1711') await h.use(new RegExp(`Press ${k}$`));
  await h.use(/Unwind the cord/);
  if (!await is("G.save.cp === 'arena'")) throw Error('the code does not open the door');
  await h.press('KeyF');
  if (await is('G.player.light')) throw Error('the light does not go out');
  await h.use(/Open the door/);
  // the bays
  for (const [i, n] of [12, 22, 7].slice(0, units).entries()) {
    const r = await sneak({ n });
    if (r !== "down") throw Error(`unit ${n} is still up: ${r}`);
    await pic('down_' + n);
    await h.run(16, `G.phone.eta === 'STOOD DOWN' && G.phone.unit === 'UNIT ${String(n).padStart(2, 0)}'`);
    if (await is('G.stats.units') !== i + 1) throw Error('not counted');
    await pic('phone_' + n);
    await h.run(6, `G.save.cp === '${['one', 'two', 'arena'][i]}'`);
    await h.use(/Go through the pockets/);
    await h.run(0.5);
    await pic('pockets_' + n);
    await putDown();
  }
  if (!await is('G.flags.pass')) throw Error('no pass');
  if (units === 1) {      // the second one is let go, and has seen you
    if (await sneak({ n: 22, hold: 4 }) !== 'free') throw Error('cannot let go');
    await pic('let_go');
    await h.run(8, 'G.level.actors.some(u => u.sure)');
    if (await is('G.stats.units') !== 1) throw Error('letting go counts');
  }
  await sneak({ x: -10.9, z: -24.9 });
  await pic('exit');
  if (units < 3) await h.use(/Use the pass/);
  await h.run(1);
  // the stairs
  await h.walk(-11.6, -27.6);
  if (!await is("G.save.cp === 'exit'")) throw Error('not in the stairwell');
  await h.run(2);
  await pic('stairwell');
  await h.use(/Answer the phone/);
  await h.run(3);
  await pic('phone');
  await h.run(20, '!G.player.frozen');
  await h.walk(-12.6, -26.8);
  await h.walk(-12.6, -30.9, { straight: true, near: 0.2 });
  await h.walk(-10.9, -31, { straight: true });
  await pic('top');
  await h.use(/Open the door/);
  await h.run(1);
  await h.walk(-10.8, -32.6, { straight: true, until: 'G.over' });
  if (await is('G.stats.units') !== units) throw Error('the count is wrong: ' + await is('G.stats.units'));
  await h.next(5);
};
