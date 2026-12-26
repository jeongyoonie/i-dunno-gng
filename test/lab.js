// A bare floor to try the actors on. Dev builds only: G.goto(0, 'officer' | 'held' | 'neighbour' | 'unit'), or 'who you' for any figure, just standing there (G.level.who).
import { Level } from '../src/engine/world.js';
import { Actor } from '../src/actors/actor.js';
import { Officer, eta } from '../src/actors/officer.js';
import { Held } from '../src/actors/held.js';
import { Neighbour } from '../src/actors/neighbour.js';
import { Unit } from '../src/actors/unit.js';

export const lab = {
  card: 'Lab', clock: '03:06',
  build(g, cp) {
    const L = new Level(g), { player: p, view: v } = g;
    L.space = 'corridor';
    L.room({ x0: 0, z0: 0, x1: 12, z1: 8, wall: 'corridor', floor: 'concrete_floor' });
    L.room({ x0: 12.16, z0: 0, x1: 16, z1: 4 });
    L.box('concrete', 5, 0, 3, 5.4, 2.45, 8, { wall: true });
    const d = L.door({ x: 12.08, z: 2, face: 'w' });
    L.prop('wardrobe', 10, 7.6, { face: 'n' });
    const hide = L.hide({ at: [10, 1.1, 7.25], eye: [10, 1.45, 7.6], yaw: 0, sound: 'wardrobe_open' });
    L.light({ x: 3, y: 2.2, z: 4, i: 6, d: 9 }); L.light({ x: 9, y: 2.2, z: 4, i: 6, d: 9 });
    L.start = function* () {
      v.fx.fade = 0;
      p.put(1, 0, 1, -Math.PI / 2);
      if (cp === 'officer') new Officer(L, { x: 11, z: 4 }).rounds([{ x: 11.5, z: 2, yaw: Math.PI / 2, d, enter: { x: 14, z: 2 } }, { x: 8, z: 0.4, yaw: Math.PI }]);
      if (cp === 'held') { new Held(L, { x: 8, z: 2 }); p.hammer = true; }
      if (cp === 'neighbour') new Neighbour(L, 'b', { x: 9, z: 2, creep: 1.2, says: ['n1_telly'] });
      if (cp === 'unit') { p.cord = true; new Unit(L, 'unit_para', { hero: 0, route: [{ x: 8, z: 1 }, { x: 8, z: 7, say: 'u12_hello' }, { x: 11, z: 5 }] }); L.caught = u => { L.got = u; }; }
      if (cp.startsWith('who ')) { L.who = new Actor(L, cp.slice(4), { x: 7, z: 2, yaw: -Math.PI / 2 }); L.solid(6.83, 0, 1.83, 7.17, 1.7, 2.17, { body: true }); }
      if (cp === 'eta') eta(g, 2, () => { L.arrived = true; });
      yield;
    };
    L.hide1 = hide; L.d1 = d;
    return L;
  },
};
