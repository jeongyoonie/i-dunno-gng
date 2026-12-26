"""Music and ambience for Stay on the Line → assets/audio/{amb,mus}_*.mp3. Synthesised from nothing, no samples.

    python tools/audio_music.py              # everything, then the check
    python tools/audio_music.py mus_hold     # just these, then the check on them

Loops are rendered circular: whatever rings past the end comes back in at the start. Then the first 1.5 s are
repeated after the end, so a 1.5 s *linear* cross-fade is seamless, and so is loopStart 0, loopEnd duration − 1.5.
"""
import os, re, subprocess, sys, zlib
os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
from scipy import fft, ndimage, signal

OUT = f'{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/assets/audio'
SR, LAP, TAU = 44100, 1.5, 2 * np.pi

# name: (seconds of loop, LUFS, encoder settings)
PIECES = {
    'mus_hold': (48, -18, '-b:a 64k'),
    'mus_end': (90, -20, '-q:a 6'),
    'mus_title': (64, -26, '-q:a 7'),
    'amb_flat': (50, -30, '-q:a 7'),
    'amb_corridor': (42, -30, '-q:a 7'),
    'amb_stairs': (44, -30, '-q:a 7'),
    'amb_fog': (46, -30, '-q:a 7'),
    'amb_tunnel': (41, -30, '-q:a 7'),
    'amb_carpark': (45, -30, '-q:a 7'),
    'amb_office': (40, -30, '-b:a 48k'),
    'amb_dawn': (46, -30, '-abr 1 -b:a 64k'),
    'amb_other': (40, -29, '-b:a 56k'),
    'mus_dread': (40, -28, '-b:a 48k'),
    'mus_chase': (44, -17, '-b:a 64k'),
}


# ── Toolkit ─────────────────────────────────────────────────────────────────
def db(x):
    return 10 ** (x / 20)


def rng_for(name):
    return np.random.default_rng(zlib.crc32(name.encode()))


def hz(note):
    """'Bb4' → 466.16"""
    m = re.fullmatch(r'([A-G])([b#]?)(\d)', note)
    semis = 'C.D.EF.G.A.B'.index(m[1]) + {'b': -1, '#': 1, '': 0}[m[2]] + 12 * int(m[3]) - 57
    return 440 * 2 ** (semis / 12)


def eq(x, *pts):
    """Zero-phase, circular. pts are (Hz, dB), joined by straight lines on a log-frequency axis."""
    f = np.log(np.maximum(fft.rfftfreq(x.shape[-1], 1 / SR), 1))
    g = db(np.interp(f, np.log([p[0] for p in pts]), [p[1] for p in pts]))
    return fft.irfft(fft.rfft(x) * g, x.shape[-1])


def noise(n, rng, *pts, corr=.3):
    """Endless stereo noise with that spectrum, unit RMS."""
    x = rng.standard_normal((2, n))
    x[1] = corr * x[0] + (1 - corr ** 2) ** .5 * x[1]
    x = eq(x, *pts)
    return x / x.std()


K_WEIGHT = (10, -24), (38, -6), (60, -2.2), (100, -.7), (500, 0), (1000, .7), (1500, 2), (2500, 3.4), (5000, 4)


def sit(x, lufs, top=False):
    """x as a stereo layer at that loudness: on average, or in its loudest tenth of a second."""
    x = np.atleast_2d(x) * np.ones((2, 1))
    p = (eq(x, *K_WEIGHT) ** 2).sum(0)
    return x * db(lufs + .7) / (ndimage.uniform_filter1d(p, SR // 10, mode='wrap').max() if top else p.mean()) ** .5


def drift(n, rng, rate, lo=0., hi=1.):
    """A slow random curve between lo and hi that joins up with itself."""
    x = signal.resample(rng.random(max(4, round(n / SR * rate * 2))), n)
    return lo + (hi - lo) * (x - x.min()) / np.ptp(x)


def phase(f, n):
    """Phase of an oscillator at f Hz (number or curve), nudged so that it closes on the loop."""
    f = np.broadcast_to(np.asarray(f, float), n)
    turns = f.sum() / SR
    return TAU * np.cumsum(f + (round(turns) - turns) * SR / n) / SR


def whistle(n, rng, f, width):
    """Noise squeezed into a band `width` Hz wide that follows the curve f: wind, breath, a singing wire."""
    k = max(4, round(n / SR * width))
    z = signal.resample(rng.standard_normal(k) + 1j * rng.standard_normal(k), n)
    x = (z * np.exp(1j * phase(f, n))).real
    return x / x.std()


def ring(freqs, amps, t60s, secs, rng=None):
    """Struck thing: a handful of decaying sines."""
    t = np.arange(int(secs * SR)) / SR
    freqs, amps, t60s = np.broadcast_arrays(freqs, amps, t60s)
    ph = rng.random(len(freqs)) * TAU if rng else np.zeros(len(freqs))
    return sum(a * np.exp(-6.91 * t / d) * np.sin(TAU * f * t + p) for f, a, d, p in zip(freqs, amps, t60s, ph))


def shape(secs, *pts):
    """Envelope through (seconds, value) points."""
    return np.interp(np.arange(int(secs * SR)) / SR, [p[0] for p in pts], [p[1] for p in pts])


def scatter(n, rng, k):
    """k moments spread over the loop, never evenly."""
    return (np.arange(k) + rng.uniform(.05, .95, k)) * n / SR / k


def mains(n, rng, *levels, base=100):
    """Hum: levels in dB of base, 2 × base, 3 × base…"""
    return sum(db(v) * np.sin(phase(base * (k + 1), n) + rng.random() * TAU) for k, v in enumerate(levels))


def put(buf, x, t, g=1., pan=0.):
    """Mix x in at t seconds. Past the end of buf it wraps to the start. pan −1…1."""
    x = np.atleast_2d(x) * g * np.array([[np.cos((pan + 1) * np.pi / 4)], [np.sin((pan + 1) * np.pi / 4)]]) * 2 ** .5
    n, i = buf.shape[1], int(round(t * SR)) % buf.shape[1]
    while x.shape[1]:
        k = min(n - i, x.shape[1])
        buf[:, i:i + k] += x[:, :k]
        x, i = x[:, k:], 0


def room(rng, *t60, pre=.01, spread=.04, early=10, tail=1.):
    """Stereo impulse response, unit energy: a few reflections, then noise that dies at a different rate in each
    octave. t60 are (Hz, seconds)."""
    n = int(SR * (pre + 1.1 * max(p[1] for p in t60)))
    t, f = np.arange(n) / SR, np.maximum(fft.rfftfreq(n, 1 / SR), 1)
    X, y = fft.rfft(rng.standard_normal((2, n))), np.zeros((2, n))
    for c in 62.5 * 2. ** np.arange(9):
        d = np.interp(np.log(c), np.log([p[0] for p in t60]), [p[1] for p in t60])
        y += fft.irfft(X * np.clip(1 - abs(np.log2(f / c)), 0, 1), n) * np.exp(-6.91 * t / d)
    y *= tail * (1 - np.exp(-t / (spread / 2)))
    y /= (y ** 2).sum() ** .5
    for k in range(early):
        at = spread * rng.random() ** 1.3
        put(y, eq(np.eye(1, 512)[0], (1000, 0), (6000, -9), (16000, -30)), at, rng.choice([-1, 1]) * .5 * (1 - .8 * at / spread) / early ** .5, rng.uniform(-.8, .8))
    y = np.concatenate([np.zeros((2, int(pre * SR))), y], 1)
    return y / ((y ** 2).sum() / 2) ** .5


def wet(x, ir):
    """x in that room (reverberation only), circular over the length of x."""
    n = np.shape(x)[-1]
    return fft.irfft(fft.rfft(np.atleast_2d(x)) * fft.rfft(ir[:, :n], n), n)


# ── Mix down ────────────────────────────────────────────────────────────────
def ffmpeg(args, data=None):
    return subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-y', *args.split()], input=data, capture_output=True, check=True)


def loudness(src):
    """(LUFS, true peak dBFS)"""
    log = ffmpeg(f'{src} -af ebur128=peak=true:framelog=quiet -f null -').stderr.decode()
    return tuple(float(re.findall(k + r':\s+(-?[\d.]+|-inf)', log)[-1]) for k in ('I', 'Peak'))


def master(name, x):
    """High-pass, level, limit, lap, encode."""
    _, lufs, enc = PIECES[name]
    x = np.atleast_2d(x)
    n = x.shape[1]
    f = np.maximum(fft.rfftfreq(n, 1 / SR), .01)
    x = fft.irfft(fft.rfft(x) / (1 + (28 / f) ** 8) ** .5, n)
    raw = f'-f f32le -ar {SR} -ac {len(x)} -i -'
    x, path, gain, top = x / x.std() * db(lufs), f'{OUT}/{name}.mp3', 0, -3.5
    os.makedirs(OUT, exist_ok=True)
    for _ in range(3):   # level the encoded file, not the mix: LAME has its own ideas about gain
        y = x * db(gain)
        need = np.minimum(1, db(top) / np.maximum(abs(y).max(0), 1e-9))
        y = y * ndimage.uniform_filter1d(ndimage.minimum_filter1d(need, 265, mode='wrap'), 265, mode='wrap')
        if name != 'mus_end':
            y = np.concatenate([y, y[:, :int(LAP * SR)]], 1)
        ffmpeg(f'{raw} -c:a libmp3lame {enc} -map_metadata -1 -id3v2_version 0 {path}', y.T.astype('<f4').tobytes())
        level, peak = loudness(f'-i {path}')
        gain += lufs - level; top -= max(0, peak + 3)


# ── Instruments ─────────────────────────────────────────────────────────────
def tine(f, vel, secs, rng):
    """Electric piano: a struck tine swinging in front of a magnetic pickup. Hit harder, it swings further across
    the field and the wave bends, so brightness follows touch by itself."""
    t = np.arange(int((secs + .3) * SR)) / SR
    swing = (.2 + .95 * vel) * (330 / f) ** .25 * np.exp(-6.91 * t / (9 * (220 / f) ** .5)) * (1 - np.exp(-t / .0015))
    x = swing * (np.sin(TAU * f * t) + .1 * np.sin(TAU * f * 1.0009 * t + 1))
    x += .022 * vel * np.exp(-6.91 * t / .4) * np.sin(TAU * 6.27 * f * t)
    flux = 1 / (1 + (x + .42) ** 2)
    y = np.diff(flux, prepend=flux[0]) * SR / (TAU * f)
    k = int(.03 * SR)
    y[:k] += .05 * vel * signal.lfilter([.06], [1, -.94], rng.standard_normal(k)) * np.hanning(k)
    return y * np.where(t < secs, 1, np.exp(-(t - secs) / .045))


def vibe(f, vel, secs, rng):
    """Vibraphone, soft mallets. Only the resonator, so only the fundamental, gets the motor's tremolo."""
    t = np.arange(int((secs + .4) * SR)) / SR
    y = np.exp(-6.91 * t / 5) * np.sin(TAU * f * t) * (1 - .22 * (1 - np.cos(TAU * 5.1 * t + rng.random() * 6)))
    y += .28 * vel * np.exp(-6.91 * t / .8) * np.sin(TAU * 4 * f * t) + .1 * vel ** 2 * np.exp(-6.91 * t / .15) * np.sin(TAU * 10.1 * f * t)
    return .5 * vel * y * (1 - np.exp(-t / .0015)) * np.where(t < secs, 1, np.exp(-(t - secs) / .1))


def bass(f, vel, secs, rng):
    """Round, flat-wound, plucked a fifth of the way along."""
    k = np.arange(1, 13)
    y = ring(f * k, np.sin(k * np.pi / 5) / k ** 1.7, 3.2 / (1 + .35 * (k - 1)), secs + .2)
    t = np.arange(len(y)) / SR
    return .7 * vel * np.tanh(1.6 * y) * (1 - np.exp(-t / .004)) * np.where(t < secs, 1, np.exp(-(t - secs) / .05))


def felt(f, vel, secs, rng):
    """An upright with the practice felt down. Stiff strings (partials run sharp), three to a note and not quite
    agreeing, each falling fast and then slowly; the hammer is a soft low-pass that opens with touch, and you
    hear the key land."""
    m = 69 + 12 * np.log2(f / 440)
    t = np.arange(int((secs + 1.2) * SR)) / SR
    stiff = np.exp(.0926 * m - 13.64) + np.exp(-.0847 * m - 5.82)
    fall = 9 * 2 ** (-(m - 45) / 20)
    y = np.zeros((2, len(t)))
    damp = np.where(t < secs, 1, np.exp(-(t - secs) / .09))
    for k in range(1, int(min(24, 5000 / f)) + 1):
        fk = k * f * (1 + stiff * k * k) ** .5
        amp = (abs(np.sin(k * np.pi * .118)) / (k * np.pi * .118)) ** .8 * np.exp(-fk / (420 + 1500 * vel ** 1.3 + .45 * f))
        if amp < 1e-4:
            break
        d = fall / (1 + .22 * (k - 1) + (fk / 2600) ** 2)
        for cents, share, slow in ((-.7, .5, 1), (.25, .4, 1.15), (.9, .16, 3.4)):
            wave = share * amp * np.exp(-6.91 * t / (d * slow)) * np.sin(TAU * fk * 2 ** ((cents + rng.normal(0, .15)) / 1200) * t + rng.normal(0, .5))
            y += wave * (1 + rng.uniform(-.3, .3, (2, 1)))
    y *= (1 - np.exp(-t / (.0028 + .003 * (1 - vel)))) ** 2 * damp
    k = int(.16 * SR)
    thud = ring([72, 104, 171, 263], [1, .8, .5, .25], [.16, .12, .07, .05], .16, rng) * shape(.16, (0, 0), (.004, 1))
    rustle = noise(k, rng, (80, -20), (300, 0), (900, -3), (2500, -18), (8000, -40))[0] * shape(.16, (0, 0), (.005, 1), (.03, .25), (.16, 0))
    y[:, :k] += (.05 * thud + .02 * rustle) * (.4 + vel)
    return y * vel ** 1.2 * min(1, (f / 300) ** .45)


def brush(rng, secs, *env):
    """Wire on calfskin."""
    x = noise(int(secs * SR), rng, (200, -30), (900, -9), (2500, 0), (6000, -2), (12000, -14))[0]
    return x * shape(secs, *env)


# ── Small sounds in real places ─────────────────────────────────────────────
def bubble(r, rng, pop=.1):
    """One bubble of radius r metres reaching the surface (van den Doel's model). It is most of the sound of water."""
    d = .13 / r + .0072 * r ** -1.5
    t = np.arange(int(min(.3, 6 / d) * SR)) / SR
    return np.sin(TAU * 3 / r * (1 + pop * d * t / 2) * t) * np.exp(-d * t)


def drip(rng, r=.0016, splash=1.):
    """A drop into a puddle: the spat of the impact, then the bubbles it traps."""
    x = np.zeros((2, int(.35 * SR)))
    k = int(.03 * SR)
    put(x, eq(rng.standard_normal(k) * np.exp(-np.arange(k) / (.0025 * SR)), (300, -20), (1500, -3), (3500, 0), (7000, -5), (14000, -16)), 0, splash * .35)
    put(x, bubble(r, rng, .2), rng.uniform(.005, .012))
    for _ in range(rng.integers(1, 5)):
        put(x, bubble(r * rng.uniform(.45, 1.5), rng, .2), rng.uniform(.004, .07), rng.uniform(.15, .6))
    return x[0]


def passing(n, rng, at, *pts):
    """A car going by at `at` seconds, on a road that sounds like pts."""
    d = (np.arange(n) / SR - at + n / SR / 2) % (n / SR) - n / SR / 2
    wide = rng.uniform(1.6, 3)
    pan = np.tanh(d / wide) * rng.choice([-.7, .7])
    car = noise(n, rng, *pts, corr=.95) / (1 + (d / wide) ** 2)
    return rng.uniform(.4, 1) * car * np.stack([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)])


def creak(rng, secs, slow, fast, modes, t60=.06):
    """Stick and slip: a run of tiny jerks, quicker then slower, each one ringing whatever is creaking."""
    x = np.zeros((2, int((secs + .3) * SR)))
    hit = ring(modes, 1 / np.arange(1, len(modes) + 1) ** .7, t60, t60 * 1.5, rng)
    t = 0.
    while t < secs:
        u = t / secs
        put(x, hit, t, np.sin(np.pi * u) ** .7 * rng.uniform(.4, 1))
        t += rng.uniform(.75, 1.25) / (slow + (fast - slow) * np.sin(np.pi * u ** .7))
    return x[0]


# ── The hold tune ───────────────────────────────────────────────────────────
# F major, 3/4, 90 to the minute: a bar is exactly two seconds. One row a bar: the melody, the bass on one and
# three, the left hand on two and on three. It was written to words that nobody in the game ever sings:
#   Stay on the line now, just for a while.   Stay on the line now, let's hear that smile.
#   Someone, someone, soon will answer.       Someone, someone, knows you're there.
# The last time round, the leap on "line" falls a semitone short (Db for D, B flat minor for major).
TUNE = [
    ('A4:1.5 G4:.5 F4:1',   'F2 C3',   'A3 C4 E4',   'A3 C4 D4'),    # Fmaj7 F6     Stay on the
    ('D5:2 C5:1',           'Bb2 F2',  'A3 D4 F4',   'A3 D4 F4'),    # Bbmaj7       line now,
    ('Bb4:1.5 A4:.5 G4:1',  'G2 D3',   'Bb3 D4 F4',  'Bb3 D4 F4'),   # Gm7          just for a
    ('C5:3',                'C3 G2',   'Bb3 D4 F4',  'Bb3 D4 E4'),   # C9sus C9     while.
    ('A4:1.5 G4:.5 F4:1',   'A2 F2',   'A3 C4 E4',   'A3 C4 D4'),    # Fmaj7/A F6   Stay on the
    ('D5:2 C5:1',           'Bb2 Bb2', 'A3 D4 F4',   'G3 Db4 F4'),   # Bbmaj7 Bbm6  line now,
    ('Bb4:1.5 A4:.5 G4:1',  'C3 C3',   'G3 C4 F4',   'G3 C4 E4'),    # C7sus C7     let's hear that
    ('F4:3',                'F2 A2',   'A3 C4 D4',   'A3 C4 Eb4'),   # F6 F7        smile.
    ('F5:2 D5:1',           'Bb2 F2',  'A3 C4 D4',   'A3 C4 D4'),    # Bbmaj9       Someone,
    ('E5:2 C5:1',           'A2 E2',   'G3 C4 E4',   'G3 C4 E4'),    # Am7          someone,
    ('Eb5:2 C5:1',          'D3 A2',   'F#3 C4 Eb4', 'F#3 C4 Eb4'),  # D7b9         soon will
    ('D5:2 Bb4:1',          'G2 D3',   'F3 Bb3 D4',  'F3 Bb3 D4'),   # Gm7          answer.
    ('Db5:2 Bb4:1',         'Bb2 F2',  'G3 Bb3 Db4', 'G3 Bb3 Db4'),  # Bbm6         Someone,
    ('C5:2 A4:1',           'C3 A2',   'F3 A3 C4',   'F3 A3 C4'),    # F/C          someone,
    ('B4:2 G4:1',           'G2 B2',   'F3 A3 D4',   'F3 A3 D4'),    # G9           knows you're
    ('C5:3',                'C3 G2',   'F3 Bb3 D4',  'E3 Bb3 D4'),   # C9sus C9     there.
    ('A4:1.5 G4:.5 F4:1',   'F2 C3',   'E3 A3 C4',   'F3 A3 C4'),    # Fmaj7 F      Stay on the
    ('D5:2 C5:1',           'Bb2 F2',  'F3 A3 D4',   'F3 A3 D4'),    # Bbmaj7       line now,
    ('Bb4:1.5 A4:.5 G4:1',  'G2 D3',   'F3 Bb3 D4',  'F3 Bb3 D4'),   # Gm7          just for a
    ('C5:3',                'C3 C3',   'F3 Bb3 D4',  'E3 Bb3 D4'),   # C9sus C9     while.
    ('A4:1.5 G4:.5 F4:1',   'D3 A2',   'F3 A3 C4',   'F3 A3 C4'),    # Dm7          Stay on the
    ('Db5:2 C5:1',          'Bb2 F2',  'G3 Db4 F4',  'G3 Db4 F4'),   # Bbm6         line now,
    ('Bb4:1.5 A4:.5 G4:1',  'C3 C3',   'G3 C4 F4',   'G3 C4 E4'),    # C7sus C7     let's hear that
    ('F4:3',                'F2 C3',   'A3 C4 D4',   'A3 C4 D4'),    # F6           smile.
]
# Where the vibraphone answers: bar → notes. In bars 10, 12 and 14 it has the tune to itself.
CHIME = {4: 'r:1 F5:1 E5:1', 8: 'r:1 C6:1 A5:1', 16: 'r:1 F5:1 G5:1', 20: 'r:1 F5:1 E5:1', 24: 'r:1 C6:1 A5:1'}
BAR = 2.


def notes(line):
    """'A4:1.5 r:1' → (note, start beat, beats)"""
    beat = 0
    for word in line.split():
        name, length = word.split(':')
        if name != 'r':
            yield name, beat, float(length)
        beat += float(length)


def waltz(bars, rng):
    """The clean band, as recorded: rows of TUNE (numbered from 1) → stereo, circular."""
    n, beat = int(len(bars) * BAR * SR), BAR / 3
    keys, mallets, low, kit = np.zeros((4, 2, n))
    for i, b in enumerate(bars):
        melody, roots, two, three = TUNE[b - 1]
        # A waltz leans: two comes early, three is almost on time, and off-beats are lazy.
        at = lambda x: i * BAR + (x + {1: -.035, 1.5: .05, 2: -.01}.get(x, 0)) * beat + rng.normal(0, .005)
        for name, start, length in notes(melody):
            loud = np.clip(.62 + .16 * (name in ('D5', 'Db5', 'F5')) - .1 * (length < 1) + rng.normal(0, .04), .2, 1)
            if b in (10, 12, 14):
                put(mallets, vibe(hz(name), loud, length * beat * 1.1, rng), at(start), 1.1, .25)
            else:
                put(keys, tine(hz(name), loud, length * beat * .98, rng), at(start), 1, .08)
            if b >= 17:
                put(mallets, vibe(2 * hz(name), .4 * loud, length * beat, rng), at(start) + .012, .8, .25)
        for name, start, length in notes(CHIME.get(b, '')):
            put(mallets, vibe(hz(name), .5 + .05 * rng.random(), length * beat * 1.8, rng), at(start), 1, .3)
        # The left hand holds what the two chords share and moves only the voices that move.
        two, three = two.split(), three.split()
        for name in two:
            put(keys, tine(hz(name), .36 + rng.normal(0, .03), beat * (1.9 if name in three else 1), rng), at(1) + rng.uniform(0, .01), .42, -.12)
        for name in [x for x in three if x not in two] or three[1:]:
            put(keys, tine(hz(name), .2 + rng.normal(0, .02), beat * .85, rng), at(2) + rng.uniform(0, .01), .42, -.12)
        root, step = roots.split()
        put(low, bass(hz(root), .85 + rng.normal(0, .04), beat * 1.9, rng), at(0))
        put(low, bass(hz(step), .6 + rng.normal(0, .04), beat * .85, rng), at(2))
        put(kit, ring([52, 88], [1, .3], [.35, .12], .5) * shape(.5, (0, 0), (.006, 1)), at(0), .35)
        put(kit, brush(rng, .9, (0, 0), (.35, .5), (.6, .25), (.9, 0)), at(0), .05, -.2)
        put(kit, brush(rng, .25, (0, 0), (.006, 1), (.05, .35), (.25, 0)), at(1), .16 + .02 * rng.random(), .15)
        put(kit, brush(rng, .25, (0, 0), (.006, 1), (.04, .3), (.25, 0)), at(2), .11 + .02 * rng.random(), .15)
    trem = 1 - .16 * (1 + np.sin(phase(5.4, n)))
    keys *= trem
    keys += .4 * np.roll(wow(keys, (.7, .004)), 480, 1)   # the chorus pedal
    dry = keys + .8 * mallets + .75 * low + kit
    return dry + .22 * wet(eq(keys + mallets + .5 * kit, (150, -20), (400, 0), (6000, 0), (12000, -20)), room(rng, (100, 1.1), (1000, 1.3), (6000, .6), pre=.02))


def wow(x, *wobbles):
    """Tape speed error. wobbles are (Hz, peak fraction of speed)."""
    n = x.shape[-1]
    t = np.arange(n, dtype=float)
    for k, (f, depth) in enumerate(wobbles):
        f = max(1, round(f * n / SR)) * SR / n
        t += depth / (TAU * f) * SR * np.sin(TAU * f * np.arange(n) / SR + 2.4 * k)
    return np.stack([ndimage.map_coordinates(c, [t], order=3, mode='grid-wrap') for c in np.atleast_2d(x)])


LINE = (100, -60), (220, -24), (300, -4), (420, 0), (1000, 0), (2400, 3), (3200, 0), (3500, -22), (3900, -70)


def telephone(x, drive=1.2):
    """Down the line: a hot input, 300–3400 Hz, 8 kHz sampling and the real A-law curve at 8 bits. Mono in, mono out."""
    x = eq(x, *LINE)
    x = np.tanh(drive * x / abs(x).max())
    y = signal.resample(x, round(len(x) * 8000 / SR)) * .8
    A = 87.6
    c = np.sign(y) * np.where(abs(y) < 1 / A, A * abs(y), 1 + np.log(np.maximum(A * abs(y), 1))) / (1 + np.log(A))
    c = (np.floor(c * 128) + .5) / 128
    y = np.sign(c) * np.where(abs(c) < 1 / (1 + np.log(A)), abs(c) * (1 + np.log(A)), np.exp(abs(c) * (1 + np.log(A)) - 1)) / A
    return eq(signal.resample(y, len(x)), *LINE)


# ── Pieces ──────────────────────────────────────────────────────────────────
def mus_hold(n, rng):
    x = waltz(range(1, 25), rng).mean(0)
    x = telephone(wow(x, (.55, .0035), (1.3, .0012), (7.3, .0005))[0])
    return x / x.std() + .012 * noise(n, rng, *LINE)[0]


# The same tune, three years later. Seconds in the bar, touch, right hand, then the voices of the left. One hand
# alone; then a fall to D flat where home should be; "someone, someone" over a C that never stops tolling; and at
# last the leap reaches D natural, and it goes home.
END = [
    (3.7, .34, 'A4:1.5 G4:.5 F4:1'),
    (3.8, .38, 'D5:2 C5:1'),
    (3.6, .34, 'Bb4:1.5 A4:.5 G4:1'),
    (4.6, .32, 'C5:3'),
    (3.6, .36, 'A4:1.5 G4:.5 F4:1',  'D3:3',  'r:1 A3:2'),
    (3.9, .44, 'Db5:2 C5:1',         'Bb2:3', 'r:1 F3:2'),
    (3.7, .38, 'Bb4:1.5 A4:.5 G4:1', 'C3:3',  'r:1 G3:1 E3:1'),
    (4.8, .33, 'F4:3',               'Db3:3', 'r:1 Ab3:2', 'r:2 C4:1'),
    (3.2, .40, 'F5:2 D5:1',          'C3:3',  'r:1 Bb3:2'),
    (3.2, .38, 'E5:2 C5:1',          'C3:3',  'r:1 A3:2'),
    (3.2, .43, 'Eb5:2 C5:1',         'C3:3',  'r:1 A3:2', 'r:2 F#3:1'),
    (3.4, .42, 'D5:2 Bb4:1',         'C3:3',  'r:1 G3:2'),
    (3.5, .50, 'Db5:2 Bb4:1',        'C3:3',  'r:1 G3:2', 'C2:3'),
    (3.6, .46, 'C5:2 A4:1',          'C3:3',  'r:1 F3:2'),
    (3.9, .40, 'B4:2 G4:1',          'C3:3',  'r:1 F3:2'),
    (5.3, .33, 'C5:3',               'C2:3',  'r:1 F3:1 E3:1', 'r:1 Bb3:2'),
    (4.0, .30, 'A4:1.5 G4:.5 F4:1',  'F2:3',  'r:1 C3:2', 'r:2 A3:1'),
    (4.4, .36, 'D5:2 C5:1',          'Bb2:3', 'r:1 F3:2', 'r:2 A3:1'),
    (5.4, .30, 'Bb4:1.5 A4:.5 G4:1', 'C3:3',  'r:1 F3:1 E3:1'),
    (6.0, .30, 'F4:3',               'F2:3',  'r:.12 C3:2', 'r:.2 A3:2', 'r:1.9 C6:1 A5:1'),
]


def mus_end(n, rng):
    out = np.zeros((2, n + 8 * SR))
    # With the pedal down every other string in the piano answers, very quietly.
    strings = 440 * 2 ** ((np.arange(29, 97) - 69) / 12) * np.array([[1], [2.001], [3.003]])
    strings = strings[strings < 3000]
    halo = np.stack([ring(strings, (110 / strings) ** .7, 5 * (110 / strings) ** .35, 5, rng) for _ in 'lr'])
    halo /= (halo ** 2).sum(1, keepdims=True) ** .5
    t = 0
    for bar, (secs, touch, right, *left) in enumerate(END):
        last = bar == len(END) - 1
        hold = n / SR - t + 6 if last else secs + .16
        here = np.zeros((2, int((hold + 1.4) * SR)))
        for v, voice in enumerate((right, *left)):
            for name, start, length in notes(voice):
                # The leap hangs back for a moment, the short note is thrown away, the hands never quite land together.
                late = .09 * (v == 0 and name in ('D5', 'Db5')) + (.02 if v == 0 else 0) + max(0, rng.normal(.01, .012))
                loud = touch * (1 if v == 0 else .62) * (.8 if length < 1 else 1) * (.93 if v == 0 and start >= 2 else 1) * (.62 if hz(name) > 800 else 1) + rng.normal(0, .012)
                when = start * secs / 3 * (1 + .03 * (start > 0)) + late
                put(here, felt(hz(name), loud, hold - when, rng), when, 1, np.clip(np.log2(hz(name) / 330) * .16, -.35, .35))
        gone = np.minimum(1, np.exp(-(np.arange(here.shape[1]) / SR - hold) / .14))
        put(out, here + .014 * wet(here, halo) * gone, t)
        t += secs
    # A small soundboard: woody modes, and not much of anything below a hundred.
    f = rng.uniform(4.6, 7.9, 90)
    board = np.stack([ring(np.exp(f), rng.normal(0, 1, 90), .3 * np.exp(-(f - 4.6) / 2.2), .3, rng) for _ in 'lr'])
    out = eq(out[:, :n], (40, -24), (65, -11), (90, -5), (130, 0), (3000, 0), (9000, -12))
    out += .3 * wet(out, board / (board ** 2).sum(1, keepdims=True) ** .5)
    out += .2 * wet(out, room(rng, (125, 1.7), (500, 1.6), (2000, 1.1), (7000, .5), pre=.014, spread=.03))
    out += out.std() * db(-46) * noise(n, rng, (40, -6), (120, 0), (600, -8), (3000, -20), (12000, -30))
    return out * shape(n / SR, (0, 1), (n / SR - 5, 1), (n / SR - .1, 0))


def mus_title(n, rng):
    """Half speed on the tape machine (so an octave down), several walls away, under the hum of whatever is still on."""
    x = signal.resample(waltz([*range(1, 9), *range(17, 25)], rng), n, axis=1)
    x = eq(wow(x, (.23, .005), (.61, .002)), (30, -8), (60, 0), (130, 0), (230, -5), (420, -19), (800, -40), (2000, -70))
    x = .5 * x + wet(x, room(rng, (60, 2.2), (250, 1.6), (1000, .5), pre=.03, spread=.08))
    x *= drift(n, rng, .06, .55, 1)
    hum = mains(n, rng, 0, -4, -11, -17, -16, -24, -22, -34, -30, -40, base=50)
    return x / x.std() + .5 * hum * drift(n, rng, .1, .8, 1) + .12 * noise(n, rng, (30, -6), (90, 0), (300, -14), (2000, -34), (9000, -56))


def amb_flat(n, rng):
    """Flat 94: a fridge that cycles, pipes, a window that never fitted."""
    small = room(rng, (125, .55), (500, .42), (4000, .22), pre=.003, spread=.012)
    t = np.arange(n) / SR
    on, off = 15.3, 45.1
    run = np.where(t < on, 0, np.where(t < off, 1 - np.exp(-(t - on) / .13), np.exp(-(t - off) / .16)))
    turn = phase(48.6 * run, n)
    motor = sum(db(v) * np.sin((k + 1) * turn + k * k) for k, v in enumerate((-7, 0, -7, -5, -12, -9, -14, -12, -19, -17, -22, -21, -26, -25))) * run ** 1.5
    motor += .7 * mains(n, rng, 0, -6, -10, -13, -20, -18, -26, -25) * run
    motor += .3 * noise(n, rng, (120, -20), (300, 0), (900, -2), (2500, -14), (8000, -40))[0] * run * (1 + .5 * np.sin(turn))
    motor *= 1 + .5 * np.exp(-((t - on - .25) / .2) ** 2)
    fridge = np.stack([motor, motor])
    for at, g in ((off + .06, 1), (off + .17, .7), (off + .31, .45), (off + .49, .22)):   # it rocks on its springs
        put(fridge, ring([54, 87, 148, 263], [1, .9, .7, .4], [.2, .16, .1, .06], .25, rng), at, 1.6 * g)
        put(fridge, ring([2310, 3720, 5170], [1, .6, .3], [.12, .08, .05], .15, rng), at + rng.uniform(.01, .04), .5 * g)
    put(fridge, ring([410, 960, 2100], [1, .7, .4], .03, .05, rng), on - .05, 1.5)
    fridge = eq(fridge, (40, -3), (80, 0), (250, -1), (700, -7), (2500, -18), (8000, -36)) * np.array([[.75], [1.2]])
    pipes = np.zeros((2, n))
    for start, k in ((4.2, 9), (29.5, 6)):
        body, at, gap = np.array([612, 1370, 2240, 3380]) * rng.uniform(.9, 1.1), start, .22
        for _ in range(k):    # copper cooling down: ticks, further and further apart
            put(pipes, ring(body * rng.normal(1, .01, 4), [1, .6, .3, .15], [.06, .045, .03, .02], .08, rng), at, rng.uniform(.25, 1), -.5)
            at += gap * rng.uniform(.6, 1.5)
            gap *= 1.32
    tap = noise(n, rng, (150, -30), (320, -4), (480, 3), (700, -6), (1150, 2), (1700, -9), (4000, -24), (9000, -50), corr=.9)
    tap *= np.interp(t, (17, 18.1, 24.6, 25.2), (0, 1, .85, 0))    # somebody upstairs, still up
    gust = drift(n, rng, .12) ** 1.6 * drift(n, rng, .5, .7, 1)
    gale = np.maximum(0, gust - .4) ** 1.5
    whine = sum(np.array([[1], [.4]]) * g * whistle(n, rng, at * (.8 + .5 * gust) * drift(n, rng, .7, .97, 1.03), at / 9) for at, g in ((415, 1), (655, .6), (1240, .3)))
    sash = np.zeros((2, n))
    for at in np.flatnonzero((gust[1:-1] > gust[:-2]) & (gust[1:-1] > gust[2:]) & (gust[1:-1] > .45)) / SR:
        for _ in range(rng.integers(3, 8)):
            put(sash, ring([190, 330, 720, 1150], [1, .8, .4, .2], [.05, .04, .025, .02], .07, rng), at + rng.exponential(.3), rng.random(), -.6)
    near = sit(fridge, -34) + sit(pipes, -33, top=True) + sit(tap, -34, top=True) + sit(sash, -34, top=True) + sit(whine * gale, -35, top=True)
    return near + .6 * wet(near, small) + sit(noise(n, rng, (30, -8), (55, 0), (150, -10), (400, -24), (1500, -42), (6000, -64)), -41) \
        + sit(noise(n, rng, (30, -4), (70, 0), (200, -8), (600, -14), (2000, -26), (7000, -46)) * gust, -40)


def amb_corridor(n, rng):
    """Ninth floor: tired strip lights, a vent, a building shifting its weight, cables moving in the lift shaft."""
    hall = room(rng, (125, 1.6), (500, 1.4), (2000, 1.), (8000, .5), pre=.006, spread=.06, early=16)
    light = np.zeros((2, n))
    for pan, bright, g in ((-.6, -6, .8), (.15, -9, 1), (.75, -16, .7)):
        strike = np.zeros(n)    # the gas re-lights a hundred times a second
        strike[(np.arange(int(n / SR * 100)) * SR / 100 + rng.uniform(0, 400)).astype(int) % n] = 1
        strike *= 1 + .25 * np.sign(np.sin(phase(50, n)))
        buzz = eq(strike, (80, -40), (900, -10), (1300, 0), (1900, -9), (2900, -6), (3600, -18), (5200, -20), (9000, -40))
        put(light, mains(n, rng, 0, -5, -9, -11, -18, -15, -24, -22, -30, -28) + 18 * db(bright) * buzz * drift(n, rng, .8, .5, 1) ** 2, 0, g, pan)
    vent = noise(n, rng, (30, -10), (60, -2), (120, 0), (240, -3), (420, -9), (1200, -25), (4000, -46), (12000, -70)) * drift(n, rng, .15, .85, 1)
    vent += .3 * whistle(n, rng, 117.4, .8) * np.array([[.8], [1.1]])
    far = np.zeros((2, n))
    for at in scatter(n, rng, 3):
        put(far, creak(rng, rng.uniform(.5, 1.3), 9, 34, np.array([170, 288, 455, 790, 1230]) * rng.uniform(.85, 1.15)), at, .12 * rng.uniform(.4, 1), rng.uniform(-.7, .7))
    for at in scatter(n, rng, 4):
        put(far, ring([58, 97, 151, 262], [1, .9, .6, .25], [.3, .25, .15, .1], .4, rng) * shape(.4, (0, 0), (.004, 1)), at, .3 * rng.uniform(.3, 1), rng.uniform(-.6, .6))
    # A struck cable: the high end of the knock runs ahead of the low, so it arrives as a falling chirp.
    cable = np.zeros((2, 4 * SR))
    for k in range(5):
        t = np.arange(int(.5 * SR)) / SR + .004
        put(cable, np.sin(TAU * np.cumsum(90 + 22 * (k + 1) / t) / SR) * np.exp(-t * 9) * (1 - np.exp(-t * 60)), .31 * k ** 1.05, .5 ** k)
    put(cable, ring([83.2, 83.9, 166.1, 251, 338.5, 510], [1, .8, .7, .4, .4, .2], [3.4, 3, 2.6, 2, 1.5, 1], 3.6, rng), 0, .35)
    for at in scatter(n, rng, 2):
        put(far, eq(cable, (60, -4), (150, 0), (600, -4), (1100, -16), (4000, -44)), at, .25 * rng.uniform(.5, 1), .55)
    far = eq(far, (80, 0), (900, -4), (4000, -26))
    return sit((light + .5 * wet(light, hall)) * drift(n, rng, 1.5, .8, 1), -37) + sit(vent, -34) + sit(.4 * far + wet(far, hall), -27, top=True)


def amb_stairs(n, rng):
    """Nine storeys of concrete with a column of air standing in it."""
    shaft = room(rng, (60, 5), (250, 4.6), (1000, 3.4), (4000, 1.5), (10000, .7), pre=.02, spread=.12, early=18)
    air = 0
    for f, g in ((34.2, .5), (46.8, .8), (57.9, 1), (71.3, .8), (93.1, .7), (117.6, .55), (139.4, .5), (186, .3), (233, .2)):
        air = air + g * np.stack([whistle(n, rng, f, f / 26) for _ in 'lr']) * drift(n, rng, .13, .2, 1)
    vent = drift(n, rng, .09) ** 2
    howl = wet(np.stack([whistle(n, rng, f * (.9 + .16 * vent), f / 8) for f in (212, 318)]) * vent, shaft)
    drops = np.zeros((2, n))
    for r, k, g, pan in ((.0019, 6, 1, -.3), (.0013, 4, .6, .5), (.0031, 3, .8, .1)):
        for at in scatter(n, rng, k):
            put(drops, drip(rng, r * rng.normal(1, .05)), at, g * rng.uniform(.25, 1), pan)
    for at in scatter(n, rng, 2):   # a rail, somewhere, takes or loses a hand
        put(drops, ring([212, 587, 1149, 1897], [1, .7, .3, .1], [1.6, 1.1, .6, .3], 1.8, rng) * shape(1.8, (0, 0), (.01, 1)), at, .07 * rng.uniform(.5, 1), rng.uniform(-.5, .5))
    drops = .12 * drops + 1.2 * wet(eq(drops, (100, 0), (2000, 0), (7000, -8)), shaft)
    return sit(air, -33) + sit(howl, -41) + sit(drops, -25, top=True) + sit(noise(n, rng, (30, -6), (60, 0), (140, -6), (400, -18), (1200, -30), (4000, -50), (10000, -70)), -40)


def amb_fog(n, rng):
    """Outside, 03:10. The road is a mile off and the fog has eaten the top of everything."""
    t = np.arange(n) / SR
    road = noise(n, rng, (30, -10), (70, -1), (130, 0), (300, -5), (650, -13), (1200, -28), (3000, -54), (9000, -80)) * drift(n, rng, .1, .6, 1)
    cars = 0
    for at in scatter(n, rng, 4):   # one at a time
        cars = cars + passing(n, rng, at, (50, -10), (110, -3), (400, 0), (750, -3), (1300, -17), (3000, -46))
    wind = drift(n, rng, .14, .1, 1) * drift(n, rng, .6, .75, 1)
    rumble = noise(n, rng, (30, 0), (60, 0), (160, -14), (500, -28), (2000, -50), corr=.1) * wind ** 1.5
    wires, pole, wetness = np.zeros((3, 2, n))
    for f, pan in ((231, -.7), (287, .5), (344, -.2), (468, .8), (590, -.5)):
        put(wires, whistle(n, rng, f * (.72 + .4 * wind) * drift(n, rng, .4, .985, 1.015), 4) * drift(n, rng, .3) * wind ** 2.5, 0, (231 / f) ** .4, pan)
    for at in np.sort(rng.uniform(0, n / SR, 44)):
        if wind[int(at * SR)] > rng.uniform(.3, 1):    # the halyard only knocks when the wind gets up
            put(pole, ring(np.array([318, 877, 1163, 1710, 2489, 3130, 3930, 5710]) * rng.normal(1, .002, 8), [.4, .5, 1, .6, .8, .5, .5, .3] * rng.uniform(.3, 1, 8), [.4, .3, .45, .25, .25, .15, .15, .08], .5, rng), at, rng.uniform(.15, 1), .45)
    pole = eq(pole, (200, -6), (1000, 0), (2500, -8), (5000, -24))
    pole += .5 * np.roll(eq(pole, (300, 0), (1200, -4), (3000, -26)), int(.43 * SR), 1)[::-1]    # and again off the tower
    for at in rng.uniform(0, n / SR, 34):
        put(wetness, eq(drip(rng, rng.uniform(.0014, .0036), 4), (400, 0), (3000, -10)), at, rng.random() ** 2, rng.uniform(-.9, .9))
    return sit(road, -35) + sit(cars, -30, top=True) + sit(rumble, -39) + sit(wires, -34, top=True) + sit(pole, -30, top=True) + sit(wetness, -34, top=True)


def amb_tunnel(n, rng):
    """The underpass. Two and a half metres square, forty long, so it hums at 69 and 82 Hz all by itself."""
    tube = room(rng, (70, 3.4), (250, 2.7), (1000, 2.2), (4000, 1.2), (10000, .5), pre=.007, spread=.09, early=20)
    air = 0
    for f, g in ((61.8, .35), (68.6, 1), (81.7, .9), (89.6, .4), (137.2, .3), (163.4, .22)):
        air = air + g * np.stack([whistle(n, rng, f, f / 40) for _ in 'lr']) * drift(n, rng, .16, .3, 1)
    water, drops = np.zeros((2, 2, n))
    for at in rng.uniform(0, n / SR, int(n / SR * 170)):    # a gutter with a finger's depth in it
        r = np.exp(rng.uniform(np.log(.0006), np.log(.0036)))
        put(water, bubble(r, rng, .1 * (rng.random() < .4)), at, rng.random() ** 3 * (r / .002) ** .7, rng.uniform(.1, .9))
    water *= drift(n, rng, .5, .4, 1)
    for r, gap, g, pan in ((.0021, 3.4, 1, -.45), (.0015, 5.9, .7, .2), (.0034, 9.7, .9, -.1)):
        at = rng.uniform(0, gap)
        while at < n / SR - gap * .4:    # each leak has its own idea of regular
            put(drops, drip(rng, r * rng.normal(1, .04)), at, g * rng.uniform(.4, 1), pan)
            at += gap * rng.uniform(.78, 1.25)
    mouth = drift(n, rng, .1) ** 2
    howl = wet(np.stack([whistle(n, rng, f * (.9 + .2 * mouth), f / 7) for f in (176, 263)]) * mouth, tube)
    return sit(air, -35) + sit(water + wet(water, tube), -35) + sit(.3 * drops + wet(drops, tube), -25, top=True) + sit(howl, -44) \
        + sit(noise(n, rng, (30, -4), (70, 0), (160, -8), (400, -20), (1200, -34), (5000, -60)), -41)


def amb_carpark(n, rng):
    """Level −1: a very big, very empty box with two fans that do not quite agree."""
    hall = room(rng, (60, 5.5), (250, 4.8), (1000, 3.2), (4000, 1.3), (10000, .5), pre=.035, spread=.2, early=20)
    fans, far = np.zeros((2, 2, n))
    for turn, pan in ((7.86, -.55), (8.03, .5)):
        spin = phase(turn * drift(n, rng, .2, .997, 1.003), n)
        fan = sum(db(v) * np.sin(6 * (k + 1) * spin + k) for k, v in enumerate((-3, 0, -7, -8, -15, -17, -24)))
        fan += .7 * noise(n, rng, (80, -14), (180, 0), (420, -3), (1000, -14), (3000, -36), (9000, -64))[0] * (1 + .25 * np.sin(spin))
        put(fans, fan, 0, 1, pan)
    for at, k in zip(scatter(n, rng, 2), (30, 17)):    # wind leaning on a roller shutter
        slats = np.array([233, 391, 620, 1010, 1660, 2480])
        for u in np.sort(rng.beta(1.6, 2.6, k)) * k * .055:
            put(far, ring(slats * rng.normal(1, .05, 6), [.7, 1, .9, .6, .35, .2] * rng.uniform(.3, 1, 6), [.3, .26, .2, .14, .1, .06], .35, rng), at + u, .12 * rng.uniform(.2, 1), .7)
    for at in scatter(n, rng, 5):
        put(far, drip(rng, rng.choice([.0017, .0024, .0036])), at, .9 * rng.uniform(.2, 1), rng.uniform(-.8, .8))
    put(far, ring([147, 311, 498, 874], [1, .8, .4, .2], [.9, .7, .4, .2], 1, rng), scatter(n, rng, 1)[0], .15, -.6)    # a pipe
    far = eq(far, (80, 0), (900, -2), (2500, -10), (7000, -28))
    return sit(.6 * fans + wet(fans, hall), -34) + sit(.12 * far + wet(far, hall), -26, top=True) + sit(mains(n, rng, 0, -6, -14, -12, -22, -20, -28), -44) \
        + sit(noise(n, rng, (30, -5), (60, 0), (150, -5), (350, -13), (900, -26), (2500, -46), (8000, -70)), -39)


def amb_office(n, rng):
    """The control room with nobody in it. Everything has been left on, including the callers."""
    t = np.arange(n) / SR
    dead = room(rng, (125, .7), (500, .5), (2000, .35), (8000, .2), pre=.006, spread=.03)
    duct = noise(n, rng, (30, -6), (63, 0), (125, -2), (250, -8), (500, -16), (1000, -27), (2500, -42), (6000, -62), (14000, -90)) * drift(n, rng, .12, .5, 1)
    desks, odd, lines = np.zeros((3, 2, n))
    for pan in (-.8, -.45, -.1, .25, .5, .85):
        turn = phase(rng.uniform(31, 52) * drift(n, rng, .12, .986, 1.014), n)    # no two fans, and no fan twice, at the same speed
        fan = .5 * np.sin(7 * turn) + .22 * np.sin(14 * turn) + .4 * np.sin(2 * turn) + .3 * np.sin(turn)
        fan += .6 * noise(n, rng, (150, -16), (350, 0), (700, -3), (1600, -16), (4000, -34), (10000, -64))[0] * (1 + .3 * np.sin(7 * turn)) * drift(n, rng, .3, .7, 1)
        put(desks, fan, 0, rng.uniform(.4, 1), pan)
        if pan == .5:    # this one has a wire in it
            catch = np.zeros(n)
            catch[np.flatnonzero(np.diff(turn // TAU))] = 1
            catch *= rng.random(n) ** 2 * drift(n, rng, .25, -1.2, 1).clip(0)
            put(desks, 30 * eq(catch, (300, -20), (900, -4), (2100, 0), (3400, -5), (8000, -40)), 0, 1, pan)
    for at in scatter(n, rng, 4):    # a hard disk remembers something
        for _ in range(rng.integers(9, 24)):
            put(odd, ring([265, 740, 1480, 3150], [.6, 1, .7, .4], [.03, .016, .012, .008], .04, rng), at, rng.choice([.25, .5, 1]) * rng.uniform(.7, 1), .25)
            at += rng.exponential(.045) + .012 + .3 * (rng.random() < .15)
    for at in scatter(n, rng, 2):    # the water cooler
        for k in range(rng.integers(2, 5)):
            put(odd, eq(np.pad(bubble(rng.uniform(.009, .014), rng, .3), (0, 3000)), (150, 0), (900, -8)), at + .17 * k * rng.uniform(.7, 1.3), rng.uniform(.3, 1), .7)
    pip = np.concatenate([np.sin(TAU * 1310 * t[:2400]) * shape(2400 / SR, (0, 0), (.004, 1), (.05, 1), (.054, 0)), np.zeros(3600)])
    for k in range(4):    # and a desk at the back says, every ten seconds, that somebody is waiting
        put(odd, np.tile(pip, 2), 6.3 + 10 * k, .3, -.6)
    # Headsets, lying where they were put down. Voices the size of insects.
    small = (300, -30), (700, -12), (1500, 0), (3000, 0), (3600, -30), (6000, -70)
    for pitch, pan in ((207, -.6), (118, .3), (243, .8)):
        there = drift(n, rng, .11, -1, 1).clip(0) ** .5
        put(lines, eq(np.tanh(1.4 * murmur(n, rng, pitch) + .12 * rng.standard_normal(n)), *small) * there, 0, 1, pan)
    tone = eq(np.tanh(np.sin(phase(350, n)) + np.sin(phase(440, n))) * ((t > 22.4) & (t < 33.7)), *small)    # one of them gives up, and somebody puts it right
    put(lines, tone, 0, 1.6, .3)
    return sit(duct, -36) + sit(desks + .5 * wet(desks, dead), -35) + sit(odd + .9 * wet(odd, dead), -27, top=True) + sit(lines + .7 * wet(lines, dead), -32, top=True) \
        + sit(mains(n, rng, 0, -5, -10, -10, -18, -16, -24, -22, -28) * drift(n, rng, 1.5, .8, 1), -42)


def murmur(n, rng, pitch, pace=3.5):
    """A voice with no words in it: a buzzing source through three wandering formants."""
    f0 = pitch * drift(n, rng, 1.2, .84, 1.2) * drift(n, rng, 5, .98, 1.02)
    saw = signal.lfilter([1], [1, -.97], np.diff(np.floor(phase(f0, n) / TAU), prepend=0))
    say = np.clip(drift(n, rng, pace, -.35, 1), 0, 1) * np.clip(drift(n, rng, .35, -.6, 1.6), 0, 1)
    out = np.zeros(n)
    for lo, hi, g in ((300, 760, 1), (850, 2100, .6), (2300, 2900, .25)):
        # A resonator that moves: shift the band down to zero, smooth it, shift it back.
        turn = np.exp(1j * phase(drift(n, rng, pace, lo, hi), n))
        z = saw * turn.conj()
        out += g * (ndimage.gaussian_filter1d(z.real, SR / 900, mode='wrap') * turn.real - ndimage.gaussian_filter1d(z.imag, SR / 900, mode='wrap') * turn.imag)
    out *= say
    return out / out.std()


def whistled(rng, *notes):
    """Birdsong is nearly a pure tone and never a straight line. notes are (start Hz, end Hz, seconds, loudness, gap after)."""
    out = []
    for a, b, secs, g, gap in notes:
        u = np.linspace(0, 1, int(secs * SR))
        f = a * (b / a) ** u ** rng.uniform(.6, 1.7) * (1 + rng.normal(0, .04) * np.sin(np.pi * u) + rng.uniform(.004, .018) * np.sin(TAU * (rng.uniform(24, 44) * secs * u + rng.random())))
        ph = TAU * np.cumsum(f) / SR
        swell = np.sin(np.pi * u ** rng.uniform(.5, 1.3)) ** .7 * (1 - rng.uniform(.1, .7) * np.sin(TAU * (rng.uniform(.5, 1.6) * u + rng.random())) ** 2)
        out += [g * (np.sin(ph) + .05 * np.sin(2 * ph)) * swell, np.zeros(int(gap * SR))]
    return np.concatenate(out)


def robin(rng):
    """The one bird that sings in November, under street lamps, before it is light: thin, high, unhurried. High, then low, then high."""
    notes, up = [], rng.integers(2)
    for k in range(up, up + rng.integers(4, 7)):
        f = rng.uniform(5000, 7200) if k % 2 else rng.uniform(2500, 3900)
        kind = rng.integers(5)
        if kind == 0:      # a long thin fall
            notes.append((f * 1.12, f * .8, rng.uniform(.16, .34), .8, rng.uniform(.03, .1)))
        elif kind == 1:    # a trickle
            for k in range(rng.integers(5, 10)):
                notes.append((f * (1 + .22 * (k % 2)) * rng.normal(1, .015), f * (.92 + .2 * (k % 2)), rng.uniform(.028, .04), rng.uniform(.35, .6), rng.uniform(.006, .016)))
        elif kind == 2:    # two notes and a lean on the second
            notes += [(f * 1.08, f * 1.02, rng.uniform(.07, .15), .9, .03), (f * .84, f * .9, rng.uniform(.12, .22), .9, .07)]
        elif kind == 3:    # a warble going up
            for k in range(rng.integers(3, 6)):
                notes.append((f * (.8 + .07 * k), f * (.97 + .07 * k), rng.uniform(.045, .065), .7, .018))
        else:              # wet: the pitch is thrown about faster than you can follow
            for k in range(rng.integers(6, 11)):
                notes.append((f * rng.uniform(.82, 1.2), f * rng.uniform(.82, 1.2), rng.uniform(.016, .03), rng.uniform(.4, .8), .002))
    return whistled(rng, *notes)


def pigeon(rng):
    """coo COO coo, coo-coo"""
    out = np.zeros((2, int(2.6 * SR)))
    for at, secs, f, g in ((0, .22, 438, .55), (.32, .52, 476, 1), (.95, .5, 452, .85), (1.62, .2, 458, .6), (1.92, .34, 446, .7)):
        u = np.linspace(0, 1, int(secs * SR))
        ph = TAU * np.cumsum(f * rng.normal(1, .004) * (1 + .05 * np.sin(np.pi * u))) / SR
        coo = (np.sin(ph) + .1 * np.sin(2 * ph)) * (1 + .12 * eq(rng.standard_normal(len(u)), (60, 0), (150, -20))) * np.sin(np.pi * u) ** .6
        put(out, coo, at, g)
    return out[0]


def amb_dawn(n, rng):
    """It gets light anyway."""
    open_air = room(rng, (125, 1.3), (1000, 1.), (4000, .55), (9000, .25), pre=.06, spread=.35, early=12)
    birds, cars, t = np.zeros((2, n)), 0, rng.uniform(.5, 2)
    while t < n / SR - 3:    # two of them, taking turns, and one that is only an echo
        for near, pan, far in ((1, .45, 0), (.4, -.65, 1), (.13, -.1, 1)):
            song = robin(rng)
            put(birds, eq(np.pad(song, (0, 900)), (2000, 0), (5000, -5), (9000, -14)) if far else song, t, near * rng.uniform(.6, 1), pan)
            t += (len(song) / SR + rng.uniform(.3, 2.4)) * (near > .2)
    start = rng.uniform(5, 12)
    for k in range(3):
        put(birds, pigeon(rng), start + 2.75 * k + rng.normal(0, .06), .45, -.45)
    for at, k in ((rng.uniform(17, 21), 7), (rng.uniform(33, 37), 11)):    # a sparrow in a gutter, making its one remark
        f = rng.uniform(3400, 4100)
        for _ in range(k):
            a = f * rng.normal(1, .03)
            put(birds, whistled(rng, (a, a * 1.25, .03, .6, 0), (a * 1.25, a * .85, .07, 1, 0)), at, .16 * rng.uniform(.4, 1), .8)
            at += rng.uniform(.38, .95)
    for at in scatter(n, rng, 5):    # people going to work
        cars = cars + passing(n, rng, at, (50, -8), (110, -2), (300, -4), (700, -2), (1100, 0), (1900, -9), (4000, -30), (9000, -62))
    town = noise(n, rng, (30, -12), (80, -2), (160, 0), (400, -8), (900, -18), (1800, -34), (4000, -56), (10000, -80)) * drift(n, rng, .08, .7, 1)
    leaves = noise(n, rng, (400, -30), (1500, -6), (3500, 0), (7000, -5), (14000, -20), corr=.1) * drift(n, rng, .2, .1, 1) ** 2
    return sit(birds + .4 * wet(birds, open_air), -23, top=True) + sit(cars, -31, top=True) + sit(town, -37) + sit(leaves, -52)


def plate(rng, base, t60, k=16, bright=.5):
    """One blow to a sheet of steel. Never the same sheet, nor the same place on it, so never the same note."""
    f = base * np.sort(rng.uniform(1, 15, k)) ** 1.15
    return ring(f, rng.uniform(.2, 1, k) * (base / f) ** (1 - bright), t60 * (base / f) ** .35 * rng.uniform(.4, 1.1, k), t60 * 1.1, rng)


def amb_other(n, rng):
    """Behind the wall: a telephone exchange, still switching, and also the inside of a throat. It breathes every ten
    seconds. The selectors climb and hunt; what they are bolted to is wet."""
    import audio_fx as fx
    r, secs = rng, n / SR
    gullet = room(rng, (60, 3.6), (250, 3.), (1000, 1.8), (4000, .8), (10000, .3), pre=.004, spread=.05, early=30)
    # Breath: in for four seconds, a pause that is slightly too long, out.
    lungs, turns = np.zeros(n), np.arange(4) * secs / 4 + np.array([0, .9, -.4, .5])
    for at in turns:
        lungs += np.exp(-((np.arange(n) / SR - at - 2.1 + secs / 2) % secs - secs / 2) ** 2 / 2.4) + .8 * np.exp(-((np.arange(n) / SR - at - 6.6 + secs / 2) % secs - secs / 2) ** 2 / 3.4)
    air = 0
    for k, f in enumerate((52, 143, 251, 338, 447, 612, 905)):          # a tube two metres long that keeps changing its mind
        air = air + np.stack([whistle(n, rng, f * drift(n, rng, .16, .8, 1.25), f / 4.5) for _ in 'lr']) * drift(n, rng, .3, .25, 1) / (1 + k) ** .75
    air *= (.1 + lungs) * (1 + .25 * whistle(n, rng, 9, 6))
    # The dial tone of an old exchange was a purr, thirty-three to the second.
    purr = np.zeros(n); beat = phase(33.3 * drift(n, rng, .25, .93, 1.05), n)
    purr[np.flatnonzero(np.diff(np.floor(beat / TAU), prepend=0) > 0)] = 1
    purr *= rng.normal(1, .16, n) * drift(n, rng, .13, 0, 1) ** 1.6
    purr = eq(purr, (30, -10), (70, 0), (130, -4), (180, -12), (240, -3), (420, -16), (900, -30), (3000, -54), (6000, -90))
    racks, wetness = np.zeros((2, 2, n))
    frame = np.array([410, 655, 1130, 1720, 2610, 3900])
    def tock(g, hard):
        return g * ring(frame * rng.normal(1, .03, 6), [.8, 1, .9, .7, .4 * hard, .25 * hard] * rng.uniform(.4, 1, 6), [.05, .045, .03, .02, .012, .008], .06, rng)
    for at in scatter(n, rng, 19):                                      # a selector: up by the number dialled, round until it finds a free line
        pan, near, t = rng.uniform(-.95, .95), rng.uniform(.3, 1) ** 1.5, 0.
        for _ in range(rng.integers(2, 10)):
            put(racks, tock(1, 1), at + t, near * rng.uniform(.7, 1), pan); t += .1 * rng.normal(1, .045)
        t += rng.uniform(.12, .3)
        for _ in range(rng.integers(3, 11)):
            put(racks, tock(.55, .6), at + t, near * rng.uniform(.6, 1), pan); t += .031 * rng.normal(1, .06)
        put(racks, tock(1.3, 1) + np.pad(ring([92, 171], [1, .6], [.05, .04], .05, rng), (0, 441)), at + t + .05, near, pan)
        if rng.random() < .6:                                           # and some of it is not a selector
            put(wetness, fx.squelch(r, rng.uniform(.18, .4), 220, 900, 18, (2, 9), 4.5), at + t + rng.uniform(.1, .6), .5 * near, pan)
    for at, g in zip(turns + 4.3, (1, .5, .9, .4)):                     # it swallows
        u = np.arange(int(.62 * SR)) / SR
        gulp = np.sin(TAU * np.cumsum(70 + 210 * np.exp(-u / .13)) / SR) * shape(.62, (0, 0), (.05, 1), (.2, .5), (.62, 0))
        put(wetness, gulp, at, .9 * g, rng.uniform(-.3, .3)); put(wetness, fx.bubbles(r, .55, 34, (3, 12), None, 4.), at + .04, .8 * g, rng.uniform(-.4, .4))
    # Crosstalk: people who are still holding, along forty years of copper.
    lines = 0
    for pitch, pan in ((196, -.8), (112, .65), (224, .2)):
        lines = lines + eq(murmur(n, rng, pitch, 3.2), *LINE) * drift(n, rng, .12, -.6, 1).clip(0) * np.array([[np.cos((pan + 1) * np.pi / 4)], [np.sin((pan + 1) * np.pi / 4)]])
    wires = sum(whistle(n, rng, f * drift(n, rng, .2, .9, 1.1), 90) * drift(n, rng, .2) ** 3 for f in (1870, 2440, 3130))
    racks = eq(racks, (100, 0), (900, 0), (2500, -9), (7000, -26)); wetness = eq(wetness, (60, 0), (800, 0), (3000, -12))
    return sit(air + .3 * wet(air, gullet), -32) + sit(purr + .3 * wet(purr, gullet), -38) + sit(racks + .5 * wet(racks, gullet), -23, top=True) \
        + sit(wetness + .5 * wet(wetness, gullet), -21, top=True) + sit(.2 * lines + wet(lines + .1 * wires, gullet), -40) + sit(mains(n, rng, 0, -4, -9, -16, -15, -26, base=50), -46)


def mus_dread(n, rng):
    """Not music. The air in a stairwell when somebody has opened a door at the bottom of it: five notes of the hold tune,
    the wrong ones, each as wide as a draught and none of them ever quite there."""
    deep = room(rng, (60, 6), (250, 5), (1000, 2.5), (4000, .8), pre=.03, spread=.15, early=12)
    air = 0
    for note, g, slow in (('F1', 1, .07), ('F2', .8, .1), ('C3', .5, .12), ('Db3', .46, .09), ('F3', .16, .14), ('Gb3', .13, .11)):
        for side in (-.55, .55):                                        # C against D flat: the leap that falls a semitone short
            f = hz(note) * drift(n, rng, .15, .988, 1.012)
            bow = 1 + .55 * whistle(n, rng, 5, 4)                       # friction, not a tone generator
            air = air + g * whistle(n, rng, f, hz(note) / 85) * bow * drift(n, rng, slow, 0, 1) ** 1.4 * np.array([[np.cos((side + 1) * np.pi / 4)], [np.sin((side + 1) * np.pi / 4)]])
    press = noise(n, rng, (28, -4), (41, 0), (70, -7), (150, -24), (500, -52), (1500, -90), corr=.15) * drift(n, rng, .08, .3, 1)
    creep = np.zeros((2, n))                                            # a long steel something, taking up load
    for at in scatter(n, rng, 5):
        secs = rng.uniform(2.5, 4.5)
        put(creep, creak(rng, secs, 3.5, rng.uniform(9, 17), 61 * np.array([1, 1.71, 2.63, 4.2, 6.6]) * rng.uniform(.8, 1.25), .32), at, rng.uniform(.4, 1), rng.uniform(-.7, .7))
    creep = eq(creep, (50, 0), (200, -3), (600, -14), (2000, -34), (6000, -80))
    ear = whistle(n, rng, 6480 * drift(n, rng, .3, .93, 1.07), 700) * (1 - drift(n, rng, .09)) ** 2      # what is left when a room goes quiet
    return sit(air + .7 * wet(air, deep), -29) + sit(press, -33) + sit(.2 * creep + wet(creep, deep), -31, top=True) + sit(ear, -56)


def mus_chase(n, rng):
    """Running. Somebody is beating on the building from inside, in no metre that can be counted, and breathing.
    No two blows share a pitch and no bar comes round again, so there is nothing to hum."""
    import audio_fx as fx
    r, secs = rng, n / SR
    steps = 126; tick = secs / steps                                    # a hard run is about a hundred and seventy strides a minute
    at = np.arange(2 * steps) * tick / 2
    at = at + rng.normal(0, .006, len(at))
    hall = room(rng, (60, 1.6), (250, 1.3), (1000, .9), (4000, .5), pre=.005, spread=.04, early=18)
    hull, sheets, small, drone = np.zeros((4, 2, n))
    k, groups = 0, []
    while k < 2 * steps:                                                # fives, sevens and threes: never the same three in a row
        size = rng.choice([3, 4, 5, 7], p=[.3, .15, .33, .22])
        if len(groups) > 1 and groups[-1] == size == groups[-2]: continue
        groups.append(size)
        lean = .72 + .28 * np.sin(TAU * 3 * k / (2 * steps) + 1)        # it surges, three times round the loop
        t = at[min(k, len(at) - 1)]
        put(hull, plate(rng, rng.uniform(38, 58), .5, 12, .25) * shape(.55, (0, 0), (.002, 1), (.55, 1)), t, rng.uniform(.8, 1.1) * lean, rng.uniform(-.25, .25))
        put(hull, ring([rng.uniform(44, 53), rng.uniform(80, 97)], [1, .5], [.3, .18], .32, rng), t, 1.5 * lean)
        if rng.random() < .62:
            put(sheets, plate(rng, rng.uniform(120, 420), rng.uniform(.25, .9), 22, .75), t + rng.uniform(-.004, .012), rng.uniform(.3, 1) * lean, rng.uniform(-.9, .9))
        for j in range(1, size):
            if k + j < len(at):
                put(small, plate(rng, rng.uniform(210, 900), rng.uniform(.04, .16), 9, .8), at[k + j], rng.uniform(.15, .7) * (.7 + .5 * (j % 2 == size % 2)), rng.uniform(-.8, .8))
                if rng.random() < .5: put(hull, ring([rng.uniform(56, 72)], [1], [.13], .14, rng), at[k + j], .5 * lean)
        k += size
    # The breath behind it: a chest twice the size of yours, two strides in, two out, and it never settles.
    moves, t = [], 0.
    while t < secs - .5:
        a, b = rng.uniform(.5, .68), rng.uniform(.52, .74)
        if t + a + b > secs - .3: b = max(.3, secs - t - a - .05)
        moves += [(t, a * .95, 'in', rng.uniform(.8, 1.05), 0), (t + a, b * .96, 'out', rng.uniform(.85, 1.1), rng.choice([0, 0, 88, 74]))]; t += a + b
    chest = fx.breath(r, secs, moves, 1.3, (560, 980, 2100), (.62, .5), wet=.8, near=.5, dark=-.5)[:n]
    # Steel dragged along a wall all the way: rough at the rate that alarms people.
    for f, pan in ((640, -.7), (910, .6), (1520, .1)):
        glide = f * drift(n, rng, .22, .7, 1.5)
        put(drone, whistle(n, rng, glide, f / 7) * (1 + .8 * np.sin(phase(drift(n, rng, .5, 46, 84), n) + 1.5 * whistle(n, rng, 11, 8))) * drift(n, rng, .45, .05, 1) ** 1.5, 0, (640 / f) ** .7, pan)
    for u in scatter(n, rng, 6):                                        # and now and then it digs in
        d = rng.uniform(.7, 1.5)
        x = creak(rng, d, 60, rng.uniform(150, 260), rng.uniform(520, 900) * np.array([1, 1.63, 2.41, 3.7, 5.3]), .05)
        put(drone, x / abs(x).max(), u, 3.2 * rng.uniform(.5, 1), rng.uniform(-.8, .8))
    sheets, small = (eq(x, (100, -8), (500, 0), (2500, -3), (6000, -12), (12000, -30)) for x in (sheets, small))
    beat = sit(hull + .2 * wet(hull, hall), -20) + sit(sheets + .7 * wet(sheets, hall), -22) + sit(small + .4 * wet(small, hall), -24)
    return np.tanh((beat + sit(chest, -25) + sit(drone + .5 * wet(drone, hall), -29) + sit(noise(n, rng, (30, 0), (60, -2), (140, -16), (400, -40), (1000, -90)), -36)) / db(-5))


# ── Render and check ────────────────────────────────────────────────────────
def check(names):
    """Raises if anything is missing, silent, the wrong length, too loud or over budget."""
    total = 0
    for name in names:
        path, (secs, lufs, _) = f'{OUT}/{name}.mp3', PIECES[name]
        size, (level, peak) = os.path.getsize(path), loudness(f'-i {path}')
        got = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, check=True).stdout)
        total += size
        print(f'{name:13} {got:6.2f} s {size / 1e3:6.0f} kB {level:6.1f} LUFS {peak:6.1f} dBTP')
        assert abs(got - secs - LAP * (name != 'mus_end')) < .1 and abs(level - lufs) < 1 and peak < -1, name
    print(f'{total / 1e6:.2f} MB')
    assert total <= 6e6, 'over budget'


if __name__ == '__main__':
    todo = sys.argv[1:] or list(PIECES)
    for name in todo:
        master(name, globals()[name](int(PIECES[name][0] * SR), rng_for(name)))
    check(todo)
