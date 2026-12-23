"""Small WAV files for the tests. The rate is absurdly low so that 24 seconds take 5 KB."""

from __future__ import annotations

import math
import struct

RATE = 100


def wav_bytes(seconds: float, loop: bool = False, rate: int = RATE) -> bytes:
    frames = round(seconds * rate)
    samples = b"".join(
        struct.pack("<h", round(6000 * math.sin(2 * math.pi * 5 * n / rate))) for n in range(frames)
    )
    chunks = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
    if loop:
        chunks += b"smpl" + struct.pack("<I", 60)
        chunks += struct.pack("<9I", 0, 0, 0, 60, 0, 0, 0, 1, 0)
        chunks += struct.pack("<6I", 0, 0, 0, frames - 1, 0, 0)
    chunks += b"data" + struct.pack("<I", len(samples)) + samples
    return b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks
