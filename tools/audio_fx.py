"""Every sound effect in the game, synthesised: no samples. Names come from docs/assets.md.

    python tools/audio_fx.py [name ...]      # no names: all of them. Either way it ends with the checks.

Needs numpy, scipy, numba, and ffmpeg with libmp3lame. Same seed, same sound.
"""
import os, subprocess, sys, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from numba import njit
from scipy import signal as sg
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import maximum_filter1d, uniform_filter1d

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'audio')
SR = 44100
XF = .25    # src/engine/audio.js folds this much of a loop's tail over its head, equal power
FX = {}


def fx(*variants, lufs=-20, loop=False, kbps=64):
    """Registers name or name_<variant>. lufs = loudest 400 ms (one-shots) or the whole (loops), as far as -3 dBFS allows.
    It is a floor: every file peaks at -3 dBFS, so what is dense by nature comes out louder, and the check says by how much."""
    def reg(f):
        for v in variants or (None,):
            FX[f.__name__ + (f'_{v}' if v else '')] = (f, v, lufs, loop, kbps)
        return f
    return reg


# ── Toolkit: signals ────────────────────────────────────────────────────────

def S(sec): return int(round(sec * SR))
def N(x): return len(x) if hasattr(x, '__len__') else S(x) if isinstance(x, float) else x     # lengths: 2. is seconds, 2 is samples, a signal is itself
def T(x): return np.arange(N(x)) / SR
def db(x): return 10 ** (x / 20)
def norm(x, peak=1.): return x * (peak / max(np.abs(x).max(), 1e-12))
def cum(f): return 2 * np.pi * np.cumsum(f) / SR                # frequency curve -> phase


def curve(sec, *pts):
    """A smooth line through (time, value) points, held flat outside them."""
    t, v = zip(*pts)
    return PchipInterpolator(t, v)(np.clip(T(sec), t[0], t[-1]))


def wander(r, x, rate, depth=1., wrap=False):
    """Slow random drift, about +-depth, turning `rate` times a second."""
    n = N(x)
    k = max(3, int(round(n / SR * rate)))
    if wrap:
        p = r.standard_normal(k + 1); p[-1] = p[0]
        return depth * CubicSpline(np.linspace(0, n, k + 1), p, bc_type='periodic')(np.arange(n))
    return depth * CubicSpline(np.arange(k + 4), r.standard_normal(k + 4))(np.arange(n) / SR * rate + 1)


def noise(r, x, lo=20, hi=18000, tilt=0):
    """Gaussian noise, lo-hi Hz, leaning `tilt` dB per octave. Unit RMS. Its end meets its start."""
    n = N(x)
    f = np.fft.rfftfreq(n, 1 / SR); f[0] = f[1]
    y = np.fft.irfft(np.fft.rfft(r.standard_normal(n)) * (f / 1000) ** (tilt / 6.02) / np.sqrt((1 + (lo / f) ** 6) * (1 + (f / hi) ** 6)), n)
    return y / y.std()


def filt(x, lo=None, hi=None, o=2):
    """Butterworth. lo alone: high-pass. hi alone: low-pass. Both: band-pass."""
    w, kind = ((lo, hi), 'bandpass') if lo and hi else (lo, 'highpass') if lo else (hi, 'lowpass')
    return sg.sosfilt(sg.butter(o, w, kind, fs=SR, output='sos'), x)


@njit(cache=True)
def _svf(x, g, k, mode):
    a = b = 0.
    y = np.empty_like(x)
    for i in range(len(x)):
        v3 = x[i] - b
        v1 = (a + g[i] * v3) / (1 + g[i] * (g[i] + k))
        v2 = b + g[i] * v1
        a, b = 2 * v1 - a, 2 * v2 - b
        y[i] = v2 if mode == 0 else v1 * k if mode == 1 else x[i] - k * v1 - v2
    return y


def sweep(x, f, q=.7, mode='lp'):
    """A filter whose corner f (Hz, a curve) moves."""
    f = np.broadcast_to(np.asarray(f, float), x.shape)
    return _svf(x.astype(float), np.tan(np.pi * np.clip(f, 10, 20000) / SR), 1 / q, {'lp': 0, 'bp': 1, 'hp': 2}[mode])


def put(out, x, at, gain=1., wrap=False):
    """Mixes x into out at `at` seconds. Past the end it is cut, or with wrap goes round to the start."""
    i = S(at)
    if wrap:
        np.add.at(out, (i + np.arange(len(x))) % len(out), gain * x)
    elif i < len(out):
        x = x[:len(out) - i]
        out[i:i + len(x)] += gain * x
    return out


def join(sec, *parts):
    """(signal, at, gain) ... laid out on `sec` seconds of silence."""
    out = np.zeros(S(sec))
    for x, at, g in parts:
        put(out, x, at, g)
    return out


def fold(x, sec):
    """Shortens x by `sec`, dissolving its tail into its head: any steady texture becomes a circle."""
    n = S(sec); k = np.arange(n) / n * np.pi / 2
    y = x[:-n].copy()
    y[:n] = y[:n] * np.sin(k) + x[-n:] * np.cos(k)
    return y


def fade(x, a=0., b=.02):
    x = x.copy(); n, m = S(a), S(b)
    if n: x[:n] *= np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    if m: x[-m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2
    return x


def drive(x, k): return np.tanh(k * x) / np.tanh(k)             # x within +-1: warmth, then dirt


def rough(r, x, rate=70, depth=.7):
    """What the ear hears as alarm: fast, uneven beating, 30-150 times a second."""
    ph = cum(rate * (1 + wander(r, x, 14, .22)))
    return x * (1 - depth * (.5 + .5 * np.tanh(2.2 * np.sin(ph) + wander(r, x, 40, .5))))


# ── Toolkit: things that are struck, dragged, wet ───────────────────────────

def ring(r, f, t60, a=1., sec=None, glide=0.):
    """What a struck object does: damped sinusoids, one per mode. glide: how far (fraction) pitch starts sharp."""
    f, t60, a = np.broadcast_arrays(np.atleast_1d(np.asarray(f, float)), t60, a)
    t = T(sec or min(6., 1.05 * t60.max()))
    y = np.zeros(len(t))
    for fi, ti, ai in zip(f, t60, a):
        m = min(len(t), S(1.2 * ti) + 8); u = t[:m]
        ph = 2 * np.pi * fi * (u + glide * .02 * (1 - np.exp(-u / .02)) if glide else u)
        y[:m] += ai * r.choice((-1, 1)) * np.exp(-6.91 / ti * u) * np.sin(ph)
    return y


def panel(r, f11, aspect, x, y, loss, top=4000, longest=.35, boom=170):
    """Modes of a flat panel struck at x, y (0..1): frequencies, T60s, weights. loss: .1 wood, .05 chipboard, .01 steel.
    Below `boom` Hz a panel moves but hardly speaks."""
    m, n = [v.ravel() for v in np.meshgrid(np.arange(1, 26), np.arange(1, 26))]
    f = f11 * (m * m + (n * aspect) ** 2) / (1 + aspect ** 2)
    f *= 1 + .05 * (np.modf(np.sin(m * 12.99 + n * 78.23) * 43758.5)[0])     # no real panel is even
    a = np.sin(np.pi * m * x) * np.sin(np.pi * n * y) / (1 + (boom / f) ** 2)
    k = f < top
    return f[k], np.minimum(longest, 2.2 / (loss * f[k])), a[k]


def strike(r, body, ms, snap=.12, band=(1500, 6000), snap_ms=1.2):
    """One contact: a Hertzian force pulse `ms` long into a body, plus the click of the two surfaces."""
    n = max(3, S(ms / 1000))
    p = np.sin(np.pi * (np.arange(n) + .5) / n) ** 1.5
    x = norm(filt(sg.fftconvolve(body, p / p.sum()), 65))             # what radiates is acceleration: no DC shove
    c = noise(r, .03, *band) * np.exp(-T(.03) / (snap_ms / 1000))
    x = np.pad(x, (0, max(0, len(c) - len(x))))
    x[:len(c)] += snap * c
    return x


def bubbles(r, sec, count, mm=(1, 5), env=None, thick=1.5, rise=.12):
    """Air getting out through something wet (van den Doel 2005). mm: bubble radius, 3 mm = 1 kHz. thick: 1 water, 4 phlegm."""
    out = np.zeros(S(sec) + S(.12))
    w = np.ones(S(sec)) if env is None else np.maximum(env[:S(sec)], 0)
    c = np.cumsum(w); at = np.searchsorted(c, r.random(count) * c[-1])
    for i in at:
        R = np.exp(r.uniform(*np.log(mm)))
        d = thick * (130 / R + 228 * R ** -1.5)
        t = T(min(.11, 7 / d))
        out[i:i + len(t)] += (w[i] / w.max()) ** .5 * r.uniform(.3, 1) * (R / mm[1]) ** .7 * np.exp(-d * t) * np.sin(2 * np.pi * 3000 / R * (t + rise * d * t * t / 2)) * np.minimum(1, t / .0004)
    return out


def grit(r, env, rate, lo=1500, hi=9000, ms=(.4, 3), heavy=1.4):
    """A great many tiny separate contacts: sand, stems, plaster, paper. env (a curve, 0..1): how many and how hard."""
    env = np.maximum(env, 0)
    out = np.zeros(len(env))
    for f in np.geomspace(lo, hi, 14):
        f *= r.uniform(.9, 1.1)
        hits = (r.random(len(env)) < env * rate / SR / 14) * r.pareto(heavy + 1, len(env)) * r.choice((-1, 1), len(env)) * env ** .5
        q = np.exp(-6.91 / (r.uniform(*ms) / 1000 * SR))
        out += sg.lfilter([1 - q], [1, -2 * q * np.cos(2 * np.pi * f / SR), q * q], hits) * (f / lo) ** .3
    return out / max(np.abs(out).max(), 1e-9)


def slips(r, rate, uneven=.15, drift=.25, ms=.5):
    """Stick-slip. Load builds at `rate` (a curve, per second) until the surfaces let go: the longer they held, the louder."""
    ph = np.cumsum(np.maximum(rate, 1e-3)) / SR
    k = int(ph[-1] * 1.6) + 8
    slow = np.cumsum(r.standard_normal(k)) * .35; slow -= uniform_filter1d(slow, 9)
    hold = np.exp(uneven * r.standard_normal(k) + drift * slow)
    at = np.cumsum(hold); hold = hold[at < ph[-1]]; at = at[at < ph[-1]]
    pos = np.interp(at, ph, np.arange(len(ph)))
    out = np.zeros(len(ph) + 2); i = pos.astype(int); w = pos - i
    np.add.at(out, i, hold ** 1.6 * (1 - w)); np.add.at(out, i + 1, hold ** 1.6 * w)
    n = max(2, S(ms / 1000))
    return sg.fftconvolve(out[:len(ph)], np.sin(np.pi * (np.arange(n) + .5) / n))[:len(ph)]


# ── Toolkit: throats ────────────────────────────────────────────────────────

HOP = 64
NEUTRAL = (587., 1720., 2660.)      # what the resting tube below measures at 44 sections (17.5 cm)


def throat(x, f1=500, f2=1500, f3=2500, gap=9., place=.8, lips=1., size=1., width=.05):
    """Vocal-tract shapes, glottis to lips: diameters in cm every HOP samples. Any argument may be a curve.
    Formants are set by perturbation theory: widen the tube where a resonance's pressure is low and it rises.
    gap (cm) pinches it at `place` (0..1): 0 shuts it, .1-.4 hisses. size: 1 adult, .5 cat, 1.3 him."""
    n, sec = N(x), int(round(44 * size))
    c = [np.broadcast_to(np.asarray(v, float), n)[::HOP] if np.ndim(v) else np.full(-(-n // HOP), float(v)) for v in (f1, f2, f3, gap, place, lips)]
    f1, f2, f3, gap, place, lips = [np.append(v, v[-1])[:, None] for v in c]
    z = (np.arange(sec) + .5) / sec
    d = np.interp(z, (0, .13, .2, .3, 1), (.62, .7, 1.2, 1.5, 1.5))[None]
    for k, (f, f0) in enumerate(zip((f1, f2, f3), NEUTRAL)):
        d = d * (f * size / f0) ** (-np.cos((2 * k + 1) * np.pi * z))
    d = np.clip(d, .25, 4) * np.where(z > .93, lips, 1)
    pinch = np.exp(-((z - place) / width) ** 2)
    return np.maximum(np.minimum(d, d * (1 - pinch) + gap * pinch), 0)


@njit(cache=True, fastmath=True)
def _tube(src, hiss, kg, D, keep):
    n = D.shape[1]
    R, L, jr, jl, k = np.zeros(n), np.zeros(n), np.zeros(n + 1), np.zeros(n + 1), np.zeros(n)
    out = np.zeros(len(src))
    lip = rad = turb = 0.
    at = n - 3
    for i in range(len(src)):
        if i % 16 == 0:
            p = min(i / HOP, D.shape[0] - 1.001); j = int(p); w = p - j
            prev = d = 0.; thin = 9.
            for m in range(n):
                d = D[j, m] * (1 - w) + D[j + 1, m] * w
                A = d * d + 1e-5
                if m:
                    k[m] = (prev - A) / (prev + A)
                prev = A
                if m > n * .25 and d < thin:
                    thin = d; at = min(m, n - 3)
            rad = 1 - np.exp(-np.pi * 11140 / max(d, .4) / SR)      # a wide mouth lets the treble go, a small one keeps it
            turb = max(0., min(1., (1.1 - thin) / .9)) * min(1., thin * 14)
        h = hiss[i] * turb
        for _ in range(2):
            jr[0] = L[0] * kg[i] + .5 * src[i]
            lip += rad * (R[n - 1] - lip)
            jl[n] = -.96 * lip
            out[i] += .5 * (R[n - 1] + .96 * lip)
            for m in range(1, n):
                w = k[m] * (R[m - 1] + L[m])
                jr[m] = R[m - 1] - w
                jl[m] = L[m] + w
            for m in range(n):
                R[m] = jr[m] * keep; L[m] = jl[m + 1] * keep
            R[at + 1] += h; L[at + 1] += h
    return out


def tube(src, shape, hiss=None, closed=.9, soft=.0015):
    """Sound at the lips of a throat (Kelly-Lochbaum waveguide) driven at the glottis by src and, where pinched, by hiss.
    closed: how well the vocal folds reflect. .95 pressed voice, .5 open, breathing. soft: what the walls swallow."""
    return _tube(src.astype(float), np.zeros(len(src)) if hiss is None else hiss.astype(float), np.broadcast_to(np.asarray(closed, float), src.shape).copy(), shape, 1 - soft)


@njit(cache=True)
def _folds(f0, oq, jit, sub, wild, rnd, up):
    n = len(f0) * up
    flow = np.empty(n)
    ph, x, k, T0, A, period = 0., .37, 0, 1., 1., 1.
    for i in range(n):
        j = i // up
        ph += f0[j] * T0 / (SR * up)
        if ph >= 1:
            ph -= 1; k += 1
            x = 3.93 * x * (1 - x)                                  # folds that no longer agree: a chaotic map, not noise
            alt = 1. if k % 2 else -1.
            tri = 1. if k % 3 == 0 else -.5
            T0 = 1 + jit[j] * rnd[(2 * k) % len(rnd)] + sub[j] * .05 * alt + wild[j] * .34 * (x - .5)
            A = max(.05, 1 + jit[j] * 3 * rnd[(2 * k + 1) % len(rnd)] - sub[j] * .35 * (alt + .4 * tri) - wild[j] * .8 * (x - .35))
        op, cl = oq[j] * .68, oq[j] * .32
        flow[i] = A * (.5 - .5 * np.cos(np.pi * ph / op) if ph < op else np.cos(np.pi / 2 * (ph - op) / cl) if ph < op + cl else 0.)
    return flow


def folds(r, f0, oq=.6, jitter=.012, sub=0., wild=0.):
    """Glottal flow, cycle by cycle. oq: open quotient, .4 pressed .9 breathy. sub: period-doubling. wild: chaos.
    Returns (excitation, how open the folds are 0..1)."""
    c = [np.broadcast_to(np.asarray(v, float), f0.shape).copy() for v in (oq, jitter, sub, wild)]
    up = 4
    flow = sg.resample_poly(_folds(f0.astype(float), *c, r.standard_normal(1 << 14), up), 1, up)
    return np.gradient(flow) * SR / 900, np.clip(flow, 0, 1.5)


def twice(f, *xs):
    """Runs a filter round a circular sound twice and keeps the second lap, so the loop has no beginning."""
    n = len(xs[0])
    return f(*[np.tile(x, 2) if hasattr(x, '__len__') else x for x in xs])[n:]


def lips(r, k=3, spread=.035, mm=(.5, 2.2)):
    """Lips or tongue coming unstuck: a few small wet pops, close together."""
    y = np.zeros(S(spread + .05))
    for i in range(k):
        put(y, strike(r, ring(r, r.uniform(900, 2600, 3), r.uniform(.006, .016, 3)), r.uniform(.15, .5), .25, (2500, 9000), .5), r.uniform(0, spread) * i / max(k - 1, 1), r.uniform(.3, 1))
    b = bubbles(r, spread, 3 * k, mm, thick=2.5)
    return norm(y[:len(b)] + .8 * b[:len(y)])


def breath(r, sec, moves, size=1., mouth=(700, 1200, 2450), pinch=(.8, .7), nose=0., wet=0., near=0., tremor=0., dark=0.):
    """moves: (start, length, 'in' or 'out', effort, voice Hz or 0). Air through a throat, as a circle of `sec` seconds.
    pinch: how far the tongue closes, breathing (out, in). near: breath landing on the ear. dark: dB/oct lean."""
    n = S(sec); t = T(n)
    i_, o_ = np.zeros(n), np.zeros(n); voice, pitch = np.zeros(n), np.full(n, 90.)
    for at, dur, way, effort, hz in moves:
        u = np.linspace(0, 1, S(dur))
        if way == 'in':
            put(i_, effort * np.sin(np.pi * u ** .8) ** .8 * (.75 + .5 * u), at, wrap=True)
        else:
            put(o_, effort * np.minimum(1, u / .13) ** 1.3 * (1 - u) ** .8 * (1 + .35 * np.exp(-((u - .55) / .2) ** 2)), at, wrap=True)
            if hz:      # the folds drift together as the air runs out
                put(voice, effort * np.exp(-((u - .74) / .13) ** 2), at, wrap=True)
                j = (S(at) + np.arange(len(u))) % n
                pitch[j] = hz * (1.12 - .3 * u if hz > 100 else 1.3 - .85 * u)
    eddy = 1 + wander(r, n, 5, .13, True) + wander(r, n, 23, .1, True)
    if tremor:
        eddy *= 1 + tremor * np.sin(2 * np.pi * round(6.8 * sec) / sec * t + wander(r, n, 1.5, 1.2, True))
    air = np.maximum(eddy, .1)
    glot = noise(r, n, 250, 8000, -3.8 + dark); hiss = noise(r, n, 600, 10000, -4.6 + dark)
    low = pitch < 100
    e, op = folds(r, pitch * (1 + wander(r, n, 6, .03, True)), np.where(low, .5, .86), np.where(low, .13, .04), .3)
    src = air * (o_ ** 1.6 * glot * (1 + .5 * voice * (op - .4)) + .35 * i_ ** 1.7 * glot) * .5 + np.where(low, 2.2, 1.1) * voice ** 1.3 * e * (o_ > 0)
    if wet:                                                             # phlegm moves with the air, from the bottom of the throat
        b = bubbles(r, sec - .12, int(26 * wet * sec), (1.6, 7), (i_ + 1.3 * o_) ** 2 * np.maximum(0, 1 + wander(r, n, 7, .9, True)), 3.2, .05)[:n]
        src = src + 2.6 * wet * b
    move = np.convolve(i_ - o_, np.ones(2205) / 2205, 'same')           # the jaw follows the breath
    f = [m * (1 + .11 * k * move + wander(r, n, 1.3, .05, True)) for m, k in zip(mouth, (-1.2, 1.3, .8))]
    gap = np.where(move > 0, pinch[1], pinch[0]) + wander(r, n, 3, .05, True)
    gap = np.convolve(np.pad(gap, 400, 'wrap'), np.ones(801) / 801, 'valid')
    shape = throat(np.zeros(2 * n), *[np.tile(q, 2) for q in f], np.tile(gap, 2), np.where(np.tile(move, 2) > 0, .76, .72) + np.tile(wander(r, n, 1, .02, True), 2), 1 - .5 * nose, size)
    y = twice(lambda a, b: tube(a, shape, b, .5, .007), src, air * (.42 * o_ ** 1.7 + 1.1 * i_ ** 1.7) * hiss * .5)
    if near:
        puff = noise(r, n, 45, 170, -5) * np.convolve(o_ ** 2 * np.maximum(0, 1 + wander(r, n, 9, .8, True)), np.ones(900) / 900, 'same')
        y = y + near * y.std() * .9 * puff
    return y


# ── Bodies ──────────────────────────────────────────────────────────────────

@fx(lufs=-26, loop=True)
def breath_calm(r):
    y = breath(r, 11.2, [(.15, 1.25, 'in', .8, 0), (1.55, 1.6, 'out', .85, 0), (3.95, 1.15, 'in', .72, 0), (5.25, 1.75, 'out', .9, 0),
                         (7.55, 1.35, 'in', .85, 0), (9.05, 1.5, 'out', .8, 0)], mouth=(560, 1250, 2450), nose=.8)
    return y + noise(r, y, 300, 5000, -4) * y.std() * .02


@fx(lufs=-21, loop=True, kbps=80)
def breath_scared(r):
    y = breath(r, 10.3, [(.05, .46, 'in', .9, 0), (.55, .55, 'out', .85, 0), (1.17, .4, 'in', 1., 0), (1.6, .62, 'out', .9, 205),
                         (2.33, .15, 'in', .8, 0), (2.53, .13, 'in', .75, 0), (2.71, .3, 'in', 1.05, 0), (3.05, .95, 'out', 1., 190),      # it comes in in pieces
                         (4.1, .42, 'in', .85, 0), (4.56, .5, 'out', .8, 0), (5.12, .38, 'in', .95, 0), (5.53, .45, 'out', .75, 0),
                         (6.78, .62, 'in', 1.1, 0), (7.44, .78, 'out', .95, 215), (8.3, .4, 'in', .9, 0), (8.74, .52, 'out', .8, 0), (9.33, .36, 'in', .85, 0), (9.72, .5, 'out', .8, 0)],
               .97, (780, 1350, 2600), tremor=.28, near=.25)
    top = np.abs(y).max()                                               # stops to listen, and swallows
    put(y, lips(r, 3), 6.18, top * .3, True)
    put(y, strike(r, ring(r, [210, 340, 560], [.05, .04, .03], [1, .7, .4]), 9, .05), 6.27, top * .35, True)
    put(y, lips(r, 2, .02), 6.42, top * .2, True)
    return y


@fx(lufs=-20, loop=True, kbps=96)
def breath_other(r):
    """A larger throat, mouth open, too close. Half as fast as yours."""
    y = breath(r, 12.6, [(.12, 1.02, 'in', .8, 0), (1.27, .95, 'in', .95, 0), (2.75, 2.75, 'out', 1., 74),
                         (6.45, 2.15, 'in', .9, 0), (9.05, 2.7, 'out', .95, 69)], 1.22, (600, 1000, 2050), (.75, .6), wet=1., near=1., dark=-1.5)
    top = np.abs(y).max()
    put(y, norm(filt(folds(r, curve(.13, (0, 62), (.13, 38)), .5, .1)[0], 90, 1400)), 1.13, top * .22, True)      # the catch
    for at, g in ((.02, .5), (2.58, .3), (6.28, .6), (6.36, .3), (8.93, .35), (11.95, .25)):
        put(y, lips(r, r.integers(2, 6), .06, (.7, 3.2)), at, top * g, True)
    return y


@fx(lufs=-23)
def breath_in(r):
    y = breath(r, 1.5, [(.0, 1.15, 'in', 1., 0)], .98, (640, 1400, 2600), near=.1)
    return fade(y[:S(1.25)], .01, .1)


@fx(lufs=-23)
def breath_out(r):
    y = breath(r, 2., [(.0, 1.6, 'out', 1., 0)], .98, tremor=.12, near=.3)
    return fade(y[:S(1.65)], .01, .15)


@fx(lufs=-21, loop=True)
def of_breath(r):
    """Someone two metres twenty who is listening: he draws it in, holds it to hear you, lets it go through a wet nose."""
    y = breath(r, 11.4, [(.1, 2.3, 'in', .8, 0), (4.3, 2.9, 'out', 1., 48), (8., .75, 'in', .5, 0), (9.5, 1.2, 'out', .55, 0)],
               1.42, (430, 850, 1750), (.7, .6), nose=.6, wet=.65, near=.7, dark=-2)
    whistle = noise(r, y, 1300, 1420) * np.interp(T(y), (4.4, 4.9, 6., 6.6), (0, 1, .5, 0)) * np.maximum(0, wander(r, y, 5, 1, True) + .4)
    return y + .16 * y.std() * whistle


@fx(lufs=-23)
def nb_breath(r):
    """No mouth. It sucks at the skin where one should be."""
    y = breath(r, 3.6, [(.0, .5, 'in', 1., 0), (.55, .62, 'out', .9, 150), (1.3, .48, 'in', 1.05, 0), (1.83, .7, 'out', 1., 160), (2.7, .85, 'in', .8, 0)],
               .96, (520, 1300, 2500), near=.3)
    skin = sum(norm(filt(slips(r, np.maximum(1, 95 * np.exp(-((T(y) - c) / w) ** 2)), .25, .2, 3), 90, 700)) * np.exp(-((T(y) - c) / w) ** 2) for c, w in ((.27, .13), (1.55, .14), (3.1, .2)))
    return fade(filt(y, hi=620, o=2) / y.std() * .3 + .12 * filt(y, hi=1800) / y.std() + 1.1 * skin, .004, .12)


# ── Knocks ──────────────────────────────────────────────────────────────────

def rattle(r, k, start, end, f=(1700, 5200), t60=(.015, .05), ms=.25):
    """Something loose settling: light taps that crowd together and die away. It is one object, so the pitches stay put."""
    f, t60 = r.uniform(*f, 5), r.uniform(*t60, 5)
    y = np.zeros(S(end + .12))
    for i in range(k):
        put(y, strike(r, ring(r, f * r.uniform(.99, 1.01), t60, r.uniform(.2, 1, 5)), ms, .15, (3000, 9000), .4), start + (end - start) * (i / k) ** .75 + r.uniform(0, .004), (1 - i / k) ** 1.4 * r.uniform(.4, 1))
    return y


def knuckles(r, body, n, ms, snap, spread=.005):
    """n knuckles of one fist, which never land together."""
    y = np.zeros(S(1.6))
    for i in range(n):
        put(y, strike(r, body(r.uniform(-.02, .02)), ms * r.uniform(.8, 1.3), snap * r.uniform(.6, 1.4), (1100, 4800), .9), 0 if i == 0 else r.uniform(.001, spread), r.uniform(.45, 1) if i else 1)
    return norm(y)


def thump(r, hz, t60, sec=.4):
    """The part of a blow you feel: low, slightly sharp at first, gone at once."""
    return norm(ring(r, [hz, hz * 1.62, hz * 2.3], [t60, t60 * .6, t60 * .4], [1, .45, .2], sec, glide=.6))


def front_door(r, x, y):
    f, t, a = panel(r, 44, .41, x, y, .048, 3600, .26, 230)
    hollow = ring(r, [112, 146, 187, 241, 318, 423, 566, 745, 990, 1330], np.geomspace(.2, .034, 10), [.2, .5, .85, 1, .95, .9, .85, .7, .55, .35])   # air between two sheets of hardboard
    return norm(join(.4, (norm(ring(r, f, t, a, .3)), 0, 1), (norm(hollow), 0, .8)))


@fx(lufs=-18)
def knock_soft(r):
    """Unhurried. He has all night."""
    y = np.zeros(S(1.9))
    for at, force, x in ((0, .92, .44), (.655, 1, .47), (1.318, .88, .43)):
        put(y, knuckles(r, lambda d: front_door(r, x + d, .73 + d), 2, 1.2, .06), at, force)
        put(y, thump(r, 78, .12), at, .22 * force)
        put(y, rattle(r, 3, .016, .05, (1500, 3600)), at, .045 * force)
    return fade(y, 0, .1)


@fx(lufs=-14)
def knock_hard(r):
    y = np.zeros(S(1.55))
    for at, force, x in ((0, .93, .5), (.392, 1, .46), (.771, .96, .53)):
        put(y, knuckles(r, lambda d: front_door(r, x + d, .7 + d), 4, .7, .14, .007), at, force)
        put(y, thump(r, 61, .17), at, .5 * force)
        put(y, norm(front_door(r, .08, .5)), at + r.uniform(.021, .028), .3 * force)        # the door jumps in its frame
        put(y, rattle(r, 7, .014, .13), at, .2 * force)
    return fade(drive(norm(y), 1.3), 0, .12)


@fx(lufs=-17)
def knock_wood_close(r):
    """Politely, on the wardrobe, with you in it."""
    def leaf(d):
        f, t, a = panel(r, 112, .34, .5 + d, .62 + d, .042, 5200, .17, 330)
        box = ring(r, [131, 174, 262, 287, 436, 573], [.17, .14, .11, .1, .07, .05], [.6, .8, 1, .9, .6, .5])                  # the air you are standing in
        return norm(join(.35, (norm(ring(r, f, t, a, .3)), 0, 1), (norm(box), 0, .4)))
    y = np.zeros(S(1.75))
    for at, force in ((0, .9), (.588, 1), (1.169, .86)):
        put(y, knuckles(r, leaf, 2, .7, .12, .004), at, force)
        put(y, rattle(r, 6, .009, .07, (640, 1900), (.012, .03), .7), at, .16 * force)                         # slats
        put(y, rattle(r, 3, .03, .16, (2600, 5400), (.05, .16)), at, .02 * force)                              # hangers
    return fade(y, 0, .12)


@fx(lufs=-15)
def knock_metal(r):
    def sheet(d):
        f, t, a = panel(r, 31, .46, .46 + d, .68 + d, .014, 5200, .75)
        return norm(ring(r, f, t * r.uniform(.5, 1.1, len(t)), a, .9))
    y = np.zeros(S(2.1))
    for at, force in ((0, 1), (.52, .9), (1.047, .97)):
        put(y, knuckles(r, sheet, 3, .6, .08), at, force)
        put(y, thump(r, 72, .14), at, .4 * force)
        put(y, rattle(r, 8, .01, .18, (900, 4300), (.03, .12), .4), at, .13 * force)
    return fade(y, 0, .35)


@fx(lufs=-16)
def knock_desk(r):
    """Laminate over chipboard, a hand from your keyboard."""
    def top(d):
        f, t, a = panel(r, 62, .5, .37 + d, .45 + d, .055, 3600, .13)
        return norm(ring(r, f, t, a * (f / 300) ** .15, .25))
    y = np.zeros(S(1.35))
    for at, force in ((0, .95), (.436, 1), (.861, .9)):
        put(y, knuckles(r, top, 2, .6, .13, .004), at, force)
        put(y, thump(r, 92, .08), at, .35 * force)
        put(y, rattle(r, 4, .006, .05, (2300, 6200), (.03, .09)), at, .05 * force)                             # pens in a mug
        put(y, rattle(r, 3, .012, .05, (900, 2300), (.01, .02), .5), at, .06 * force)                          # keys
    return fade(y, 0, .1)


# ── Feet ────────────────────────────────────────────────────────────────────

def squelch(r, sec, lo=350, hi=1600, count=40, mm=(1.2, 7), thick=3., closing=False):
    """Water and air squeezed out of something soft (or, closing, sucked back in)."""
    env = curve(sec, (0, 0), (sec * .22, 1), (sec * .6, .5), (sec, 0))
    if closing: env = env[::-1]
    u = np.linspace(0, 1, len(env))
    f = lo * (hi / lo) ** (u if closing else 1 - u) * np.exp(wander(r, env, 28, .18))
    s = sweep(noise(r, env, 150, 9000, -3), f, 2.2, 'bp') * env * np.maximum(.12, wander(r, env, 55, .8) + .45)
    return norm(norm(bubbles(r, sec, count, mm, env, thick)[:len(env)]) + .7 * norm(s))


def step(r, heel, ms, toe, toe_ms, low, sec=.42, gap=(.075, .11)):
    """Heel, then the ball of the foot, through whatever is underneath. Returns the sound and when the ball lands."""
    at = r.uniform(*gap); k = r.uniform(.94, 1.06)
    y = np.zeros(S(sec))
    put(y, strike(r, heel(k), ms * r.uniform(.85, 1.2), .06, (1500, 6000), 1.5), 0)
    put(y, strike(r, heel(k * 1.13), toe_ms, .04, (1200, 5000), 2), at, toe * r.uniform(.75, 1.2))
    put(y, thump(r, low[0] * k, low[1], .3), 0, low[2])
    put(y, thump(r, low[0] * k * 1.2, low[1] * .7, .3), at, low[2] * toe * .7)
    return y, at


@fx(1, 2, 3, 4, lufs=-24)
def step_concrete(r, i):
    y, at = step(r, lambda k: ring(r, np.array([175, 315, 540, 830, 1270, 1950, 2900]) * k, [.055, .05, .04, .03, .021, .014, .009], [.4, .7, 1, 1, .85, .6, .35]), 1.5, .5, 2.8, (92, .08, .35))
    g = curve(.42, (0, 1), (.012, .5), (.03, .18), (at - .01, .3), (at + .01, .85), (at + .05, .25), (at + .1, .05), (.26, .02), (.29, .2), (.33, 0))
    return norm(y) + .42 * grit(r, g, 2600, 1500, 9500) + .028 * noise(r, y, 900, 8000, -4) * g


@fx(1, 2, 3, 4, lufs=-26)
def step_carpet(r, i):
    y, at = step(r, lambda k: ring(r, np.array([118, 196, 310, 470]) * k, [.07, .06, .045, .03], [1, .9, .5, .25]), 11, .55, 15, (74, .1, .8), .4, (.085, .125))
    brush = curve(.4, (0, .2), (.02, .9), (.06, .5), (at, .7), (at + .03, 1), (at + .1, .35), (.3, .05), (.4, 0))
    return norm(filt(y, hi=1400)) + .05 * noise(r, y, 500, 5200, -4) * brush * (1 + wander(r, y, 60, .35)) + .06 * grit(r, brush, 1500, 900, 4200, (.4, 1.4))


@fx(1, 2, 3, 4, lufs=-24)
def step_lino(r, i):
    y, at = step(r, lambda k: ring(r, np.array([210, 395, 690, 1180, 1960, 3100]) * k, [.06, .05, .036, .024, .014, .008], [.6, .9, 1, .8, .5, .25]), 1.7, .6, 3, (104, .07, .4))
    y = norm(y)
    for t, g in ((0, .3), (at, .22)):                                   # the sheet slaps the floor under it
        put(y, noise(r, .05, 700, 4200, -2) * np.exp(-T(.05) / .007), t + .001, g * .25)
    y += .022 * noise(r, y, 500, 5000, -4) * curve(.42, (0, 0), (.02, 1), (at, .8), (at + .06, .7), (at + .14, 0), (.42, 0)) * np.maximum(0, 1 + wander(r, y, 80, .6))
    peel = filt(slips(r, curve(.055, (0, 420), (.055, 110)), .3, .2, .25), 1100, 5500) * curve(.055, (0, .4), (.03, 1), (.055, 0))
    put(y, norm(peel), at + r.uniform(.1, .15), r.uniform(.05, .13))    # and lets the sole go with a tick
    return y


@fx(1, 2, 3, 4, lufs=-22)
def step_wet(r, i):
    y, at = step(r, lambda k: ring(r, np.array([150, 290, 500, 840]) * k, [.06, .05, .035, .02], [.8, 1, .8, .4]), 3.5, .5, 6, (84, .08, .6), .5)
    y = .7 * norm(y)
    for t, g in ((.002, 1), (at, .75)):
        put(y, noise(r, .16, 900, 11000, -2.5) * curve(.16, (0, 0), (.004, 1), (.02, .5), (.06, .2), (.16, 0)) * (1 + wander(r, .16, 90, .3)), t, .22 * g)      # the slap
        put(y, bubbles(r, .24, 60, (.5, 4.2), curve(.24, (0, .2), (.035, 1), (.1, .4), (.24, 0)), 2.1, .1), t + .012, .3 * g)                                # the hole it leaves
        put(y, grit(r, curve(.26, (0, 0), (.05, 1), (.13, .5), (.26, 0)), 420, 2400, 11000, (.5, 2)), t + .03, .16 * g)                                        # drops coming down
    return y


@fx(1, 2, 3, 4, lufs=-22)
def step_metal(r, i):
    def tread(k):
        f, t, a = panel(r, 118, .28, .33 + .1 * i / 4, .4 + .07 * i, .0042, 8000, .42, 750)
        return ring(r, f, t * r.uniform(.4, 1.1, len(f)), a, .5)
    y, at = step(r, tread, .7, .5, 1.1, (112, .09, .35), .62)
    y = norm(y)
    put(y, rattle(r, 5, .012, .14, (1100, 5200), (.03, .1)), 0, .16)
    return fade(y + .1 * grit(r, curve(.62, (0, 1), (.03, .2), (at, .6), (at + .05, .1), (.3, 0)), 1200, 2500, 9000), 0, .1)


@fx(1, 2, 3, 4, lufs=-25)
def step_grass(r, i):
    y, at = step(r, lambda k: ring(r, np.array([105, 170, 260]) * k, [.07, .05, .04], [1, .7, .4]), 13, .6, 17, (66, .1, .8), .5, (.09, .13))
    crush = curve(.5, (0, .3), (.02, 1), (.06, .55), (at, .6), (at + .035, 1), (at + .1, .4), (.27, .08), (.31, .25), (.4, 0))
    y = norm(filt(y, hi=900)) + .3 * grit(r, crush, 2300, 800, 7500, (.4, 2.2), 1.1) + .045 * noise(r, y, 900, 8000, -4) * crush * np.maximum(0, 1 + wander(r, y, 70, .7))
    put(y, squelch(r, .13, 260, 900, 14, (2, 7), 4.5), at + .01, .2 * r.uniform(.6, 1.3))
    return put(y, squelch(r, .1, 300, 1300, 8, (1.5, 5), 4., True), .27, .1)


@fx(1, 2, 3, 4, lufs=-19, kbps=80)
def of_step(r, i):
    """All four are one step. Nobody alive walks that evenly. The boot is full of water."""
    heel = lambda k: ring(r, np.array([88, 143, 232, 384, 640, 1050]) * k, [.12, .1, .075, .05, .03, .018], [.9, 1, .8, .55, .3, .15])
    y = np.zeros(S(.74))
    put(y, strike(r, heel(1), 4.2, .06, (900, 4000), 2.5), 0)
    put(y, strike(r, heel(1.09), 6.5, .03, (900, 3500), 3), .118, .6)
    y = norm(y)
    put(y, thump(r, 47, .24, .5), 0, .95); put(y, thump(r, 58, .15), .118, .4)
    put(y, noise(r, .14, 300, 5200, -4) * curve(.14, (0, 0), (.006, 1), (.03, .5), (.14, 0)), .004, .09)
    put(y, squelch(r, .27, 320, 1500, 62, (1.3, 8), 3), .035, .42)       # water driven out through the lace holes
    put(y, filt(slips(r, curve(.12, (0, 60), (.12, 190)), .3, .3, .9), 250, 2600) * curve(.12, (0, 0), (.05, 1), (.12, 0)), .1, .12)
    put(y, squelch(r, .2, 420, 2100, 26, (1, 5), 2.6, True), .44, .26)   # and drawn back in as it lifts
    for t in r.uniform(.3, .68, 3):
        put(y, bubbles(r, .02, 1, (.8, 1.6), None, 1.1, .3), t, .09)
    return y


@fx(lufs=-18)
def heart(r):
    """One beat, from the inside: two valves, neither of them quite together."""
    y = np.zeros(S(.62))
    for at, hz, t60, g in ((0, 41, .17, 1), (.022, 56, .13, .6), (.305, 58, .1, .62), (.322, 74, .08, .3)):
        put(y, fade(thump(r, hz, t60, .3), .006, .02), at, g)
    y += .02 * noise(r, y, 60, 260, -4) * curve(.62, (0, 0), (.03, 1), (.3, .5), (.36, 1), (.62, 0))        # the blood after it
    return drive(norm(y), 2.2)


def voice(r, f0, amp, f1=600, f2=1300, f3=2600, oq=.5, jitter=.012, sub=0., wild=0., air=.12, hiss=0., gap=9., place=.8, lips=1., size=1., closed=.93, soft=.002):
    """A throat making a noise. f0 and amp are curves; any of the rest may be."""
    e, op = folds(r, f0, oq, jitter, sub, wild)
    src = amp * (e + air * noise(r, f0, 300, 9000, -3) * (.25 + op))
    return tube(src, throat(f0, f1, f2, f3, gap, place, lips, size), amp * hiss * noise(r, f0, 900, 12000, -3), closed, soft)


@fx(lufs=-15)
def hurt_1(r):
    """Knocked out of you."""
    s = .46
    v = voice(r, curve(s, (0, 236), (.05, 252), (.2, 184), (s, 128)) * (1 + wander(r, s, 25, .02)), curve(s, (0, .5), (.012, 1), (.09, .8), (.22, .3), (.34, .05), (s, 0)),
              curve(s, (0, 760), (.12, 640), (.3, 430)), curve(s, (0, 1320), (.3, 1050)), 2500, curve(s, (0, .42), (.2, .7), (s, .9)), sub=curve(s, (0, .6), (.1, .1), (s, .6)), wild=curve(s, (0, .35), (.08, .05), (s, .3)), air=.5)
    b = breath(r, 1.2, [(.0, .55, 'out', 1., 0)], .98)[:S(s)]
    return fade(join(s, (norm(v), 0, 1), (norm(b), .01, .4), (thump(r, 96, .08), 0, .35)), 0, .05)


@fx(lufs=-15)
def hurt_2(r):
    """Then in, through the teeth, and the shake on the way out."""
    s = .4
    v = voice(r, curve(s, (0, 205), (.07, 268), (.25, 205), (s, 150)) * (1 + .03 * np.sin(2 * np.pi * 8 * T(s))), curve(s, (0, .6), (.03, 1), (.16, .7), (.32, .15), (s, 0)),
              curve(s, (0, 620), (.08, 820), (s, 560)), 1400, 2600, curve(s, (0, .45), (s, .85)), sub=curve(s, (0, .1), (.2, .7), (s, .4)), wild=.12, air=.45)
    teeth = tube(np.zeros(S(.42)), throat(.42, 380, 1900, 2700, .24, .92), noise(r, .42, 1500, 13000, -2) * curve(.42, (0, 0), (.06, .6), (.3, 1), (.42, 0)) * (1 + wander(r, .42, 30, .2)), .6, .004)
    b = breath(r, 1.5, [(.0, .7, 'out', 1., 178)], .98, tremor=.4)[:S(.7)]
    return fade(join(1.42, (norm(v), 0, 1), (norm(teeth), .4, .3), (norm(b), .84, .34)), 0, .1)


@fx(lufs=-24)
def cloth(r):
    y = np.zeros(S(.62))
    for at, d, g in ((0, .3, 1), (.21, .36, .7)):
        e = curve(d, (0, 0), (d * .3, 1), (d * .55, .5), (d * .7, .7), (d, 0)) * np.clip(1 + wander(r, d, 38, .55) + wander(r, d, 11, .3), 0, None)
        w = sweep(noise(r, d, 250, 8000, -5), 900 + 2300 * np.clip(e, 0, 1), .8, 'lp')
        put(y, norm(w * e) + .22 * grit(r, e, 1500, 1200, 6000, (.2, .9), 1.6), at, g)
    return y


# ── Things that scream ──────────────────────────────────────────────────────

def tear(r, sec, rate=(90, 700), lo=700, hi=7000, env=None):
    """Something that was one piece becoming two: fibres going in crowds."""
    env = curve(sec, (0, 0), (sec * .12, 1), (sec * .7, .7), (sec, 0)) if env is None else env
    env = np.maximum(env, 0) * np.clip(1 + wander(r, env, 19, .45), .05, None)
    a = filt(slips(r, rate[0] + (rate[1] - rate[0]) * env, .5, .5, .25), lo, hi, 1)
    return norm(norm(a * env) + .8 * grit(r, env, 5000, lo, hi * 1.2, (.2, 1.4), 1.2))


@fx(lufs=-8, kbps=112)
def nb_scream(r):
    """It has no mouth, so first it has to make one."""
    s, t0 = 1.58, .2
    amp = curve(s, (0, 0), (.02, 1.6), (t0 - .03, 2.6), (t0 + .04, 1), (.5, .95), (.6, .75), (.72, 1), (1.2, 1), (1.4, .5), (s, 0))
    lip = curve(s, (0, .22), (t0, .26), (t0 + .07, 1.75), (1.1, 1.9), (s, 1.3))
    y = np.zeros(S(s))
    for k, (hz, size, g, late, wild) in enumerate(((905, .93, 1, 0, .3), (742, 1.02, .75, .012, .55), (1163, .88, .4, .03, .2), (417, 1.1, .6, .02, .85))):
        f0 = hz * curve(s, (0, .46), (t0, .8), (t0 + .06, 1.03), (.48, 1.0), (.58, .8), (.7, 1.08), (1.02, 1.27), (1.2, 1.16), (1.42, .7), (s, .5)) * (1 + wander(r, s, 7, .035) + wander(r, s, 31, .018))
        crack = wild * np.clip(curve(s, (0, .2), (.42, .2), (.54, 1.5), (.63, 1.4), (.72, .15), (1.0, .3), (1.18, 1.3), (s, 1.8)) + wander(r, s, 5, .3), 0, 1.6)      # where the voice breaks up
        v = voice(r, f0, amp, 1080 + wander(r, s, 4, 60), 1720 + wander(r, s, 4, 90), 3050, .52, .02, np.clip(crack * 1.3, 0, 1), np.clip(crack, 0, 1), .3, .1, lips=lip, size=size, closed=.95)
        put(y, norm(rough(r, v, curve(s, (0, 45), (t0, 62), (.8, 88), (s, 48)) * (1 + .1 * k), .78)), late, g)
    y = norm(y) + .16 * norm(filt(noise(r, y, 1800, 9500, -2) * amp * lip * np.maximum(.2, 1 + wander(r, y, 60, .5)), 1500))
    rip = tear(r, .2, (140, 1500), 500, 8000)
    y = join(s, (drive(norm(y), 2.6), 0, 1), (rip, t0 - .06, 1.), (squelch(r, .16, 500, 2600, 30, (.8, 4)), t0 - .03, .6))
    return fade(drive(norm(y), 1.4), 0, .05)


@fx(lufs=-7, kbps=128)
def of_shriek(r):
    """A man's scream, and the noise a telephone makes when it has been left off the hook. They are the same noise."""
    s = 1.52; t = T(s)
    sq = np.tanh(6 * np.sin(2 * np.pi * 9.1 * t + wander(r, t, 3, .5)))                                      # the howler: 800, 970, 800, 970
    hz = 885 + 85 * sq + 26 * wander(r, t, 9)
    slide = curve(s, (0, .62), (.05, 1.0), (.8, 1.0), (1.2, 1.13), (s, 1.24))
    amp = curve(s, (0, .7), (.012, 1), (1.2, 1), (s, 1))
    beat = 1 - .62 * (.5 + .5 * np.sin(2 * np.pi * 100 * t + wander(r, t, 12, .7)))                          # 350 against 450 Hz: a dial tone is already rough
    a = voice(r, hz * slide, amp, 1000, 1540, 2700, .5, .02, np.clip(.5 + wander(r, t, 5, .4), 0, 1), np.clip(.15 + wander(r, t, 4, .35), 0, 1), .2, lips=1.7, size=1.24, closed=.96)
    b = voice(r, hz * slide * .5 * (1 + wander(r, t, 8, .02)), amp, 820, 1350, 2500, .45, .02, .8, .4, .2, lips=1.7, size=1.36, closed=.96)
    c = voice(r, hz * slide * 1.189 * (1 + wander(r, t, 6, .03)), amp, 1200, 1900, 3200, .5, .02, .3, .3, .2, lips=1.6, size=1.05, closed=.96)
    ph = cum(hz * slide)
    tone = np.sin(ph) + .6 * np.sin(2 * ph) + .8 * np.sin(4 * ph + .3) + .7 * (np.sin(cum(350 * slide)) + np.sin(cum(450 * slide)))
    line = drive(filt(norm(tone), 300, 3600), 3.5) * (1 + .3 * wander(r, t, 50))                               # every handset in the building
    man = norm(rough(r, norm(a) + .9 * norm(b) + .5 * norm(c), 74, .55)) * beat
    y = norm(man) + .42 * norm(line * beat) + .05 * noise(r, t, 1500, 9000, -2) * (.4 + .6 * beat)
    y = drive(norm(y), 2.2)
    y[:S(.006)] += .8 * norm(noise(r, S(.006), 600, 6000)) * np.linspace(1, 0, S(.006))
    return fade(norm(y), 0, .004)                                       # and then the line is cut


@fx(lufs=-15, kbps=80)
def of_snap(r):
    """The neck, coming upright. A ladder of small dry cracks, faster and faster, then the two that finish it."""
    y = np.zeros(S(.86))
    meat = lambda k, big: ring(r, np.array([230, 390, 660, 1120, 1900, 3300]) * k, np.array([.05, .038, .026, .016, .01, .006]) * big, [.7, 1, .9, .8, .6, .4])
    at, gap, n = 0., .062, 12
    for i in range(n):
        g = .2 + .42 * (i / n) ** 1.4 * r.uniform(.6, 1.25)
        put(y, strike(r, meat(r.uniform(.8, 1.35), 1), .22, .5, (1500, 11000), .35), at, g)
        if r.random() < .5: put(y, strike(r, meat(r.uniform(1.1, 1.6), .7), .15, .6, (2500, 12000), .25), at + r.uniform(.003, .009), .5 * g)
        at += gap * r.uniform(.72, 1.25); gap *= .86
    put(y, norm(filt(slips(r, curve(at, (0, 35), (at, 240)), .4, .4, .4), 700, 4500)) * curve(at, (0, .2), (at * .9, 1), (at, .6)), 0, .13)       # sinew, tightening
    for t, g, k in ((at + .012, .92, .92), (at + .087, 1, .74)):
        put(y, strike(r, meat(k, 1.6), .35, .7, (900, 9000), .7), t, g)
        put(y, strike(r, meat(k * 1.31, 1), .2, .6, (2500, 12000), .3), t + .004, .5 * g)
        put(y, thump(r, 88 * k, .1), t, .6 * g)
    put(y, squelch(r, .2, 500, 2200, 34, (.8, 4), 3), at + .02, .2)
    put(y, norm(cloth.__wrapped__(r)) if hasattr(cloth, '__wrapped__') else norm(cloth(r)), at + .06, .16)    # the collar, following
    return fade(y, 0, .1)


def gag(x):
    """Heard round a telephone receiver: a plastic cavity, holes drilled in it, and no treble."""
    return .55 * filt(x, hi=1500) + sum(g * sg.lfilter(*sg.iirpeak(f, q, fs=SR), x) for f, q, g in ((640, 6, .9), (1180, 9, 1.), (2350, 12, .7), (3150, 10, .35)))


def gargle(r, x, rate=38, depth=.85):
    """Voice through liquid: the flow is cut up unevenly, 25-50 times a second."""
    ph = cum(rate * (1 + wander(r, x, 9, .28)))
    return x * (1 - depth * np.clip(.5 + .7 * np.sin(ph) + wander(r, x, 60, .25), 0, 1))


def clicks(r, k, sec, f=(500, 2400), g=(.3, 1)):
    """A throat closing on something hard."""
    y = np.zeros(S(sec + .1)); at = np.sort(r.uniform(0, sec, k))
    for t in at:
        c = r.uniform(*f)
        put(y, strike(r, ring(r, [c * .42, c, c * 1.7, c * 2.9], [.022, .014, .009, .005], [.7, 1, .6, .3]), r.uniform(.2, .6), .3, (1800, 8000), .35), t, r.uniform(*g))
        if r.random() < .4: put(y, bubbles(r, .02, 2, (1, 3), None, 3), t + .004, .3)
    return y


@fx(lufs=-23, loop=True)
def held_idle(r):
    """Upright, patient, swallowing on a receiver it can neither swallow nor lose."""
    y = np.zeros(S(9.7)); n = len(y)
    for at, k, d, g in ((.1, 4, .16, .8), (.9, 1, .01, .5), (1.72, 7, .42, 1), (3.1, 2, .05, .6), (3.95, 5, .2, .85), (5.3, 1, .01, .7), (5.61, 9, .55, .95), (7.4, 3, .12, .6), (8.35, 6, .3, .9)):
        put(y, clicks(r, k, d), at, g, True)
        if k > 3: put(y, squelch(r, .22, 300, 1100, 14, (1.5, 6), 4), at + d * .7, .3 * g, True)
    w = np.zeros(n)
    for at, d in ((.45, 1.1), (2.35, 1.2), (4.3, .95), (6.35, 1.2), (8.75, .9)):
        put(w, np.sin(np.pi * np.linspace(0, 1, S(d))) ** 1.5, at, 1, True)
    w *= np.clip(1 + wander(r, n, 7, .35, True) + wander(r, n, 31, .3, True), .02, None)
    wheeze = twice(lambda a: tube(a, throat(a, *[f * np.tile(1 + wander(r, n, 1.4, .1, True), 2) for f in (420, 1150, 2300)], .55, .55, .6, 1.05), a * .4, .6, .008), noise(r, n, 300, 5000, -5) * w)
    reed = norm(twice(lambda a: gag(a), np.sin(cum(612 + 60 * w + wander(r, n, 4, 16, True))) * w ** 3 * np.clip(wander(r, n, 17, .8, True), 0, 1)))
    return norm(y) + .3 * norm(gag(wheeze)) + .05 * reed


@fx(lufs=-15)
def held_alert(r):
    """The clicking stops being idle."""
    s = 1.02
    w = curve(s, (0, 0), (.12, .15), (.62, 1), (.78, .7), (.84, 0), (s, 0))
    gasp = tube(noise(r, s, 400, 9000, -4) * w * .3, throat(s, curve(s, (0, 380), (.8, 640)), curve(s, (0, 1000), (.8, 1750)), 2500, .5, .72, .8, 1.04), noise(r, s, 700, 11000, -4) * w, .6, .005)
    v = voice(r, curve(s, (0, 160), (.4, 210), (.78, 560), (s, 600)) * (1 + wander(r, s, 14, .06)), w ** 2, 520, 1500, 2500, .55, .05, .8, .6, .4)
    y = join(s, (gag(gargle(r, norm(gasp) + .5 * norm(v), 33, .6)), 0, 1))
    at, gap = 0., .13
    while at < .74:
        put(y, clicks(r, 1, .004), at, .35 + .5 * at); at += gap * r.uniform(.8, 1.2); gap *= .84
    put(y, clicks(r, 3, .03, (380, 1300), (.8, 1)), .8, 1.); put(y, thump(r, 120, .06), .81, .5)
    return norm(y)


@fx(lufs=-9, kbps=96)
def held_attack(r):
    s = 1.18
    amp = curve(s, (0, .1), (.07, .5), (.13, 1), (.75, 1), (.95, .7), (s, 0))
    y = np.zeros(S(s))
    for hz, size, wild, g in ((318, 1.06, .35, 1), (473, .97, .2, .6), (159, 1.2, .5, .5)):
        f0 = hz * curve(s, (0, .5), (.1, .75), (.2, 1.2), (.42, 1.08), (.62, 1.42), (.85, 1.2), (s, .55)) * (1 + wander(r, s, 11, .035))
        v = voice(r, f0, amp, 860 + wander(r, s, 6, 90), 1330 + wander(r, s, 5, 120), 2500, .45, .02, .7, np.clip(wild * curve(s, (0, 1.4), (.2, .5), (.45, 1.6), (.62, .5), (s, 2)), 0, 1), .2, .1, curve(s, (0, .3), (.12, .85), (.8, .7), (s, .4)), .5, 1.6, size, .95)
        y += g * norm(v)
    y = rough(r, gargle(r, norm(y), 41, .6), 72, .4)
    y = drive(norm(.7 * norm(gag(y)) + .5 * norm(filt(y, 250, 5200)) + .04 * noise(r, y, 1200, 8000, -3) * amp), 2)
    put(y, clicks(r, 9, .9, (400, 1800), (.4, 1)), .06, .55); put(y, bubbles(r, .9, 70, (1, 5), amp[:S(.9)], 3), .1, .5)
    return fade(drive(norm(y), 1.3), 0, .05)


def held_hurt(r, i):
    s = (.5, .62)[i - 1]; k = (1, .82)[i - 1]
    amp = curve(s, (0, .7), (.02, 1), (.15, .6), (.3, .2), (s, 0))
    v = voice(r, k * curve(s, (0, 330), (.05, 455), (.2, 300), (s, 170)) * (1 + wander(r, s, 20, .05)), amp, 700, 1500, 2500, .5, .04, .8, curve(s, (0, .3), (.2, .8), (s, 1)), .5, .2, .6, .55, 1.2, 1.04)
    knock = strike(r, ring(r, np.array([410, 760, 1240, 2080, 3300]) * k, [.03, .026, .02, .013, .008]), .5, .3)       # teeth on Bakelite
    return fade(join(s, (norm(gag(gargle(r, v, 36, .6))), 0, 1), (knock, .0, .6), (clicks(r, 4, .25, (500, 1700)), .1, .5), (squelch(r, .2, 300, 1400, 20), .12, .35)), 0, .06)


fx(1, 2, lufs=-15)(held_hurt)


@fx(lufs=-18, kbps=80)
def held_die(r):
    """It lets go of the breath it has been holding since it rang."""
    s = 2.7
    amp = curve(s, (0, .6), (.1, 1), (.6, .7), (1.4, .4), (2.1, .14), (s, 0))
    v = voice(r, curve(s, (0, 300), (.12, 350), (.7, 190), (1.3, 92), (2., 44), (s, 23)) * (1 + wander(r, s, 8, .05)), amp, curve(s, (0, 700), (s, 420)), curve(s, (0, 1400), (s, 950)), 2400, curve(s, (0, .5), (1.3, .6), (s, .4)), .06, .6, curve(s, (0, .7), (1, .3), (s, .1)), .6, .2, curve(s, (0, .8), (s, .5)), .6, 1.1, 1.06)
    y = norm(gag(gargle(r, norm(v), curve(s, (0, 44), (s, 13)), .75)))
    y = y + .5 * bubbles(r, s, 90, (1.5, 7), amp ** .7 * curve(s, (0, .3), (1, 1), (s, .4)), 3.4)[:len(y)]
    put(y, clicks(r, 5, .8, (400, 1500), (.3, .8)), 1.5, .5); put(y, clicks(r, 1, .001, (900, 1000)), 2.55, .3)
    return fade(y, 0, .15)


@fx(lufs=-20, loop=True)
def held_crawl(r):
    """A hand put down flat, then the rest of it dragged up to the hand."""
    y = np.zeros(S(8.8))
    for i, at in enumerate((.04, 2.31, 4.35, 6.71)):
        d = r.uniform(.8, 1.05); e = curve(d, (0, 0), (.09, .8), (d * .5, 1), (d * .8, .5), (d, 0)) * np.clip(1 + wander(r, d, 13, .4), .1, None)
        palm = strike(r, ring(r, [145, 260, 430, 780], [.05, .04, .03, .015], [.8, 1, .7, .4]), 5, .12, (900, 5500), 4)
        put(y, palm, at, .8, True); put(y, palm, at + .55 + r.uniform(-.05, .05), .45, True)
        rub = sweep(noise(r, d, 120, 7000, -5), 500 + 1500 * e, .9, 'lp') * e * np.clip(1 + wander(r, d, 47, .5), 0, None)
        judder = filt(slips(r, 16 + 38 * e, .3, .4, 4), 80, 900) * e                                         # skin on lino
        cord = grit(r, e, 260, 1900, 6500, (1, 5), 1.3)
        put(y, norm(rub) + .7 * norm(judder) + .3 * cord, at + .26, .75, True)
        put(y, rattle(r, 9, 0, .5, (1300, 4200), (.008, .02), .4), at + .4, .12, True)                      # the curl of the cord, tick tick tick
        if i in (1, 3): put(y, clicks(r, 5, .25), at + 1.4, .4, True)
        put(y, thump(r, 82, .12), at + .24, .3, True)
    return y


@fx(lufs=-18, loop=True)
def choke(r):
    """Someone who only wanted to help. Tiny sounds, each cut off."""
    y = np.zeros(S(7.9)); n = len(y)
    for at, d, hz, g in ((.05, .16, 330, .8), (.34, .09, 390, .6), (.52, .3, 420, 1), (1.35, .12, 300, .5), (1.62, .1, 350, .6), (1.8, .42, 460, .95), (2.75, .08, 280, .4), (3.2, .2, 380, .8), (3.5, .13, 430, .7),
                         (3.72, .34, 350, .9), (4.7, .1, 260, .45), (5.05, .5, 330, .8), (5.95, .08, 240, .4), (6.3, .24, 290, .65), (6.95, .1, 230, .35)):
        a = curve(d + .03, (0, .3), (.012, 1), (d * .8, .7), (d, .05), (d + .03, 0))
        v = voice(r, hz * curve(d + .03, (0, r.uniform(.7, 1.2)), (d * r.uniform(.25, .75), r.uniform(.9, 1.25)), (d + .03, r.uniform(.6, 1.3))) * (1 + wander(r, a, 26, .03)), a * np.clip(1 + wander(r, a, 33, .3), .1, None), curve(d + .03, (0, 300), (d + .03, r.uniform(380, 560))),
                  r.uniform(1050, 1250) * curve(d + .03, (0, 1), (d + .03, r.uniform(.9, 1.35))), 2350, .4, .05, .8, np.clip(.45 + wander(r, a, 20, .4), 0, 1), .5, .12, .55, .3, .75, .97, .95, .005)
        v = filt(v, hi=5200)
        put(y, norm(v), at, .55 * g, True)
        put(y, strike(r, ring(r, [310, 720, 1500, 2600], [.03, .02, .012, .007], [1, .8, .5, .3]), .5, .4, (1200, 7000), .8), at + d, .5 * g, True)      # shut
        put(y, squelch(r, .14, 400, 1500, 12, (1, 4), 3.5), at + d * .5, .3 * g, True)
    for at in (.9, 2.35, 4.35, 5.7, 7.2):
        put(y, norm(cloth(r)), at, .16, True)
    for at in (1.1, 2.52, 2.68, 4.42, 5.83):                            # a heel
        put(y, norm(step_concrete(r, 1)), at, .2, True)
    return y


# ── Telephones ──────────────────────────────────────────────────────────────

def phone(x, dirt=1.4):
    """300-3400 Hz, a little too loud for the speaker."""
    return drive(norm(filt(filt(x, 300, 3400), 260, 3600)), dirt)


def tick(r, f=(1800, 5200), ms=.2, t60=(.004, .014), k=4, low=0.):
    """A small hard plastic or metal contact."""
    x = strike(r, ring(r, r.uniform(*f, k), r.uniform(*t60, k), r.uniform(.3, 1, k)), ms, .35, (2500, 11000), .3)
    return norm(join(.12, (x[:S(.12)], 0, 1), (thump(r, low, .03, .1), 0, .5))) if low else norm(x)


def clack(r, size=1., t60=1., ms=.7, snap=.25):
    """Hollow plastic: a handset, a drawer runner, a keypad case."""
    return strike(r, ring(r, np.array([330, 610, 980, 1540, 2380, 3700]) / size, np.array([.045, .036, .028, .02, .013, .008]) * t60, [.7, 1, .9, .7, .5, .3]), ms, snap, (2000, 9000), .6)


def warble(r, melody, tempo, sec, tone):
    """(beat, length in beats, semitones from A4) -> notes."""
    y = np.zeros(S(sec))
    for at, d, st in melody:
        put(y, tone(440 * 2 ** (st / 12), d * 60 / tempo), at * 60 / tempo, 1, True)
    return y


@fx(lufs=-14, loop=True)
def ring_mobile(r):
    """A free handset, 2012: four-voice polyphony, a speaker the size of a fingernail, and the table it is lying on."""
    def tone(hz, d):
        t = T(d * .96 + .16)
        a = np.exp(-t / .22) * np.minimum(1, t / .002) * np.where(t > d, np.exp(-(t - d) / .03), 1)
        return a * np.sin(2 * np.pi * hz * t + (1.9 * np.exp(-t / .09)) * np.sin(2 * np.pi * hz * 3.01 * t)) + .35 * a * np.sin(4 * np.pi * hz * t)
    riff = [(0, .5, 7), (.5, .5, 10), (1, .5, 14), (1.5, .5, 10), (2, 1, 12), (3, .5, 5), (3.5, .5, 10), (4, .5, 9), (4.5, .5, 5), (5, 1.2, 7), (0, 1.8, -5), (2, 1.8, -7), (4, 2, -2)]
    P = 3.2; n = S(P * 2); y = np.zeros(n)
    for k in range(2):
        put(y, warble(r, riff, 150, 2.7, tone), k * P, 1, True)
    y = drive(norm(twice(lambda v: filt(filt(v, 620, 7500), 500), y)), 2.4)
    y = y + .35 * twice(lambda v: filt(v, 1900, 2700), y)
    t = T(n); on = (t % P < 1.05) | ((t % P > 1.3) & (t % P < 2.35))
    on = np.convolve(np.pad(on.astype(float), (S(.05), 0), 'wrap')[:n], np.hanning(S(.05)) / np.hanning(S(.05)).sum(), 'same')
    spin = 168 * on ** .4 * (1 + wander(r, n, 5, .012, True)) + 1
    ph = cum(spin)
    motor = on * (np.sin(ph) + .4 * np.sin(2 * ph + 1))
    hop = np.zeros(n)                                                   # the case leaves the table and comes back, most turns
    i = np.flatnonzero(np.diff(np.floor(ph / (2 * np.pi))) > 0); i = i[r.random(len(i)) < .86]
    hop[i] = r.uniform(.3, 1, len(i)) * on[i]
    table = ring(r, [174, 262, 418, 690, 1130, 1870, 2900], [.05, .045, .035, .025, .016, .01, .006], [1, .9, .8, .8, .7, .5, .3])
    buzz = twice(lambda a: sg.fftconvolve(a, table)[:len(a)], hop)
    return norm(y) + .42 * norm(norm(buzz) + .5 * norm(motor))


def gongs(r, strikes, sec, wrap=False, a=1195., b=1498.):
    """Two steel domes and a clapper between them. strikes: (time, which, how hard)."""
    y = np.zeros(S(sec))
    bell = []
    for f0 in (a, b):
        f = np.array([1, 1.0021, 2.83, 2.836, 5.42, 5.45, 8.77, .31]) * f0        # hemisphere modes, each split in two: that is the shimmer
        bell.append(ring(r, f, [1.05, .95, .62, .55, .3, .26, .12, .05], [1, .8, .85, .7, .45, .4, .2, .3]))
    for t, which, g in strikes:
        x = bell[which]
        put(y, sg.lfilter([1, -r.uniform(-.1, .45)], 1, x), t, g, wrap)
    return y


@fx(lufs=-11, loop=True, kbps=80)
def ring_land(r):
    """British ringing: .4 on, .2 off, .4 on, 2 off. A real clapper, twenty-five times a second each way."""
    hits, body = [], []
    for c in range(3):
        for start in (0, .6):
            t, k = c * 3. + start, 0
            while t < c * 3. + start + .4:
                hits.append((t, k % 2, r.uniform(.75, 1) * min(1, .55 + k * .15))); body.append(t)
                t += .02 * r.uniform(.96, 1.04); k += 1
    y = norm(gongs(r, hits, 9., True))
    case = np.zeros(S(9.))
    for t in body:
        put(case, clack(r, 1.25, .6), t, r.uniform(.5, 1), True)
    return drive(norm(y + .22 * norm(case)), 1.5)


@fx(lufs=-18)
def pickup(r):
    return fade(join(.62, (clack(r, 1.), 0, .8), (clack(r, .8), .021, .45), (tick(r, low=210), .075, .9), (tick(r), .083, .5), (rattle(r, 6, 0, .16, (700, 2600), (.008, .02), .5), .11, .22),
                     (norm(filt(slips(r, curve(.3, (0, 30), (.12, 85), (.3, 20)), .4, .4, 1.2), 500, 4000)) * curve(.3, (0, 0), (.1, 1), (.3, 0)), .2, .1),      # the cord paying out
                     (thump(r, 140, .05), 0, .35)), 0, .08)


@fx(lufs=-16)
def hangup(r):
    y = join(1.1, (clack(r, 1.15, 1.1, .9), 0, 1), (clack(r, .95), .047, .6), (tick(r, low=230), .058, .8), (clack(r, 1.05), .112, .22), (thump(r, 118, .07), 0, .6))
    return fade(norm(y) + .1 * norm(gongs(r, [(0, 0, 1), (.049, 1, .5)], 1.1)), 0, .3)         # the bell notices


@fx(lufs=-20)
def line_click(r):
    y = join(.3, (tick(r, (600, 2600), .5), 0, 1), (tick(r, (500, 2200), .7), .034, .7), (tick(r, (700, 3000), .3), .041, .35))
    y += .03 * noise(r, y, 300, 3400) * curve(.3, (0, 1), (.12, .5), (.3, 0)) + .02 * np.sin(2 * np.pi * 50 * T(y)) * curve(.3, (0, 1), (.3, 0))
    return fade(phone(y, 2), 0, .05)


@fx(lufs=-26, loop=True)
def line_noise(r):
    """An open line. Somebody else's conversation is in there, too far down to follow."""
    s = 9.3; n = S(s); t = T(n)
    hiss = noise(r, n, 300, 3400, -3) * (1 + wander(r, n, 1.2, .12, True))
    hum = sum(a * np.sin(2 * np.pi * round(f * s) / s * t + p) for f, a, p in ((150, .4, 0), (250, .3, 1), (350, .35, 2), (450, .2, .4), (650, .12, 2.2)))
    pops = np.zeros(n)
    for k in range(34):
        put(pops, tick(r, (500, 3000), r.uniform(.1, .6)), r.uniform(0, s), r.pareto(2.2) * .25, True)
    return twice(lambda v: phone(v, 1.2), .32 * hiss + .1 * hum + np.clip(pops, -1.6, 1.6))


@fx(lufs=-14)
def interference(r):
    """What every cheap speaker did a second before a mobile rang. dit-di-dit, dit-di-dit, dit-di-dit, ddrrrrr."""
    y = np.zeros(S(1.75)); frame = 120 / 26e3
    pulses = [at + i * frame for at in (0, .148, .296) for g in (0, .038, .062) for i, at in [(0, at + g), (1, at + g)]] + [.47 + i * frame for i in range(int(.98 / frame)) if i % 26 != 25]
    for t in pulses:
        x = np.zeros(S(.0046)); x[:S(.000577)] = 1
        x = np.diff(np.concatenate([[0], x])) + .16 * x                 # the envelope of a radio burst, detected by a transistor
        put(y, x, t, r.uniform(.8, 1.05) * (1 if t < .47 else .72 + .3 * np.sin(t * 9)))
    y = sg.fftconvolve(y, ring(r, [310, 820, 1650, 2900, 4300], [.02, .012, .007, .005, .003], [.5, 1, .9, .7, .4]))[:len(y)]
    return fade(drive(norm(filt(y, 180, 7000)), 2.5) + .02 * noise(r, y, 300, 6000), 0, .06)


@fx(lufs=-16)
def beep_end(r):
    """Call ended. Three, falling away."""
    y = np.zeros(S(.95))
    for k in range(3):
        t = T(.19)
        put(y, (np.sin(2 * np.pi * 425 * t) + .25 * np.sin(2 * np.pi * 850 * t + 1) + .12 * np.sin(2 * np.pi * 1275 * t)) * np.minimum(1, t / .004) * np.minimum(1, (.19 - t) / .008), k * .31, 1 - .08 * k)
    return fade(phone(y + .012 * noise(r, y, 300, 3400), 1.6), 0, .02)


@fx(lufs=-16, loop=True)
def dial_tone(r):
    n = S(6.); t = T(n)                                                 # 350 + 450 Hz, whole cycles, so it never seams
    y = np.sin(2 * np.pi * 350 * t) + .93 * np.sin(2 * np.pi * 450 * t + .6) + .05 * np.sin(2 * np.pi * 100 * t) + .04 * np.sin(2 * np.pi * 50 * t)
    return twice(lambda v: phone(v, 1.1), y * (1 + wander(r, n, .7, .015, True)) + .02 * noise(r, n, 300, 3400, -3))


@fx(lufs=-24)
def light_click(r):
    return fade(join(.14, (tick(r, (2100, 6500), .12, low=310), 0, 1), (tick(r, (2600, 7500), .1), .031, .45)), 0, .03)


@fx(lufs=-18)
def key_beep(r):
    t = T(.115)
    return join(.16, (drive(.5 * np.sin(2 * np.pi * 852 * t) + .5 * np.sin(2 * np.pi * 1477 * t), 1.8) * np.minimum(1, t / .002) * np.minimum(1, (.115 - t) / .006), .004, .7), (tick(r, (1500, 5000), low=260), 0, .5))


@fx(lufs=-17)
def phone_die(r):
    """The little falling tune, and not enough battery to finish it."""
    y = np.zeros(S(1.7)); sag = curve(1.7, (0, 1), (.62, 1), (.95, .93), (1.25, .6), (1.7, .28))
    for at, st, d in ((0, 15, .2), (.19, 10, .2), (.38, 7, .22), (.6, 3, .75)):
        n = S(d + .25); f = 440 * 2 ** (st / 12) * sag[S(at):S(at) + n]; f = np.pad(f, (0, n - len(f)), 'edge')
        ph = cum(f); e = np.minimum(1, T(n) / .002) * np.exp(-T(n) / (.13 if d < .5 else .4))
        put(y, e * (np.sin(ph) + .4 * np.sin(2 * ph) + .25 * np.sin(3 * ph)), at)
    y = drive(norm(filt(y, 450, 7000)), 1.8)
    cut = curve(1.7, (0, 1), (.9, 1), (1.3, .45), (1.7, 0)) * np.where(np.sin(cum(curve(1.7, (0, 5), (.9, 9), (1.7, 34)))) > curve(1.7, (0, -1.1), (.85, -1.1), (1.5, .3), (1.7, .8)), 1, .08)
    y *= uniform_filter1d(cut, 60)
    put(y, tick(r, (300, 1600), 1., low=95), 1.42, .5)
    return fade(y + .012 * noise(r, y, 500, 7000) * sag, 0, .1)


# ── Doors ───────────────────────────────────────────────────────────────────

def air(r, sec, lo, hi, *pts):
    """A body or a door moving a lot of air slowly: low noise that opens up as it goes faster."""
    e = curve(sec, *pts)
    return norm(sweep(noise(r, e, 30, 6000, -6), lo + (hi - lo) * np.clip(e, 0, 1) ** 1.5, .8, 'lp') * np.clip(e, 0, None) * np.clip(1 + wander(r, e, 14, .2), 0, None))


def latch(r, size=1., hard=1.):
    """A sprung steel tongue and the plate it hits."""
    f = np.array([540, 1130, 1820, 2690, 3900, 5600]) / size * r.uniform(.96, 1.04, 6)
    x = strike(r, ring(r, f, np.array([.05, .045, .035, .028, .02, .012]) * size, [.5, 1, .9, .8, .6, .4]), .3, .3, (2500, 10000), .4)
    y = join(.2, (x[:S(.2)], 0, 1), (x[:S(.15)], r.uniform(.011, .017), .35 * hard), (thump(r, 190 / size, .04, .15), 0, .5))
    return norm(y)


def creak(r, body, rate, uneven=.14, drift=.3, ms=.6, env=None):
    """Hinge or board: stick-slip, heard through whatever it is attached to."""
    s = slips(r, rate, uneven, drift, ms)
    x = sg.fftconvolve(s, body)[:len(s)]
    return norm(x * env if env is not None else x)


def hinge(r):
    """A door driven from its edge: more middle than a knock, and the pin itself squeals."""
    f, t, a = panel(r, 44, .41, .035, .82, .045, 4200, .14, 420)
    return norm(norm(ring(r, f, t, a, .2)) + .7 * norm(ring(r, [690, 1040, 1530, 2180, 2960], [.03, .034, .028, .02, .013], [.8, 1, .9, .7, .4], .2)))


@fx(lufs=-21)
def door_open(r):
    y = np.zeros(S(1.15))
    put(y, tick(r, (1300, 4200), .3, low=260), 0, .4)
    put(y, norm(filt(slips(r, curve(.1, (0, 160), (.1, 60)), .3, .3, .4), 900, 5000)), .02, .1)
    put(y, latch(r), .105, .8)
    put(y, norm(front_door(r, .9, .5)), .165, .3); put(y, thump(r, 83, .1), .165, .4)          # paint letting go of paint
    put(y, air(r, .85, 90, 600, (0, 0), (.25, 1), (.5, .6), (.85, 0)), .17, .22)
    d = .7; put(y, creak(r, hinge(r), curve(d, (0, 24), (.2, 62), (.42, 38), (d, 9)), .3, .5, .7, curve(d, (0, .2), (.15, 1), (.35, .5), (d, 0))), .3, .13)
    return fade(y, 0, .1)


@fx(lufs=-19)
def door_close(r):
    y = np.zeros(S(1.))
    put(y, air(r, .16, 80, 900, (0, .1), (.13, 1), (.16, 0)), 0, .28)
    put(y, latch(r, .95, .6), .135, .55)
    for k, (t, g) in enumerate(((.149, 1), (.188, .2))):
        put(y, strike(r, front_door(r, .93, .5), 2.6, .05), t, g); put(y, thump(r, 66, .16), t, .75 * g)
    put(y, latch(r, 1.1), .171, .5)
    put(y, rattle(r, 6, .02, .14, (900, 3600)), .17, .1)
    return fade(y, 0, .1)


@fx(lufs=-18, kbps=80)
def door_creak(r):
    s = 2.75
    rate = curve(s, (0, 9), (.25, 17), (.55, 46), (.8, 88), (1.0, 71), (1.15, 128), (1.42, 176), (1.6, 141), (1.78, 58), (1.95, 24), (2.15, 78), (2.4, 122), (2.6, 60), (s, 12))
    rate = rate * (1 + wander(r, rate, 7, .07))
    env = curve(s, (0, .5), (.5, .7), (1.1, 1), (1.6, .9), (1.8, .35), (1.95, .18), (2.2, .7), (2.45, .6), (s, .0)) * np.clip(1 + wander(r, rate, 9, .18), .1, None)
    x = creak(r, hinge(r), rate, .1, .16, .55, env)
    lo = creak(r, front_door(r, .1, .8), rate * .5, .2, .2, 1.4, env)                                       # the leaf, groaning an octave under
    return fade(x + .3 * lo + .05 * air(r, s, 60, 400, (0, 0), (1.2, 1), (s, 0)), 0, .08)


@fx(lufs=-17)
def door_locked(r):
    """Lever down, shoulder to it, twice, and it does not."""
    y = np.zeros(S(1.)); y[:1] = 0
    put(y, tick(r, (1200, 3900), .3, low=240), 0, .5)
    for t, g in ((.07, .8), (.235, 1), (.41, .7), (.53, .3)):
        put(y, strike(r, front_door(r, .92, .5), 3, .04), t, .8 * g); put(y, thump(r, 74, .11), t, .5 * g)
        put(y, latch(r, 1.25), t + .006, .7 * g); put(y, rattle(r, 5, .015, .08, (1100, 3800)), t, .24 * g)
    put(y, tick(r, (1300, 4100), .25, low=280), .7, .35)
    return fade(y, 0, .08)


@fx(lufs=-11, kbps=96)
def door_slam(r):
    y = np.zeros(S(1.5))
    for t, g in ((0, 1), (.031, .35), (.07, .16)):
        put(y, strike(r, front_door(r, .95, .52), 1.3, .3, (900, 6500), 2.5), t, g)
        put(y, thump(r, 49, .3, .9), t, .9 * g); put(y, thump(r, 97, .14), t, .5 * g)
    put(y, latch(r, 1.2), .004, .5)
    f, t, a = panel(r, 27, .62, .5, .1, .06, 900, .5, 60)               # the wall it hangs in
    put(y, norm(ring(r, f, t, a, .8)), .002, .5)
    put(y, rattle(r, 14, .02, .42, (800, 4600), (.015, .06), .4), 0, .22)
    put(y, grit(r, curve(.7, (0, 0), (.1, .5), (.3, .3), (.7, 0)), 130, 1800, 7000), .06, .06)              # and what comes off it
    return fade(drive(norm(y), 2.2), 0, .25)


@fx(lufs=-21)
def door_unlock(r):
    y = np.zeros(S(1.05))
    for k in range(6):                                                  # six pins, one key
        put(y, tick(r, (2600, 7000), .1, (.004, .02)), k * .023 * r.uniform(.8, 1.2), .25 + .06 * k)
    put(y, norm(filt(noise(r, .16, 2000, 9000) * curve(.16, (0, .3), (.1, 1), (.16, 0)), 1500)), 0, .06)
    put(y, tick(r, (1500, 4800), .25, low=330), .165, .5)
    put(y, norm(filt(slips(r, curve(.28, (0, 40), (.2, 150), (.28, 60)), .4, .3, .4), 1100, 6000)), .3, .13)
    put(y, latch(r, 1.45), .55, 1); put(y, thump(r, 132, .07), .55, .6); put(y, norm(front_door(r, .95, .5)), .552, .3)
    put(y, rattle(r, 7, .03, .3, (3200, 9000), (.03, .12), .15), .56, .09)                                  # the other keys
    return fade(y, 0, .1)


def plate_steel(r, f11=33, loss=.008, longest=1.1, top=6500, x=.12, y=.5, boom=240):
    f, t, a = panel(r, f11, .46, x, y, loss, top, longest, boom)
    return norm(ring(r, f, t * r.uniform(.45, 1.1, len(f)), a * r.uniform(.5, 1, len(f)), min(1.4, longest * 1.2)))


@fx(lufs=-16, kbps=80)
def door_metal_open(r):
    y = np.zeros(S(2.1)); steel = plate_steel(r, longest=.5)
    put(y, latch(r, 1.9), 0, .9); put(y, strike(r, steel, 1.2, .15), .004, .6); put(y, thump(r, 88, .12), 0, .6)
    d = 1.45; rate = curve(d, (0, 14), (.25, 38), (.6, 66), (.85, 47), (1.15, 82), (d, 18))
    e = curve(d, (0, .1), (.3, .8), (.65, 1), (.85, .5), (1.15, .9), (d, 0))
    put(y, creak(r, plate_steel(r, 41, .02, .16, 5200, .04, .85, 380), rate, .16, .25, .7, e), .17, .55)
    put(y, strike(r, steel, 2.2, .08), 1.6, .45); put(y, thump(r, 71, .15), 1.6, .5); put(y, rattle(r, 6, .02, .2, (700, 3300), (.03, .09), .5), 1.6, .1)
    return fade(y, 0, .25)


@fx(lufs=-12, kbps=96)
def door_metal_close(r):
    y = np.zeros(S(2.5)); steel = plate_steel(r, 29, .006, 1.5)
    d = .26; put(y, creak(r, plate_steel(r, 41, .02, .16, 5200, .04, .85, 380), curve(d, (0, 40), (d, 105)), .2, .2, .6), 0, .16)
    for t, g in ((.262, 1), (.301, .4), (.352, .16)):
        put(y, strike(r, steel, .9, .2, (1200, 8000), 1.5), t, g); put(y, thump(r, 57, .24, .7), t, .8 * g)
    put(y, latch(r, 2.1), .29, .7); put(y, latch(r, 1.6), .41, .3)
    put(y, rattle(r, 12, .02, .5, (600, 4200), (.04, .14), .5), .3, .14)
    return fade(drive(norm(y), 1.6), 0, .5)


@fx(lufs=-24)
def handle_slow(r):
    """Somebody is finding out, very gently, whether this is locked."""
    s = 3.3; y = np.zeros(S(s))
    turn = curve(s, (0, 0), (.1, 1), (.35, .25), (.55, .9), (.95, .35), (1.15, .05), (1.3, .7), (1.5, 0), (2.25, 0), (2.4, .55), (2.75, .3), (3.0, .05), (s, 0))
    spindle = ring(r, [430, 870, 1390, 2240, 3350, 4900], [.03, .026, .024, .018, .012, .008], [.5, 1, .9, .7, .5, .3], .06)
    put(y, creak(r, spindle, 2 + 34 * turn, .45, .5, .35, .25 + .75 * turn), 0, .62)
    put(y, norm(filt(noise(r, s, 1500, 7500, -3) * turn ** 1.5 * np.clip(1 + wander(r, s, 30, .5), 0, None), 1200)), 0, .035)       # the spring, over itself
    for t, g in ((.0, .3), (1.47, .95), (2.27, .28)):
        put(y, tick(r, (1100, 3800), .3, low=270), t, g)
    put(y, norm(front_door(r, .93, .5)), 1.56, .3); put(y, thump(r, 82, .09), 1.56, .28)                    # it leans. That is all it does.
    put(y, tick(r, (900, 3200), .35, low=230), 3.02, .5)
    return fade(y, 0, .1)


def link(r):
    """One link of a small steel chain."""
    f = r.uniform(.8, 1.25) * np.array([2350, 3640, 5120, 7350, 9800])
    return strike(r, ring(r, f, np.array([.1, .08, .06, .04, .025]) * r.uniform(.5, 1.1), [.7, 1, .9, .6, .4]), .12, .3, (4000, 13000), .2)


def links(r, sec, n, env=None, spread=1.):
    y = np.zeros(S(sec + .15)); w = np.ones(S(sec)) if env is None else env[:S(sec)]
    c = np.cumsum(np.maximum(w, 0))
    for i in np.searchsorted(c, r.random(n) * c[-1]):
        put(y, link(r), i / SR, r.uniform(.1, 1) ** 1.5 * spread)
    return y


@fx(lufs=-20)
def chain_on(r):
    y = np.zeros(S(1.35))
    put(y, link(r), 0, .7)
    put(y, links(r, .34, 13), .01, .55)
    put(y, tick(r, (1700, 5200), .25, low=360), .36, .7)                # the stud finds the slot
    d = .3; e = curve(d, (0, .4), (.05, 1), (.24, .7), (d, 0))
    put(y, norm(filt(slips(r, 260 + 330 * e, .35, .3, .2), 1500, 7500) * e), .4, .24); put(y, norm(filt(noise(r, d, 2500, 9000) * e, 2000)), .4, .07)
    put(y, latch(r, .8), .7, .9); put(y, norm(front_door(r, .9, .6)), .701, .3)
    put(y, links(r, .5, 15, np.exp(-T(.5) / .16)), .72, .5)
    return fade(y, 0, .1)


@fx(lufs=-11, kbps=96)
def chain_snap(r):
    y = np.zeros(S(1.7))
    put(y, latch(r, 1.3), 0, 1); put(y, link(r), 0, .9); put(y, link(r), .002, .8)
    put(y, strike(r, front_door(r, .9, .55), 1.1, .35, (1200, 8000), 2), .001, 1); put(y, thump(r, 54, .25, .7), 0, .9)
    put(y, tear(r, .16, (120, 900), 500, 5200), .004, .6)               # four screws leaving a door frame
    put(y, strike(r, plate_steel(r, 60, .02, .2), .5, .2), .003, .35)
    put(y, links(r, .3, 16, np.exp(-T(.3) / .1)), .03, .6)
    for t, g in ((.41, .7), (.52, .4), (.6, .25), (.66, .15)):          # it lands, link by link
        put(y, link(r), t, g); put(y, links(r, .12, 6), t, .5 * g); put(y, strike(r, ring(r, [210, 390, 660], [.05, .04, .02]), 1.5, .1), t, .4 * g)
    put(y, rattle(r, 7, .05, .34, (900, 3200), (.02, .05)), .1, .16)
    return fade(drive(norm(y), 1.9), 0, .3)


def ply(r, d=0.):
    f, t, a = panel(r, 104, .34, .9, .5 + d, .05, 4800, .15, 300)
    return norm(ring(r, f, t, a, .3))


@fx(lufs=-22)
def wardrobe_open(r):
    y = np.zeros(S(1.15))
    put(y, strike(r, ply(r), .8, .12), 0, .8); put(y, tick(r, (900, 3200), .3, low=310), .004, .6)          # the magnet
    d = .8; e = curve(d, (0, 0), (.12, .7), (.3, 1), (.5, .35), (.62, .6), (d, 0))
    put(y, creak(r, norm(ring(r, [780, 1240, 1890, 2670, 3700], [.03, .03, .024, .016, .01], [.7, 1, .9, .6, .3])), 60 + 250 * e, .12, .22, .35, e), .09, .2)
    put(y, rattle(r, 9, 0, .5, (640, 1900), (.012, .03), .7), .1, .15)
    put(y, rattle(r, 6, 0, .6, (2300, 5200), (.05, .18)), .3, .035)      # hangers, left swinging
    return fade(y, 0, .12)


@fx(lufs=-21)
def wardrobe_close(r):
    y = np.zeros(S(.95))
    d = .17; put(y, creak(r, norm(ring(r, [780, 1240, 1890, 2670], [.03, .03, .024, .016])), curve(d, (0, 130), (d, 260)), .15, .2, .35, curve(d, (0, .5), (.1, 1), (d, 0))), 0, .13)
    for t, g in ((.165, 1), (.194, .3)):
        put(y, strike(r, ply(r, .05), 1.3, .08), t, g); put(y, thump(r, 98, .09), t, .5 * g)
    put(y, tick(r, (900, 3200), .3, low=310), .173, .6); put(y, rattle(r, 8, .01, .13, (640, 1900), (.012, .03), .7), .17, .22)
    put(y, rattle(r, 6, 0, .5, (2300, 5200), (.05, .18)), .2, .05)
    return fade(y, 0, .12)


@fx(lufs=-16)
def locker(r):
    y = np.zeros(S(1.7)); thin = lambda: plate_steel(r, 61, .0065, .8, 7500, .9, r.uniform(.4, .6), 380)
    put(y, latch(r, 1.3), 0, .8); put(y, strike(r, thin(), .6, .15), .003, .5)
    put(y, strike(r, thin(), 1., .1), .085, .9); put(y, latch(r, 1.15), .09, .4)
    d = .42; put(y, creak(r, plate_steel(r, 70, .03, .1, 5000, .04, .8, 500), curve(d, (0, 50), (.2, 165), (d, 60)), .2, .3, .5, curve(d, (0, 0), (.2, 1), (d, 0))), .2, .2)
    for t, g in ((.66, .75), (.735, .3), (.79, .13)):                   # swings round and meets the next one
        put(y, strike(r, thin(), .8, .12), t, g); put(y, rattle(r, 4, .01, .09, (800, 3600), (.02, .06)), t, .14 * g)
    return fade(y, 0, .3)


@fx(lufs=-20)
def drawer(r):
    y = np.zeros(S(.95)); d = .47
    e = curve(d, (0, .1), (.05, .9), (.2, .6), (.38, 1), (d, .2)) * np.clip(1 + wander(r, d, 17, .3), .1, None)
    box = norm(ring(r, [128, 214, 347, 562, 910, 1420], [.07, .06, .045, .03, .02, .012], [.8, 1, .9, .7, .5, .3]))
    put(y, clack(r, 1.3), 0, .35)
    put(y, creak(r, box, 45 + 110 * e, .5, .5, 1.1, e), 0, .45); put(y, norm(sg.fftconvolve(noise(r, d, 250, 6000, -4) * e, box)[:S(d)]), 0, .3)
    put(y, rattle(r, 9, .02, .42, (1500, 6000), (.02, .08), .3), 0, .2)
    put(y, strike(r, box, 1.8, .1), .475, 1); put(y, thump(r, 104, .08), .475, .5)
    put(y, rattle(r, 11, .0, .26, (1500, 6500), (.02, .09), .3), .482, .35)       # everything in it arrives late
    return fade(y, 0, .1)


@fx(lufs=-9, kbps=96)
def shutter(r):
    """Two hundredweight of up-and-over garage door, let go."""
    y = np.zeros(S(3.4)); sheet = [plate_steel(r, 38, .009, .5, 6000, r.uniform(.2, .8), r.uniform(.2, .8), 200) for _ in range(5)]
    at, gap = 0., .085
    while at < 1.13:
        g = .16 + .42 * (at / 1.13) ** 1.5
        put(y, strike(r, sheet[r.integers(5)], r.uniform(.4, 1), .25, (1500, 9000)), at, g * r.uniform(.5, 1.2))
        if r.random() < .4: put(y, latch(r, r.uniform(1, 2)), at + r.uniform(0, .02), .5 * g)
        at += gap * r.uniform(.6, 1.35); gap = max(.022, gap * .93)
    d = 1.15; put(y, norm(ring(r, [118, 203, 377, 640, 1090], [1.4, 1.1, .8, .5, .3], [1, .8, .6, .4, .2], d)) * curve(d, (0, .2), (1., 1), (d, .8)), 0, .13)    # the springs
    put(y, air(r, 1.18, 60, 700, (0, 0), (1.1, 1), (1.18, 0)), 0, .25)
    big = plate_steel(r, 23, .005, 1.7, 5000, .5, .03, 120)
    for t, g in ((1.17, 1), (1.236, .5), (1.31, .27), (1.36, .14)):
        put(y, strike(r, big, 1.1, .4, (900, 8000), 3), t, g); put(y, thump(r, 43, .4, 1.), t, 1.1 * g); put(y, thump(r, 86, .2), t, .5 * g)
    put(y, rattle(r, 26, .02, 1., (500, 4500), (.03, .12), .5), 1.2, .3)
    put(y, grit(r, curve(1.2, (0, 1), (.3, .4), (1.2, 0)), 200, 1800, 8000), 1.2, .1)
    return fade(drive(norm(y), 2.4), 0, .6)


@fx(lufs=-18)
def lift_ding(r):
    y = ring(r, np.array([1, 1.003, 2.756, 2.77, 5.404, .5]) * 1043, [1.9, 1.7, .9, .8, .3, .1], [1, .7, .4, .25, .2, .2], 1.7)
    y = norm(sg.fftconvolve(y, np.hanning(S(.0012)))[:len(y)])
    put(y, tick(r, (700, 2600), .5, low=170), 0, .25)
    return fade(y * (1 + .05 * np.sin(2 * np.pi * 4.7 * T(y))), 0, .4)


@fx(lufs=-18)
def lift_doors(r):
    s = 2.7; y = np.zeros(S(s))
    speed = curve(s, (0, 0), (.18, .3), (.6, 1), (1.5, .95), (1.95, .35), (2.12, .1), (2.2, 0), (s, 0))
    put(y, tick(r, (300, 1700), .8, low=120), 0, .5)
    ph = cum(26 + 118 * speed * (1 + wander(r, s, 6, .02)))
    whine = sum(a * np.sin(k * ph + p) for k, a, p in ((1, .5, 0), (2, 1, 1), (3, .5, 2), (5, .35, .3), (8, .3, 1.1), (13, .16, .5))) * speed ** .5
    roll = sweep(noise(r, s, 40, 5000, -5), 180 + 900 * speed, .9, 'lp') * speed * np.clip(1 + wander(r, s, 24, .35), .1, None)
    y += .16 * norm(filt(whine, 60, 3500)) + .4 * norm(roll)
    turn = np.flatnonzero(np.diff(np.floor(np.cumsum(speed) / SR * 7.3)) > 0) / SR
    for t in turn:                                                      # a flat spot on one roller
        put(y, strike(r, plate_steel(r, 55, .03, .15), 1.5, .08), t, .2 * r.uniform(.6, 1.2)); put(y, thump(r, 95, .06), t, .15)
    for t, g in ((2.14, 1), (2.2, .4)):
        put(y, strike(r, plate_steel(r, 47, .02, .35), 1.6, .1), t, g); put(y, thump(r, 68, .16), t, .8 * g)
    put(y, latch(r, 1.6), 2.31, .45)
    return fade(y, 0, .15)


@fx(lufs=-22, loop=True)
def lift_move(r):
    P = 9.; n = S(P); t = T(n)
    drift = 1 + wander(r, n, .5, .004, True)
    ph = 2 * np.pi * np.cumsum(drift - drift.mean() + 1) / SR          # whole turns in nine seconds: 100 Hz mains and a gear a little off it
    hum = sum(a * np.sin(f * ph + p) for f, a, p in ((50, .7, 0), (100, 1, 1), (200, .45, 2), (300, .2, .2), (29, .5, .5), (87, .25, 1.4)))
    gear = sum(a * np.sin(k * 377 * ph + 1.5 * np.sin(29 * ph) + p) for k, a, p in ((1, 1, 0), (2, .5, 1), (3, .2, 2)))
    y = hum * (1 + .15 * np.sin(29 * ph)) + .16 * gear * (1 + wander(r, n, 2, .25, True)) + .22 * noise(r, n, 60, 900, -6) * (1 + wander(r, n, 3, .3, True))
    y = .5 * norm(y)
    for k in range(6):                                                  # guide rails come in five-metre lengths
        for q, g in ((0, 1), (.062, .6)):
            put(y, strike(r, plate_steel(r, 52, .03, .16), 2., .05), .3 + k * 1.5 + q, .24 * g * r.uniform(.7, 1.2), True); put(y, thump(r, 77, .09), .3 + k * 1.5 + q, .2 * g, True)
    for at in (2.1, 6.4):
        d = .8; put(y, creak(r, plate_steel(r, 50, .03, .1), curve(d, (0, 20), (.4, 70), (d, 15)), .3, .4, .8, curve(d, (0, 0), (.4, 1), (d, 0))), at, .1, True)
    return y


# ── Next door ───────────────────────────────────────────────────────────────

# X-SAMPA letter: what to ask of throat() so that the tube rings at a southern Englishman's formants, milliseconds,
# then for the consonants: voice, breath, hiss, gap (cm), place (0..1), nose
VOWEL = (1, .05, 0, 3, .8, 0)
SPEECH = {
    'i': (352, 2499, 2609, 105, *VOWEL), 'I': (442, 2206, 2330, 62, *VOWEL), 'e': (581, 1886, 2441, 80, *VOWEL), 'a': (864, 1460, 2447, 95, *VOWEL),
    'V': (1415, 1001, 2053, 78, *VOWEL), 'A': (1684, 911, 1810, 135, *VOWEL), 'Q': (1546, 849, 1690, 82, *VOWEL), 'O': (1097, 774, 1718, 130, *VOWEL),
    'U': (501, 967, 2171, 60, *VOWEL), 'u': (347, 1194, 2244, 100, *VOWEL), '3': (517, 1323, 2480, 130, *VOWEL), '@': (485, 1382, 2542, 46, *VOWEL),
    'p': (300, 850, 2200, 82, 0, 0, .5, 0, .97, 0), 'b': (300, 850, 2200, 62, .14, 0, .2, 0, .97, 0), 'm': (300, 900, 2200, 68, .9, 0, 0, 0, .97, 1),
    't': (330, 1750, 2700, 72, 0, 0, .9, 0, .87, 0), 'd': (330, 1750, 2700, 52, .14, 0, .3, 0, .87, 0), 'n': (330, 1650, 2600, 58, .9, 0, 0, 0, .87, 1),
    'k': (320, 1800, 2150, 78, 0, 0, .8, 0, .66, 0), 'g': (320, 1800, 2150, 58, .14, 0, .3, 0, .66, 0), 'N': (320, 1900, 2400, 68, .9, 0, 0, 0, .66, 1),
    'f': (330, 1100, 2300, 88, 0, 0, .55, .22, .96, 0), 'v': (330, 1100, 2300, 55, .4, 0, .25, .3, .96, 0), 'T': (340, 1400, 2600, 78, 0, 0, .4, .25, .91, 0),
    'D': (340, 1400, 2600, 42, .45, 0, .15, .35, .91, 0), 's': (330, 1700, 2650, 92, 0, 0, 1, .2, .87, 0), 'z': (330, 1700, 2650, 68, .35, 0, .6, .25, .87, 0),
    'S': (330, 1900, 2500, 92, 0, 0, 1, .28, .78, 0), 'Z': (330, 1900, 2500, 62, .35, 0, .6, .3, .78, 0), 'h': (485, 1382, 2542, 52, 0, .7, 0, 3, .8, 0),
    'l': (408, 1084, 2602, 58, .8, 0, 0, 1, .87, .05), 'r': (407, 1328, 1725, 58, .8, 0, 0, 3, .8, 0), 'w': (599, 816, 1840, 58, .8, 0, 0, 3, .8, 0), 'j': (336, 2362, 2719, 48, .8, 0, 0, 3, .8, 0),
}
SHUT_UP = (485, 1382, 2542, 0, 0, 0, 0, 3, .8, 0)


def say(r, text, hz=112., pace=1., size=1., whisper=False, lift=.3):
    """Talking. ' before a stressed vowel; a comma, a full stop or a question mark for a breath. lift: how lively, in octaves."""
    keys, tune, line, at, start, stress = [(0, SHUT_UP)], [], {}, .02, 0, 1
    for c in text + ' ':
        if c == "'":
            stress = 1.45
        elif c in SPEECH:
            v = SPEECH[c]; d = v[3] / 1000 / pace * r.uniform(.86, 1.16) * (stress if v[4] == 1 else 1)
            keys += [(at + .3 * d, v), (at + .74 * d, v)]
            if stress > 1 and v[4] == 1: tune.append((at + .4 * d, lift * r.uniform(.55, 1.2), .085)); stress = 1
            at += d
        elif c in ',.?':
            line |= {start: .16, max(at, start + .1): -.2}
            if c == '?': tune.append((at - .02, .5, .09))
            d = (.2 if c == ',' else .46) / pace; keys += [(at + .05, SHUT_UP), (at + d - .03, SHUT_UP)]; at += d; start = at
    keys.append((at + .07, SHUT_UP)); line |= {start: .16, at + .071: -.25}
    t = T(at + .09); k = np.maximum.accumulate([a for a, _ in keys]) + 1e-6 * np.arange(len(keys))
    f1, f2, f3, _, amp, asp, hiss, gap, place, nose = np.maximum(PchipInterpolator(k, [v for _, v in keys])(np.minimum(t, k[-1])).T, 0)
    when = np.array(sorted(line))
    f0 = hz * 2 ** (np.interp(t, when, [line[w] for w in when]) + sum(a * np.exp(-((t - c) / w) ** 2) for c, a, w in tune) + wander(r, t, 3, .03))
    e, _ = folds(r, f0, .45, .015); air = noise(r, t, 300, 8000, -4)
    src = .7 * (amp + asp) * air if whisper else amp * (e + .06 * air) + .5 * asp * air
    y = tube(src, throat(t, f1, f2, f3, gap, place, 1, size), hiss * noise(r, t, 900, 11000, -2) * (.16 if whisper else .05), .8 if whisper else .92, .004)
    return norm(y + 1.2 * filt(src * nose, 160, 420, 1))


def laughter(r, sec, big=.5):
    """A tape of an audience that was dead before you were born. big: 0 a titter, 1 the roof."""
    y = np.zeros(S(sec + 1))
    for k in range(11):
        d = r.uniform(.7, 1.15) * sec * (.75 + .3 * big); t = T(d); woman = k % 2
        ha = np.cumsum(r.uniform(4.4, 5.9) * (1 - .22 * t / d) * (1 + wander(r, t, 3, .07))) / SR % 1
        on = np.exp(-((ha - .3) / .17) ** 2) * curve(d, (0, .2), (.18, 1), (.45 * d, .8), (d, .0)) * np.clip(1 + wander(r, t, 2.3, .4), .15, None)
        v = voice(r, r.uniform(300, 430) ** woman * r.uniform(150, 235) ** (1 - woman) * (1.12 - .3 * t / d) * (1.05 - .16 * ha) * (1 + wander(r, t, 5, .03)), on, r.uniform(620, 860), r.uniform(1150, 1500), 2600, .5, .02, wild=.12, air=.5, size=.88 if woman else 1.02)
        v = norm(v)
        for _ in range(4):                                              # three more people a little like this one
            put(y, sg.resample_poly(v, *r.permutation([r.integers(17, 20), 18])), r.uniform(0, .3 + .12 * sec), r.uniform(.2, 1) ** 1.5)
    if big > .6:
        e = curve(sec + 1, (0, 0), (.35 * sec, .15), (.55 * sec, 1), (.85 * sec, .7), (sec + 1, 0))
        hands = (r.random(len(y)) < 230 * e / SR) * r.uniform(.2, 1, len(y)) ** 2
        y = norm(y) + .8 * norm(sg.fftconvolve(hands, noise(r, .02, 700, 3200) * np.exp(-T(.02) / .003))[:len(y)])
    return norm(fade(y, .03, .5))


def next_door(r, x):
    """Out of an oval speaker in a wooden box, round a stranger's living room, through the party wall. x goes round."""
    n = len(x); f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1)
    x = twice(lambda v: drive(norm(filt(v, 170, 6000, 1)), 1.4), x)
    ir = put(np.eye(1, n)[0], noise(r, .55, 90, 4000, -2) * np.exp(-6.91 * T(.55) / .45), .005, .017)
    wall = (1 + (f / 450) ** 2) ** -.33 * (1 + (f / 2900) ** 4) ** -.5 * (1 + sum(g / (1 + (9 * np.log2(f / c)) ** 2) for c, g in ((92, 1.2), (138, .9), (215, .8), (342, .5), (610, .3))))
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(ir) * wall, n) + .004 * noise(r, n, 60, 900, -5)


@fx(lufs=-22, loop=True, kbps=40)
def telly_1(r):
    """The late weather. It is going to be foggy."""
    talk = say(r, "Its @ kw'aI@t n'aIt, f@ m'@Ust @v Vs. De@ meI bi @ lIt@l r'eIn, aUt In D@ w'est. bVt f@ D@ r'est @v ju, Its m'Ist, @nd f'Qg, @nd DatS sl'@U t@ kl'I@r In D@ m'OnIN."
                  " f3D@ n'OT, @nVD@ k'@Uld wVn, daUn t@ t'u O Tr'i dIgr'iz. @nd D'ats @baUt It, frQm m'i. hav @ v'eri g'Ud n'aIt.", 116, 1.02)
    y = np.zeros(len(talk) + S(.9))
    return next_door(r, put(y, talk, .3))


@fx(lufs=-22, loop=True, kbps=40)
def telly_2(r):
    """A farce. Somebody is hiding from somebody. The audience is a tape, and whoever plays it is a little too keen."""
    y = np.zeros(S(18.6)); she = dict(hz=212, size=.87, lift=.42, pace=1.05); he = dict(hz=128, size=1.0, lift=.42, pace=1.08)
    small, large = laughter(r, 1.7, .3), laughter(r, 2.5, .9)
    for at, text, who in ((.15, "h@l'@U? Iz De@ s'Vmb@di D'e@?", she), (4.3, "aIm In D@ w'Odr@Ub.", he), (7.75, "wel d'@Unt dZVst st'and De@.", she), (11., "A DeI g'Qn?", he), (13.75, "'@Up@n D@ d'O!", she)):
        put(y, say(r, text, **who), at, .8)
    for at, tape, g in ((2.2, small, .55), (5.4, large, .8), (9.1, small, .7), (11.75, small, .5), (14.65, large, 1.)):      # it is the same two laughs
        put(y, tape, at, .75 * g, True)
    return next_door(r, y + .006 * noise(r, y, 200, 5000, -4))


@fx(lufs=-18, loop=True, kbps=40)
def telly_3(r):
    """An advertisement. Somebody whistles; somebody owns a ukulele."""
    bpm = 132; b = 60 / bpm; bars = 12; y = np.zeros(S(bars * 4 * b))
    def pluck(hz, d):
        k = np.arange(1, 9)
        return ring(r, hz * k, .75 / k ** .6, np.sin(k * np.pi * .27) / k ** .8, .5) * np.minimum(1, T(.5) / .0008)
    def lips_(hz, d):
        t = T(d + .05); return (np.sin(cum(hz * (1 + .012 * np.sin(2 * np.pi * 5.6 * t) * np.minimum(1, t / .2)) * (1 - .05 * np.exp(-t / .02)))) + .05 * noise(r, t, hz * .8, hz * 1.3)) * np.minimum(1, t / .025) * np.minimum(1, (d + .05 - t) / .05)
    chords = {'D': (-7, -3, 0, 5), 'A': (-8, -5, 0, 4), 'b': (-7, -2, 2, 5), 'G': (-7, -2, 2, 10)}
    for bar, name in enumerate('DAbGDAGDGADD'[:bars]):
        for k, (beat, g) in enumerate(((0, 1), (1, .7), (1.5, .5), (2.5, .6), (3, .7), (3.5, .5))):
            for j, st in enumerate(chords[name][::1 if k in (0, 1, 4) else -1]):
                put(y, pluck(440 * 2 ** (st / 12), 0), (bar * 4 + beat) * b + j * .009 + r.uniform(0, .006), .16 * g, True)
        root = {'D': -31, 'A': -36, 'b': -34, 'G': -38}[name]
        for beat in (0, 2):
            put(y, ring(r, 440 * 2 ** (root / 12) * np.arange(1, 6), .5, [1, .6, .3, .2, .1], .45), (bar * 4 + beat) * b, .4, True)
        for beat in (1, 3):
            for _ in range(5): put(y, noise(r, .03, 900, 3500) * np.exp(-T(.03) / .005), (bar * 4 + beat) * b + r.uniform(0, .014), .035, True)
    tune = [(0, 1, 9), (1.5, .5, 9), (2, .5, 10), (2.5, 1.5, 12), (4, 1, 7), (5.5, .5, 7), (6, .5, 9), (6.5, 1.5, 7), (8, 1, 5), (9.5, .5, 5), (10, .5, 7), (10.5, 1, 9), (11.5, .5, 5), (12, 3, 2),
            (16, 1, 9), (17.5, .5, 9), (18, .5, 10), (18.5, 1.5, 12), (20, .5, 7), (20.5, .5, 12), (21, 1, 10), (22, .5, 9), (22.5, 1.5, 7), (24, 1, 5), (25, 1, 7), (26, .5, 4), (26.5, 1.5, 7), (28, 3, 5)]
    y += .34 * warble(r, tune, bpm, bars * 4 * b, lips_)
    put(y, say(r, "s'@U, p'Ik Vp D@ f'@Un. w'i@r 'OlweIz h'I@.", 236, 1.12, .86, lift=.5), 33 * b, 1.)
    return next_door(r, y)


# ── The street, and what is behind the paint ────────────────────────────────

def siren(sec, period, sunk=0.):
    """Two notes a fourth apart from the horn on the roof of a van. period: seconds to a nee-naw. sunk: octaves fallen so far.
    As the horn sinks its upper octave comes up to meet it, so it can go down for ever without getting anywhere (Shepard, 1964)."""
    n = S(sec); sunk = np.broadcast_to(np.asarray(sunk, float), n)
    turn = np.cumsum(1 / np.broadcast_to(period, n)) / SR % 1
    note = uniform_filter1d(np.where(turn < .5, np.log2(746), np.log2(562)), S(.011))
    f = 2 ** (note - sunk); ph = cum(f); y = np.zeros(n)
    for k in range(int(sunk.max()) + 2):
        g = np.cos(np.pi / 2 * np.clip(k - sunk, -1, 1))
        for h in range(1, 12):
            y += g * np.sin(h * 2 ** k * ph + .4 * h) / h ** .75 * np.clip((7000 - h * 2 ** k * f) / 1500, 0, 1)
    bell = sum(a * filt(y, c / 1.25, c * 1.25, 1) for c, a in ((880, 1.), (1650, .8), (2700, .6)))
    return norm(filt(.35 * y + bell, 380, 3800, 1))


def street(r, x, along, away, dull, tail=.2):
    """x comes from a van `along` metres up the road (a curve), `away` from the window. Doppler, and the fronts of the houses."""
    out = np.zeros(len(x)); i = np.arange(len(x), dtype=float); first = np.hypot(along[0], away)
    for k, (off, back, g) in enumerate(((0, 0, 1), (6, 17, .42), (-19, 24, .34), (31, 43, .26), (-44, 61, .2), (12, 95, .15))):
        d = np.hypot(along - off, away + back)
        out += g * away / d * filt(np.interp(i - (d - first) / 343 * SR, i, x, left=0), hi=dull / (1 + .22 * k), o=1)
    ir = noise(r, 1.9, 120, 2500, -4) * np.exp(-6.91 * T(1.9) / 1.7)
    return out + tail * norm(sg.fftconvolve(out, ir)[:len(x)]) * np.abs(out).max()


@fx(lufs=-13)
def siren_far(r):
    """Three streets away, going to somebody else."""
    s = 9.; t = T(s)
    y = street(r, siren(s, 1.08), 15.5 * (t - 4.6), 78, 1500, .3)
    return fade(y * (1 + wander(r, t, .9, .12)), 1.1, 3.)[S(.02):]


@fx(lufs=-14, kbps=64)
def siren_melt(r):
    """The same van. It comes up the road, it goes past the window, and the note drops as it should. It does not stop dropping."""
    s = 14.; t = T(s); by = 3.35
    rate = .3 * np.clip((t - by + .35) / 3.2, 0, 1) ** 1.3
    sunk = np.cumsum(rate) / SR
    after = np.maximum(t - by, 0)                                       # it never gets any further away, either
    y = street(r, siren(s, 1.08 * 2 ** (.42 * sunk), sunk), np.where(t < by, 15.5 * (t - by), 15.5 * 1.1 * (1 - np.exp(-after / 1.1))), 19, 2600, .22)
    return fade(y, .25, 2.2)[S(.01):]


@fx(lufs=-14, kbps=80)
def peel(r):
    """Forty years of paper and paint, off wet plaster, in one pull. Something behind it is holding on."""
    s = 6.
    pull = curve(s, (0, 0), (.03, .5), (.16, .12), (.5, .42), (.95, .62), (1.2, .1), (1.38, .06), (1.5, .75), (1.95, .5), (2.4, .33), (2.75, .07), (3.12, .03), (3.2, .95), (3.6, .8), (3.85, .45), (4.2, .6), (4.45, .12), (4.75, .04), (4.84, 1), (5.3, .9), (5.55, .5), (5.62, 0), (s, 0))
    pull = pull * np.clip(1 + wander(r, s, 9, .22) + wander(r, s, 31, .16), .1, None)
    load = np.zeros(S(s)); held = 0.                                    # what is behind stretches while the paper sticks, and gives when it goes
    for i in range(0, len(load), 64):
        held += (1.15 * (.36 - pull[i]) if pull[i] < .36 else -9 * held * pull[i]) * 64 / SR; held = min(max(held, 0), 1); load[i:i + 64] = held
    load = uniform_filter1d(load, S(.02))
    rip = slips(r, 24 + 900 * pull ** 1.35, .42, .5, .22) * pull ** .7
    y = np.zeros(S(s))
    for a, b, hz in ((0, 2.1, 430), (1.4, 4., 290), (3.1, s, 205)):     # the sheet that is ringing gets bigger as it comes away
        sheet = ring(r, hz * np.array([1, 1.63, 2.4, 3.3, 4.7, 6.9, 10.1, 14.2]), np.geomspace(.03, .003, 8), np.array([.5, .8, 1, 1, .85, .6, .4, .25]))
        w = curve(s, (a - .01, 0), (a + .5, 1), (b - .5, 1), (b + .01, 0)) if a else curve(s, (0, 1), (b - .6, 1), (b, 0))
        y += sg.fftconvolve(rip * w, sheet)[:len(y)]
    y = norm(y) + .3 * norm(grit(r, pull, 5200, 900, 6500, (.2, 1.4), 1.25)) + .16 * norm(noise(r, s, 350, 5200, -5) * pull ** 1.6 * np.clip(1 + wander(r, s, 70, .5), 0, None))
    cord = slips(r, 34 + 120 * load, .12, .25, 1.6) * load ** 1.2 * np.clip(1 + wander(r, s, 6, .3), 0, None)
    hz = 105 + 330 * load + 8 * wander(r, s, 5)
    y += .62 * norm(sum(g * sweep(cord, hz * k, 9, 'bp') for k, g in ((1, 1), (1.72, .6), (2.9, .35), (5.3, .2))))
    for t, g in ((1.44, .5), (3.13, .75), (4.77, 1)):                                  # three strands let go
        put(y, norm(ring(r, np.array([96, 143, 251, 402]), [.2, .16, .1, .06], [1, .8, .5, .3], .3, glide=1.6)), t, .42 * g)
        put(y, squelch(r, .24, 260, 1300, 34, (1.5, 7), 3.2), t, .3 * g)
        put(y, tear(r, .11, (300, 1300), 500, 6500), t + .01, .5 * g)
    y += .16 * bubbles(r, s, 120, (1., 5.5), pull ** 1.5 + .02, 2.6)[:len(y)]
    for t in np.sort(r.uniform(1.6, 5.9, 17)):                          # plaster, on the lino
        k = r.uniform(.7, 1.7)
        put(y, strike(r, ring(r, np.array([620, 1240, 2110, 3400]) * k, np.array([.016, .012, .008, .005]), [1, .8, .6, .3]), r.uniform(.3, .9), .25, (1800, 7500), .5), t, .16 * r.uniform(.2, 1) ** 1.3)
    put(y, air(r, .42, 70, 900, (0, 0), (.1, 1), (.42, 0)), 5.42, .5)     # and the whole sheet folds over on itself
    put(y, strike(r, ring(r, [92, 161, 270, 433], [.09, .07, .05, .03], [1, .8, .5, .3]), 9, .1, (700, 3500), 4), 5.66, .4)
    return fade(y, 0, .12)


# ── Stings: nothing here is played on an instrument ─────────────────────────

def dead_cut(x): return np.append(x, np.zeros(S(.03)))                  # master() fades the last 20 ms: let it fade nothing


@fx(lufs=-14, kbps=80)
def sting_low(r):
    """Something the size of a lift comes to rest, several floors below, and the building hears about it."""
    s = 3.6; y = np.zeros(S(s))
    slab = ring(r, [33.5, 41.2, 52.7, 68, 86.5, 109, 141, 187, 244, 318], [2.4, 2.1, 1.7, 1.4, 1.2, 1., .8, .6, .45, .3], [.6, .7, .8, .9, 1, .9, .8, .6, .45, .3], s)
    put(y, strike(r, slab, 9, 0), 0, 1); put(y, strike(r, slab, 14, 0), .31, .34)        # it bounces once, heavily
    put(y, air(r, 1.6, 45, 260, (0, 0), (.05, 1), (.5, .45), (1.6, 0)), .01, .5)
    duct = [plate_steel(r, f, .012, .9, 1400, .3, .4, 90) for f in (17, 26)]
    for t in (.052, .11, .158, .24, .36, .55, .71, 1.02, 1.3):          # and everything loose on the way up
        put(y, filt(strike(r, duct[r.integers(2)], 5, .02, (300, 1200)), hi=900), t + r.uniform(0, .02), .11 * np.exp(-t / .6) * r.uniform(.5, 1.3))
    d = 1.7; put(y, creak(r, plate_steel(r, 23, .01, .6, 1500, .2, .6, 120), curve(d, (0, 27), (.5, 15), (d, 6)), .35, .4, 3., curve(d, (0, 0), (.35, 1), (1., .5), (d, 0))), .7, .16)      # and leans
    y = drive(norm(y), 1.5)
    return fade(y + .035 * grit(r, curve(s, (0, 0), (.2, .4), (.7, 1), (1.8, .3), (s, 0)), 45, 700, 3200, (1, 5)), 0, .8)      # dust


@fx(lufs=-11, kbps=80)
def sting_near(r):
    """He has heard you. One blow to the breastbone, one breath the size of the corridor, taken in and kept."""
    s = .84; y = np.zeros(S(s))
    put(y, thump(r, 43, .42, .8), 0, 1); put(y, thump(r, 71, .22, .6), .004, .7); put(y, norm(ring(r, [118, 171, 233, 347], [.12, .09, .07, .05], [1, .8, .55, .3], .3)), .001, .65)
    t = T(s); gulp = curve(s, (0, 0), (.02, .35), (.07, .6), (.3, 1), (.555, 1), (.562, 0), (s, 0))
    chest = voice(r, curve(s, (0, 36), (.3, 31), (.6, 27), (s, 26)), gulp, 210, 640, 1500, .42, .05, .45, .15, .5, 0, 9, .8, .5, 1.75, .96, .006)      # too low to be a note
    suck = tube(.5 * gulp * noise(r, s, 180, 3500, -5), throat(t, curve(s, (0, 260), (.5, 520)), curve(s, (0, 620), (.5, 980)), 1900, .75, .62, .9, 1.7), .6 * gulp * noise(r, s, 300, 5000, -6), .55, .006)
    y += .34 * norm(filt(chest, 30, 700, 1)) + .3 * norm(filt(suck, 120, 1700, 1)) * (1 - .45 * (.5 + .5 * np.sin(cum(curve(s, (0, 52), (.55, 71), (s, 71))))))
    shut = strike(r, ring(r, [84, 160, 390, 720], [.05, .035, .02, .012], [1, .8, .45, .25]), 2.2, .12, (700, 3000), 1)
    put(y, shut, .553, .42)                                             # the throat closes on it
    return dead_cut(drive(norm(y), 2.1)[:S(.66)] * curve(.66, (0, 1), (.6, 1), (.66, 0)))


@fx(lufs=-14, kbps=80)
def sting_reverse(r):
    """Three seconds of a room being breathed in: a slammed door, a struck rail and a dropped tray, all arriving at once and never heard."""
    s = 3.; u = T(s) / s; y = np.zeros(S(s))
    for f11, loss, top, g in ((19, .002, 3000, 1), (31, .003, 4200, .7), (52, .0045, 6000, .45)):
        f, d, a = panel(r, f11, .46, r.uniform(.2, .45), r.uniform(.3, .6), loss, top, 5., 90)
        put(y, strike(r, ring(r, f, d * r.uniform(.5, 1.1, len(f)), a * r.uniform(.4, 1, len(f)), s), 1.8, .02), 0, g)
    put(y, strike(r, ring(r, [37, 48, 59, 77, 96, 127, 166, 214, 281], np.geomspace(3.4, 1.2, 9), [.7, .9, 1, 1, .9, .8, .6, .45, .3], s), 8, 0), 0, 1.1)       # the floor under all three
    y = norm(y[:S(s)][::-1])
    lungs = breath(r, s + .4, [(0, s + .35, 'in', 1., 0)], 1.35, (430, 900, 1900), (.7, .55), dark=-1)[:S(s)] * (.08 + .92 * u ** 1.8)
    draw = sweep(noise(r, s, 60, 9000, -4), 150 + 2600 * u ** 3.2, .9, 'lp') * u ** 2.6 * np.clip(1 + wander(r, s, 8, .16), 0, None)
    crowd = norm(filt(slips(r, 14 + 260 * u ** 4, .5, .5, .7), 160, 3200)) * u ** 2.4      # every hinge in the building
    y += .42 * norm(lungs) + .4 * norm(draw) + .24 * norm(rough(r, crowd, 38 + 34 * u, .6))
    return dead_cut(drive(norm(y * db(-13 * (1 - u))), 1.4))


@fx(lufs=-13, kbps=80)
def sting_scrape(r):
    """A steel bedstead, a concrete floor, and somebody in no hurry."""
    s = 1.95
    go = curve(s, (0, .25), (.03, 1), (.2, .7), (.55, .92), (.8, .35), (.93, .12), (1.02, .95), (1.35, 1), (1.62, .5), (1.72, 0), (s, 0)) * np.clip(1 + wander(r, s, 13, .2), .05, None)
    rate = 46 + 150 * go + 90 * np.maximum(0, wander(r, s, 5, 1)) * go
    frame = [plate_steel(r, f, l, .26, 7000, .05, r.uniform(.2, .8), 260) for f, l in ((58, .02), (83, .028))]
    y = np.zeros(S(s))
    y += norm(sg.fftconvolve(slips(r, rate, .3, .4, .35) * go, frame[0])[:len(y)]) + .6 * norm(sg.fftconvolve(slips(r, rate * 2.72, .22, .5, .2) * go ** 1.5, frame[1])[:len(y)])
    squeal = 1180 + 240 * go + 60 * wander(r, s, 9)
    y += .28 * norm(rough(r, sum(g * sweep(noise(r, s, 500, 8000), squeal * k, 34, 'bp') for k, g in ((1, 1), (1.503, .7), (2.31, .45))) * np.maximum(0, go - .45) ** 1.3, 63, .7))
    y += .3 * norm(grit(r, go, 3800, 1300, 8500)) + .32 * norm(sweep(noise(r, s, 40, 900, -5), 130 + 400 * go, .9, 'lp') * go)
    for at, g in ((0, .5), (1.0, .55), (1.735, 1), (1.79, .35)):        # one leg is shorter than the others
        put(y, strike(r, frame[0], 1.2, .2, (1200, 7000)), at, .8 * g); put(y, thump(r, 74, .13), at, .7 * g)
    return fade(drive(norm(filt(y, 88)), 1.7), 0, .1)


@fx(lufs=-11, kbps=64)
def sub_drop(r):
    """The floor of a lift, leaving. The brake lets go, and after that it is air, rope, and guide shoes."""
    s = 2.9; y = np.zeros(S(s))
    hz = curve(s, (0, 86), (.1, 75), (.7, 51), (1.5, 36), (s, 27)) * (1 + wander(r, s, 3.5, .03) + wander(r, s, 15, .012))
    a = curve(s, (0, .35), (.05, 1), (.5, .9), (1.4, .55), (2.3, .2), (s, 0)) * np.clip(1 + wander(r, s, 6, .22) + wander(r, s, 22, .14), .1, None)
    y += norm(np.sin(cum(hz)) * a) + .8 * norm(sweep(noise(r, s, 25, 700, -3), 1.9 * hz, 2.4, 'bp') * a)
    y = drive(norm(y), 2.2)
    rope = slips(r, curve(s, (0, 70), (.8, 28), (s, 6)), .5, .5, 1.8) * a
    y += .45 * norm(sg.fftconvolve(rope, plate_steel(r, 34, .014, .4, 1900, .2, .4, 90))[:len(y)]) + .1 * air(r, s, 90, 900, (0, 0), (.4, 1), (1.6, .5), (s, 0))
    put(y, strike(r, plate_steel(r, 27, .01, .6, 2600, .3, .45, 90), 2.6, .08, (700, 3000), 2), 0, .9); put(y, latch(r, 2.2), .004, .35)
    put(y, rattle(r, 15, .08, 2.3, (320, 1500), (.02, .06)), .1, .2)
    return fade(y, 0, .4)


# ── The building ────────────────────────────────────────────────────────────

@fx(lufs=-21)
def of_coat(r):
    """Knee-length PVC with half a bucket of rain in it, swinging after the boot."""
    s = 1.02; y = np.zeros(S(s))
    for at, d, g in ((0, .34, 1), (.27, .42, .6), (.62, .34, .28)):     # out, back, and settling
        e = curve(d, (0, .1), (d * .24, 1), (d * .5, .55), (d * .7, .75), (d, 0)) * np.clip(1 + wander(r, d, 26, .4) + wander(r, d, 9, .25), .02, None)
        flap = sweep(noise(r, d, 110, 5000, -4), 260 + 900 * np.clip(e, 0, 1.4), .9, 'lp') * e
        fold_ = norm(sg.fftconvolve(grit(r, e, 260, 420, 2600, (1.5, 9), 1.15), ring(r, [240, 520, 930, 1540], [.02, .016, .011, .007], [.6, 1, .8, .5]))[:S(d)])      # stiff sheet, creasing: snaps, not hiss
        put(y, .62 * norm(flap) + fold_ + .28 * grit(r, e, 1100, 1500, 6500, (.2, 1.2), 1.5), at, g)
        put(y, norm(filt(slips(r, 70 + 260 * e, .3, .5, .8), 380, 2300) * e ** 1.5), at, .1 * g)          # wet on wet
        put(y, squelch(r, .16, 260, 950, 16, (1.8, 7), 2.8), at + .3 * d, .2 * g)
    put(y, strike(r, ring(r, [74, 121, 196], [.07, .05, .03], [1, .7, .3]), 14, .05, (600, 2600), 4), .07, .4)      # the hem meets his shin
    for t in (.44, .58, .73, .79, .93):
        put(y, bubbles(r, .02, 1, (.9, 1.8), None, 1.1, .3), t + r.uniform(-.03, .03), .12 * r.uniform(.4, 1))
        put(y, grit(r, curve(.012, (0, 1), (.012, 0)), 900, 2500, 9000, (.3, 1)), t, .03)
    return fade(y, 0, .1)


def copper(r, span, t60=.3):
    """A length of 15 mm pipe between two clips: a stiff bar, so its partials spread like odd squares."""
    n = np.arange(1, 10) + .5; f = 3.6 / span ** 2 * n ** 2 * 6.2 * r.uniform(.985, 1.015, 9)
    return f, t60 * (f[0] / f) ** .45, np.abs(np.sin(n * r.uniform(.6, 1.1))) / (1 + (120 / f) ** 2) / (1 + (f / 1900) ** 2)


@fx(lufs=-21)
def pipe_1(r):
    """The heating has gone off. The pipe gets shorter, and says so."""
    y = np.zeros(S(3.4)); f, d, a = copper(r, .52, .34); at = 0.
    for gap, g in ((0, .8), (.19, 1), (.31, .55), (.155, .7), (.62, .85), (.98, .4)):
        at += gap; k = r.uniform(.993, 1.007)
        put(y, strike(r, ring(r, f * k, d, a * r.uniform(.6, 1.3, 9)), .5, .1, (1200, 4200), 1), at, g)
        put(y, thump(r, 104, .07), at, .3 * g)                          # the joist it runs through
        if g > .6: put(y, strike(r, ring(r, f * k * 1.002, d, a), .7, .05), at + r.uniform(.018, .03), .3 * g)
    put(y, creak(r, ring(r, f[:5], .03, a[:5]), curve(.22, (0, 30), (.22, 75)), .4, .3, .8, curve(.22, (0, 0), (.16, 1), (.22, .6))), .98, .1)
    return fade(filt(y, hi=3200, o=1), 0, .2)


@fx(lufs=-18)
def pipe_2(r):
    """A cistern two floors up: the water stops, the valve sings, and the whole run of pipe shakes itself still."""
    s = 4.1; t = T(s); y = np.zeros(S(s))
    flow = curve(s, (0, .06), (.25, .7), (.9, 1), (1.9, .75), (2.55, .22), (2.72, 0), (s, 0))
    rush = noise(r, s, 180, 3200, -5) * flow ** 1.4 * (1 + wander(r, s, 11, .16)) + .5 * bubbles(r, s, 240, (1.2, 5), flow ** 2 + 1e-4, 1.5)[:S(s)]
    pipe = lambda v: v + sum(g * sg.lfilter(*sg.iirpeak(c, q, fs=SR), v) for c, q, g in ((214, 9, 1.6), (436, 10, 1.4), (655, 11, .9), (905, 12, .6)))
    y += .5 * norm(pipe(rush))
    hz = curve(s, (0, 168), (.8, 176), (1.7, 189), (2.3, 226), (2.7, 262), (s, 262)) * (1 + wander(r, s, 5, .012))
    moan = np.tanh(2.2 * np.sin(cum(hz)) + .5 * wander(r, s, 40, .5)) * curve(s, (0, 0), (.9, .12), (1.7, .5), (2.4, 1), (2.68, .6), (2.72, 0), (s, 0)) * np.clip(1 + wander(r, s, 14, .3), 0, None)
    y += .4 * norm(filt(moan, 120, 1500, 1))
    f, d, a = copper(r, .74, .22); at, gap, g = 2.72, .064, 1.
    while g > .05:                                                      # hammer: it swings against its clips, quicker and quieter
        put(y, strike(r, ring(r, f * r.uniform(.98, 1.02), d, a * r.uniform(.5, 1.4, 9)), .9, .06, (900, 3500), 1.2), at, g); put(y, thump(r, 82, .08), at, .5 * g)
        at += gap * r.uniform(.86, 1.14); gap *= .965; g *= r.uniform(.7, .9)
    return fade(filt(y, hi=2600, o=1), .002, .2)


def glass_ting(r, size=1., t60=.12, k=9):
    """Thin glass: many modes, high and short."""
    f = 1850 / size * np.sort(r.uniform(1, 6.2, k)); return ring(r, f, t60 * (f[0] / f) ** .7 * r.uniform(.5, 1.2, k), r.uniform(.3, 1, k) * (f[0] / f) ** .3)


@fx(lufs=-17)
def light_pop(r):
    """The far tube goes. Two half-cycles of arc, the end-cap, and a little glass that does not fall."""
    y = np.zeros(S(1.15))
    for k, g in enumerate((.35, .28, 0, .4)):                           # it flares first: mains, chopped
        put(y, noise(r, .006, 500, 9000, -2) * np.exp(-T(.006) / .0016), .01 * k, g)
    put(y, strike(r, ring(r, [410, 890, 1500, 2350, 3600], [.05, .04, .03, .02, .012], [.7, 1, .9, .6, .4]), .16, .9, (900, 14000), 1.4), .041, 1)
    put(y, thump(r, 132, .05), .041, .55); put(y, strike(r, plate_steel(r, 96, .016, .3, 4500, .3, .4, 300), .5, .1), .042, .32)      # the tray it is bolted to
    put(y, glass_ting(r, 1.15, .22), .043, .2)
    for t, g in ((.13, .5), (.171, .3), (.26, .4), (.41, .2), (.56, .26), (.83, .12)):
        put(y, strike(r, glass_ting(r, r.uniform(.5, .9), .05, 6), .1, .1, (5000, 14000), .2), t + r.uniform(-.01, .01), .3 * g)        # cooling
    y += .014 * noise(r, y, 1200, 7000) * curve(1.15, (0, 0), (.045, 1), (.3, .3), (1.15, 0))
    return fade(y, 0, .1)


@fx(lufs=-21)
def light_flick(r):
    """Starter, tube, starter: it nearly catches."""
    y = np.zeros(S(.92)); tray = plate_steel(r, 96, .016, .3, 4500, .3, .4, 300)
    for at, burst, g in ((0, 2, .8), (.13, 3, .6), (.385, 1, .5), (.45, 7, 1), (.71, 2, .5)):
        put(y, strike(r, ring(r, [2350, 3980, 5600, 7900], [.03, .026, .016, .01], [1, .8, .6, .3]), .1, .3, (4000, 12000), .2), at, .55 * g)          # plink
        for k in range(burst):                                          # a half-cycle of light, a half-cycle of light
            put(y, noise(r, .007, 700, 8000, -2) * np.exp(-T(.007) / .0019) * r.uniform(.6, 1.1), at + .006 + .01 * k, .3 * g)
        hum = T(.01 * burst + .03); put(y, np.sin(2 * np.pi * 100 * hum) * np.exp(-hum / (.01 * burst + .006)) * (1 + .5 * np.sin(2 * np.pi * 300 * hum)), at + .004, .16 * g)
        put(y, tray, at + .004, .1 * g)
    return fade(y, 0, .06)


@fx(lufs=-14, loop=True)
def buzz_light(r):
    """A strip light, tired. The ballast hums at twice the mains; the gas goes out a hundred times a second and never relights quite the same."""
    s = 7.; n = S(s); t = T(n); y = np.zeros(n); hiss = np.zeros(n); k = np.arange(int(s * 100))
    limp = 1 + wander(r, n, 1.7, .22, True) + .5 * np.minimum(0, wander(r, n, .8, 1, True) + 1.1)        # it dims, a little, without warning
    at = ((k * .01 + r.normal(0, 7e-5, len(k)) + 4e-4 * (k % 2)) * SR).astype(int) % n
    y[at] = (1 - .22 * (k % 2)) * r.normal(1, .11, len(k)) * limp[at]
    tube_ = ring(r, [980, 1430, 2170, 2960, 4150, 6100], [.006, .008, .006, .005, .003, .002], [.5, 1, .8, .9, .5, .3])
    zap = twice(lambda a: sg.fftconvolve(a, tube_)[:len(a)], y)
    glow = twice(lambda a: sg.lfilter([1], [1, -np.exp(-1 / (.0021 * SR))], a), y) * noise(r, n, 2200, 10000)
    rust = twice(lambda a: sg.fftconvolve(a, ring(r, [310, 520, 790], [.02, .016, .01], [.7, 1, .6]))[:len(a)], np.roll(y, S(.0032)) * np.clip(wander(r, n, 3.1, 1, True), 0, None))      # a loose lamination, on and off
    hum = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in ((50, .1, .4), (100, 1, 0), (200, .5, 1.1), (300, .34, 2.6), (400, .2, .3), (500, .12, 1.9), (600, .1, .8), (700, .05, 2)))
    return .55 * norm(hum) * (1 + wander(r, n, .9, .05, True)) + .42 * norm(zap) + .1 * norm(glow) + .16 * norm(rust)


@fx(lufs=-17, loop=True, kbps=64)
def rings_many(r):
    """Thirty desks. Nobody rang them all at once, so nothing ever lands together, and there is never a gap."""
    s = 12.; n = S(s); y = np.zeros(n)
    def warbler(hz, up, rate, d):                                       # a chip, and a paper cone the size of a two-pound coin
        t = T(d); f = uniform_filter1d(np.where((t * rate) % 1 < .5, hz, hz * up), S(.002)); ph = cum(f)
        return (np.sin(ph) + .33 * np.sin(3 * ph) * (f < 1500) + .12 * np.sin(5 * ph) * (f < 900)) * np.minimum(1, t / .004) * np.minimum(1, (d - t) / .006)
    case = ring(r, [390, 760, 1240, 1900], [.02, .018, .012, .008], [.6, 1, .8, .4])
    for k in range(30):
        far = r.uniform(.6, 1) if k < 5 else r.uniform(.08, .4)          # 1 is the next desk
        kind = (0, 3, 1, 2, 0)[k] if k < 5 else r.choice(4, p=(.42, .3, .14, .14)); tune = 2 ** r.normal(0, .045)
        every = s / r.choice([3, 4, 4, 4, 5]); start = r.uniform(0, every); on = ((0, .4), (.6, .4)) if kind != 1 else ((0, r.uniform(.9, 1.2)),)
        one = np.zeros(S(every + .9)); level = r.uniform(.7, 1.1)
        for at, d in on:
            if kind == 0: x = warbler(820 * tune, 1.245, 17 * tune, d)
            elif kind == 1: x = warbler(640 * tune, 1.333, 23, d)
            elif kind == 2: x = warbler(1040 * tune, 1.122, 9, d)
            else:                                                       # there is always one old one
                hits = [(u, j % 2, r.uniform(.7, 1)) for j, u in enumerate(np.arange(0, d, .021))]
                x = gongs(r, hits, d + .8, False, 1020 * tune, 1290 * tune)
            put(one, norm(x), at, level)
        one = .7 * norm(filt(one, 420, 3400, 1)) + .3 * norm(sg.fftconvolve(one, case)[:len(one)])
        one = filt(one, hi=900 + 3300 * far, o=1)
        for j in range(int(round(s / every))):
            put(y, one, start + j * every, far ** 1.2 * r.uniform(.85, 1.1), True)
    room = noise(r, .7, 200, 4500, -4) * np.exp(-6.91 * T(.7) / .55)
    y = norm(y) + .3 * norm(twice(lambda a: sg.fftconvolve(a, room)[:len(a)], y))
    return twice(lambda a: filt(a, 300, 3300, 1), y)


# ── What you do ─────────────────────────────────────────────────────────────

def bone(r, k=1., big=1.):
    """Dry, then hollow: a stick inside a wet cloth."""
    return ring(r, np.array([310, 560, 940, 1530, 2480, 4100]) * k, np.array([.032, .028, .02, .013, .008, .005]) * big, [.6, 1, .95, .8, .55, .35])


@fx(1, 2, lufs=-19)
def swing(r, i):
    """A claw hammer and the arm on the end of it. The blow lands .28 s after this starts."""
    s = (.44, .47)[i - 1]; v = curve(s, (0, 0), (.09, .22), (.2, .8), (.262, 1), (.31, .5), (s, 0)) * np.clip(1 + wander(r, s, 17, .1), 0, None)
    y = norm(sweep(noise(r, s, 90, 9000, -4), 130 + 760 * v ** 1.2, 1.5, 'bp') * v ** 2.2) + .4 * norm(sweep(noise(r, s, 200, 12000, -3), 420 + (1900, 1650)[i - 1] * v, 2.6, 'bp') * v ** 3.2)
    return fade(put(y, cloth(r)[:S(.3)], 0, .16), 0, .06)


@fx(1, 2, lufs=-13, kbps=80)
def hit_flesh(r, i):
    """One: ribs. Two: the shoulder, and what is under it. There is not enough of them left to be soft."""
    s = .6; y = np.zeros(S(s)); k = (1, .8)[i - 1]
    put(y, thump(r, 84 * k, .13), 0, 1); put(y, strike(r, ring(r, np.array([118, 204, 335, 520]) * k, [.07, .055, .035, .02], [1, .9, .6, .3]), 5, .08, (700, 3500), 2.5), 0, .8)      # meat
    put(y, strike(r, bone(r, k, 1.2), .5, .3, (1200, 6000), .6), .0012, .75)
    for t in np.cumsum(r.uniform(.004, .017, (5, 2)[i - 1])):           # and the ones next to it
        put(y, strike(r, bone(r, k * r.uniform(.85, 1.6), .8), .25, .5, (1800, 9000), .35), .003 + t, r.uniform(.2, .6))
    put(y, squelch(r, .26, 330, 1500, 48, (1, 6), 2.6), .006, .5)
    put(y, strike(r, ring(r, [2870, 4650, 7300], [.05, .035, .02], [1, .6, .3]), .12, .2, (3000, 9000), .3), .0005, .1)          # the hammer is still a hammer
    put(y, rattle(r, 7, .02, .2, (1300, 4200), (.008, .02), .4), .01, .14)      # cord
    put(y, squelch(r, .16, 420, 2300, 20, (1, 5), 2.6, True), .3, .22)          # it comes out again
    return fade(drive(norm(y), 1.9), 0, .08)


@fx(lufs=-14, kbps=80)
def hit_wall(r):
    y = np.zeros(S(.95))
    put(y, strike(r, ring(r, [133, 251, 420, 760, 1290], [.05, .04, .03, .02, .012], [.8, 1, .8, .6, .4]), .7, .5, (1100, 8000), 1.6), 0, 1)     # skim, render, brick
    put(y, thump(r, 97, .09), 0, .8)
    put(y, strike(r, ring(r, [2210, 3390, 5230, 8150, 11400], [.16, .13, .09, .05, .03], [.7, 1, .7, .5, .3]), .1, .2, (4000, 13000), .25), 0, .42)
    put(y, strike(r, ring(r, [2230, 3420, 5200], [.07, .06, .04]), .2, .2), .058, .12)                                   # it skids off
    put(y, grit(r, curve(.9, (0, 1), (.02, .7), (.09, .25), (.3, .2), (.6, .06), (.9, 0)), 900, 1300, 8000, (.3, 2)), .002, .3)
    for t in (.24, .33, .37, .52, .61): put(y, strike(r, ring(r, r.uniform(700, 3200, 4), r.uniform(.005, .015, 4)), .5, .3, (1800, 7000), .5), t, .09 * r.uniform(.4, 1))
    return fade(drive(norm(y), 1.6), 0, .1)


@fx(lufs=-15, kbps=80)
def body_fall(r):
    """Knees, hip, then the head, which has a telephone in it. It weighs less than it should."""
    y = np.zeros(S(1.5)); meat = lambda k: ring(r, np.array([72, 126, 214, 350, 610]) * k, [.1, .08, .055, .035, .018], [1, .9, .7, .4, .2])
    for t, k, g in ((0, 1.3, .5), (.043, 1.45, .4), (.315, 1, 1), (.352, 1.12, .55), (.71, 1.5, .28), (.79, 1.6, .16)):
        put(y, strike(r, meat(k), 8 / k, .1, (600, 3600), 3), t, g); put(y, thump(r, 58 * k, .15), t, .8 * g)
        put(y, strike(r, bone(r, 1.1 * k, .7), .7, .3, (1000, 5000), .7), t + .002, .25 * g)
    put(y, strike(r, bone(r, .72, 1.4), .6, .25), .455, .6); put(y, clack(r, .95, 1.2, .5, .4), .461, .75); put(y, clack(r, .9), .53, .3); put(y, clack(r, .87), .569, .14)
    rag = curve(.8, (0, .1), (.05, .7), (.3, 1), (.42, .4), (.8, 0)) * np.clip(1 + wander(r, .8, 21, .4), 0, None)
    put(y, norm(sweep(noise(r, .8, 120, 5000, -5), 300 + 1500 * rag, .8, 'lp') * rag), 0, .2)
    put(y, rattle(r, 14, 0, .5, (1300, 4200), (.008, .02), .4), .33, .2)
    put(y, squelch(r, .2, 260, 1200, 22, (1.5, 6), 3.2), .32, .3)
    put(y, norm(gag(breath(r, .8, [(0, .6, 'out', 1., 62)], 1.04, wet=.8)[:S(.6)])), .36, .16)           # the air it fell on
    return fade(drive(norm(y), 1.6), 0, .2)


@fx(lufs=-12, kbps=96)
def stomp(r):
    """Finishing it. The floor is underneath, and then the floor is nearer."""
    s = .95; y = np.zeros(S(s))
    put(y, thump(r, 66, .16), 0, 1); put(y, strike(r, ring(r, [104, 178, 300, 505], [.08, .06, .04, .02], [1, .9, .6, .3]), 4, .15, (800, 4000), 2), 0, .7)
    at, gap = .002, .0035                                               # it holds, it holds, it goes
    for j in range(17):
        put(y, strike(r, bone(r, r.uniform(.55, 1.5), r.uniform(.6, 1.3)), r.uniform(.15, .5), .5, (1300, 9000), .5), at, (.95 if j in (0, 3) else .5) * r.uniform(.4, 1) * np.exp(-at / .09))
        at += gap * r.uniform(.5, 1.7); gap *= 1.11
    put(y, tear(r, .15, (90, 800), 380, 4200), .006, .4)
    put(y, squelch(r, .3, 240, 1500, 70, (1.2, 8), 2.9), .012, .8)
    put(y, clack(r, .8, .7, .4, .5), .004, .5); put(y, clack(r, .72, .6), .041, .25)      # the receiver
    put(y, squelch(r, .24, 300, 1900, 34, (1.2, 6), 3, True), .5, .24)          # the boot comes away
    put(y, thump(r, 88, .08), .76, .16); put(y, strike(r, ring(r, [160, 310, 520], [.04, .03, .02]), 3, .1), .76, .12)
    return fade(drive(norm(y), 2.1), 0, .1)


@fx(lufs=-18)
def cord_tight(r):
    """Four feet of curly cord with a neck in the middle."""
    s = 1.25; y = np.zeros(S(s))
    pull = curve(s, (0, .5), (.07, 1), (.12, .55), (.4, .75), (.62, 1), (.85, .8), (1.1, .5), (s, .1)) * np.clip(1 + wander(r, s, 11, .16), .05, None)
    put(y, rattle(r, 12, 0, .1, (1500, 4600), (.006, .014), .4)[::-1][-S(.12):], 0, .5)       # the curls open, one by one, and then there are none
    put(y, ring(r, np.array([148, 297, 447, 599, 1210]), [.2, .15, .1, .07, .03], [1, .7, .5, .3, .2], .3, glide=.8), .1, .7)
    vinyl = ring(r, [640, 1130, 1790, 2710, 4200], [.012, .014, .011, .008, .005], [.6, 1, .9, .6, .3])
    put(y, creak(r, vinyl, 70 + 210 * pull ** 2, .25, .45, .35, pull ** 1.5), .1, .62)
    put(y, creak(r, ring(r, [180, 330, 560], [.03, .024, .016], [1, .9, .6]), 16 + 30 * pull, .35, .4, 2., pull), .1, .3)      # sleeves, knuckles
    put(y, norm(filt(noise(r, s, 700, 5000, -4) * pull ** 2 * np.clip(wander(r, s, 24, 1), 0, None), 500)), .1, .08)
    return fade(y[S(.016):S(s)], 0, .15)


@fx(lufs=-15)
def torch_drop(r):
    """Aluminium, two cells in it, and a long way to roll."""
    y = np.zeros(S(2.4)); f = np.array([1240, 2060, 3310, 4870, 6900])
    def hit(k, g, t):
        put(y, strike(r, ring(r, f * k, np.array([.11, .1, .075, .05, .03]), r.uniform(.4, 1, 5)), .22, .25, (2500, 10000), .4), t, g)
        put(y, clack(r, .8, .5), t + .001, .35 * g); put(y, thump(r, 150, .04), t, .4 * g)
        put(y, tick(r, (1500, 4200), .3), t + r.uniform(.003, .012), .25 * g)                       # the batteries land after it does
    for t, g in ((0, 1), (.236, .6), (.247, .3), (.392, .42), (.489, .26), (.55, .17), (.589, .11)): hit(r.uniform(.985, 1.015), g, t)
    d = 1.55; roll = curve(d, (0, .5), (.12, 1), (.7, .6), (1.2, .25), (d, 0)); turn = cum(3.4 * roll + .5)
    skin = noise(r, d, 500, 6500, -4) * roll ** 1.5 * (.55 + .45 * np.sin(turn)) * np.clip(1 + wander(r, d, 60, .4), 0, None)
    put(y, norm(sg.fftconvolve(skin, ring(r, f * .99, .03, [.5, 1, .8, .5, .3]))[:S(d)]), .6, .13)
    for t in np.flatnonzero(np.diff(np.floor(turn / (2 * np.pi) + .3)) > 0) / SR: hit(1, .1 * r.uniform(.6, 1.1), .6 + t)      # the switch, once a turn
    return fade(y, 0, .1)


@fx(lufs=-18)
def nb_shift(r):
    """A slipper, a hem. It was further away a moment ago."""
    s = .62; y = np.zeros(S(s))
    e = curve(.3, (0, .1), (.06, 1), (.17, .55), (.24, .8), (.3, 0)) * np.clip(1 + wander(r, .3, 33, .35), 0, None)
    put(y, norm(sweep(noise(r, .3, 180, 5000, -4), 380 + 1300 * e, .8, 'lp') * e), .0, 1)
    put(y, grit(r, e, 1500, 900, 4200, (.3, 1.2)), 0, .14)
    put(y, strike(r, ring(r, [96, 170, 290], [.05, .04, .025], [1, .7, .4]), 12, .04, (500, 2500), 5), .27, .5)
    put(y, cloth(r)[:S(.36)], .2, .3)
    return fade(y, .004, .08)


@fx(lufs=-23, loop=True, kbps=56)
def whispers(r):
    """What the neighbours told the police, all of it at once."""
    y = np.zeros(S(10.4)); n = len(y)
    said = ("aI TOt It w@z D@ t'elI.", "wi @s'jumd s'VmbQdi 'els @d r'VN.", "ju d@Unt l'aIk t@ get Inv'Qlvd, d'u ju.", "It went 'Qn f@ @ bIt. Den It st'Qpt.", "aI t'3nd D@ telI 'Vp.", "aI dId@nt l'Uk f@ verI l'QN.",
            "hi sed hi w@z p@l'is. hi h'ad D@ k'@Ut.", "s'VmwVn S@d du s'VmTIN.", "It w'Qz@nt a@ fl'O.", "aI l'Ukt at D@ kl'Qk. It went kw'aI@t.")
    for k in range(17):
        near = 1 if k in (2, 7, 11) else r.uniform(.15, .5)
        x = say(r, said[k % len(said)], 100, r.uniform(.8, 1.12), r.uniform(.84, 1.08), True)
        x = filt(x, 420 if near == 1 else 250, 1800 + 7000 * near ** 2, 1)
        put(y, x, k / 17 * 10.4 + r.uniform(-.3, .3), near ** 1.2, True)
        if near == 1: put(y, lips(r, 2, .03), k / 17 * 10.4 + r.uniform(0, 1.5), .22, True)
    return y + .02 * noise(r, n, 250, 4000, -5)


# ── Small, dull, real ───────────────────────────────────────────────────────

@fx(1, 2, lufs=-22)
def drip(r, i):
    """One: a bathroom sink. Two: a bucket somebody put there once."""
    y = np.zeros(S(.5)); mm = (1.75, 3.1)[i - 1]
    put(y, noise(r, .012, 1200, 9000) * np.exp(-T(.012) / .0014), 0, .22)
    for t, k, g in (((.009, 1, 1), (.031, .62, .28), (.052, .8, .16)), ((.014, 1, 1), (.047, .55, .4), (.071, .7, .2), (.12, .4, .12)))[i - 1]:
        put(y, bubbles(r, .02, 1, (mm * k, mm * k * 1.02), None, 1., .16), t, g)
    if i == 1: put(y, strike(r, ring(r, [318, 742, 1290], [.09, .06, .03], [1, .6, .3]), 1.5, 0), .002, .12)
    else: put(y, strike(r, ring(r, [212, 463, 871, 1390], [.3, .24, .14, .08], [1, .8, .5, .25]), 2, 0), .003, .3)
    return fade(y, 0, .06)


@fx(lufs=-14, loop=True, kbps=40)
def fridge(r):
    """The motor turns a little slower than the mains, so it leans on the hum about three times a second. Something in the door touches something else."""
    s = 7.; n = S(s); t = T(n); f = 340 / 7                             # whole turns, whole cycles
    sway = 1 + wander(r, n, .7, .1, True)
    y = sum(a * np.sin(2 * np.pi * f * k * t + p) for k, a, p in ((1, .55, 0), (2, 1, .7), (3, .34, 2), (4, .42, 1.1), (5, .16, .3), (6, .24, 2.4), (8, .13, 1.9), (10, .08, .5), (12, .06, 2.8))) * sway
    y += sum(a * np.sin(2 * np.pi * 100 * k * t + p) for k, a, p in ((1, .22, 0), (2, .12, 1.4), (3, .06, .6)))
    y = norm(y) + .2 * norm(noise(r, n, 160, 2200, -5) * (1 + .4 * np.sin(2 * np.pi * f * t)) * (1 + wander(r, n, 1.1, .25, True)))
    jar = ring(r, [1730, 2940, 4470, 6120], [.05, .04, .03, .016], [1, .7, .5, .3]); shake = np.clip(wander(r, n, .55, 1, True) - .35, 0, None)
    for k in np.flatnonzero(r.random(int(s * f)) < .8):
        put(y, strike(r, jar * r.uniform(.9, 1.1), .15, .1), k / f + r.normal(0, .0012), .05 * shake[int(k / f * SR) % n] * r.uniform(.3, 1.4), True)
    return y + .035 * np.resize(bubbles(r, s, 70, (1.5, 5), np.clip(wander(r, n, .4, 1, True), 0, None) + .02, 2.2), n)


@fx(lufs=-27, loop=True, kbps=48)
def clock(r):
    """Quartz: a coil kicks a plastic wheel, the wheel kicks back. The minute hand is loose, so no two are the same weight."""
    y = np.zeros(S(6.)); dial = np.array([560, 1130, 1870, 2950, 4600])
    for k in range(6):
        g = (.95, .74, 1, .82, .9, .7)[k]; body = ring(r, dial * r.uniform(.985, 1.015), [.016, .014, .01, .006, .004], np.array([.6, 1, .9, .6, .4]) * r.uniform(.7, 1.3, 5))
        put(y, strike(r, body, .25, .35, (2500, 9000), .3), k + .01, g)
        put(y, strike(r, body * .9, .3, .2, (2500, 8000), .3), k + .01 + r.uniform(.0165, .0195), g * r.uniform(.3, .5))
        put(y, thump(r, 185, .03, .1), k + .01, .18 * g)
    return y + .0012 * noise(r, y, 200, 5000, -4)


@fx(lufs=-22, loop=True, kbps=40)
def washer(r):
    """Forty degrees, no hurry. The wet things climb the drum and fall off the top of it, and there is a zip."""
    s = 9.6; n = S(s); t = T(n); y = np.zeros(n); turn = s / 8
    motor = sum(a * np.sin(2 * np.pi * f * t + 1.1 * np.sin(2 * np.pi * t / turn + p)) for f, a, p in ((100, 1, 0), (200, .5, 1), (237.5, .6, 2), (475, .35, .4), (712.5, .16, 2.2), (41.25, .5, 1)))
    y += .3 * norm(motor * (1 + .16 * np.sin(2 * np.pi * t / turn)) * (1 + wander(r, n, 2, .06, True)))
    belt = noise(r, n, 700, 3200, -4) * (1 + .5 * np.sin(2 * np.pi * 5 * t / turn + 1)) * (1 + wander(r, n, 6, .2, True)); y += .045 * norm(belt)
    for k in range(8):
        at = k * turn + r.normal(.35, .035); g = r.uniform(.6, 1)
        put(y, strike(r, ring(r, [58, 97, 154, 243, 390], [.13, .1, .08, .05, .03], [1, 1, .7, .4, .2]), 16, .05, (400, 2000), 6), at, .8 * g, True)       # the lump
        put(y, strike(r, ring(r, [66, 109, 171], [.1, .08, .05]), 14, 0), at + r.uniform(.1, .2), .35 * g, True)
        wave = curve(.62, (0, 0), (.1, 1), (.3, .5), (.62, 0)) * np.clip(1 + wander(r, .62, 13, .4), 0, None)
        put(y, norm(sweep(noise(r, .62, 140, 5000, -5), 320 + 900 * wave, .9, 'lp') * wave) + .5 * norm(bubbles(r, .62, 60, (1.5, 9), wave, 1.6)[:S(.62)]), at - .08, .3 * g, True)
        for q, w in ((.18, 1), (.77, .6)):                              # once against the glass, once against the drum
            if r.random() < .8: put(y, tick(r, (2100, 5600), .15, (.01, .04)), at + q + r.normal(0, .02), .13 * w * r.uniform(.4, 1), True)
    return y


@fx(lufs=-21, loop=True, kbps=40)
def swing_creak(r):
    """An empty swing. Two metres of chain, so two and three-quarter seconds there and back; the shackle on the left is dry."""
    P = 2.84; y = np.zeros(S(3 * P)); iron = lambda k: ring(r, np.array([415, 760, 1180, 1760, 2690, 3900]) * k, [.06, .055, .045, .03, .02, .012], [.4, .8, 1, .9, .6, .35])
    for i in range(3):
        for half, (rate, k, d, g) in enumerate((((38, 88, 61), 1., .78, 1), ((57, 31, 14), .84, .62, .7))):
            at = i * P + half * P / 2 + r.normal(.22, .03); d *= r.uniform(.88, 1.1); g *= r.uniform(.75, 1.05)
            c = curve(d, (0, rate[0]), (d * .45, rate[1]), (d, rate[2])) * r.uniform(.93, 1.07)
            e = curve(d, (0, .15), (d * .3, 1), (d * .7, .7), (d, 0)) * np.clip(1 + wander(r, d, 9, .2), .1, None); body = iron(k * r.uniform(.985, 1.015))
            put(y, creak(r, body, c, .08, .14, .45, e), at, .5 * g, True)
            put(y, creak(r, body, 7.3 * c * (1 + wander(r, d, 12, .015)), .025, .05, .2, e ** 1.6), at, (.42, .2)[half] * g, True)       # and over the top of it, the squeal
            for _ in range(r.integers(1, 4)): put(y, link(r), at + d + r.uniform(-.1, .3), .1 * r.uniform(.3, 1), True)
            put(y, strike(r, ring(r, [92, 187, 311], [.12, .09, .05], [.7, 1, .5]), 5, 0), at + .02, .16 * g, True)       # the crossbar takes the weight
    return y + .012 * noise(r, y, 120, 1500, -5)


@fx(lufs=-19)
def bottle(r):
    """Kicked, not dropped. It goes round and round and stops against something."""
    y = np.zeros(S(2.5)); f = np.array([1610, 2730, 3890, 5480, 7700])
    def clink(t, g, k=1.): put(y, strike(r, ring(r, f * k * r.uniform(.995, 1.005), np.array([.16, .13, .1, .06, .03]), r.uniform(.3, 1, 5)), .13, .15, (3500, 12000), .25), t, g)
    clink(0, 1); put(y, ring(r, [196], .11), .001, .22); clink(.031, .35)     # the air in it says one low note
    d = 1.8; spin = curve(d, (0, 7.5), (.5, 5.6), (1.2, 2.6), (d, .6)); ph = np.cumsum(spin) / SR
    glass_ = ring(r, f * .996, [.05, .04, .03, .02, .01], [.7, 1, .8, .5, .3])
    skin = (r.random(S(d)) < (120 + 60 * spin) / SR) * r.pareto(2.6, S(d)) * (spin / 7.5) ** 1.2 * (.45 + .55 * np.cos(2 * np.pi * ph) ** 2)
    put(y, norm(sg.fftconvolve(skin, glass_)[:S(d)]), .05, .2); put(y, norm(filt(sg.fftconvolve(skin, ring(r, [210, 390], [.03, .02]))[:S(d)], 120, 900)), .05, .12)
    for t in np.flatnonzero(np.diff(np.floor(ph)) > 0) / SR: clink(.05 + t + r.normal(0, .006), .22 * r.uniform(.5, 1), .997)       # the seam
    clink(1.83, .5, 1.002); clink(1.874, .2); put(y, thump(r, 170, .04), 1.83, .15)
    return fade(y, 0, .15)


@fx(lufs=-14, kbps=80)
def glass(r):
    """A pane. One crack, a breath of nothing, then all of it on the floor."""
    y = np.zeros(S(2.)); put(y, strike(r, ring(r, [420, 730, 1240, 2150, 3560, 5900], [.05, .05, .04, .03, .02, .012], [.5, .8, 1, 1, .8, .5]), .12, .8, (1500, 13000), .9), 0, 1); put(y, thump(r, 128, .06), 0, .4)
    for t in np.concatenate([r.exponential(.014, 26), .16 + r.gamma(1.6, .085, 74), .42 + r.exponential(.3, 26)]):
        if t < 1.7: put(y, strike(r, glass_ting(r, np.exp(r.uniform(-.75, .75)), r.uniform(.03, .16), 6), .09, .35, (4000, 14000), .2), t, .42 * r.uniform(.12, 1) ** 1.5 * (1 if t < .5 else .45))
    put(y, grit(r, curve(1.1, (0, .2), (.12, .3), (.2, 1), (.4, .5), (1.1, 0)), 1500, 3000, 12000, (.3, 2.5)), .01, .16)
    put(y, strike(r, ring(r, [240, 410, 690], [.05, .04, .02]), 2, .1), .19, .25)
    return fade(drive(norm(y), 1.4), 0, .15)


@fx(lufs=-20, kbps=48)
def above_steps(r):
    """Whoever lives up there has got up for a glass of water."""
    y = np.zeros(S(5.)); at = 0.
    for k in range(7):
        g = (.8, 1, .85, .95, .8, .6, .42)[k]; floor = lambda q: ring(r, np.array([54, 81, 117, 168, 239, 352]) * q, [.17, .14, .1, .075, .05, .03], [.8, 1, .9, .6, .35, .15])
        put(y, strike(r, floor(r.uniform(.97, 1.04)), 13, 0), at, g); put(y, strike(r, floor(1.1), 19, 0), at + r.uniform(.09, .13), .38 * g)
        if k in (1, 4): put(y, creak(r, ring(r, [260, 410, 690], [.03, .025, .015], [1, .7, .3]), curve(.4, (0, 16), (.2, 34), (.4, 11)), .3, .3, 1.2, curve(.4, (0, 0), (.15, 1), (.4, 0))), at + .1, .12)
        at += r.uniform(.56, .7) * (1.25 if k == 4 else 1)
    put(y, strike(r, ring(r, [139, 262, 470], [.07, .05, .03]), 3, 0), at + .28, .3); put(y, strike(r, ring(r, [144, 268, 481], [.07, .05, .03]), 3, 0), at + .39, .14)      # the glass goes down
    return fade(filt(y, hi=520, o=2) + .1 * filt(y, hi=1300, o=1), 0, .2)


@fx(lufs=-17, kbps=48)
def dog_far(r):
    """Four gardens away. It barks because another one did."""
    y = np.zeros(S(4.6))
    def bark(hz, d, wild):
        a = curve(d, (0, 0), (.012, 1), (d * .45, .8), (d, 0)); v = voice(r, hz * curve(d, (0, .72), (d * .25, 1.12), (d, .62)) * (1 + wander(r, d, 30, .03)), a, curve(d, (0, 480), (d * .3, 980), (d, 560)), curve(d, (0, 1050), (d * .3, 1500), (d, 1000)), 2600, .42, .03, .35, wild, .35, size=.82)
        return norm(v)
    for t, hz, d, g in ((0, 455, .15, .9), (.27, 470, .16, 1), (1.02, 440, .15, .8), (1.27, 465, .14, .85), (1.51, 430, .19, .95), (2.75, 420, .17, .7)): put(y, bark(hz * r.uniform(.96, 1.04), d * r.uniform(.9, 1.15), r.uniform(.2, .5)), t, g)
    y = filt(y, 240, 1500, 1)
    out = y.copy()
    for t, g in ((.083, .3), (.171, .22), (.262, .2), (.43, .12)): put(out, filt(y, hi=900, o=1), t, g)       # fences, a garage, the flats
    return fade(out + .5 * norm(sg.fftconvolve(y, noise(r, 1.4, 200, 1300, -5) * np.exp(-6.91 * T(1.4) / 1.2))[:len(y)]) * np.abs(out).max() * .35, 0, .5)


@fx(lufs=-14)
def cat(r):
    """Biscuit would like to know where everybody is."""
    s = .92; t = T(s)
    f0 = curve(s, (0, 430), (.1, 560), (.34, 690), (.6, 640), (.8, 500), (s, 410)) * (1 + .012 * np.sin(2 * np.pi * 6.5 * t) + wander(r, s, 9, .012))
    a = curve(s, (0, .04), (.05, .35), (.16, .55), (.36, 1), (.62, .8), (.82, .3), (s, 0))
    v = voice(r, f0, a, curve(s, (0, 420), (.2, 760), (.45, 1420), (.72, 1000), (s, 560)), curve(s, (0, 2500), (.2, 2700), (.45, 2350), (.72, 1700), (s, 1150)), 4300, .5, .014, curve(s, (0, .1), (.3, 0), (.75, .25), (s, .6)), .05, .3, .05,
              curve(s, (0, .2), (.1, .5), (.2, 5), (.8, 5), (s, .6)), .97, curve(s, (0, .5), (.35, 1.4), (s, .6)), .5, .95)
    return fade(norm(v) + .04 * norm(noise(r, s, 2500, 9000) * a), .004, .06)


# ── Things with a plug ──────────────────────────────────────────────────────

@fx(lufs=-18, loop=True, kbps=56)
def telly_static(r):
    """No signal. A set hisses in bursts: the picture is noise too, and it leaks into the sound fifty times a second."""
    s = 5.; n = S(s); t = T(n)
    y = noise(r, n, 180, 9500, 2.5) * (1 + wander(r, n, 2.6, .1, True) + wander(r, n, 45, .16, True))
    spit = twice(lambda a: sg.fftconvolve(a, ring(r, [900, 2300, 4100, 6800], [.004, .003, .002, .0015]))[:len(a)], (r.random(n) < 55 / SR) * r.pareto(1.9, n) * r.choice((-1, 1), n))
    frame = np.maximum(0, np.sin(2 * np.pi * 50 * t)) ** 18 * noise(r, n, 700, 6000)
    y = norm(y) + .3 * np.clip(spit / np.abs(spit).std() / 60, -1, 1) + .1 * norm(frame) + .05 * np.sin(2 * np.pi * 100 * t) + .02 * np.sin(2 * np.pi * 50 * t + 1)
    box = lambda v: filt(v, 160, 7200, 1) + sum(g * sg.lfilter(*sg.iirpeak(f, q, fs=SR), v) for f, q, g in ((235, 5, .8), (620, 6, .5), (1450, 5, .5), (3100, 6, .5)))
    return twice(box, y)


@fx(lufs=-15, loop=True, kbps=40)
def radio_noise(r):
    """A set clipped to somebody's chest, squelch open. There is a carrier in there, and it keeps nearly being a voice."""
    s = 6.4; n = S(s); t = T(n)
    held = np.clip(.75 + wander(r, n, 1.4, .5, True), 0, 1)              # how much of a signal: noise falls as it rises
    hiss = noise(r, n, 350, 3400, 3) * (1 - .62 * held) * (1 + wander(r, n, 60, .2, True))
    who = np.zeros(n)
    for at, text in ((.5, "n'VTIN On D@ gr'aUnd fl'O."), (3.4, "s'eI @g'en, k@ntr'@Ul.")):
        put(who, say(r, text, 122, 1.15, 1.), at, 1, True)
    fade_ = np.clip(wander(r, n, 7, 1.1, True) + .1, 0, 1) * held        # flutter: it goes behind buildings
    het = np.sin(cum(1080 + 160 * wander(r, n, .8, 1, True))) * np.clip(wander(r, n, 1.1, 1, True) - .5, 0, 1)
    pops = (r.random(n) < 26 / SR) * r.pareto(2.2, n)
    y = norm(hiss) + .5 * norm(who * fade_) + .07 * het + .25 * np.clip(twice(lambda a: sg.fftconvolve(a, ring(r, [780, 1650, 2700], .003))[:len(a)], pops), -1, 1)
    return twice(lambda v: phone(v, 2.2), y)


@fx(lufs=-12)
def radio_blip(r):
    """Press to talk, let go of it: a click, a chirp, and the tail."""
    s = .34; t = T(s); y = np.zeros(S(s))
    y += noise(r, s, 350, 3400, 2) * curve(s, (0, .55), (.02, .3), (.055, .06), (.175, .05), (.182, .9), (.27, .7), (.285, 0), (s, 0)) * (1 + wander(r, s, 70, .2)) * .5
    pip = np.where(t < .11, 1210, 1525); y += .5 * np.sin(cum(pip)) * curve(s, (0, 0), (.052, 0), (.056, 1), (.105, 1), (.11, .5), (.116, 1), (.165, 1), (.172, 0), (s, 0))
    y = phone(y, 1.9); put(y, tick(r, (700, 3000), .4, low=240), 0, .6); put(y, tick(r, (900, 3200), .3), .279, .35)
    return fade(y, 0, .03)


def piezo(r, hz, d):
    """A disc of brass in a plastic case. It has one note it likes, and everything else is thin."""
    t = T(d); y = np.sin(2 * np.pi * hz * t) + .22 * np.sin(2 * np.pi * 3 * hz * t + .7) + .1 * np.sin(2 * np.pi * 2 * hz * t)
    return y * np.minimum(1, t / .0025) * np.minimum(1, (d - t) / .004)


@fx(lufs=-16)
def keypad(r):
    """A rubber dome under a steel button, and a beep to say that somebody noticed."""
    y = np.zeros(S(.2)); put(y, tick(r, (900, 3400), .4, low=190), 0, .7); put(y, piezo(r, 1975, .072), .014, .42)
    put(y, tick(r, (1200, 4200), .3), .115, .3)
    return fade(y, 0, .03)


@fx(lufs=-16)
def keypad_ok(r):
    """Two beeps, and the bolt goes back."""
    y = np.zeros(S(.95)); put(y, piezo(r, 1975, .09), 0, .4); put(y, piezo(r, 2637, .15), .11, .4)
    put(y, tick(r, (1500, 5200), .2, low=300), .3, .35)
    put(y, latch(r, 1.5), .33, 1); put(y, thump(r, 118, .08), .33, .7); put(y, strike(r, plate_steel(r, 52, .02, .25), .9, .12), .331, .45)
    b = T(.17); put(y, np.tanh(3 * np.sin(2 * np.pi * 100 * b)) * np.exp(-b / .09), .335, .12)       # the coil, holding it
    put(y, rattle(r, 6, .01, .16, (800, 3600)), .34, .16)
    return fade(y, 0, .12)


def rasp(r, sec, hz, dirt=.05):
    """An armature slapping its stop at the mains: never quite the same slap."""
    y = np.zeros(S(sec) + S(.05)); arm = ring(r, [310, 640, 1130, 1890, 2960, 4400], [.012, .011, .009, .007, .005, .003], [.6, 1, .9, .8, .5, .3])
    for t in np.arange(0, sec, 1 / hz): put(y, arm, t + max(0, r.normal(0, 2.2e-4)), r.normal(1, .1 + dirt))
    return norm(y)


@fx(lufs=-15)
def keypad_no(r):
    y = np.zeros(S(.62))
    for t, d in ((0, .15), (.215, .29)):
        put(y, filt(rasp(r, d, 148), hi=3200, o=1), t, .8); put(y, piezo(r, 296, d), t, .2)
    return fade(filt(y, 180), 0, .03)


@fx(lufs=-14, kbps=64)
def buzzer(r):
    """The strike plate in a street door. Somebody upstairs has let you in, or is letting themselves out."""
    d = 1.35; y = np.zeros(S(1.75)); swell = curve(d + .05, (0, .7), (.05, 1), (.6, .85), (1.1, .95), (d + .05, .9)) * (1 + wander(r, d + .05, 9, .07))
    x = rasp(r, d, 100, .12); put(y, x * swell[:len(x)], .006, .8)
    put(y, sg.fftconvolve(x * swell[:len(x)], plate_steel(r, 47, .02, .2, 4200, .06, .5, 260))[:len(x)] / 6, .006, .5)
    put(y, latch(r, 1.4), 0, .6); put(y, thump(r, 96, .09), 0, .4)
    put(y, latch(r, 1.7), d + .012, .8); put(y, thump(r, 78, .12), d + .012, .5); put(y, rattle(r, 8, .01, .22, (700, 3600)), d + .02, .16)
    return fade(drive(norm(y), 1.6), 0, .15)


def contactor(r, k=1.):
    """The big switch in the cupboard with the lightning on the door."""
    y = np.zeros(S(.6))
    for t, g in ((0, 1), (.013, .6), (.029, .3)):
        put(y, strike(r, ring(r, np.array([188, 342, 610, 1080, 1870, 3100]) * k, [.07, .06, .045, .03, .018, .01], [.8, 1, .9, .7, .45, .3]), .9, .3, (1200, 7000), 1.2), t, g)
    put(y, thump(r, 61 * k, .2), 0, 1); put(y, strike(r, plate_steel(r, 41, .012, .5, 4200, .4, .5, 120), 1.4, .1), .001, .5)
    return norm(y)


@fx(lufs=-15, kbps=80)
def power_down(r):
    """Everything you had stopped hearing stops."""
    s = 3.1; t = T(s); y = np.zeros(S(s)); run = curve(s, (0, 1), (.08, .97), (.7, .66), (1.5, .33), (2.4, .1), (s, .02))
    fan = cum(97 * run); hum = sum(a * np.sin(k * fan + p) for k, a, p in ((1, 1, 0), (2, .7, 1), (3, .4, 2.2), (5, .24, .6), (7, .2, 1.7), (11, .1, .2)))
    y += .5 * norm(hum * run ** 1.3 * (1 + wander(r, s, 5, .06))) + .3 * norm(sweep(noise(r, s, 60, 6000, -5), 90 + 1700 * run ** 1.6, .9, 'lp') * run ** 1.8)
    y += .12 * norm(sum(np.sin(2 * np.pi * 100 * k * t) / k for k in (1, 2, 3, 5)) * np.exp(-t / .05))        # the lamps lose the mains at once; the fans take their time
    put(y, contactor(r), 0, 1); put(y, contactor(r, 1.3), .52, .22); put(y, contactor(r, 1.45), .81, .12)
    for at, g in ((.05, .5), (.11, .35), (.32, .3), (.74, .2), (1.3, .16)): put(y, strike(r, ring(r, [2350, 3980, 5600], [.05, .04, .02]), .1, .3, (4000, 12000), .2), at, .2 * g)     # tubes, cooling
    d = 1.1; put(y, creak(r, plate_steel(r, 60, .03, .1, 3000), curve(d, (0, 26), (d, 5)), .4, .4, .8, curve(d, (0, 0), (.3, 1), (d, 0))), 1.7, .05)        # the last fan, on its bearing
    return fade(drive(norm(y), 1.3), 0, .4)


@fx(lufs=-15, kbps=80)
def power_up(r):
    """And comes back, all of it at once, a little too bright."""
    s = 2.7; t = T(s); y = np.zeros(S(s)); run = curve(s, (0, 0), (.3, .22), (1., .72), (1.8, .96), (s, 1))
    inrush = sum(a * np.sin(2 * np.pi * 50 * k * t + p) for k, a, p in ((1, .5, 0), (2, 1, .4), (3, .5, 1), (4, .6, 2), (6, .35, .3), (8, .2, 1.4), (10, .12, 2)))
    y += .5 * norm(inrush * (.3 + np.exp(-t / .28)) * np.minimum(1, t / .004))                             # iron, complaining until its field settles
    fan = cum(97 * run + .5); y += .22 * norm(sum(np.sin(k * fan + k) / k ** .9 for k in (1, 2, 3, 5, 7)) * run ** 1.3) + .2 * norm(sweep(noise(r, s, 60, 6000, -5), 90 + 1500 * run ** 1.5, .9, 'lp') * run ** 1.6)
    put(y, contactor(r), 0, 1)
    flick = light_flick(r)
    for at, g in ((.09, .5), (.31, .8), (.62, .45), (1.05, .3)): put(y, norm(flick[S(r.choice((0, .13, .385))):]), at, .2 * g)
    return fade(drive(norm(y), 1.3), 0, .55)


@fx(lufs=-21, loop=True, kbps=40)
def beacon(r):
    """A lamp that stands still and a mirror that goes round it, twice a second, on nylon gears out of a toy."""
    s = 4.; n = S(s); t = T(n); y = np.zeros(n); rev = 2 * np.pi * 2 * t
    ph = np.cumsum(372 * (1 + .012 * np.sin(rev) + .007 * np.sin(2 * rev + 1) + wander(r, n, 3, .007, True))) / SR; ph *= 372 * s / ph[-1]      # whole turns of every wheel, or the loop clicks
    at = np.flatnonzero(np.diff(np.floor(ph), prepend=0)); bite = np.zeros(n)                      # one push per tooth, twelve teeth, none of them the same
    bite[at] = (1 + .5 * r.standard_normal(12)[np.arange(len(at)) % 12]) * r.normal(1, .2, len(at)) * (1 + .35 * np.sin(rev[at] + .7))
    y += .5 * norm(twice(lambda v: sg.fftconvolve(v, ring(r, [455, 790, 1340, 2280, 3600], [.012, .01, .008, .005, .003], [1, .9, .7, .5, .3]))[:len(v)], bite))
    y += .2 * norm(noise(r, n, 500, 5200, -3) * (1 + .5 * np.sin(rev + 2)) * (1 + wander(r, n, 18, .25, True)))
    y += .06 * norm(np.sin(ph * 2 * np.pi / 6) + .4 * np.sin(ph * 2 * np.pi / 3 + 1)) * (1 + wander(r, n, 5, .15, True))
    for k in range(8):                                                  # one tooth is chipped, and the mirror brushes something
        put(y, tick(r, (1200, 4300), .2, (.006, .018)), k * .5 + .12 + r.normal(0, .004), .5 * r.uniform(.5, 1), True)
        e = curve(.13, (0, 0), (.05, 1), (.13, 0)); put(y, norm(filt(noise(r, .13, 900, 6000) * e, 700)), k * .5 + .3, .16 * r.uniform(.5, 1), True)
    return y


# ── Out to disk ─────────────────────────────────────────────────────────────

def loudness(x, whole):
    """BS.1770 LUFS: of everything, or of the loudest 400 ms."""
    w = 2 * np.pi * 1682 / SR; al = np.sin(w) / 1.4142; c = np.cos(w); g = 10 ** (4 / 40); s = 2 * g ** .5 * al
    k = sg.lfilter(np.array([g * (g + 1 + (g - 1) * c + s), -2 * g * (g - 1 + (g + 1) * c), g * (g + 1 + (g - 1) * c - s)]), [g + 1 - (g - 1) * c + s, 2 * (g - 1 - (g + 1) * c), g + 1 - (g - 1) * c - s], x)
    p = filt(k, 38) ** 2
    m = p.mean() if whole else uniform_filter1d(np.pad(p, S(.4)), S(.4)).max()
    return -.691 + 10 * np.log10(m + 1e-12)


@njit(cache=True)
def _release(g, k):
    for i in range(1, len(g)):
        g[i] = min(g[i], g[i - 1] + (1 - g[i - 1]) * k)
    return g


def limit(x, top=1.):
    """Round the first 2 dB off, then look 1.5 ms ahead and duck for the rest."""
    a = np.abs(x) / top
    x = np.where(a > .8, np.sign(x) * top * (.8 + .5 * np.tanh((a - .8) / .5)), x)
    g = _release(np.minimum(1, top / np.maximum(maximum_filter1d(np.abs(x), 2 * S(.0015) + 1), 1e-9)), 1 / (.05 * SR))
    return x * uniform_filter1d(g, S(.0015))


def master(x, lufs, loop):
    x = np.asarray(x, float)
    if not loop:                                                        # nothing after the last thing you could hear
        x = fade(x[:np.flatnonzero(np.abs(x) > np.abs(x).max() * db(-66))[-1] + S(.02)], 0, .02)
    x = twice(lambda v: filt(v, 24), x) if loop else filt(x, 24)
    x = norm(x - x.mean() if loop else x)
    go = lambda k: (twice if loop else lambda f, v: f(v))(limit, x * k)
    lo, hi = 0., 5.                                                     # dB into the limiter: past that a blow goes flat
    if loudness(norm(go(1), db(-3)), loop) < lufs:
        for _ in range(7):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if loudness(norm(go(db(mid)), db(-3)), loop) < lufs else (lo, mid)
    x = norm(go(db(lo)))
    if loop:
        n = S(XF); k = np.arange(n) / n * np.pi / 2; g = 1 / (np.sin(k) + np.cos(k))    # the engine's fold gives back exactly x
        x = np.concatenate([x, x[:n]]); x[:n] *= g; x[-n:] *= g
    return x


def mp3(x, path, kbps):
    enc = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-c:a', 'libmp3lame', '-b:a', f'{kbps}k', '-compression_level', '0',
           '-map_metadata', '-1', '-id3v2_version', '0', path]
    gain, tried = db(-3.1), []
    for k in range(7):                                                  # the codec overshoots, unevenly: measure what comes back, keep the best
        if k == 6: gain = min(tried)[1]
        subprocess.run(enc, input=(x * gain).astype('<f4').tobytes(), check=True)
        off = 20 * np.log10(np.abs(decode(path)).max()) + 3.1
        if abs(off) < .1: break
        tried.append((abs(off), gain)); gain *= db(-off)


def decode(path):
    return np.frombuffer(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout, '<f4')


def render(name):
    f, v, lufs, loop, kbps = FX[name]
    r = np.random.default_rng(zlib.crc32(name.encode()))
    x = master(f(r) if v is None else f(r, v), lufs, loop)
    mp3(x, f'{OUT}/{name}.mp3', kbps)
    return name


# ── Checks ──────────────────────────────────────────────────────────────────

def blows(x):
    """When each knock of three lands."""
    top = np.abs(x).max(); at = []
    for i in np.flatnonzero(np.abs(x) > .3 * top) / SR:
        if not at or i - at[-1] > .25: at.append(i)
    return at


def check(names):
    """Raises if a file is missing, clipped or badly joined, if it is a machine that knocks, or if the folder is too big."""
    for name in names:
        _, _, lufs, loop, _ = FX[name]; path = f'{OUT}/{name}.mp3'; note = []
        x = decode(path).astype(float); peak = 20 * np.log10(np.abs(x).max()); level = loudness(x, loop); late = np.argmax(np.abs(x) > db(-80)) / SR * 1000
        assert -4 < peak < -1.5, (name, peak)
        if level < lufs - 1: note.append('as loud as it goes')
        if loop:                                                        # joined as the engine joins it, the seam must be no rougher than the rest of it
            y = fold(x, XF); step = np.abs(np.diff(np.append(y, y[0]))); b = len(y) // S(.05)
            rms = 10 * np.log10((y[:b * S(.05)].reshape(b, -1) ** 2).mean(1) + 1e-9); jump = np.abs(np.diff(np.append(rms, rms[0])))
            note.append(f'seam {jump[-1]:.1f} dB, elsewhere up to {jump[:-1].max():.1f}')
            assert step[-1] <= step[:-1].max() and jump[-1] <= 1.1 * jump[:-1].max() + .5, (name, note)
        elif late > 5: note.append(f'{late:.0f} ms late')
        if name.startswith('knock_'):
            a, b = np.diff(blows(x)); note.append(f'gaps {a * 1000:.0f} and {b * 1000:.0f} ms')
            assert .005 < abs(a / b - 1) < .12, (name, note)
        print(f"{name:18} {len(x) / SR:6.2f} s {os.path.getsize(path) / 1e3:6.1f} kB {level:6.1f} LUFS (asked {lufs}) {peak:5.1f} dBFS  {', '.join(note)}")
    total = sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) / 1e6
    print(f'{total:.2f} MB in {OUT}')
    assert total <= 9, 'over budget'


if __name__ == '__main__':
    todo = [n for n in FX if not sys.argv[1:] or any(n == a or n.startswith(a + '_') and n[len(a) + 1:].isdigit() for a in sys.argv[1:])]
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(2) as pool:
        for n in pool.map(render, todo):
            print(n, flush=True)
    check(todo)
