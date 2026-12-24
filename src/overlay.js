// 2D layer: subtitles, chyrons, title cards. Authored on a 1920x1080 sheet.
const DELA = '"Dela Gothic One"', COND = '"Barlow Condensed"';
export const c01 = x => Math.min(1, Math.max(0, x));
export const outE = x => 1 - (1 - c01(x)) ** 4;
export function makeOverlay(w, h) {
  const canvas = Object.assign(document.createElement('canvas'), { width: w, height: h }), g = canvas.getContext('2d');
  const text = (s, x, y, size, { font = COND, col = '#fff', align = 'left', weight = 600, italic = false, a = 1, sp = 0, stroke } = {}) => {
    g.save(); g.globalAlpha *= a; g.font = `${italic ? 'italic ' : ''}${font === DELA ? 400 : weight} ${size}px ${font}`; g.textAlign = align; g.textBaseline = 'alphabetic'; g.letterSpacing = sp + 'px';
    if (stroke) { g.strokeStyle = stroke; g.lineWidth = size * .16; g.lineJoin = 'round'; g.strokeText(s, x, y); } g.fillStyle = col; g.fillText(s, x, y); g.restore();
  };
  const quad = (col, x, y, ww, hh, sk = 0, a = 1) => { g.save(); g.globalAlpha *= a; g.fillStyle = col; g.beginPath(); g.moveTo(x + sk, y); g.lineTo(x + ww + sk, y); g.lineTo(x + ww, y + hh); g.lineTo(x, y + hh); g.fill(); g.restore(); };
  let used = false, last = false, shown = false;
  return {
    canvas, g, text, quad, DELA, COND,
    begin() { last = shown; used = false; g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, w, h); g.setTransform(w / 1920, 0, 0, h / 1080, 0, 0); },
    dirty() { shown = used; return used || last; },
    mark() { used = true; },
    sub(line, t, from, to) {
      if (t < from || t > to) return; used = true;
      const a = Math.min(c01((t - from) * 6), c01((to - t) * 6));
      text('VESPER', 960, 918, 26, { align: 'center', col: '#e6ff2e', a, weight: 700, sp: 3, stroke: 'rgba(10,8,24,.85)' });
      text(line, 960, 966, 45, { align: 'center', a, stroke: 'rgba(10,8,24,.85)' });
    },
  };
}
