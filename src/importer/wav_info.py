"""The length and the loop of a WAV file, from its headers only."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from src.common.errors import ClioError

_FMT_MIN = 16
_SMPL_LOOP_COUNT = 28
_SMPL_HEADER = 36


@dataclass(frozen=True)
class WavInfo:
    seconds: float
    loop: bool  # the file has a loop region ('smpl' chunk)


def _read_exact(data: BinaryIO, size: int, where: str) -> bytes:
    block = data.read(size)
    if len(block) != size:
        raise ClioError(where, "the WAV file is cut short")
    return block


def read_wav_info(path: Path, where: str) -> WavInfo:
    try:
        with path.open("rb") as data:
            return _read(data, path.stat().st_size, where)
    except OSError as problem:
        raise ClioError(where, f"cannot be read: {problem.strerror or problem}") from None


def _read(data: BinaryIO, file_size: int, where: str) -> WavInfo:
    head = data.read(12)
    if len(head) != 12 or head[:4] != b"RIFF" or head[8:] != b"WAVE":
        raise ClioError(where, "is not a WAV file")
    rate = block_align = 0
    data_bytes: int | None = None
    loop = False
    while header := data.read(8):
        if len(header) != 8:
            raise ClioError(where, "the WAV file is cut short")
        name, size = struct.unpack("<4sI", header)
        body = data.tell()
        if body + size > file_size:
            raise ClioError(where, "the WAV file is cut short")
        if name == b"fmt " and size >= _FMT_MIN:
            _, _, rate, _, block_align, _ = struct.unpack("<HHIIHH", _read_exact(data, 16, where))
        elif name == b"data":
            data_bytes = size
        elif name == b"smpl" and size >= _SMPL_HEADER:
            smpl = _read_exact(data, _SMPL_HEADER, where)
            loop = struct.unpack_from("<I", smpl, _SMPL_LOOP_COUNT)[0] > 0
        data.seek(body + size + (size & 1))
    if rate == 0 or block_align == 0 or data_bytes is None:
        raise ClioError(where, "the WAV file has no usable format or data")
    return WavInfo(seconds=round(data_bytes // block_align / rate, 3), loop=loop)
