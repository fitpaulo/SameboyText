# Shared fixtures copied from the original watch.py self-test.

from __future__ import annotations

import io
import subprocess
import time
import wave

from sameboy_text.decoder import WIDTH
from sameboy_text.settings import SPEAKER


def put_box(buf: bytearray, x: int, y: int, x2: int, y2: int) -> None:
    buf[y * WIDTH + x] = 0x79
    buf[y * WIDTH + x2] = 0x7B
    buf[y2 * WIDTH + x] = 0x7D
    buf[y2 * WIDTH + x2] = 0x7E
    for col in range(x + 1, x2):
        buf[y * WIDTH + col] = 0x7A
        buf[y2 * WIDTH + col] = 0x7A
    for row in range(y + 1, y2):
        buf[row * WIDTH + x] = 0x7C
        buf[row * WIDTH + x2] = 0x7C


def tone(nframes: int, rate: int = 1000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as dst:
        dst.setnchannels(1)
        dst.setsampwidth(2)
        dst.setframerate(rate)
        dst.writeframes(b"\x01\x00" * nframes)
    return buf.getvalue()


def memory_packet(addr: int, data: bytes) -> bytes:
    body = " ".join(f"{byte:02X}" for byte in data)
    return f"READ_CORE_MEMORY {addr:x} {body}\n".encode()


class ReplySock:
    def __init__(self, packet: bytes) -> None:
        self.packet = packet

    def settimeout(self, _timeout: float) -> None:
        return None

    def sendto(self, _data: bytes, _addr: tuple[str, int]) -> None:
        return None

    def recv(self, _size: int) -> bytes:
        return self.packet

    def close(self) -> None:
        return None


played: list[str] = []
spoken: list[str] = []


class FakePlay:
    def __init__(self, args: list[str], *_args: object, **_kwargs: object) -> None:
        played.append(args[-1])
        self.args = args
        self.returncode: int | None = None
        self._until = time.monotonic() + 5

    def poll(self) -> int | None:
        if self.returncode is None and time.monotonic() >= self._until:
            self.returncode = 0
        return self.returncode

    def wait(self, timeout: float | None = None) -> int:
        deadline = None if timeout is None else time.monotonic() + timeout
        while self.poll() is None:
            if deadline is not None and time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(self.args, timeout)
            time.sleep(0.01)
        return self.returncode or 0

    def terminate(self) -> None:
        self.returncode = -15

    def kill(self) -> None:
        self.returncode = -9


def fake_synthesize(text: str, speaker: int = SPEAKER) -> bytes:
    spoken.append(text)
    return tone(20)
