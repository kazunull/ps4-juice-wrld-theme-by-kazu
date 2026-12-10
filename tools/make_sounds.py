#!/usr/bin/env python3
"""
Eigene System-Sounds im Space-/Juice-WRLD-Look (verträumt, weich, Hall), als PS4-VAG.

    python tools/make_sounds.py [--out Image0/sound]

se_cursor.vag  kurzer weicher "Sonar-Blip" mit Weltraum-Echo (Cursor bewegen)
se_decide.vag  zwei aufsteigende Glocken-Töne (cis-Moll) + Funkeln (Bestätigen)
se_cancel.vag  sanft absteigender Gleitton mit leisem Whoosh (Zurück)

Format wie die Original-Dateien: "VAGp" v0x00020001, Mono, 48000 Hz, PS-ADPCM-Blöcke
(Prädiktor 0..4 = kompatible Untermenge von HEVAG), Endblock-Flag 1 + zwei 0x07-Blöcke.
Zusätzlich landen WAV-Vorhörversionen (aus dem VAG zurückdekodiert) in out/sounds_preview/.
"""
import argparse
import shutil
import struct
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SR = 48000
COEF = [(0, 0), (60, 0), (115, -52), (98, -55), (122, -60)]


# ------------------------------------------------------------- Synthese ----
def note(n):                     # MIDI-Note -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, attack, decay):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    tail = np.clip((n - 1 - np.arange(n)) / (0.04 * SR), 0, 1)     # 40 ms Ausblenden, kein Klick
    return a * np.exp(-t / decay) * np.sin(0.5 * np.pi * tail) ** 2


def bell(freq, dur, decay, attack=0.006, bright=0.35):
    n = int(dur * SR)
    t = np.arange(n) / SR
    # weiche Glocke: Grundton + leicht verstimmte Obertöne (Chorus-Schimmer)
    s = (np.sin(2 * np.pi * freq * t)
         + 0.5 * np.sin(2 * np.pi * freq * 1.003 * t + 1.1)
         + bright * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t / (decay * 0.4))
         + 0.12 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t / (decay * 0.25)))
    return s * env(n, attack, decay)


def glide(f0, f1, dur, decay, attack=0.006):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (f1 / f0) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + 0.25 * np.sin(2 * ph)) * env(n, attack, decay)


def noise_whoosh(dur, rng, f_from=6000, f_to=600):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    out = np.zeros(n)
    y = 0.0
    for i in range(n):                          # einfacher Tiefpass mit wanderndem Cutoff
        fc = f_from * (f_to / f_from) ** (i / n)
        a = 1 - np.exp(-2 * np.pi * fc / SR)
        y += a * (x[i] - y)
        out[i] = y
    return out * np.sin(np.pi * np.arange(n) / n) ** 2


def place(buf, sig, at):
    i = int(at * SR)
    buf[i:i + len(sig)] += sig[:len(buf) - i]


def space_reverb(x, mix=0.35, size=1.0, fb=0.68, damp=0.45):
    """Gedämpfter Schroeder-Hall (4 Kamm- mit Tiefpass im Rücklauf + 2 Allpass):
    klingt weich wie Weltraum-Tiefe statt metallisch nachzuklingeln."""
    out = np.zeros_like(x)
    for d in (1557, 1617, 1491, 1422):
        d = int(d * size * SR / 44100)
        y = np.zeros_like(x)
        lp = 0.0
        for i in range(len(x)):
            back = y[i - d] if i >= d else 0.0
            lp = (1 - damp) * back + damp * lp
            y[i] = x[i] + fb * lp
        out += y
    out /= 4
    for d, g in ((225, .5), (556, .5)):
        d = int(d * SR / 44100)
        y = np.zeros_like(out)
        for i in range(len(out)):
            xd = out[i - d] if i >= d else 0.0
            yd = y[i - d] if i >= d else 0.0
            y[i] = -g * out[i] + xd + g * yd
        out = y
    return (1 - mix) * x + mix * out


def echo(x, delay, fb, taps=3):
    y = x.copy()
    d = int(delay * SR)
    for k in range(1, taps + 1):
        y[d * k:] += x[:len(x) - d * k] * fb ** k
    return y


def finish(x, peak_db):
    n = len(x)
    fade = int(0.3 * n)
    x[-fade:] *= np.linspace(1, 0, fade) ** 2
    x -= np.mean(x)
    x *= 10 ** (peak_db / 20) / (np.max(np.abs(x)) + 1e-9)
    return np.clip(np.round(x * 32767), -32768, 32767).astype(np.int16)


def make_cursor():
    buf = np.zeros(int(0.42 * SR))
    place(buf, glide(note(88), note(85), 0.16, 0.045, attack=0.005), 0)   # E6 -> C#6 Blip
    place(buf, 0.25 * bell(note(100), 0.12, 0.03, bright=0), 0.004)       # leiser Glanz oben
    buf = echo(buf, 0.085, 0.22, taps=2)
    return finish(space_reverb(buf, 0.2, 0.6), -11)


def make_decide():
    rng = np.random.default_rng(999)
    buf = np.zeros(int(0.95 * SR))
    place(buf, bell(note(73), 0.8, 0.22), 0.0)        # C#5
    place(buf, bell(note(80), 0.8, 0.30), 0.075)      # G#5
    place(buf, 0.45 * bell(note(85), 0.7, 0.25), 0.075)  # C#6 (Oktave, verträumt)
    for k in range(5):                                # Sternen-Funkeln
        place(buf, 0.10 * bell(note(rng.choice([97, 100, 104, 109])), 0.1, 0.025, bright=0),
              0.09 + 0.05 * k + rng.uniform(0, 0.02))
    return finish(space_reverb(buf, 0.38, 1.0), -8)


def make_cancel():
    rng = np.random.default_rng(9)
    buf = np.zeros(int(0.75 * SR))
    place(buf, glide(note(80), note(68), 0.32, 0.12), 0)          # G#5 -> G#4 weich runter
    place(buf, 0.35 * glide(note(87), note(75), 0.25, 0.07), 0.01)
    place(buf, 0.025 * noise_whoosh(0.28, rng, 3000, 400), 0)
    buf = echo(buf, 0.11, 0.22, taps=2)
    return finish(space_reverb(buf, 0.3, 0.8), -10)


# --------------------------------------------------------- PS-ADPCM/VAG ----
def _encode_block(x, h1, h2):
    best = None
    for p, (c1, c2) in enumerate(COEF):
        for sh in range(13):
            s1, s2, err, nib = h1, h2, 0, []
            for v in x:
                pred = (s1 * c1 + s2 * c2 + 32) >> 6
                q = int(round(((v - pred) << sh) / 4096.0))
                q = max(-8, min(7, q))
                out = ((q << 12) >> sh) + pred
                out = max(-32768, min(32767, out))
                err += (v - out) ** 2
                if best is not None and err >= best[0]:
                    break
                nib.append(q & 0xF)
                s2, s1 = s1, out
            else:
                best = (err, p, sh, nib, s1, s2)
    return best


def vag_encode(pcm, name, template):
    pcm = [int(v) for v in pcm]
    pcm += [0] * (-len(pcm) % 28)
    blocks = [bytes(16), bytes(16)]               # wie im Original: zwei Stille-Blöcke vorne
    h1 = h2 = 0
    for b in range(0, len(pcm), 28):
        _, p, sh, nib, h1, h2 = _encode_block(pcm[b:b + 28], h1, h2)
        last = b + 28 >= len(pcm)
        data = bytes(nib[i] | (nib[i + 1] << 4) for i in range(0, 28, 2))
        blocks.append(bytes([(p << 4) | sh, 0x01 if last else 0x00]) + data)
    blocks += [b"\x00\x07" + b"\x77" * 14] * 2   # Endmarker wie im Original
    body = b"".join(blocks)
    hdr = bytearray(template[:48])
    struct.pack_into(">I", hdr, 0x0C, len(body))
    struct.pack_into(">I", hdr, 0x10, SR)
    hdr[0x20:0x30] = name.encode()[:16].ljust(16, b"\0")
    return bytes(hdr) + body


def vag_decode(buf):
    size, = struct.unpack(">I", buf[0x0C:0x10])
    body = buf[48:48 + size]
    out, h1, h2 = [], 0, 0
    for o in range(0, len(body), 16):
        b0, fl = body[o], body[o + 1]
        if fl == 0x07:
            break
        p, sh = b0 >> 4, b0 & 0xF
        c1, c2 = COEF[p]
        for byte in body[o + 2:o + 16]:
            for nb in (byte & 0xF, byte >> 4):
                q = nb - 16 if nb >= 8 else nb
                v = ((q << 12) >> sh) + ((h1 * c1 + h2 * c2 + 32) >> 6)
                v = max(-32768, min(32767, v))
                out.append(v)
                h2, h1 = h1, v
    return np.array(out, np.int16)


def write_wav(path, pcm):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.astype("<i2").tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "Image0" / "sound"))
    a = ap.parse_args()
    out = Path(a.out)
    prev = ROOT / "out" / "sounds_preview"
    prev.mkdir(parents=True, exist_ok=True)
    backup = ROOT / "out" / "sounds_backup"
    if not backup.exists():
        backup.mkdir(parents=True)
        for f in out.glob("se_*.vag"):
            shutil.copy2(f, backup / f.name)
        print("Alte Sounds gesichert in", backup)
    template = (backup / "se_cursor.vag").read_bytes()

    for fname, fn in (("se_cursor", make_cursor), ("se_decide", make_decide), ("se_cancel", make_cancel)):
        pcm = fn()
        vag = vag_encode(pcm, fname, template)
        (out / f"{fname}.vag").write_bytes(vag)
        dec = vag_decode(vag)[56:56 + len(pcm)]          # 2 Stille-Blöcke vorne = 56 Samples
        snr = 10 * np.log10(np.sum(pcm.astype(float) ** 2) /
                            (np.sum((pcm.astype(float) - dec) ** 2) + 1e-9))
        write_wav(prev / f"{fname}.wav", dec)
        print(f"{fname}.vag  {len(vag):6d} B  {len(pcm) / SR:.2f} s  SNR {snr:5.1f} dB")


if __name__ == "__main__":
    main()
