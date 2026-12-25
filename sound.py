"""Zero-dependency offline cute WAV sound effects for Windows."""
import io
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import wave

if sys.platform == "win32":
    import winsound
else:
    winsound = None

RATE = 44100
BUNDLED_SOUNDS = Path(__file__).resolve().parent / "assets" / "sounds"
PACKS = (
    ("soft", "软萌泡泡"),
    ("boing", "Q 弹果冻"),
    ("chime", "清脆风铃"),
)
_CACHE = {}
_FILE_CACHE = {}


def _cache_dir():
    base = os.environ.get("LOCALAPPDATA")
    folder = (Path(base) / "CodexObserver" / "sounds" / ".cache") if base else (Path(tempfile.gettempdir()) / "CodexObserver_sounds")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def cached_wav_path(kind="tap", pack="soft", volume=0.7):
    """Return a disk path to the synthesized WAV so SND_FILENAME | SND_ASYNC works."""
    vol = max(0.0, min(1.0, float(volume)))
    key = (kind, pack, round(vol, 2))
    path = _FILE_CACHE.get(key)
    if path is not None and path.is_file():
        return path
    data = build_wav(kind, pack, vol)
    path = _cache_dir() / f"{pack}_{kind}_{int(round(vol * 100))}.wav"
    if not path.is_file() or path.stat().st_size != len(data):
        path.write_bytes(data)
    _FILE_CACHE[key] = path
    return path


def custom_wav_path(kind):
    """Look for a user-supplied or bundled WAV override for the given event kind."""
    folders = [BUNDLED_SOUNDS]
    base = os.environ.get("LOCALAPPDATA")
    if base:
        folders.insert(0, Path(base) / "CodexObserver" / "sounds")
    for folder in folders:
        candidate = folder / f"{kind}.wav"
        if candidate.is_file():
            return candidate
    return None


def _pack_wav(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(RATE)
        frames = bytearray()
        for s in samples:
            v = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(v * 32767)))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _mix_tone(buf, start_s, dur_s, f0, f1, amp, harmonic=0.18, attack=0.008):
    n0 = int(start_s * RATE)
    n = int(dur_s * RATE)
    if n0 + n > len(buf):
        buf.extend([0.0] * (n0 + n - len(buf)))
    phase = 0.0
    for i in range(n):
        t = i / RATE
        u = i / max(1, n - 1)
        freq = f0 + (f1 - f0) * (1.0 - (1.0 - u) ** 2)
        phase += math.tau * freq / RATE
        env = min(1.0, t / max(0.001, attack)) * ((1.0 - u) ** 1.8)
        sample = math.sin(phase) + harmonic * math.sin(2.0 * phase)
        buf[n0 + i] += amp * env * sample


def build_wav(kind="tap", pack="soft", volume=0.7):
    """Synthesize a crisp, gentle in-memory WAV for the given event and pack."""
    vol = max(0.0, min(1.0, float(volume)))
    key = (kind, pack, round(vol, 2))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    buf = []
    gain = 0.42 * vol
    if kind == "tap":
        if pack == "boing":
            _mix_tone(buf, 0.00, 0.055, 290, 690, gain * 0.95, 0.22, 0.005)
            _mix_tone(buf, 0.045, 0.065, 650, 510, gain * 0.65, 0.14, 0.006)
        elif pack == "chime":
            _mix_tone(buf, 0.00, 0.12, 1046.5, 1046.5, gain * 0.72, 0.25, 0.004)
            _mix_tone(buf, 0.01, 0.10, 1568.0, 1568.0, gain * 0.30, 0.10, 0.004)
        else:
            _mix_tone(buf, 0.00, 0.085, 520, 820, gain * 0.85, 0.16, 0.006)
            _mix_tone(buf, 0.02, 0.075, 1040, 1180, gain * 0.28, 0.08, 0.006)
    elif kind == "combo":
        notes = (1046.5, 1318.5, 1568.0) if pack != "boing" else (660.0, 880.0, 1320.0)
        for idx, freq in enumerate(notes):
            _mix_tone(buf, idx * 0.055, 0.14, freq, freq * 1.03, gain * 0.72, 0.20, 0.005)
    elif kind == "done":
        if pack == "boing":
            _mix_tone(buf, 0.00, 0.09, 523.3, 659.3, gain * 0.78, 0.18, 0.006)
            _mix_tone(buf, 0.08, 0.15, 784.0, 1046.5, gain * 0.82, 0.18, 0.006)
        else:
            _mix_tone(buf, 0.00, 0.13, 784.0, 784.0, gain * 0.70, 0.18, 0.006)
            _mix_tone(buf, 0.085, 0.18, 1046.5, 1046.5, gain * 0.82, 0.22, 0.006)
    elif kind == "alert":
        _mix_tone(buf, 0.00, 0.11, 880.0, 932.3, gain * 0.82, 0.22, 0.005)
        _mix_tone(buf, 0.125, 0.15, 1174.7, 1174.7, gain * 0.85, 0.22, 0.005)
    else:
        _mix_tone(buf, 0.00, 0.09, 640, 820, gain * 0.75, 0.15, 0.006)

    data = _pack_wav(buf)
    _CACHE[key] = data
    return data


def play(kind="tap", pack="soft", volume=0.7):
    """Play a custom WAV override or synthesized WAV asynchronously without blocking."""
    if winsound is None or volume <= 0:
        return False
    try:
        override = custom_wav_path(kind)
        target = override if override is not None else cached_wav_path(kind, pack, volume)
        winsound.PlaySound(str(target), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except (RuntimeError, OSError, ValueError):
        return False
