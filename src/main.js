import { loadPack, has, json, list } from './engine/pack.js';
import { loadMaterials } from './engine/materials.js';
import { loadProps, loadChars } from './engine/models.js';
import { Game } from './engine/game.js';
import { Player } from './engine/player.js';
import { U } from './engine/render.js';
import { chapters } from './levels/index.js';

const load = document.getElementById('load'), say = k => { load.textContent = `Connecting ${Math.round(k * 100)}%`; };

async function boot() {
  await loadPack(k => say(k * 0.7));
  await Promise.all(['500 20px Barlow', '600 20px Barlow', '400 20px "Plex Mono"'].map(f => document.fonts.load(f)));
  const names = dir => Object.keys(json(dir + '/meta.json')).filter(k => has(`${dir}/${k}.webp`));
  await loadMaterials(names('tex'), names('decal'), k => say(0.7 + k * 0.2));
  await loadProps();
  await loadChars(list('char/').map(p => p.slice(5, -4)));
  say(1);
  const g = window.G = new Game(document.getElementById('view'), chapters);
  g.player = new Player(g);
  g.phone.mount(g.player.hands.screen);
  document.getElementById('boot').remove();
  g.quit();
  let last = performance.now();
  const frame = now => {
    requestAnimationFrame(frame);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (g.manual) return;                      // the test bot turns the handle itself
    if (g.paused) U.time.value += dt; else g.tick(dt);
    g.view.render();
  };
  requestAnimationFrame(frame);
}

boot().catch(e => {
  console.error(e);
  load.textContent = /webgl/i.test(e) ? 'This needs a browser with WebGL 2, and it is switched off or missing here.' : `The call could not be connected. (${e.message})`;
});
