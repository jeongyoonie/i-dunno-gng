import * as THREE from 'three';

// The handset's screen, drawn. The picture is 360 lines high and this is a corner of it: few things, big.
export class Phone {
  constructor(g) {
    this.g = g;
    const c = this.c = document.createElement('canvas');
    c.width = 256; c.height = 456;
    this.x = c.getContext('2d');
    this.tex = new THREE.CanvasTexture(c);
    this.tex.colorSpace = THREE.SRGBColorSpace;
    Object.assign(this, { clock: null, task: '', eta: null, unit: 'UNIT 31', signal: 4, dead: false, t: 1, calling: true });
  }

  mount(mesh) {
    if (!mesh) return;
    mesh.material = new THREE.MeshBasicMaterial({ map: this.tex });
    this.tex.flipY = false;                    // glTF UVs
    mesh.material.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\ngl_Position.z=(gl_Position.z+gl_Position.w)*.04-gl_Position.w;'); };
    this.mesh = mesh;
  }

  /** Minutes, or null. Below one it is just NOW. */
  get etaText() { const e = this.eta; return e === null ? '' : typeof e === 'string' ? e : e <= 0 ? 'ON SCENE' : `${Math.ceil(e)} MIN`; }

  update(dt) {
    if ((this.t += dt) < 0.25) return;
    this.t = 0;
    const { x, g } = this, W = 256, F = (w, s) => { x.font = `${w} ${s}px Barlow, sans-serif`; };
    x.fillStyle = this.dead ? '#000' : '#0b1114'; x.fillRect(0, 0, W, 456);
    if (!this.dead) {
      x.textAlign = 'left'; x.fillStyle = '#8fa3a8'; F(500, 24);
      for (let i = 0; i < 4; i++) { x.globalAlpha = i < this.signal ? 1 : 0.25; x.fillRect(16 + i * 11, 32 - i * 6, 7, 8 + i * 6); }
      x.globalAlpha = 1;
      x.fillText(this.signal ? '999' : 'NO SIGNAL', 68, 38);
      const d = new Date(), now = this.clock ?? `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
      x.textAlign = 'center'; x.fillStyle = '#eef4f2'; F(600, 96); x.fillText(now, W / 2, 142);
      if (this.eta !== null) {
        const hot = typeof this.eta === 'number' && this.eta < 1, on = !hot || Math.floor(g.time * 2) % 2;
        x.fillStyle = on ? '#e4f03a' : '#5c6118'; x.fillRect(12, 172, W - 24, 104);
        x.fillStyle = '#11140a'; F(700, 42); x.fillText(this.unit, W / 2, 212, W - 40); F(700, 54); x.fillText(this.etaText, W / 2, 263, W - 40);
      }
      x.fillStyle = '#dbe6e5'; F(500, 33);
      let line = '', y = 330;
      for (const w of (this.task || '').split(' ')) { if (x.measureText(line + w).width > W - 28) { x.fillText(line, W / 2, y); y += 38; line = ''; } line += w + ' '; }
      x.fillText(line, W / 2, y);
    }
    this.tex.needsUpdate = true;
  }
}
