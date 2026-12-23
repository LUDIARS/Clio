import struct

from src.common.errors import ClioError
from src.importer.wav_info import WavInfo, read_wav_info
from tests.helpers import TempFolder
from tests.wav_maker import wav_bytes


class Wav(TempFolder):
    def read(self, data: bytes) -> WavInfo:
        path = self.folder / "a.wav"
        path.write_bytes(data)
        return read_wav_info(path, "a.wav")

    def test_length_and_loop(self) -> None:
        self.assertEqual(self.read(wav_bytes(24, loop=True)), WavInfo(24.0, True))
        self.assertEqual(self.read(wav_bytes(1.5, rate=8000)), WavInfo(1.5, False))
        self.assertEqual(self.read(wav_bytes(0)), WavInfo(0.0, False))

    def test_chunks_of_an_odd_size_are_padded(self) -> None:
        data = wav_bytes(1)
        self.assertEqual(self.read(data[:12] + b"LIST\x03\0\0\0abc\0" + data[12:]).seconds, 1.0)

    def test_broken_files(self) -> None:
        good = wav_bytes(1)
        for data in (
            b"", b"RIFF", b"OggS" + good[4:], good[:-10], good[:40], good[:12], good[:14],
            good[:20] + struct.pack("<HHIIHH", 1, 1, 0, 0, 0, 16) + good[36:],
        ):
            with self.assertRaises(ClioError, msg=data[:50]):
                self.read(data)
