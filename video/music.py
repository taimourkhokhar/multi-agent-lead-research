"""Writes the music and the small sounds of the film. Made for this project, no samples.

    python music.py <file.wav> <seconds> [marks.json]
"""
import json
import sys
from pathlib import Path
import wave

import numpy as np

RATE, BEAT = 48000, 60 / 104
target, seconds = sys.argv[1], float(sys.argv[2])
length = int(seconds * RATE)
dry, wet = np.zeros((length + RATE * 4, 2)), np.zeros((length + RATE * 4, 2))
random = np.random.default_rng(7)
hertz = lambda note: 440 * 2 ** ((note - 69) / 12)

# One chord for each bar: A minor 9, F major 7, C major 9, G with a sixth. Notes are MIDI numbers.
CHORDS = [(33, (60, 64, 67, 71)), (29, (57, 60, 64, 69)), (36, (59, 62, 64, 67)), (31, (59, 62, 64, 67))]
SCALE = [64, 67, 69, 72, 74, 76, 79, 81, 84]


def put(sound, start, left, right, echo):
    at = int(start * RATE)
    if at >= length:
        return
    end = min(at + len(sound), len(dry))
    both = np.stack([sound * left, sound * right], 1)[:end - at]
    dry[at:end] += both
    wet[at:end] += both * echo


def pad(note, start, long, loud):
    t = np.arange(int((long + 1.6) * RATE)) / RATE
    shape = np.clip(t / 1.1, 0, 1) ** 1.5 * np.clip((long + 1.6 - t) / 1.6, 0, 1) ** 1.5
    for shift, side in ((-0.06, 0.8), (0.05, 0.2)):
        f = hertz(note + shift)
        tone = np.sin(2 * np.pi * f * t) + 0.28 * np.sin(4 * np.pi * f * t + 0.4) + 0.09 * np.sin(6 * np.pi * f * t)
        put(tone * shape * loud * (1 + 0.12 * np.sin(2 * np.pi * 0.23 * t + note)), start, 1 - side, side, 0.7)


def kalimba(note, start, loud, side):
    t, f = np.arange(int(1.9 * RATE)) / RATE, hertz(note)
    tone = np.sin(2 * np.pi * f * t) * np.exp(-3.1 * t) + 0.32 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-6 * t)
    tone += 0.16 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-26 * t)
    put(tone * np.clip(t / 0.004, 0, 1) * loud, start, 1 - side, side, 0.85)


def bass(note, start, long, loud):
    t, f = np.arange(int(long * RATE)) / RATE, hertz(note)
    tone = np.sin(2 * np.pi * f * t) + 0.22 * np.sin(4 * np.pi * f * t)
    put(tone * np.clip(t / 0.03, 0, 1) * np.exp(-1.15 * t) * np.clip((long - t) / 0.1, 0, 1) * loud, start, 0.5, 0.5, 0.1)


def brush(start, loud):
    t = np.arange(int(0.09 * RATE)) / RATE
    noise = np.diff(random.standard_normal(len(t) + 1)) * np.exp(-55 * t)
    put(noise * loud, start, 0.42, 0.58, 0.3)


bars = int(np.ceil(seconds / (4 * BEAT)))
steps = [0, 2, 4, 3, 5, 4, 2, 3]
for bar in range(bars):
    begin, (low, chord) = bar * 4 * BEAT, CHORDS[bar % 4]
    last = bar >= bars - 2
    if last:
        low, chord = CHORDS[0]
    for note in chord:
        pad(note, begin, 4 * BEAT, 0.05)
    if bar >= 1:
        bass(low, begin, 2.4 * BEAT, 0.16)
        if not last:
            bass(low + 12, begin + 2.5 * BEAT, 1.3 * BEAT, 0.07)
    if bar >= 1 and not last:
        near = [min(SCALE, key=lambda n: abs(n - (c + 12))) for c in chord]
        for i, step in enumerate(steps):
            if (bar + i) % 5 == 3:
                continue  # small gaps let it breathe
            note = (near + [n + 12 for n in near])[(step + bar) % 6]
            kalimba(note, begin + i * BEAT / 2 + random.uniform(-0.008, 0.008), 0.105 if i % 4 == 0 else 0.07, 0.3 + 0.4 * (i % 2))
    if 3 <= bar and not last:
        for i in range(1, 8, 2):
            brush(begin + i * BEAT / 2, 0.012)
ending = (bars - 2) * 4 * BEAT
for i, note in enumerate((64, 67, 72, 76, 79, 84)):
    kalimba(note, ending + i * BEAT / 2, 0.1, 0.3 + 0.08 * i)



def glass(start, note, loud=0.16):
    """A block of glass lands."""
    t, f = np.arange(int(1.3 * RATE)) / RATE, hertz(note)
    tone = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-d * t) for k, a, d in ((1, 1, 5), (2.76, 0.5, 9), (5.4, 0.28, 16)))
    put(tone * np.clip(t / 0.002, 0, 1) * loud, start, 0.4, 0.6, 0.8)
    thump(start, 92, 0.1, 26)


def thump(start, f, loud, fall=16):
    t = np.arange(int(0.4 * RATE)) / RATE
    put(np.sin(2 * np.pi * (f * t + 5 * (1 - np.exp(-30 * t)))) * np.exp(-fall * t) * loud, start, 0.5, 0.5, 0.25)


def tick(start, loud):
    t = np.arange(int(0.03 * RATE)) / RATE
    put((np.sin(2 * np.pi * 1900 * t) + 0.5 * random.standard_normal(len(t))) * np.exp(-190 * t) * loud, start, 0.45, 0.55, 0.15)


def slide(start, loud):
    """Paper or a row moves in."""
    t = np.arange(int(0.42 * RATE)) / RATE
    noise = np.convolve(random.standard_normal(len(t)), np.ones(14) / 14, "same")
    put(noise * np.sin(np.pi * t / 0.42) ** 2 * loud, start, 0.6, 0.4, 0.3)


for name, at in json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else []:
    if name.startswith("block"):
        glass(at, (60, 64, 67, 72, 76)[int(name[-1])])
    elif name == "click":
        tick(at, 0.11)
    elif name == "wrong":
        [kalimba(n, at + i * 0.13, 0.15, 0.5) for i, n in enumerate((64, 60))]
    elif name in ("right", "proof"):
        [kalimba(n, at + i * 0.09, 0.13, 0.4 + 0.1 * i) for i, n in enumerate((72, 76, 79))]
    elif name == "stamp":
        thump(at, 58, 0.62, 13), tick(at, 0.2)
    elif name == "row":
        slide(at, 0.22), glass(at + 0.38, 76, 0.07)

# A soft room: the wet part goes through noise that fades within two seconds.
t = np.arange(int(2.2 * RATE)) / RATE
size = 1 << int(np.ceil(np.log2(len(wet) + len(t))))
mix = dry.copy()
for side in (0, 1):
    room = np.convolve(random.standard_normal(len(t)), np.ones(9) / 9, "same") * np.exp(-3.1 * t) * np.clip(t / 0.02, 0, 1)
    room /= np.sqrt(np.sum(room ** 2))
    mix[:, side] += 0.42 * np.fft.irfft(np.fft.rfft(wet[:, side], size) * np.fft.rfft(room, size), size)[:len(wet)]
mix = mix[:length]
fade = np.ones(length)
fade[:int(0.4 * RATE)] = np.linspace(0, 1, int(0.4 * RATE))
fade[-int(1.6 * RATE):] = np.linspace(1, 0, int(1.6 * RATE)) ** 1.5
mix *= fade[:, None]
mix *= 10 ** (-24 / 20) / np.sqrt(np.mean(mix ** 2))
mix = np.tanh(mix * 1.1) / 1.1
print(f"loudest {20 * np.log10(np.abs(mix).max()):.1f} dB, average {20 * np.log10(np.sqrt(np.mean(mix ** 2))):.1f} dB")
with wave.open(target, "wb") as file:
    file.setnchannels(2)
    file.setsampwidth(2)
    file.setframerate(RATE)
    file.writeframes((mix * 32767).astype("<i2").tobytes())
