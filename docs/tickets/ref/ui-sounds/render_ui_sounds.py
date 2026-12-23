"""Render the game's own interface sounds (user's choice, 2026-12-23: set 1 "Podzial").

Plain interface clicks, made from code, no third-party audio:
- ``tick``: a short dry click, for light gestures (hover, click, select, close, start of draw),
- ``pop``: a soft drop, for gestures that change something and for game events.

Usage: ``uv run python <this file> <output folder>``. Deterministic: the noise is seeded and the
order of the calls in ``build_sounds`` is part of the result, so do not reorder them.
"""

from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

Signal = NDArray[np.float64]

SR = 48000
# Peak of ``click``; the user judged the set with it at 0.302. The extra 2.6 dB lets the game
# reach the approved loudness with the interface channel trim at 1.0.
CLICK_PEAK = 0.302 * 10 ** (2.6 / 20)

rng = np.random.default_rng(7)


def _time(ms: float) -> Signal:
    return np.arange(int(SR * ms / 1000)) / SR


def _modes(ms: float, parts: list[tuple[float, float, float]], attack_ms: float = 0.6) -> Signal:
    """Damped inharmonic partials (Hz, gain, decay ms): a small struck object, not a tone."""
    x = _time(ms)
    y: Signal = np.zeros_like(x)
    for i, (freq, gain, decay) in enumerate(parts):
        y += gain * np.sin(2 * np.pi * freq * x + i) * np.exp(-x / (decay / 1000))
    out: Signal = y * np.clip(x / (attack_ms / 1000), 0, 1)
    return out


def _noise(ms: float, lo: float, hi: float, decay_ms: float) -> Signal:
    x = _time(ms)
    spec = np.fft.rfft(rng.standard_normal(len(x)))
    f = np.fft.rfftfreq(len(x), 1 / SR)
    octaves = np.log2(np.maximum(f, 1) / np.sqrt(lo * hi)) / (np.log2(hi / lo) / 2)
    y = np.fft.irfft(spec * np.exp(-(octaves**2)), len(x))
    out: Signal = y / np.abs(y).max() * np.exp(-x / (decay_ms / 1000)) * np.clip(x / 0.0006, 0, 1)
    return out


def _mix(*layers: tuple[Signal, float, float]) -> Signal:
    """Sum of (signal, gain, delay ms)."""
    y = np.zeros(max(len(s) + int(SR * delay / 1000) for s, _, delay in layers))
    for s, gain, delay in layers:
        start = int(SR * delay / 1000)
        y[start : start + len(s)] += gain * s
    return y


def tick(k: float = 1.0, d: float = 1.0) -> Signal:
    """Dry click; ``k`` scales the pitch, ``d`` the length."""
    d = min(d, 1.5)
    body = _modes(70, [(2350 * k, 1, 9 * d), (3180 * k, 0.6, 6 * d), (4470 * k, 0.3, 4 * d)])
    return _mix((body, 1, 0), (_noise(12, 2500, 7000, 2), 0.35, 0))


def pop(k: float = 1.0, d: float = 1.0, down: bool = False) -> Signal:
    """Soft drop gliding up (or down)."""
    f0, f1 = (720 * k, 400 * k) if down else (380 * k, 760 * k)
    x = _time(90 * max(1.0, d))
    f = f0 + (f1 - f0) * (1 - np.exp(-x / 0.012))
    wave_ = np.sin(2 * np.pi * np.cumsum(f) / SR)
    out: Signal = wave_ * np.exp(-x / (15 * d / 1000)) * np.clip(x / 0.002, 0, 1)
    return out


def _paper(ms: float = 70) -> Signal:
    x = _time(ms)
    out: Signal = _noise(ms, 900, 3200, 400) * np.sin(np.pi * x / x[-1]) ** 2
    return out


def build_sounds() -> dict[str, tuple[Signal, float]]:
    """Role -> (signal, loudness step in dB relative to ``click``)."""
    return {
        "hover": (tick(1.15, 0.35), -7),
        "click": (tick(), 0),
        "select": (tick(1.15, 0.7), -1),
        "toggleOn": (pop(1.12, 0.8), 0),
        "toggleOff": (pop(0.95, 0.8, down=True), -1),
        "confirm": (_mix((pop(0.95, 0.7), 0.6, 0), (pop(1.3), 1, 75)), 3),
        "close": (tick(0.78 * 0.85), 0),
        "error": (_mix((pop(0.55, 0.9, True), 1, 0), (pop(0.5, 1, True), 0.9, 95)), 3),
        "draw": (_mix((_paper(), 0.5, 0), (tick(1.05, 0.7), 0.7, 55)), 1),
        "drop": (_mix((pop(0.62), 1, 0), (_noise(30, 500, 1800, 6), 0.3, 0)), 2),
        "activate": (_mix((pop(0.75, 1.2), 0.8, 0), (pop(1.0, 1.4), 1, 85)), 4),
        "notify": (_mix((pop(1.3, 1.3), 1, 0), (pop(1.3, 1.6), 0.8, 120)), 5),
        "turn": (_mix((pop(0.9, 1.8), 0.8, 0), (pop(1.2, 2.2), 1, 130)), 6),
        "tech": (
            _mix((pop(0.9, 1.2), 0.7, 0), (pop(1.12, 1.3), 0.8, 70), (pop(1.4, 2), 1, 140)),
            5,
        ),
    }


def _loudness(y: Signal) -> float:
    """A-weighted energy in dB."""
    s = np.abs(np.fft.rfft(y, SR)) ** 2
    f2 = np.fft.rfftfreq(SR, 1 / SR) ** 2
    a = (12194**2 * f2**2) / (
        (f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194**2) + 1e-9
    )
    return float(10 * np.log10((s * a**2).sum() + 1e-20))


def render(out: Path) -> None:
    levelled = {
        role: y * 10 ** ((step - _loudness(y)) / 20) for role, (y, step) in build_sounds().items()
    }
    scale = CLICK_PEAK / np.abs(levelled["click"]).max()
    out.mkdir(parents=True, exist_ok=True)
    for role, signal in levelled.items():
        y = signal * scale
        fade = int(SR * 0.006)
        y[-fade:] *= np.linspace(1, 0, fade)
        with wave.open(str(out / f"{role}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((y * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    render(Path(sys.argv[1]))
