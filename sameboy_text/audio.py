# VOICEVOX client, wav/mp3 helpers, and the Player/Recorder threads.

from __future__ import annotations

import io
import json
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from .decoder import utterance
from .settings import SPEAKER

ENGINE = "http://127.0.0.1:50021"
# Spoken stretches keep this pause between them. A saved mp3 holds it as silence.
LINE_GAP = 0.45


def mp3_filename(lines: list[str]) -> str:
    text = utterance(lines[0]) if lines else ""
    cleaned = "".join(ch for ch in text if ch.isprintable() and ch not in '/\\:')
    return (cleaned[:24] or "sameboy-text") + ".mp3"


def encode_mp3(wav: bytes) -> bytes:
    # Preply shows a wav as zero length. The same speech as an mp3 keeps its length.
    # Writing a real file lets ffmpeg store that length in the mp3 header.
    with tempfile.TemporaryDirectory(prefix="sameboy-text-") as folder:
        wav_path = Path(folder) / "speech.wav"
        mp3_path = Path(folder) / "speech.mp3"
        wav_path.write_bytes(wav)
        result = subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(wav_path),
                "-codec:a", "libmp3lame", "-q:a", "2",
                str(mp3_path),
            ],
            capture_output=True,
            check=False,
        )
        if result.returncode != 0 or not mp3_path.exists():
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise RuntimeError(detail or "ffmpeg could not write the mp3.")
        return mp3_path.read_bytes()


def join_wavs(chunks: list[bytes], gap: float = LINE_GAP) -> bytes:
    # One file, with the same pause Play waits between stretches.
    if not chunks:
        raise ValueError("No audio to save.")
    frames: list[bytes] = []
    params = None
    silence = b""
    for index, chunk in enumerate(chunks):
        with wave.open(io.BytesIO(chunk)) as src:
            if params is None:
                params = src.getparams()
                silence = b"\x00" * (
                    round(params.framerate * gap) * params.nchannels * params.sampwidth
                )
            elif (src.getnchannels(), src.getsampwidth(), src.getframerate()) != (
                params.nchannels,
                params.sampwidth,
                params.framerate,
            ):
                raise ValueError("VOICEVOX returned a different wav.")
            if index:
                frames.append(silence)
            frames.append(src.readframes(src.getnframes()))
    out = io.BytesIO()
    with wave.open(out, "wb") as dst:
        dst.setparams(params)
        dst.writeframes(b"".join(frames))
    return out.getvalue()



def synthesize(text: str, speaker: int = SPEAKER) -> bytes:
    query_url = (
        ENGINE
        + "/audio_query?speaker="
        + str(speaker)
        + "&text="
        + urllib.parse.quote(text)
    )
    try:
        query = urllib.request.urlopen(
            urllib.request.Request(query_url, data=b"", method="POST"),
            timeout=30,
        ).read()
        return urllib.request.urlopen(
            urllib.request.Request(
                ENGINE + "/synthesis?speaker=" + str(speaker),
                data=query,
                headers={"Content-Type": "application/json"},
                method="POST",
            ),
            timeout=60,
        ).read()
    except urllib.error.URLError as error:
        raise ConnectionError("VOICEVOX is not answering.") from error


class Player(QThread):
    result = pyqtSignal(str)

    def __init__(self, lines: list[str], speaker: int, slow: bool) -> None:
        super().__init__()
        self._lines = lines
        self._speaker = speaker
        self._slow = slow
        self._run = True
        self._play: subprocess.Popen | None = None

    def stop(self) -> None:
        self._run = False
        self._halt_play()

    def _halt_play(self) -> None:
        proc = self._play
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    def _pause(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while self._run:
            left = end - time.monotonic()
            if left <= 0:
                return
            time.sleep(min(0.05, left))

    def run(self) -> None:
        paths: list[str] = []
        try:
            for line in self._lines:
                if not self._run:
                    self.result.emit("")
                    return
                wav = synthesize(utterance(line, slow=self._slow), self._speaker)
                if not self._run:
                    self.result.emit("")
                    return
                handle = tempfile.NamedTemporaryFile(prefix="sameboy-text-", suffix=".wav", delete=False)
                handle.write(wav)
                handle.close()
                paths.append(handle.name)
            for index, path in enumerate(paths):
                if not self._run:
                    break
                proc = subprocess.Popen(["pw-play", path])
                self._play = proc
                try:
                    while True:
                        try:
                            code = proc.wait(timeout=0.05)
                            break
                        except subprocess.TimeoutExpired:
                            if not self._run:
                                self._halt_play()
                                code = proc.poll()
                                break
                    if self._run and code not in (0, None):
                        raise subprocess.CalledProcessError(code, ["pw-play", path])
                finally:
                    self._play = None
                if not self._run:
                    break
                if index + 1 < len(paths):
                    self._pause(LINE_GAP)
            self.result.emit("")
        except Exception as error:
            self.result.emit("" if not self._run else str(error))
        finally:
            self._play = None
            for path in paths:
                Path(path).unlink(missing_ok=True)


class Recorder(QThread):
    result = pyqtSignal(str)

    def __init__(self, lines: list[str], speaker: int, slow: bool, path: str) -> None:
        super().__init__()
        self._lines = lines
        self._speaker = speaker
        self._slow = slow
        self._path = path
        self._run = True

    def stop(self) -> None:
        self._run = False

    def run(self) -> None:
        try:
            chunks = []
            for line in self._lines:
                if not self._run:
                    self.result.emit("")
                    return
                chunks.append(synthesize(utterance(line, slow=self._slow), self._speaker))
            if not self._run:
                self.result.emit("")
                return
            Path(self._path).write_bytes(encode_mp3(join_wavs(chunks)))
            self.result.emit("")
        except Exception as error:
            self.result.emit("" if not self._run else str(error))


def load_voices() -> list[tuple[str, list[tuple[str, int]]]]:
    try:
        with urllib.request.urlopen(ENGINE + "/speakers", timeout=2) as reply:
            data = json.loads(reply.read().decode())
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return [("No.7", [("ノーマル", SPEAKER)])]
    voices = []
    for speaker in data:
        styles = [
            (style.get("name") or "style", int(style["id"]))
            for style in speaker.get("styles", [])
            if "id" in style
        ]
        if styles:
            voices.append((speaker.get("name") or "voice", styles))
    return voices or [("No.7", [("ノーマル", SPEAKER)])]
