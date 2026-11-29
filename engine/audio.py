import json, os, subprocess, sys, tempfile, wave
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from content import VIDEOS

SR = 48000


def write_wav(path, a):
    a = np.clip(a, -1, 1)
    if a.ndim == 1:
        a = np.stack([a, a], 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((a * 32767).astype("<i2").tobytes())


def read_wav(path):
    with wave.open(path, "rb") as w:
        n, ch = w.getnframes(), w.getnchannels()
        a = np.frombuffer(w.readframes(n), "<i2").astype(np.float32) / 32767
    return a.reshape(-1, ch).mean(1)


def load_tts():
    if os.environ.get("FAKE_TTS"):
        return None
    import torch
    os.makedirs("models", exist_ok=True)
    for name in ("v5_ru", "v4_ru"):
        path = "models/%s.pt" % name
        try:
            if not os.path.isfile(path):
                torch.hub.download_url_to_file("https://models.silero.ai/models/tts/ru/%s.pt" % name, path)
            m = torch.package.PackageImporter(path).load_pickle("tts_models", "model")
            m.to("cpu")
            print("TTS model:", name, flush=True)
            return m
        except Exception as e:
            print("model failed", name, e, flush=True)
    raise SystemExit("no Silero model could be loaded")


def speak(model, text, speaker):
    if model is None:  # fake voice for offline tests
        n = int(0.075 * len(text) * SR)
        t = np.arange(n) / SR
        return (0.4 * np.sin(2 * np.pi * (180 + 40 * np.sin(t * 7)) * t) * np.minimum(1, t * 30)).astype(np.float32)
    try:
        a = model.apply_tts(text=text, speaker=speaker, sample_rate=SR, put_accent=True, put_yo=True)
    except Exception as e:
        print("accent failed, retry plain:", e, flush=True)
        a = model.apply_tts(text=text, speaker=speaker, sample_rate=SR)
    a = a.numpy().astype(np.float32)
    idx = np.where(np.abs(a) > 0.01)[0]
    if len(idx):
        a = a[max(0, idx[0] - 2000): idx[-1] + 2000]
    return a * (0.95 / max(1e-6, np.abs(a).max()))


def speed_up(a, f):
    with tempfile.TemporaryDirectory() as d:
        i, o = os.path.join(d, "i.wav"), os.path.join(d, "o.wav")
        write_wav(i, a)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", i, "-filter:a", "atempo=%.4f" % f, o], check=True)
        return read_wav(o)


# ---------- synthesized backing track ----------
def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def pluck(f, dur, decay):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    return s * np.exp(-t * decay) * np.minimum(1, t * 400)


def kick():
    t = np.arange(int(0.25 * SR)) / SR
    return np.sin(2 * np.pi * np.cumsum(45 + 95 * np.exp(-t * 28)) / SR) * np.exp(-t * 13)


def noise(dur, decay, seed):
    n = np.random.RandomState(seed).randn(int(dur * SR))
    n = np.diff(n, prepend=0)
    return n * np.exp(-(np.arange(len(n)) / SR) * decay)


def add(buf, sig, t, g):
    i = int(t * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += g * sig[: j - i]


def music(total, bpm, energy):
    beat = 60.0 / bpm
    bar = 4 * beat
    buf = np.zeros(int(total * SR) + SR, np.float32)
    chords = [(36, [60, 64, 67]), (31, [55, 59, 62]), (33, [57, 60, 64]), (29, [53, 57, 60])]
    lead = [72, 74, 76, 74, 79, 76, 74, 72]
    arp = [0, 1, 2, 1, 0, 1, 2, 1]
    K, SN, HH = kick(), noise(0.14, 22, 3) * 0.5, noise(0.05, 70, 5)
    for b in range(len(energy)):
        root, ch = chords[b % 4]
        t0, en = b * bar, energy[b]
        for k in (0, 2):
            add(buf, pluck(midi(root + 12), 0.9 * beat, 3.5), t0 + k * beat, 0.5)
            add(buf, K, t0 + k * beat, 0.55)
        for k in (1, 3):
            add(buf, SN, t0 + k * beat, 0.16 + 0.12 * en)
        for k in range(8):
            add(buf, pluck(midi(ch[arp[k]] + (12 if k % 4 == 3 else 0)), 0.6, 7), t0 + k * beat / 2, 0.20)
            add(buf, HH, t0 + k * beat / 2, 0.05 + 0.05 * en)
        if en > 0.6:
            for k in range(8):
                add(buf, pluck(midi(lead[(k + b) % 8]), 0.5, 6), t0 + k * beat / 2, 0.15 * en)
    return buf


def main(name):
    spec = VIDEOS[name]
    lines = spec["lines"]
    beat = 60.0 / spec["bpm"]
    bar = 4 * beat
    model = load_tts()
    cache = {}
    voice_parts = []
    cursor = 2 * bar  # two bars of intro music for the title card
    prev = {"sky": lines[0].get("sky", 0.1), "props": [], "field": 0.0}
    tl = []
    for ln in lines:
        key = (ln["speaker"], ln["text"])
        if key not in cache:
            cache[key] = speak(model, ln["text"], ln["speaker"])
        a = cache[key]
        slot = ln["bars"] * bar
        d = len(a) / SR
        room = slot - 0.45
        if d > room:
            f = min(1.45, d / room)
            print("speed %.2f for: %s (%.2fs > %.2fs)" % (f, ln["text"], d, room), flush=True)
            a = speed_up(a, f)
            d = len(a) / SR
        t0 = cursor + 0.3
        voice_parts.append((t0, a))
        e = dict(prev)
        e["rain"] = 0.0
        e.update({k: v for k, v in ln.items()})
        e.setdefault("mouth", False)
        e.update(t0=t0, t1=t0 + d, slot0=cursor, slot1=cursor + slot)
        prev = {k: e[k] for k in ("sky", "props", "field")}
        tl.append(e)
        cursor += slot
    total = cursor + 2 * bar
    nbars = int(round(total / bar))
    energy = []
    for b in range(nbars):
        tm = (b + 0.5) * bar
        en = 0.7
        for e in tl:
            if e["slot0"] <= tm < e["slot1"]:
                en = 1.0 if e.get("chorus") else 0.4
        energy.append(en)
    mus = music(total, spec["bpm"], energy)
    voice = np.zeros_like(mus)
    for t0, a in voice_parts:
        add(voice, a, t0, 1.0)
    w = 2400
    cs = np.cumsum(np.abs(voice))
    env = np.zeros_like(voice)
    env[w:] = (cs[w:] - cs[:-w]) / w
    duck = 1 - 0.5 * np.clip(env / 0.06, 0, 1)
    mix = mus * 0.55 * duck + voice * 0.95
    mix = np.tanh(mix * 1.15)
    n = int(total * SR)
    mix = mix[:n]
    fade = int(1.5 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix *= 0.95 / max(1e-6, np.abs(mix).max())
    os.makedirs("out", exist_ok=True)
    write_wav("out/%s.wav" % name, mix)
    json.dump(dict(title=spec["title"], subtitle=spec["subtitle"], bye=spec["bye"], duration=n / SR,
                   bar=bar, lead=2 * bar, lines=tl), open("out/%s_timeline.json" % name, "w"), ensure_ascii=False)
    print("audio done: %.1fs, %d lines" % (n / SR, len(tl)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
