// All assets travel in one blob: u32 index length, JSON {path: [offset, length]}, bytes.
// It is either inlined as base64 (the double-click build) or fetched beside the page (the web build).
let index = {}, data, base;

export async function loadPack(progress) {
  const el = document.getElementById('pack');
  if (el) {
    const s = atob(el.textContent);
    el.remove();
    data = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) data[i] = s.charCodeAt(i);
  } else {
    const res = await fetch('game.bin');
    if (!res.ok) throw new Error('game.bin ' + res.status);
    const total = +document.documentElement.dataset.pack || 1, parts = [];
    let got = 0;
    for (const r = res.body.getReader(); ;) {
      const { done, value } = await r.read();
      if (done) break;
      parts.push(value);
      progress((got += value.length) / total);
    }
    data = new Uint8Array(got);
    let o = 0;
    for (const p of parts) { data.set(p, o); o += p.length; }
  }
  const n = new DataView(data.buffer).getUint32(0, true);
  index = JSON.parse(new TextDecoder().decode(data.subarray(4, base = 4 + n)));
}

export const has = p => p in index;
export const list = prefix => Object.keys(index).filter(p => p.startsWith(prefix));
export const bytes = p => data.slice(base + index[p][0], base + index[p][0] + index[p][1]);
export const json = p => (has(p) ? JSON.parse(new TextDecoder().decode(bytes(p))) : {});

export async function image(path, type = 'image/webp') {
  const img = new Image(), url = URL.createObjectURL(new Blob([bytes(path)], { type }));
  img.src = url;
  await img.decode();
  URL.revokeObjectURL(url);
  return img;
}
