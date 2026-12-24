"""Synthesises the whole soundtrack (score + effects) from src/timeline.json. Usage: audio.py out.wav"""
import json, sys, wave
from pathlib import Path
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
T = json.loads((Path(__file__).parent.parent / 'src/timeline.json').read_text())
BEAT = T['beat'] / T['fps']
at, acc = {}, 0
for name, beats in T['shots']:
    at[name] = acc * BEAT; acc += beats
N = int((acc * BEAT) * SR)
rng = np.random.default_rng(3)
beat = lambda name: at[name] / BEAT

def tt(d): return np.arange(int(d * SR)) / SR
def filt(x, kind, f): return sosfilt(butter(2, np.clip(np.array(f) / (SR / 2), 1e-4, .99), kind, output='sos'), x)
def noise(d): return rng.standard_normal(int(d * SR))
def env(n, a, r):
    e = np.ones(n); a, r = min(n, int(a * SR)), min(n, int(r * SR))
    if a: e[:a] = np.linspace(0, 1, a)
    if r: e[-r:] *= np.linspace(1, 0, r) ** 1.6
    return e
def saw(f, d, ph=0.):
    dt = f / SR; p = (ph + dt * np.arange(int(d * SR))) % 1; y = 2 * p - 1       # polyBLEP keeps the leads from aliasing
    a = p < dt; b = p > 1 - dt; u = p[a] / dt; y[a] -= 2 * u - u * u - 1; u = (p[b] - 1) / dt; y[b] -= u * u + 2 * u + 1
    return y
hz = lambda m: 440 * 2 ** ((m - 69) / 12)

class Bus:
    def __init__(s): s.b = np.zeros((N + SR * 6, 2))
    def add(s, x, t, g=1., pan=0.):
        i = int(t * SR)
        if i < 0: x, i = x[-i:], 0
        x = x[:len(s.b) - i]; s.b[i:i + len(x)] += np.outer(x, [g * np.cos((pan + 1) * np.pi / 4), g * np.sin((pan + 1) * np.pi / 4)]) if x.ndim == 1 else x * g
pads, keys, lead, bass, drums, fx, amb = (Bus() for _ in range(7))

# ---- instruments
def supersaw(ms, d, bright=1.):
    out = np.zeros((int(d * SR), 2))
    for m in ms:
        for det in (-.13, -.06, 0, .07, .12): out += np.outer(saw(hz(m + det), d, rng.random()), [.5 - det * 2.4, .5 + det * 2.4])
    return np.stack([filt(filt(out[:, c], 'low', 5200 * bright), 'high', 180) for c in (0, 1)], 1) * env(len(out), .006, .10)[:, None] / (len(ms) * 2.6)
def ep(m, d=1.6, v=1.):
    t = tt(d); f = hz(m); return v * np.exp(-t * 2.6) * np.sin(2 * np.pi * f * t + 1.4 * v * np.exp(-t * 5) * np.sin(2 * np.pi * f * 2 * t)) * env(len(t), .003, .2)
def kick(): t = tt(.42); return np.tanh(2.2 * np.sin(2 * np.pi * (46 * t + 150 / 34 * (1 - np.exp(-34 * t)))) * np.exp(-t * 8)) + .3 * filt(noise(.42), 'high', 3000) * np.exp(-t * 260)
def snare(): t = tt(.3); return .75 * np.sin(2 * np.pi * (188 * t + 60 / 40 * (1 - np.exp(-40 * t)))) * np.exp(-t * 20) + .8 * filt(noise(.3), 'high', 1300) * np.exp(-t * 16)
def hat(o=False): d = .22 if o else .05; return filt(noise(d), 'high', 8200) * np.exp(-tt(d) * (15 if o else 75))
def reese(m, d, drive=2.4):
    t = tt(d); f = hz(m); x = saw(f * 1.004, d) + saw(f * .994, d, .3) + .8 * np.sign(np.sin(np.pi * f * t))
    lfo = .5 + .5 * np.sin(2 * np.pi * t / (BEAT / 2) - 1.2); lo, hi = filt(x, 'low', 260), filt(x, 'low', 1700)
    return (np.tanh(drive * (lo * (1 - lfo) + hi * lfo) * .55) * .6 + .7 * np.sin(2 * np.pi * f * t)) * env(len(t), .004, .05)
def boom(d=2.6, f=38, dist=2.5): t = tt(d); return np.tanh(dist * np.sin(2 * np.pi * (f * t + 90 / 12 * (1 - np.exp(-12 * t)))) * np.exp(-t * 2.2)) + .55 * filt(noise(d), 'low', 900) * np.exp(-t * 5)
def sweep(d, f0, f1, q=.5, shape=None):
    x = noise(d); out = np.zeros(len(x)); n = 24; e = np.sin(np.linspace(0, np.pi, len(x))) ** 1.5 if shape is None else shape(np.linspace(0, 1, len(x)))
    w = np.linspace(0, n - 1, len(x))
    for i in range(n): f = f0 * (f1 / f0) ** (i / (n - 1)); out += filt(x, 'band', (f * (1 - q * .5), f * (1 + q * .5))) * np.clip(1 - np.abs(w - i), 0, 1)
    return out * e * 2.2
def ring(fs, d, k): t = tt(d); return sum(np.sin(2 * np.pi * f * t + i) * np.exp(-t * (k + i * 1.1)) for i, f in enumerate(fs)) / len(fs)
def slash(): x = np.pad(ring((2350, 3720, 5210, 7300), .66, 7) * .3, (int(.05 * SR), 0)); w = sweep(.22, 1400, 9500, .7); x[:len(w)] += w; return x
def crackle(d): x = noise(d) * (rng.random(int(d * SR)) > .9985); return filt(fftconvolve(x, np.exp(-tt(.02) * 300))[:len(x)], 'high', 1500) * 3

# ---- harmony: IV-V-iii-vi in F, the anime "royal road"
BB, C, AM, DM = (58, 62, 65, 69), (60, 64, 67, 71), (57, 60, 64, 67), (62, 65, 69, 72)
def pad(ch, t, d, g=.3): pads.add(supersaw([m - 12 for m in ch] + [ch[0]], d + .8, .28) * env(int((d + .8) * SR), .5, 1.1)[:, None], t, g)

# act I: dusk
for i, ch in enumerate((BB, C, AM, DM)):
    t0 = i * 8 * BEAT; pad(ch, t0, 8 * BEAT if i < 3 else 8.6 * BEAT, .34)
    for j, k in enumerate((0, 2, 1, 3, 2, 0, 3, 1, 0, 2, 3, 1, 2, 3, 1, 2)): keys.add(ep(ch[k] + 12, 1.8, .5 + .2 * (j % 4 == 0)), t0 + j * BEAT / 2 + rng.random() * .008, .17, np.sin(j) * .5)
    bass.add(np.sin(2 * np.pi * hz(ch[0] - 24) * tt(7.5 * BEAT)) * env(int(7.5 * BEAT * SR), .05, .6), t0, .20)
for j, (b, m) in enumerate(((3, 77), (5, 76), (6, 72), (11, 74), (13, 72), (14, 67), (19, 72), (21, 76), (22, 79), (27, 77))): keys.add(ep(m + 12, 2.6, .8), b * BEAT, .16, -.2)
eat = at['silence'] + .5
amb.add(filt(noise(eat + 2), 'band', (180, 900)) * (1 + .5 * np.sin(tt(eat + 2) * 1.1)) * env(int((eat + 2) * SR), 1, 2), 0, .035)
for t in np.arange(.7, eat, 1.31): amb.add(sweep(1.6, 700, 260, .5), t + rng.random(), .05, rng.random() * 2 - 1)

# the city goes quiet: tape-stop the music, kill the lights
for b in (pads, keys, bass, amb):
    i, n = int(eat * SR), int(1.7 * SR); src = b.b[i - 200:i + n].copy(); u = np.linspace(0, 1, n); pos = np.minimum(n * (u - .5 * u * u), len(src) - 2) + 200; k = pos.astype(int)
    b.b[i:i + n] = src[np.minimum(k, len(src) - 1)] * ((1 - u) ** 1.3)[:, None]; b.b[i + n:] = 0
for i in range(9): fx.add(filt(noise(.12), 'band', (90, 420)) * np.exp(-tt(.12) * 40), eat + .15 + i * .2, .5, rng.random() * 2 - 1)
drone_end = at['play'] + 2.06; d = drone_end - eat - .8; t = tt(d)
amb.add((np.sin(2 * np.pi * 36.7 * t) + .6 * np.sin(2 * np.pi * 38.9 * t) + .25 * filt(saw(73.4, d), 'low', 190)) * env(len(t), 2, .5), eat + .8, .28)
for x in np.arange(at['silence'] + 2.5, at['play'] + 1.9, BEAT * 2.4): amb.add(boom(.5, 40, 1), x, .32); amb.add(boom(.4, 36, 1), x + .26, .22)
for x, g in ((.70, .5), (2.0, 1.)): fx.add(boom(2.4, 34), at['silence'] + x, .8 * g); fx.add(crackle(1.1) * np.exp(-tt(1.1) * 2.5), at['silence'] + x, .9 * g); fx.add(sweep(.5, 3000, 300), at['silence'] + x - .05, .7 * g)
def growl(d, f): t = tt(d); x = saw(f, d) + saw(f * 1.06, d, .4) + saw(f * .5, d, .1); m = 1 + .7 * np.sin(2 * np.pi * 27 * t); return np.tanh(3 * filt(x * m, 'band', (70, 900))) * np.sin(np.linspace(0, np.pi, len(t))) ** .6
fx.add(growl(1.9, 41), at['silence'] + 2.6, .28); fx.add(sweep(.5, 200, 1400), at['hush'] + .60, .7); fx.add(boom(3, 32, 3), at['hush'] + 1.0, 1.); fx.add(filt(noise(1.6), 'low', 700) * np.exp(-tt(1.6) * 3), at['hush'] + 1.02, .5); fx.add(growl(1.6, 36), at['hush'] + 1.7, .34)

# press play
P, D = at['play'], at['draw']
fx.add(filt(noise(.03), 'band', (900, 4200)) * np.exp(-tt(.03) * 140), P + 2.03, 1.2)
for i, m in enumerate((74, 81, 86)): fx.add(ep(m, .9), P + 2.08 + i * .07, .26)
fx.add(sweep(.84, 300, 9000, .6, lambda u: u ** 2.2), P + 2.08, .75); fx.add(kick(), P + 2.06, .5)

# act II + III: the drop
hits = []
def bar(b0, ch, n=4, melody=(), full=1., lo=1.):
    t0 = b0 * BEAT
    for s in range(n * 4):
        t, q = t0 + s * BEAT / 4, s % 16
        if q in (0, 6, 10): drums.add(kick(), t, .95 * full); hits.append(t)
        if q in (4, 12): drums.add(snare(), t, .72 * full)
        if q in (7, 15): drums.add(snare(), t, .18 * full)
        drums.add(hat(q % 8 == 6), t + (.012 if s % 2 else 0), (.26 if s % 2 == 0 else .14) * full, .25 * (-1) ** s)
    for s, l in ((0, 1.5), (1.5, 1), (2.5, .5), (3, 1)):
        if s < n: bass.add(reese(ch[0] - 24 + (12 if s == 2.5 else 0), l * BEAT * .94), t0 + s * BEAT, .40 * lo)
    for s, l in ((0, .7), (.75, .7), (1.5, .45), (2, .7), (2.75, .7), (3.5, .45)):
        if s < n: lead.add(supersaw(ch + (ch[0] + 12,), l * BEAT, 1.), t0 + s * BEAT, .50 * full)
    for s, m, l in melody: lead.add(supersaw((m, m + 12), l * BEAT, 1.3), t0 + s * BEAT, .34 * full); keys.add(ep(m + 12, .8), t0 + s * BEAT, .22)
M = (((0, 74, .7), (.75, 77, .7), (1.5, 81, .9), (2.5, 79, .4), (3, 77, .9)), ((0, 79, .7), (.75, 76, .7), (1.5, 72, .9), (2.5, 74, .4), (3, 76, .9)),
     ((0, 72, .7), (.75, 76, .7), (1.5, 79, .9), (2.5, 81, .4), (3, 84, .9)), ((0, 86, 1.4), (1.5, 84, .4), (2, 81, .9), (3, 77, .9)))
b0 = round(beat('draw'))
for i, ch in enumerate((BB, C, AM, DM, BB, C)): bar(b0 + i * 4, ch, melody=M[i % 4])
b1 = round(beat('splash')); bar(b1, BB, melody=M[0]); bar(b1 + 4, C, melody=M[1])
for x in (D, at['splash']): fx.add(boom(2.2, 40, 2), x, .75); drums.add(filt(noise(2.2), 'high', 4500) * np.exp(-tt(2.2) * 2.2), x, .30)
# charge: build
b2 = round(beat('charge')); L = 7
for i, ch in ((0, AM), (4, DM)): lead.add(supersaw(ch, min(4, L - i) * BEAT * .98, .5 + .1 * i), (b2 + i) * BEAT, .42); pad(ch, (b2 + i) * BEAT, 3, .3)
for s in range(int(L * 4)):
    if s < 16 and s % 2 and s < 8: continue
    drums.add(snare(), (b2 + s / 4) * BEAT, .12 + .42 * (s / (L * 4)) ** 1.5)
for s in range(4): drums.add(kick(), (b2 + s) * BEAT, .7)
fx.add(sweep(L * BEAT, 250, 10000, .5, lambda u: u ** 1.8), b2 * BEAT, .75); rt = tt(L * BEAT); fx.add(np.sin(2 * np.pi * (110 * rt + 55 * rt ** 2 / (L * BEAT) * 3)) * (rt / rt[-1]) ** 2, b2 * BEAT, .16)

# effects for the fight
fx.add(ring((1880, 2960, 4430, 6100), 1.6, 2.6), D + .30, .5); fx.add(slash(), D + .27, .9); fx.add(crackle(.5), D, .7); fx.add(sweep(.5, 900, 200), D + 1.0, .35)
s = at['dash']
for i in range(7): fx.add(filt(noise(.1), 'low', 1500) * np.exp(-tt(.1) * 45), s + .1 + i * np.pi / 15.5, .8, .4 * (-1) ** i)
fx.add(sweep(1.7, 400, 2600, .8), s, .45)
s = at['evade']; fx.add(sweep(.5, 250, 1500), s + .08, .8); fx.add(boom(2.8, 34, 3), s + .50, 1.); fx.add(filt(noise(1.8), 'low', 900) * np.exp(-tt(1.8) * 2.4), s + .5, .5); fx.add(ring((880, 1320, 1760, 2640), 1.8, 1.8), s + .62, .34); fx.add(sweep(1.3, 5000, 350, .7), s + .62, .5); fx.add(sweep(.6, 300, 5200, .7), s + 1.85, .6)
s = at['flurry']
for i in range(3): x = s + .2 + i * 1.5 * BEAT; fx.add(slash(), x, 1.1, (-.4, .4, 0)[i]); fx.add(boom(.8, 52, 2.5), x + .03, .7)
for i in range(9): fx.add(slash(), s + .1 + 4.5 * BEAT + i * .055, .55, np.sin(i * 2) * .7)
fx.add(growl(.85, 58), at['roar'], .5); fx.add(sweep(.8, 600, 3000), at['roar'], .5); fx.add(sweep(.8, 500, 8000, .6, lambda u: u ** 2), at['eye'], .5)
fx.add(slash(), at['splash'] + .04, .8)
for i in range(4): fx.add(crackle(.7), at['charge'] + .3 + i * .45, .7, np.sin(i * 3) * .6)
fx.add(sweep(.5, 800, 6000), at['charge'] + 2.35, .8)

# sever: one cut, then nothing
X, B = at['sever'], at['encore'] + 2 * BEAT
for b in (pads, keys, lead, bass, drums):
    i, j = int((X + .30) * SR), int(B * SR); b.b[i:j] *= np.exp(-np.arange(j - i) / SR * 26)[:, None]
fx.add(slash(), X + .16, 1.3); fx.add(boom(1.2, 44, 3), X + .30, .9); t = tt(B - X - .4); fx.add((np.sin(2 * np.pi * 4186 * t) + .6 * np.sin(2 * np.pi * 4205 * t)) * np.exp(-t * .7), X + .36, .10); fx.add(ring((1980, 3110, 4650), 2.2, 1.6), X + .36, .25)
fx.add(sweep(.55, 9000, 700, .6, lambda u: u ** 2), B - .55, .8)
fx.add(boom(4.5, 28, 4), B, 1.35); fx.add(filt(noise(4), 'low', 1600) * np.exp(-tt(4) * 1.5), B, .75); fx.add(filt(noise(3), 'high', 3500) * np.exp(-tt(3) * 1.6), B, .35)
for i, ch in enumerate((BB, C, DM)):
    n = 4 if i < 2 else 2; bar(round(B / BEAT) + i * 4, ch, n, M[(0, 1, 3)[i]], 1.0)
fx.add(sweep(.22, 900, 5200), at['encore'] + 3.28, .7); fx.add(ring((2350, 3720, 5210), 1.2, 4), at['encore'] + 3.42, .25)

# quiet + title
Q, E_ = at['quiet'], at['title']
for t0, ch, l in ((Q, BB, 4), (Q + 4 * BEAT, C, 4), (Q + 8 * BEAT, AM, 4), (E_, BB, 4), (E_ + 4 * BEAT, (53, 60, 65, 69), 5)):
    pad(ch, t0, l * BEAT, .34); bass.add(np.sin(2 * np.pi * hz(ch[0] - 24) * tt(l * BEAT)) * env(int(l * BEAT * SR), .02, .4), t0, .22)
    for j, k in enumerate((0, 1, 2, 3, 2, 3, 1, 2)[:l * 2]): keys.add(ep(ch[k] + 12, 2., .6), t0 + j * BEAT / 2, .20, np.sin(j) * .5)
for b, m in ((1, 81), (3, 79), (5, 76), (6.5, 79), (9, 84), (12, 81), (14, 77), (16, 89)): keys.add(ep(m + 0, 2.8, .8), Q + b * BEAT, .20, .1)
amb.add(filt(noise(8.4), 'band', (180, 900)) * env(int(8.4 * SR), 1, 3), Q, .035); fx.add(filt(noise(.05), 'band', (500, 2500)) * np.exp(-tt(.05) * 90), Q + 1.5, .5); fx.add(boom(2.4, 40, 1.6), E_ + .35, .55)

# ---- mix
pump = np.ones(N + SR * 6); r = tt(.26)
for h in hits: i = int(h * SR); pump[i:i + len(r)] = np.minimum(pump[i:i + len(r)], .28 + .72 * (r / r[-1]) ** 1.4)
ir = np.stack([noise(2.4) * np.exp(-tt(2.4) * 2.9) for _ in (0, 1)], 1); ir[:, 0] = filt(ir[:, 0], 'low', 5200); ir[:, 1] = filt(ir[:, 1], 'low', 5200); ir /= np.sqrt((ir ** 2).sum(0))
send = pads.b * .3 + keys.b * .55 + lead.b * .22 + fx.b * .28 + drums.b * .05
wet = np.stack([fftconvolve(send[:, c], ir[:, c])[:len(send)] for c in (0, 1)], 1)
music = (pads.b + lead.b) * pump[:, None] + bass.b * (.35 + .65 * pump[:, None]) + keys.b
# slow motion swallows the highs during the evade
i, j = int((at['evade'] + .62) * SR), int((at['evade'] + 1.9) * SR); f = np.zeros(len(music)); f[i:j] = 1; f = np.convolve(f, np.ones(2200) / 2200, 'same')[:, None]
mx = music + drums.b; mx = mx * (1 - f) + np.stack([filt(mx[:, c], 'low', 420) for c in (0, 1)], 1) * 1.2 * f
out = np.tanh((mx * .82 + fx.b * .62 + amb.b + wet * .75) * 1.05)[:N]
fade = int(1.2 * SR); out[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.3; out *= .89 / np.abs(out).max()
assert np.isfinite(out).all() and len(out) == N
with wave.open(sys.argv[1], 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype('<i2').tobytes())
print(f'{N / SR:.2f}s', {k: round(v, 2) for k, v in at.items()})
