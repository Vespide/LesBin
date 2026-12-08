#!/usr/bin/env python3
# lesbin.audio : FFT du son de sortie (moniteur, jamais le micro) -> niveaux par bande.
# usage : lesbin.audio.py <pid conky> <fichier de sortie> <nb bandes>
import array, cmath, math, os, shlex, signal, subprocess, sys, time

PID, OUT, BARS = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
RATE, N, FPS = 22050, 1024, 30
FMIN, FMAX = 45.0, 10000.0
HOP = RATE // FPS
CMD = os.environ.get('GGAUDIO_CMD') or (
    'parec -d @DEFAULT_MONITOR@ --format=s16le --rate=%d --channels=1 --latency-msec=30' % RATE)

HALF = N // 2
WIN = [0.5 - 0.5 * math.cos(2 * math.pi * i / N) for i in range(N)]
TW = {}
n = 2
while n <= HALF:
    TW[n] = [cmath.exp(-2j * math.pi * k / n) for k in range(n // 2)]
    n *= 2
TR = [cmath.exp(-2j * math.pi * k / N) for k in range(HALF)]

def fft(x):
    n = len(x)
    if n == 2:
        return [x[0] + x[1], x[0] - x[1]]
    e, o = fft(x[::2]), fft(x[1::2])
    t = [a * b for a, b in zip(TW[n], o)]
    return [a + b for a, b in zip(e, t)] + [a - b for a, b in zip(e, t)]

def spectrum(s):                       # FFT réelle via une FFT complexe deux fois plus courte
    w = [a * b for a, b in zip(s, WIN)]
    z = fft([complex(a, b) for a, b in zip(w[::2], w[1::2])])
    out = [0.0] * HALF
    for k in range(1, HALF):
        c = z[HALF - k].conjugate()
        out[k] = abs(0.5 * (z[k] + c) - 0.5j * TR[k] * (z[k] - c))
    return out

EDGE = [FMIN * (FMAX / FMIN) ** (i / BARS) * N / RATE for i in range(BARS + 1)]

def bands(sp):
    res = []
    for i in range(BARS):
        a, b = EDGE[i], EDGE[i + 1]
        lo, hi = math.ceil(a), math.floor(b)
        c = (a + b) / 2                # interpolation : indispensable dans les graves
        k = int(c)
        m = sp[k] + (sp[k + 1] - sp[k]) * (c - k)
        if hi >= lo:
            m = max(m, max(sp[lo:hi + 1]))
        res.append(m * (1 + 2.5 * i / BARS))  # compense la pente naturelle de la musique
    return res

proc = None
def stop(*_):
    if proc:
        proc.kill()
    for f in (OUT, OUT + '.t'):
        try: os.remove(f)
        except OSError: pass
    os._exit(0)

signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

def alive():
    try:
        os.kill(PID, 0)
        return True
    except OSError:
        return False

def tick(*_):                          # surveille conky même si l'audio ne livre rien
    if not alive():
        stop()
    signal.alarm(2)
signal.signal(signal.SIGALRM, tick)
signal.alarm(2)

ref, seq = 1.0, 0
while alive():
    try:
        proc = subprocess.Popen(shlex.split(CMD), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        buf = [0] * N
        while True:
            raw = proc.stdout.read(HOP * 2)
            if len(raw) < HOP * 2:
                break
            new = array.array('h', raw)
            buf = buf[HOP:] + list(new)
            seq += 1
            if max(new) < 12 and min(new) > -12:
                lv = [0] * BARS        # silence : aucune FFT
            else:
                b = bands(spectrum(buf))
                ref = max(max(b), ref * 0.995, 60000.0)   # gain automatique
                lv = [max(0, min(100, int(100 + 20 * math.log10(x / ref + 1e-9) * 2.4))) for x in b]
            with open(OUT + '.t', 'w') as f:
                f.write('%d %s\n' % (seq, ' '.join(map(str, lv))))
            os.replace(OUT + '.t', OUT)
    except OSError:
        pass
    if proc:
        proc.kill(); proc.wait()
    time.sleep(1)                      # serveur audio relancé : on se reconnecte
stop()
