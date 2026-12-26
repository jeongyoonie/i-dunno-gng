"""Every spoken line. src/story/lines.js -> assets/voice/<id>.mp3 and meta.json {id: seconds}.

    python tools/voice.py [id ...]      needs numpy scipy soundfile pyworld; node ffmpeg pico2wave RHVoice-test on the path

speak() is the only thing that knows there is a speech engine. Everything after it works on plain audio: it is taken
apart (pitch, vocal tract, breath), acted, put back together, and then heard down a line, through a door or in the dark.
"""
import json, os, re, subprocess, sys, tempfile, zlib
import numpy as np, pyworld, soundfile
from scipy.ndimage import binary_opening, gaussian_filter1d, median_filter
from scipy.signal import fftconvolve, istft, resample_poly, sosfilt, stft

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f'{ROOT}/assets/voice'
R, HOP, FS = 24000, 120, 44100      # working rate, 5 ms frames, file rate
TMP = tempfile.mkdtemp()
F = np.linspace(0, R / 2, 513)


def speak(speaker, text):
    """One phrase from the engine: (mono float array, sample rate). In the text, +word leans on a word, -word throws it
    away, and word(xsampa) says how. An engine that cannot do that may ignore them."""
    wav = f'{TMP}/x.wav'
    if speaker in ('u12', 'n4'):
        plain = re.sub(r'\([^)]*\)|(?<!\w)[+-](?=\w)', '', text)
        subprocess.run(['RHVoice-test', '-p', 'alan', '-o', wav], input=plain, text=True, check=True)
    else:
        text = re.sub(r"[\w'’]+\(([^)]+)\)", r'<phoneme alphabet="xsampa" ph="\1"/>', text)
        text = re.sub(r"(?<!\w)([+-])(<[^>]+>|[\w'-]+)", lambda m: f'<pitch level="{114 if m[1] == "+" else 88}">{m[2]}</pitch>', text)
        subprocess.run(['pico2wave', '-l', 'en-GB', '-w', wav, text], check=True)
    x, sr = soundfile.read(wav)
    return x.astype(float), sr


# ── Acting ──────────────────────────────────────────────────────────────────────────────────────────────────────────────

def drift(n, seconds, rng):
    """Slow aimless wander, unit variance: nobody holds anything still."""
    return gaussian_filter1d(rng.standard_normal(n + 400), seconds * R / HOP)[200:200 + n] * np.sqrt(2 * np.sqrt(np.pi) * seconds * R / HOP)


def analyse(speaker, text):
    """Pitch in semitones (bridged over the gaps), log spectral envelope, aperiodicity, voicing: 5 ms frames."""
    x, sr = speak(speaker, text)
    x = resample_poly(x, R, sr) + np.random.default_rng(0).normal(0, 1e-5, -(-len(x) * R // sr))
    f0, t = pyworld.harvest(x, R, f0_floor=60, f0_ceil=420, frame_period=5)
    f0 = pyworld.stonemask(x, f0, t, R)
    sp, ap = np.log(pyworld.cheaptrick(x, f0, t, R)), pyworld.d4c(x, f0, t, R)
    level = np.log(np.exp(sp).mean(1)) * 4.34
    v = binary_opening((f0 > 0) & (ap[:, 30:120].mean(1) < .6) & (level > level.max() - 38), iterations=2)
    st = 12 * np.log2(np.interp(np.arange(len(f0)), np.flatnonzero(v), f0[v]) / 100) if v.any() else np.zeros(len(f0))
    st = gaussian_filter1d(median_filter(st, 7), 1.5)
    on = np.flatnonzero(level > level.max() - 42)
    s = slice(max(on[0] - 3, 0), on[-1] + 8)
    # The engines stop at 8 kHz. Air above it is what makes a voice near.
    top = np.searchsorted(F, 7300)
    sp[:, top:] = np.minimum(sp[:, top:], 0) * 0 + sp[:, top - 30:top].mean(1, keepdims=True) - np.linspace(0, 3.5, 513 - top)
    ap[:, top:] = 1
    return st[s], sp[s], ap[s], v[s], level[s] - level.max()


def act(frames, s, rng, place):
    """The performance. place: where in the line this phrase falls, 0 first .. 1 last."""
    st, sp, ap, v, level = frames
    n = len(st)
    to_end = (n - np.arange(n)) * HOP / R
    ask, last = s['ask'], place == 1
    # pace: consonants keep their length, the end of a phrase slows, pauses inside it are ours to choose
    speed = s['rate'] * (1 + .06 * drift(n, .16, rng))
    speed = np.where(v, speed, 1 - (1 - speed) * .4) * (1 - (.22 if last else .12) * np.exp(-(to_end / .16) ** 2))
    quiet = binary_opening(level < -36, iterations=8)
    edges = np.flatnonzero(np.diff(np.r_[0, quiet, 0]))
    for a, b in zip(edges[::2], edges[1::2]):
        speed[a:b] = (b - a) * HOP / R / (s['comma'] * rng.uniform(.75, 1.3))
    t = np.cumsum(1 / speed)
    k = np.interp(np.arange(int(t[-1])), t, np.arange(n))
    pick = lambda a: a[k.astype(int)] * (1 - k % 1).reshape(-1, *[1] * (a.ndim - 1)) + a[np.minimum(k.astype(int) + 1, n - 1)] * (k % 1).reshape(-1, *[1] * (a.ndim - 1))
    st, sp, ap, v, level = pick(st), pick(sp), pick(ap), pick(v.astype(float)) > .5, pick(level)
    n = len(st)
    to_end = (n - np.arange(n)) * HOP / R
    # pitch: the engine's own tune, narrowed or widened, sinking through the line; statements settle, questions lift
    st = st * s['range'] + (.5 - place) * s['sink'] + .25 * drift(n, .25, rng) + rng.normal(0, .06, n)
    st += np.exp(-(to_end / .2) ** 2) * (.8 if ask else -1.2 if last else .3)
    gain = .45 * (st - np.median(st[v] if v.any() else st)) - 2.5 * np.arange(n) / n + .5 * drift(n, .08, rng) + s['uneven'] * drift(n, .22, rng)
    # vocal tract: longer or shorter, a little sharper than the engine draws it
    sp = np.stack([np.interp(F / s['form'], F, r) for r in np.where(v[:, None], gaussian_filter1d(sp, 1.2, axis=0), sp)])
    sp += .22 * (sp - gaussian_filter1d(sp, 14, axis=1)) * v[:, None]
    ap = np.stack([np.interp(F / s['form'], F, r) for r in ap])
    ap = np.maximum(ap, s['air'] * (.35 + .65 * np.clip((F - 800) / 3500, 0, 1)))
    return st, sp + gain[:, None] * .23, ap, v


def noise(sp, rng):
    """Breath through a vocal tract: noise shaped frame by frame. There is no pitch in here to find."""
    cut, n = dict(fs=R, nperseg=384, noverlap=384 - HOP, nfft=1024), len(sp) * HOP
    S = stft(rng.standard_normal(n + 5 * HOP), **cut)[2]
    sp = np.pad(sp, ((0, S.shape[1] - len(sp)), (0, 0)), mode='edge')
    return istft(S * np.exp(.5 * sp.T), **cut)[1][:n] * 20


def whisper(sp, v, rng):
    # An open throat has no chest: what the vocal folds put under 1.5 kHz goes, the consonants stay, the first formant rises
    chest = np.interp(F, [0, 250, 450, 800, 1300, 2000, 4000, 12000], [-44, -34, -24, -14, -6, 0, 1, 0]) * .23
    hiss = np.interp(F, [0, 250, 600, 1200, 2000, 3500, 5000, 12000], [-40, -28, -12, 0, 4, 5, 1, 0]) * .23
    low = np.stack([np.interp(F, F * np.interp(F, [0, 700, 2500], [1.16, 1.12, 1.02]), r) for r in sp])
    v = gaussian_filter1d(v.astype(float), 1)[:, None]
    return noise((low + chest) * v + (sp + hiss) * (1 - v), rng)


def breath(seconds, rng, form=1., out=False, shake=.25):
    """In (brightening, cut off by the next word) or out (sinking away)."""
    n = int(seconds * R / HOP)
    u = np.linspace(0, 1, n)[:, None]
    env = np.clip(u / .4, 0, 1) ** 1.4 * np.clip((1 - u) / .16, 0, 1) if not out else np.clip(u / .15, 0, 1) * (1 - u) ** 1.7
    turn = 260 if not out else -260
    peaks = [(560, 170, -12), (1350 + turn * u, 210, 0), (2500 + turn * .6 * u, 260, -5), (3650, 420, -11), (5400, 1500, -19)]
    sp = sum(10 ** (g / 10) * np.exp(-((F / form - f) / w) ** 2) for f, w, g in peaks) + 1e-3 / (1 + (F / 4000) ** 4)
    flutter = np.exp(shake * drift(n, .028, rng))[:, None]
    return noise(np.log(sp * (env * flutter) ** 2 + 1e-12), rng) * .03


def spit(n, rate, rng):
    """Small wet clicks."""
    y = np.zeros(n + 400)
    for a in rng.integers(0, n, rng.poisson(rate * n / R)):
        t = np.arange(rng.integers(40, 160))
        y[a:a + len(t)] += rng.exponential(.3) * np.sin(2 * np.pi * rng.uniform(900, 4200) * t / R) * np.exp(-t / rng.uniform(8, 30))
    return y[:n]


def perform(speaker, text, s, rng):
    """A line of text to one bare performance at R. '...' is a long pause with a breath in it, {0.4} a pause of that length."""
    parts = re.split(r'\s*(\.\.\.|\{[\d.]+\})\s*|(?<=[.?!])\s+', text.strip())
    parts = [p for p in parts if p]
    takes, gaps = [], [0.]
    for p in parts:
        if p == '...': gaps[-1] = -rng.uniform(*s['long'])
        elif p[0] == '{': gaps[-1] = float(p[1:-1])
        else: takes.append(p); gaps.append(s['gap'] * rng.uniform(.75, 1.3))
    raw = [analyse(speaker, p) for p in takes]
    mid = np.median(np.concatenate([r[0][r[3]] for r in raw]))
    out = []
    for i, (p, r, g) in enumerate(zip(takes, raw, gaps)):
        if g < 0 or (i == 0 and s['gasp'] > rng.random()):    # breathe in, late in the pause
            b = breath(rng.uniform(.32, .6), rng, s['form']) * s['breath']
            hush = np.zeros(int(max(abs(g) - len(b) / R - .06, 0) * R))
            out += [hush, b, np.zeros(int(.05 * R))]
        else: out.append(np.zeros(int(g * R)))
        st, sp, ap, v = act((r[0] - mid, *r[1:]), {**s, 'ask': p.endswith('?')}, rng, i / max(len(takes) - 1, 1))
        y = np.zeros(len(st) * HOP)
        if s['whisper'] < 1:
            f0 = s['hz'] * 2 ** (st / 12)
            z = pyworld.synthesize(f0, np.exp(sp).copy('C'), np.clip(ap, 1e-3, 1).copy('C'), R, 5.0)[:len(y)]
            y[:len(z)] += z * (1 - s['whisper'])
        if s['whisper']: y += whisper(sp, v, rng) * s['whisper']
        out.append(y)
    return np.concatenate(out)


# ── What it is heard through ────────────────────────────────────────────────────────────────────────────────────────────

def eq(x, sr, **pts):
    """Any filter there is: eq(x, sr, _300=-6, _400=0). Decibels at frequencies, straight lines between them."""
    f, g = [int(k[1:]) for k in pts], list(pts.values())
    h = 10 ** (np.interp(np.log(np.fft.rfftfreq(len(x) + sr, 1 / sr) + 1), np.log(np.array(f) + 1), g) / 20)
    return np.fft.irfft(np.fft.rfft(x, len(x) + sr) * h, len(x) + sr)[:len(x)]


def level(x, sr, ms=12):
    return np.sqrt(gaussian_filter1d(x ** 2, ms * sr / 1000) + 1e-12)


def squash(x, sr, k, ms=12):
    """Compression: k = 0 leaves it alone, 1 irons it flat."""
    e = level(x, sr, ms)
    ref = np.percentile(e, 95)
    return x * (np.maximum(e, ref * .03) / ref) ** -k


def gsm(x):
    """A real GSM full-rate codec, out and back."""
    a = (np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()
    ff = ['ffmpeg', '-v', 'error', '-ar', '8000', '-ac', '1']
    b = subprocess.run([*ff, '-f', 's16le', '-i', '-', '-f', 'gsm', '-'], input=a, capture_output=True, check=True).stdout
    c = subprocess.run([*ff[:3], '-f', 'gsm', '-i', '-', '-f', 's16le', '-'], input=b, capture_output=True, check=True).stdout
    y = np.frombuffer(c, '<i2') / 32768
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


LINE = dict(_120=-34, _220=-14, _320=0, _900=0, _2300=3.5, _3000=2.5, _3400=-6, _3900=-54)
SOFT = dict(_100=-34, _220=-12, _380=0, _1500=0, _2600=2, _3400=-2, _4200=-14, _5400=-40)


def phone(x, rng, drive=1.6, codec=.4, hiss=1., band=LINE):
    x = squash(eq(np.pad(x, (0, R // 6)), R, **band), R, .35)
    x *= .5 / abs(x).max()
    if codec: x = (1 - codec) * x + codec * resample_poly(gsm(resample_poly(x, 1, 3)), 3, 1)[:len(x)]
    x = np.tanh(drive * x + .04) - np.tanh(.04)
    mu = np.sign(x) * np.log1p(255 * abs(x)) / np.log(256)
    x = np.sign(mu) * np.expm1(abs(np.round(mu * 127) / 127) * np.log(256)) / 255
    # the line is only there while somebody is on it
    on = level(x, R, 60)
    x += eq(rng.standard_normal(len(x)), R, _250=-30, _400=0, _1500=-4, _3300=-8, _3700=-40) * np.clip(on / np.percentile(on, 90), 0, 1) ** .3 * .0045 * hiss
    return resample_poly(eq(x, R, **{k: min(g, 0) for k, g in band.items()}), FS // 100, R // 100)


def near(x, rng, air=0.):
    """No line, no room: a mouth beside your ear."""
    x = eq(squash(x, R, .3), R, _50=-20, _110=5, _260=4, _600=-1, _1800=0, _3500=1.5, _6000=1, _9000=3, _12000=0)
    return resample_poly(x, FS // 100, R // 100)


def room(x, rng, wet=.1, seconds=.22):
    x = resample_poly(np.pad(x, (0, int(seconds * R))), FS // 100, R // 100)
    n = int(seconds * FS)
    ir = rng.standard_normal(n) * np.exp(-6 * np.arange(n) / n) * .06
    ir[(rng.uniform(.003, .035, 7) * FS).astype(int)] += rng.uniform(.3, .7, 7) * rng.choice([-1, 1], 7)
    return x + wet * eq(fftconvolve(x, ir)[:len(x)], FS, _200=-6, _600=0, _4000=-3, _9000=-18)


def radio(x, rng):
    x = resample_poly(x, 1, 3)
    x = squash(eq(x, 8000, _250=-40, _550=0, _1200=3, _2400=5, _2900=-6, _3300=-50), 8000, .5)
    x = np.clip(gsm(x / abs(x).max() * .8) * 3, -.7, .7)
    tail = lambda s: rng.standard_normal(int(s * 8000)) * .35
    x = np.r_[tail(.07), np.zeros(240), x + rng.normal(0, .012, len(x)), np.zeros(160), tail(.16) * np.linspace(1, .6, int(.16 * 8000))]
    return resample_poly(eq(x, 8000, _250=-30, _500=0, _2700=0, _3200=-30), FS, 8000)


# ── Loudness and files ──────────────────────────────────────────────────────────────────────────────────────────────────

K = [[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, .73248077421585], [1, -2, 1, 1, -1.99004745483398, .99007225036621]]


def lufs(x):
    """ITU BS.1770, gated."""
    p = np.cumsum(sosfilt(K, resample_poly(np.pad(x, 9000), 160, 147)) ** 2)
    b = (p[19200::4800] - p[:-19200:4800]) / 19200 + 1e-12
    b = b[b > 10 ** ((-70 + .691) / 10)]
    return 10 * np.log10(b[b > b.mean() / 10].mean()) - .691


def master(x, target):
    on = np.flatnonzero(level(x, FS, 2) > abs(x).max() * .004)
    x = x[max(on[0] - 60, 0):on[-1] + 1]
    x[:60] *= np.linspace(0, 1, 60)
    n = min(int(.08 * FS), len(x) // 4)
    x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    for _ in range(3):      # limiting costs a little level: go round again
        x = x * 10 ** ((target - lufs(x)) / 20)
        x = np.where(abs(x) > .6, np.sign(x) * (.6 + .19 * np.tanh((abs(x) - .6) / .19)), x)
    return x


def save(name, x):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(FS), '-ac', '1', '-i', '-', '-b:a', '48k', f'{OUT}/{name}.mp3'],
                   input=x.astype('<f4').tobytes(), check=True)


# ── Cast ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

BASE = dict(range=.95, form=1., air=.15, whisper=0, rate=1., gap=.4, comma=.2, long=(.7, 1.6), sink=1.6, uneven=.6, gasp=0, breath=.5, lufs=-20, via=phone)
CAST = {
    'op': dict(hz=160, form=.92, range=.9, rate=.9, gap=.42),
    'le': dict(hz=1, form=1.04, whisper=1, rate=.9, gap=.55, comma=.3, uneven=1.8, gasp=.7, breath=1.4, lufs=-26, via=lambda x, r: phone(x, r, 1, 0, 1.5, SOFT)),
    'of': dict(hz=80, form=.74, range=.6, rate=.74, gap=.9, comma=.4, air=.3, gasp=1, breath=1.2, lufs=-20, via=near),
    'ho': dict(hz=205, form=1.03, range=1.25, uneven=.1, sink=0, rate=1, lufs=-19),
    'ctl': dict(hz=192, form=.98, range=1, rate=1.12, gap=.2, comma=.1, lufs=-20, via=radio),
    'u12': dict(hz=104, range=.85, rate=.92, gap=.5, lufs=-20, via=room),
    'u07': dict(hz=124, form=.85, range=1.1, rate=1.05, gap=.3, lufs=-20, via=room),
    'u22': dict(hz=182, form=.96, range=1.1, rate=.95, gap=.4, lufs=-20, via=room),
    'n1': dict(hz=172, form=.95, whisper=.55, rate=.85, lufs=-26, via=near),
    'n2': dict(hz=98, form=.8, whisper=.5, rate=.9, lufs=-26, via=near),
    'n3': dict(hz=205, form=1.05, whisper=.6, rate=1, lufs=-26, via=near),
    'n4': dict(hz=118, form=1.04, whisper=.5, rate=.88, lufs=-26, via=near),
    'n5': dict(hz=150, form=.89, whisper=.65, rate=.78, lufs=-26, via=near),
}
TONES = {
    'loud': dict(hz=172, range=1.05, rate=.95, lufs=-15, via=lambda x, r: phone(x, r, 5, .5, 1.5)),
    'low': dict(hz=148, range=.75, rate=.84, air=.3, lufs=-24),
    'close': dict(hz=150, range=.75, rate=.84, air=.3, gasp=.6, breath=.7, lufs=-21, via=near),
    'dead': dict(hz=142, range=.5, rate=.76, air=.35, sink=3, gap=.8, lufs=-25),
    'beg': dict(hz=146, range=.8, rate=.68, air=.55, gasp=1, breath=.9, sink=3, gap=.8, lufs=-25, via=near),
    'mimic': dict(hz=152, range=.35, rate=.8, gap=.7, lufs=-21, via=near),
    'true': dict(hz=162, range=1.05, rate=.86, gap=.5, air=.22, lufs=-21, via=near),
    'count': dict(range=.5, rate=1.),
}
SAY = {}


def line(name, speaker, text, tone=None, say=None):
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    s = {**BASE, **CAST[speaker], **TONES.get(tone, {})}
    text = SAY.get(name, say or text)
    if tone == 'count':
        x = np.zeros(int(6.4 * R))
        for i, w in enumerate(text.split()):
            y = perform(speaker, w, s, rng)
            a = np.flatnonzero(level(y, R, 2) > abs(y).max() * .03)[0]
            y = y[a:a + int(.54 * R)]
            x[int(.56 * i * R):][:len(y)] += y
    else: x = perform(speaker, text, s, rng)
    return master(s['via'](x, rng), s['lufs'])


if __name__ == '__main__':
    js = f"import('file://{ROOT}/src/story/lines.js').then(m => console.log(JSON.stringify(m.LINES)))"
    LINES = json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)
    os.makedirs(OUT, exist_ok=True)
    meta = json.load(open(f'{OUT}/meta.json')) if os.path.exists(f'{OUT}/meta.json') else {}
    for name in sys.argv[1:] or LINES:
        x = line(name, *LINES[name][:2], **(LINES[name][2] if len(LINES[name]) > 2 else {}))
        save(name, x)
        meta[name] = round(len(x) / FS, 3)
    json.dump({k: meta[k] for k in LINES if k in meta}, open(f'{OUT}/meta.json', 'w'), indent=0)
    missing = [k for k in LINES if k not in meta or not os.path.exists(f'{OUT}/{k}.mp3')]
    assert not missing, f'no voice for {missing}'
    print(len(meta), 'lines', round(sum(meta.values())), 's')
