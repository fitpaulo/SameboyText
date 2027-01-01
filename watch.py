#!/usr/bin/env python3
# Show the kana on the SameBoy screen. Play speaks the current text.

from __future__ import annotations

import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import wave
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import NamedTuple

from PyQt6.QtCore import QEvent, QTimer, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

PORT = 55355
TILEMAP = 0xC3A0
BATTLE_FLAG = 0xD034
WIDTH = 20
HEIGHT = 18
SPEAKER = 29
ENGINE = "http://127.0.0.1:50021"
YOMITAN = "http://127.0.0.1:19633"
YOMITAN_DOWN = (
    "Yomitan is not answering. Open the browser with Yomitan, "
    "and enable the Yomitan API."
)
APP_ID = "sameboy-text"
CONFIG = Path.home() / ".config" / APP_ID / "settings.json"
LEGACY_LOG_DIR = Path(__file__).resolve().parent / "logs"
LOG_NAMES = ("overworld.txt", "battle.txt")
CHOOSING_POKEMON = (
    "Choosing a Pokémon. The names, levels, and HP are written on the game screen."
)
BOX = "┌─┐│└┘"
CURSORS = "▶▷▼"
# Spoken stretches keep this pause between them. A saved mp3 holds it as silence.
LINE_GAP = 0.45
# A page clear lasts about a third of a second. A menu stays up longer.
SPEECH_GAP = 0.8
# The same page coming back after this long is a new speech, not a menu.
MENU_GAP = 5.0
# Yomitan's scanning parser looks this far ahead of the click.
SCAN_LENGTH = 16
LOOKUP_BREAKS = " 　\t\r\n\u2029。！？…．．，、・「」『』（）()[]【】!?.,"

# Tile indexes from the Japanese Gen 1 font. Marks sit on the row above.
CHAR = {
    0x60: "Ａ", 0x61: "Ｂ", 0x62: "Ｃ", 0x63: "Ｄ",
    0x64: "Ｅ", 0x65: "Ｆ", 0x66: "Ｇ", 0x67: "Ｈ",
    0x68: "Ｉ", 0x69: "Ｖ", 0x6A: "Ｓ", 0x6B: "Ｌ",
    0x6C: "Ｍ", 0x6D: "：", 0x6E: "ぃ", 0x6F: "ぅ",
    0x70: "「", 0x71: "」", 0x72: "『", 0x73: "』",
    0x74: "・", 0x75: "…", 0x76: "ぁ", 0x77: "ぇ",
    0x78: "ぉ", 0x79: "┌", 0x7A: "─", 0x7B: "┐",
    0x7C: "│", 0x7D: "└", 0x7E: "┘", 0x7F: "　",
    0x80: "ア", 0x81: "イ", 0x82: "ウ", 0x83: "エ",
    0x84: "オ", 0x85: "カ", 0x86: "キ", 0x87: "ク",
    0x88: "ケ", 0x89: "コ", 0x8A: "サ", 0x8B: "シ",
    0x8C: "ス", 0x8D: "セ", 0x8E: "ソ", 0x8F: "タ",
    0x90: "チ", 0x91: "ツ", 0x92: "テ", 0x93: "ト",
    0x94: "ナ", 0x95: "ニ", 0x96: "ヌ", 0x97: "ネ",
    0x98: "ノ", 0x99: "ハ", 0x9A: "ヒ", 0x9B: "フ",
    0x9C: "ホ", 0x9D: "マ", 0x9E: "ミ", 0x9F: "ム",
    0xA0: "メ", 0xA1: "モ", 0xA2: "ヤ", 0xA3: "ユ",
    0xA4: "ヨ", 0xA5: "ラ", 0xA6: "ル", 0xA7: "レ",
    0xA8: "ロ", 0xA9: "ワ", 0xAA: "ヲ", 0xAB: "ン",
    0xAC: "ッ", 0xAD: "ャ", 0xAE: "ュ", 0xAF: "ョ",
    0xB0: "ィ", 0xB1: "あ", 0xB2: "い", 0xB3: "う",
    0xB4: "え", 0xB5: "お", 0xB6: "か", 0xB7: "き",
    0xB8: "く", 0xB9: "け", 0xBA: "こ", 0xBB: "さ",
    0xBC: "し", 0xBD: "す", 0xBE: "せ", 0xBF: "そ",
    0xC0: "た", 0xC1: "ち", 0xC2: "つ", 0xC3: "て",
    0xC4: "と", 0xC5: "な", 0xC6: "に", 0xC7: "ぬ",
    0xC8: "ね", 0xC9: "の", 0xCA: "は", 0xCB: "ひ",
    0xCC: "ふ", 0xCD: "へ", 0xCE: "ほ", 0xCF: "ま",
    0xD0: "み", 0xD1: "む", 0xD2: "め", 0xD3: "も",
    0xD4: "や", 0xD5: "ゆ", 0xD6: "よ", 0xD7: "ら",
    0xD8: "り", 0xD9: "る", 0xDA: "れ", 0xDB: "ろ",
    0xDC: "わ", 0xDD: "を", 0xDE: "ん", 0xDF: "っ",
    0xE0: "ゃ", 0xE1: "ゅ", 0xE2: "ょ", 0xE3: "ー",
    0xE6: "？", 0xE7: "！", 0xE8: "。", 0xE9: "ァ",
    0xEA: "ゥ", 0xEB: "ェ", 0xEC: "▷", 0xED: "▶",
    0xEE: "▼", 0xEF: "♂", 0xF0: "円", 0xF1: "×",
    0xF2: "．", 0xF3: "／", 0xF4: "，", 0xF5: "♀",
    0xF6: "０", 0xF7: "１", 0xF8: "２", 0xF9: "３",
    0xFA: "４", 0xFB: "５", 0xFC: "６", 0xFD: "７",
    0xFE: "８", 0xFF: "９",
}

# Codes the text engine writes when it stores a voiced kana directly.
PRE = {
    0x05: "ガ", 0x06: "ギ", 0x07: "グ", 0x08: "ゲ", 0x09: "ゴ",
    0x0A: "ザ", 0x0B: "ジ", 0x0C: "ズ", 0x0D: "ゼ", 0x0E: "ゾ",
    0x0F: "ダ", 0x10: "ヂ", 0x11: "ヅ", 0x12: "デ", 0x13: "ド",
    0x19: "バ", 0x1A: "ビ", 0x1B: "ブ", 0x1C: "ボ",
    0x26: "が", 0x27: "ぎ", 0x28: "ぐ", 0x29: "げ", 0x2A: "ご",
    0x2B: "ざ", 0x2C: "じ", 0x2D: "ず", 0x2E: "ぜ", 0x2F: "ぞ",
    0x30: "だ", 0x31: "ぢ", 0x32: "づ", 0x33: "で", 0x34: "ど",
    0x3A: "ば", 0x3B: "び", 0x3C: "ぶ", 0x3D: "べ", 0x3E: "ぼ",
    0x40: "パ", 0x41: "ピ", 0x42: "プ", 0x43: "ポ",
    0x44: "ぱ", 0x45: "ぴ", 0x46: "ぷ", 0x47: "ぺ", 0x48: "ぽ",
}

DAKUTEN = {
    "か": "が", "き": "ぎ", "く": "ぐ", "け": "げ", "こ": "ご",
    "さ": "ざ", "し": "じ", "す": "ず", "せ": "ぜ", "そ": "ぞ",
    "た": "だ", "ち": "ぢ", "つ": "づ", "て": "で", "と": "ど",
    "は": "ば", "ひ": "び", "ふ": "ぶ", "へ": "べ", "ほ": "ぼ",
    "カ": "ガ", "キ": "ギ", "ク": "グ", "ケ": "ゲ", "コ": "ゴ",
    "サ": "ザ", "シ": "ジ", "ス": "ズ", "セ": "ゼ", "ソ": "ゾ",
    "タ": "ダ", "チ": "ヂ", "ツ": "ヅ", "テ": "デ", "ト": "ド",
    "ハ": "バ", "ヒ": "ビ", "フ": "ブ", "ヘ": "ベ", "ホ": "ボ",
    "う": "ゔ", "ウ": "ヴ",
}
HANDAKUTEN = {
    "は": "ぱ", "ひ": "ぴ", "ふ": "ぷ", "へ": "ぺ", "ほ": "ぽ",
    "ハ": "パ", "ヒ": "ピ", "フ": "プ", "ヘ": "ペ", "ホ": "ポ",
}
VOICE = {0xE5: DAKUTEN, 0xE4: HANDAKUTEN}

WAITING = (
    "RetroArch is not answering on port 55355.\n"
    "Quit RetroArch and open it again."
)


def glyph(code: int, text_row: bool) -> str:
    if code in (0xE4, 0xE5):
        return "　"
    if code == 0x7F:
        return "　"
    if code in CHAR:
        return CHAR[code]
    if text_row and code in PRE:
        return PRE[code]
    return "　"


def _top_bars(rows: list[bytes]) -> list[tuple[int, int, int]]:
    bars = []
    for y, row in enumerate(rows):
        x = 0
        while x < WIDTH:
            if row[x] != 0x79:
                x += 1
                continue
            x2 = x + 1
            while x2 < WIDTH and row[x2] == 0x7A:
                x2 += 1
            if x2 < WIDTH and row[x2] == 0x7B:
                bars.append((x, y, x2))
                x = x2 + 1
            elif x2 > x + 1 and x2 < WIDTH and row[x2] == 0x79:
                # The corner was covered by the box that starts here.
                bars.append((x, y, x2))
                x = x2
            else:
                x += 1
    return bars


def _on_left_edge(boxes: list[tuple[int, int, int, int]], x: int, y: int) -> bool:
    return any(x1 == x and y1 <= y <= y2 for x1, y1, _x2, y2 in boxes)


def _finish_box(
    rows: list[bytes],
    x: int,
    y: int,
    x2: int,
    boxes: list[tuple[int, int, int, int]],
    overlap: bool,
) -> tuple[int, int, int, int] | None:
    def right_border(y2: int) -> bool:
        if rows[y2][x2] in (0x7C, 0x7E):
            return True
        return overlap and rows[y2][x2] in (0x79, 0x7C, 0x7D) and _on_left_edge(boxes, x2, y2)

    y2 = y + 1
    while y2 < HEIGHT and rows[y2][x] == 0x7C and right_border(y2):
        y2 += 1
    if y2 >= HEIGHT or y2 == y + 1 or rows[y2][x] != 0x7D or not right_border(y2):
        return None
    for mx in range(x + 1, x2):
        if rows[y2][mx] == 0x7A:
            continue
        return None
    return (x, y, x2, y2)


def _message_box_under_list(rows: list[bytes]) -> tuple[int, int, int, int] | None:
    # The mart list's bottom border is drawn on the message box's top border,
    # so the ┐ is gone. The clerk's line is still in the box.
    if rows[12][0] != 0x79 or rows[17][0] != 0x7D or rows[17][WIDTH - 1] != 0x7E:
        return None
    if any(rows[y][0] != 0x7C or rows[y][WIDTH - 1] != 0x7C for y in range(13, 17)):
        return None
    if any(rows[17][x] != 0x7A for x in range(1, WIDTH - 1)):
        return None
    return (0, 12, WIDTH - 1, 17)


def text_boxes(rows: list[bytes]) -> list[tuple[int, int, int, int]]:
    # Inclusive corners. A box drawn on top may cover the right edge of the one under it,
    # including the top corner, as the fight menu does.
    found: list[tuple[int, int, int, int]] = []
    bars = _top_bars(rows)
    for overlap in (False, True):
        for x, y, x2 in bars:
            if any(bx == x and by == y and bx2 == x2 for bx, by, bx2, _by2 in found):
                continue
            box = _finish_box(rows, x, y, x2, found, overlap)
            if box:
                found.append(box)
    covered = _message_box_under_list(rows)
    if covered and covered not in found:
        found.append(covered)
    return found


def _lines_in(rows: list[bytes], boxes: list[tuple[int, int, int, int]]) -> list[str]:
    shown = []
    for y, row in enumerate(rows):
        row_has_text = any(0x60 <= b <= 0xFF and b != 0x7F for b in row)
        chars = []
        for x, code in enumerate(row):
            inside = any(x1 < x < x2 and y1 < y < y2 for x1, y1, x2, y2 in boxes)
            if boxes and not inside:
                chars.append("　")
                continue
            ch = glyph(code, inside or row_has_text)
            if y:
                voiced = VOICE.get(rows[y - 1][x], {}).get(ch)
                if voiced:
                    ch = voiced
            chars.append(ch)
        line = "".join(chars).strip("　")
        if any(ch not in f"　{BOX}" for ch in line):
            shown.append(line)
    return shown


def visible_lines(screen: bytes) -> list[str]:
    rows = [screen[y * WIDTH:(y + 1) * WIDTH] for y in range(HEIGHT)]
    boxes = text_boxes(rows)
    if not boxes:
        return _lines_in(rows, [])
    shown = []
    for box in sorted(boxes, key=lambda item: (item[1], item[0])):
        shown.extend(_lines_in(rows, [box]))
    return shown


class Readout(NamedTuple):
    # dialogue is None when the message box is not open, and [] when it is blank.
    dialogue: list[str] | None
    sides: list[list[str]]
    loose: list[str]
    # None when the battle byte was not read. Any non-zero value is a battle.
    in_battle: bool | None = None
    notice: str = ""
    # A failed poll. The window keeps the last good screen until a read succeeds.
    failed: bool = False


def _rows(screen: bytes) -> list[bytes]:
    return [screen[y * WIDTH:(y + 1) * WIDTH] for y in range(HEIGHT)]


def readout(screen: bytes) -> Readout:
    rows = _rows(screen)
    found = text_boxes(rows)
    if not found:
        return Readout(None, [], _lines_in(rows, []))
    # The message box opens at the bottom left. The move list starts higher,
    # and the type box and the fight menu start further right.
    dialogue = None
    sides = []
    for box in sorted(found, key=lambda item: (item[1], item[0])):
        lines = _lines_in(rows, [box])
        if box[0] == 0 and box[1] == 12 and dialogue is None:
            dialogue = lines
        elif lines:
            sides.append(lines)
    return Readout(dialogue, sides, [])


def _level_row(row: bytes) -> bool:
    # The level mark is ぃ, and the digits sit in the next tiles.
    for index, tile in enumerate(row[:-1]):
        if tile == 0x6E and 0xF6 <= row[index + 1] <= 0xFF:
            return True
    return False


def _hp_bar(row: bytes) -> bool:
    # Ｃ is the left of the bar and Ｍ is the right. On this screen the bar
    # sits on the row above the level.
    return 0x62 in row and 0x6C in row


def choosing_pokemon(screen: bytes) -> bool:
    rows = _rows(screen)
    boxes = text_boxes(rows)
    if not any(box[0] == 0 and box[1] == 12 for box in boxes):
        return False
    return any(
        _level_row(rows[y]) and _hp_bar(rows[y - 1]) for y in range(1, 12)
    )


def spoken_lines(text: str) -> list[str]:
    skip = f"{BOX}{CURSORS}"
    lines = []
    for line in text.replace("\u2029", "\n").splitlines():
        cleaned = "".join(ch for ch in line if ch not in skip).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


# A line break with one of these after it is a new stretch. Anything else flows on.
BREAKS = "。！？…．．，"


def playback_groups(text: str) -> list[str]:
    # A wrapped sentence has no punctuation at the line break, so it is spoken
    # as one stretch. A blank line, or punctuation, keeps the gap.
    skip = f"{BOX}{CURSORS}"
    groups: list[str] = []
    current = ""
    for line in text.replace("\u2029", "\n").splitlines():
        cleaned = "".join(ch for ch in line if ch not in skip).strip()
        if not cleaned:
            if current:
                groups.append(current)
                current = ""
            continue
        current += cleaned
        if cleaned[-1] in BREAKS:
            groups.append(current)
            current = ""
    if current:
        groups.append(current)
    return groups


def speakable(text: str) -> str:
    return "\n".join(spoken_lines(text))


def utterance(line: str, *, slow: bool = False) -> str:
    # The blank between words is only spacing. VOICEVOX reads it as a comma.
    # Slow mode leaves the blank in so that pause comes back.
    if slow:
        return line
    return line.replace("\u3000", "").replace(" ", "")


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


def _plain(lines: list[str]) -> list[str]:
    return spoken_lines("\n".join(lines))


def _continues(old: str, new: str) -> bool:
    if new.startswith(old):
        return True
    if not old or len(new) < len(old) or not new.startswith(old[:-1]):
        return False
    changed = new[len(old) - 1]
    base = old[-1]
    return DAKUTEN.get(base) == changed or HANDAKUTEN.get(base) == changed


def _grew(old: list[str], new: list[str]) -> bool:
    # Still the same page: existing lines only lengthen, and a line may gain ゛ or ゜.
    if not old or len(new) < len(old):
        return False
    return all(_continues(before, after) for before, after in zip(old, new))


def _departed(old: list[str], new: list[str]) -> list[str]:
    # A scroll leaves the bottom line on screen. Anything above it has gone.
    if not new:
        return old
    overlap = min(len(old), len(new))
    for size in range(overlap, 0, -1):
        if old[-size:] == new[:size]:
            return old[:-size]
    return old


class DialogueHistory:
    def __init__(self) -> None:
        self._pages: list[list[str]] = []
        self._gaps: list[bool] = []
        self._settled: list[str] = []
        self._live: list[str] = []
        self._repeats = 0
        self._empty_since: float | None = None
        self._restore_ok = False
        self._gap_next = False
        self._pending_gap = False
        self._battle: bool | None = None
        self._battle_now: bool | None = None
        # Every kept page, including ones the window has dropped.
        self._archive: list[tuple[bool | None, bool, list[str]]] = []

    def set_battle(self, in_battle: bool | None) -> None:
        # The latest fight flag. A speech already on screen keeps the flag it started with.
        if in_battle is None:
            return
        self._battle_now = in_battle
        if self._battle is None:
            self._battle = in_battle

    def _same_kept_page(self, lines: list[str]) -> bool:
        # A page kept in the other log is a new speech, even when the words match.
        return bool(
            lines
            and self._pages
            and lines == self._pages[-1]
            and self._archive
            and self._archive[-1][0] == self._battle
        )

    def _short_return(self, now: float) -> bool:
        return self._empty_since is not None and now - self._empty_since < MENU_GAP

    def _uncover(self, lines: list[str], now: float) -> bool:
        # The switch menu covers the message box, so the line looks like it left.
        # When the same line comes back soon, it is still the one already kept.
        if (
            self._same_kept_page(lines)
            and not self._live
            and not self._settled
            and self._short_return(now)
        ):
            self._pop_kept()
            self._settled = list(lines)
            self._live = list(lines)
            self._repeats = 1
            self._empty_since = None
            self._restore_ok = False
            return True
        return False

    def separate(self) -> None:
        # Overworld and battle are different speeches. The next new line starts one.
        self._pending_gap = True

    def _apply_separate(self, lines: list[str]) -> None:
        if not self._pending_gap or not lines:
            return
        previous = self._live or self._settled
        if previous and _grew(previous, lines):
            return
        if previous:
            page = self._live or self._settled
            if page and not (self._pages and self._pages[-1] == page):
                # Keep the gap this page already had. The fight break is the next speech.
                self._push(page)
            self._settled = []
        if self._pages or self._settled:
            self._gap_next = True
        self._pending_gap = False
        # The page stored above stays in the log it started in. The next speech switches.
        if self._battle_now is not None:
            self._battle = self._battle_now

    def note(self, lines: list[str], now: float) -> None:
        lines = _plain(lines)
        # The mart list is drawn on the message box's top edge, so the box
        # vanishes on the next poll. The line just finished has not sat still,
        # and without this it leaves the window.
        if (
            not lines
            and self._live
            and self._live != self._settled
            and (not self._settled or _grew(self._settled, self._live))
        ):
            self._settled = list(self._live)
        if lines != self._live:
            self._apply_separate(lines)
            if self._uncover(lines, now):
                return
        if lines == self._live:
            self._repeats += 1
        else:
            self._live = lines
            self._repeats = 0
        if not lines:
            if self._empty_since is None:
                self._empty_since = now
        elif self._empty_since is not None:
            # The page is kept only after it sits still, so remember whether
            # this return was soon enough to be the same speech.
            self._restore_ok = self._short_return(now)
            if now - self._empty_since >= SPEECH_GAP and (self._pages or self._settled):
                self._gap_next = True
            self._empty_since = None
        # A scroll passes through a broken frame. Wait until the text sits still
        # before keeping what left, or that frame is stored as its own page.
        if self._repeats < 1 or lines == self._settled:
            return
        self._commit(lines, self._restore_ok)
        self._restore_ok = False

    def _commit(self, lines: list[str], restore: bool = False) -> None:
        old = self._settled
        if restore and not old and self._same_kept_page(lines):
            # The box only blinked, or a menu covered it. The same page came back.
            self._pop_kept()
            self._settled = lines
            return
        if old and not lines:
            self._push(old)
        elif old and not _grew(old, lines):
            left = _departed(old, lines)
            if left:
                self._push(left)
        self._settled = lines

    def _bridge(self) -> list[str]:
        # Lines that have left the box but have not been kept yet.
        old = self._settled
        live = self._live
        if not old or old == live:
            return []
        if live and _grew(old, live):
            return []
        if not live:
            return old
        return _departed(old, live)

    def _push(self, lines: list[str]) -> None:
        if self._pages and self._pages[-1] == lines and not self._gap_next:
            return
        self._pages.append(lines)
        self._gaps.append(self._gap_next)
        self._archive.append((self._battle, self._gap_next, list(lines)))
        self._gap_next = False
        while sum(len(page) for page in self._pages) > 60 and len(self._pages) > 1:
            self._pages.pop(0)
            self._gaps.pop(0)
        if self._gaps:
            self._gaps[0] = False

    def _head(self) -> list[str]:
        kept: list[str] = []
        for gap, page in zip(self._gaps, self._pages):
            if gap and kept:
                kept.append("")
            kept.extend(page)
        kept.extend(self._bridge())
        return kept

    def text(self) -> str:
        out = self._head()
        if self._live:
            if self._gap_next and out:
                out.append("")
            out.extend(self._live)
        return "\n".join(out)

    def live_offset(self) -> int | None:
        # The live page is the one still on the game screen. Older pages sit above it.
        if not self._live:
            return None
        head = self._head()
        if not head:
            return 0
        gap = 2 if self._gap_next else 1
        return len("\n".join(head)) + gap

    def _pop_kept(self) -> None:
        self._pages.pop()
        self._gap_next = self._gaps.pop()
        self._archive.pop()

    def logged(self, in_battle: bool) -> tuple[list[list[str]], bool]:
        # Speeches for one play log, and whether the last one is still on screen.
        speeches: list[list[str]] = []

        def add(page: list[str], gap: bool) -> None:
            if not page:
                return
            if gap or not speeches:
                speeches.append(list(page))
            else:
                speeches[-1].extend(page)

        for battle, gap, page in self._archive:
            if battle is in_battle:
                add(page, gap)
        open_now = False
        if self._battle is in_battle:
            bridge = self._bridge()
            if bridge:
                add(bridge, False)
                open_now = True
            if self._live:
                add(self._live, bool(self._gap_next) and bool(speeches))
                open_now = True
        return speeches, open_now


def render_log(speeches: list[list[str]], last_open: bool) -> str:
    # A trailing blank line means the last speech has left the box. While it is
    # still on screen the file ends on that speech, so a restart continues it.
    parts = ["\n".join(speech) for speech in speeches if speech]
    if not parts:
        return ""
    text = "\n\n".join(parts) + "\n"
    if not last_open:
        text += "\n"
    return text


def parse_log(text: str) -> tuple[list[list[str]], list[str] | None]:
    if not text:
        return [], None
    closed = text.endswith("\n\n")
    body = text[:-2] if closed else text[:-1] if text.endswith("\n") else text
    if not body:
        return [], None
    speeches = [block.split("\n") for block in body.split("\n\n")]
    if closed:
        return speeches, None
    return speeches[:-1], speeches[-1]


def _overlap_tail(old: list[str], new: list[str]) -> int:
    for size in range(min(len(old), len(new)), 0, -1):
        if old[-size:] == new[:size]:
            return size
    return 0


def _same_open_speech(old: list[str], new: list[str], continued: bool = False) -> bool:
    # After a restart the open line may still be on screen, or it may have
    # scrolled. A new speech that only starts with the old text is not that line.
    # Once this session has continued it, later typing can still lengthen it.
    if old == new or _overlap_tail(old, new) > 0:
        return True
    return continued and _grew(old, new)


def _merge_open(old: list[str], new: list[str]) -> list[str]:
    if _grew(old, new):
        return list(new)
    size = _overlap_tail(old, new)
    if size and len(new) > size:
        return old[:-size] + list(new)
    if size:
        return list(old)
    return list(new)


class LogFile:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.error = ""
        self.raw = ""
        self._speeches: list[list[str]] = []
        self._open: list[str] | None = None
        try:
            if path.is_file():
                self.raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            self.error = f"Could not read {path.name}: {error}"
            return
        self._speeches, self._open = parse_log(self.raw)
        self._continued = False

    def update(self, speeches: list[list[str]], last_open: bool) -> None:
        if self.error:
            return
        pending = [speech for speech in speeches if speech]
        if not pending:
            return
        text = self._compose(pending, last_open)
        if text == self.raw:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(str(self.path) + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(self.path)
        self.raw = text

    def _compose(self, speeches: list[list[str]], last_open: bool) -> str:
        base = [list(speech) for speech in self._speeches]
        pending = [list(speech) for speech in speeches]
        if self._open is not None:
            if _same_open_speech(self._open, pending[0], self._continued):
                pending[0] = _merge_open(self._open, pending[0])
                self._continued = True
            else:
                base.append(list(self._open))
        return render_log(base + pending, last_open)


class PlayLogs:
    def __init__(self, folder: Path) -> None:
        self.overworld = LogFile(folder / "overworld.txt")
        self.battle = LogFile(folder / "battle.txt")

    def update(self, history: DialogueHistory) -> str:
        errors: list[str] = []
        for in_battle, log in ((False, self.overworld), (True, self.battle)):
            speeches, last_open = history.logged(in_battle)
            try:
                log.update(speeches, last_open)
            except OSError as error:
                log.error = f"Could not write {log.path.name}: {error}"
            if log.error:
                errors.append(log.error)
        return " ".join(errors)


def read_core_memory(addr: int, length: int) -> bytes:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.4)
    try:
        sock.sendto(f"READ_CORE_MEMORY {addr:X} {length}\n".encode(), ("127.0.0.1", PORT))
        packet = sock.recv(8192)
    except TimeoutError:
        raise ConnectionError(WAITING) from None
    finally:
        sock.close()
    reply = packet.decode("ascii", "replace").strip()
    if not reply.startswith("READ_CORE_MEMORY"):
        raise ConnectionError(reply or WAITING)
    payload = reply[len("READ_CORE_MEMORY"):].strip()
    got_addr, _, rest = payload.partition(" ")
    if rest.startswith("-1") or not rest:
        detail = rest.removeprefix("-1").strip()
        if "memory map" in detail or "descriptor" in detail:
            raise ConnectionError("RetroArch is up. Load the game.")
        raise ConnectionError(detail or "RetroArch could not read the screen.")
    try:
        answered = int(got_addr, 16)
        data = bytes(int(part, 16) for part in rest.split())
    except ValueError:
        raise ConnectionError("RetroArch could not read the screen.") from None
    # Keep a reply only when it is the requested address and the requested length.
    if answered != addr or len(data) != length:
        raise ConnectionError("RetroArch could not read the screen.")
    return data


def read_tilemap() -> bytes:
    return read_core_memory(TILEMAP, WIDTH * HEIGHT)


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


class Reader(QThread):
    updated = pyqtSignal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self._run = True

    def stop(self) -> None:
        self._run = False

    def run(self) -> None:
        while self._run:
            try:
                screen = read_tilemap()
                in_battle = bool(read_core_memory(BATTLE_FLAG, 1)[0])
                got = readout(screen)._replace(
                    in_battle=in_battle,
                    notice=CHOOSING_POKEMON if in_battle and choosing_pokemon(screen) else "",
                )
                if got.dialogue is not None or got.sides or got.loose:
                    status = "Select the words, then Play."
                else:
                    status = "Connected. No text on the screen."
            except ConnectionError as error:
                status = str(error)
                got = Readout(None, [], [], failed=True)
            except Exception as error:
                status = str(error)
                got = Readout(None, [], [], failed=True)
            self.updated.emit(status, got)
            self.msleep(250)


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


def default_settings() -> dict:
    return {"speaker": SPEAKER, "slow": False, "yomitanUrl": YOMITAN}


def _valid_speaker(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def read_settings(path: Path | None = None) -> tuple[dict, str]:
    target = CONFIG if path is None else path
    settings = default_settings()
    try:
        text = target.read_text(encoding="utf-8")
    except FileNotFoundError:
        return settings, ""
    except (OSError, UnicodeDecodeError):
        return settings, "The settings file could not be read. Using the defaults."
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return settings, "The settings file is not valid JSON. Using the defaults."
    if not isinstance(data, dict):
        return settings, "The settings file is not a JSON object. Using the defaults."
    ignored: list[str] = []
    if "speaker" in data:
        if _valid_speaker(data["speaker"]):
            settings["speaker"] = data["speaker"]
        else:
            ignored.append("speaker")
    if "slow" in data:
        if isinstance(data["slow"], bool):
            settings["slow"] = data["slow"]
        else:
            ignored.append("slow")
    if "saveDir" in data:
        if isinstance(data["saveDir"], str):
            settings["saveDir"] = data["saveDir"]
        else:
            ignored.append("saveDir")
    if "yomitanUrl" in data:
        if _valid_yomitan_url(data["yomitanUrl"]):
            settings["yomitanUrl"] = str(data["yomitanUrl"]).strip().rstrip("/")
        else:
            ignored.append("yomitanUrl")
    for key, value in data.items():
        if key not in ("speaker", "slow", "saveDir", "yomitanUrl"):
            settings[key] = value
    warning = ""
    if ignored:
        warning = "Ignoring invalid settings: " + ", ".join(ignored) + ". Using the defaults."
    return settings, warning


def load_settings(path: Path | None = None) -> dict:
    settings, _warning = read_settings(path)
    return settings


def _write_settings(settings: dict, path: Path | None = None) -> None:
    target = CONFIG if path is None else path
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(str(target) + ".tmp")
    temporary.write_text(json.dumps(settings), encoding="utf-8")
    temporary.replace(target)


def save_settings(speaker: int, slow: bool) -> None:
    settings = load_settings()
    settings["speaker"] = speaker
    settings["slow"] = slow
    _write_settings(settings)


def remember_save_dir(path: str) -> None:
    settings = load_settings()
    settings["saveDir"] = str(Path(path).expanduser().parent)
    _write_settings(settings)


def state_home() -> Path:
    configured = os.environ.get("XDG_STATE_HOME", "")
    if configured and Path(configured).is_absolute():
        return Path(configured)
    return Path.home() / ".local" / "state"


def state_dir() -> Path:
    return state_home() / APP_ID


def resolve_log_dir(legacy: Path | None = None, dest: Path | None = None) -> Path:
    source = LEGACY_LOG_DIR if legacy is None else legacy
    target = state_dir() if dest is None else dest
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:
        return source if source.is_dir() else target
    for name in LOG_NAMES:
        old = source / name
        new = target / name
        if old.is_file() and not new.exists():
            try:
                new.write_bytes(old.read_bytes())
            except OSError:
                pass
    return target


def save_start(folder: object, name: str) -> str:
    # The next Save mp3 opens in the last folder that was used.
    path = Path(folder).expanduser() if isinstance(folder, str) and folder else Path.home()
    if not path.is_dir():
        path = Path.home()
    return str(path / name)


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


def card_from_lines(selected: str, lines: list[str]) -> tuple[str, str] | None:
    reading = utterance(speakable(selected.replace("\u2029", "\n")).replace("\n", ""))
    if not reading:
        return None
    sentence = "".join(utterance(speakable(line)) for line in lines)
    return reading, sentence


POKEMON_DECK = "ポケモンブルー (gen 1)"


def anki_query_reading(reading: str) -> str:
    escaped = reading.replace("\\", "\\\\").replace('"', '\\"')
    return f'deck:"{POKEMON_DECK}" note:Pokemon Reading:"{escaped}"'


def anki(action: str, **params: object) -> object:
    payload = json.dumps({"action": action, "version": 6, "params": params}).encode()
    request = urllib.request.Request(
        "http://127.0.0.1:8765",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as reply:
            body = json.loads(reply.read().decode())
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise ConnectionError("Anki is not open.") from error
    if body.get("error"):
        raise ConnectionError(str(body["error"]))
    return body.get("result")


def _valid_yomitan_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    return text.startswith("http://") or text.startswith("https://")


def yomitan_url(settings: dict | None = None) -> str:
    data = load_settings() if settings is None else settings
    url = data.get("yomitanUrl", YOMITAN)
    if _valid_yomitan_url(url):
        return str(url).strip().rstrip("/")
    return YOMITAN


def yomitan(path: str, body: object | None = None, url: str | None = None) -> object:
    base = (url or yomitan_url()).rstrip("/")
    payload = b"{}" if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        base + "/" + path.lstrip("/"),
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as reply:
            return json.loads(reply.read().decode())
    except urllib.error.HTTPError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise ConnectionError(YOMITAN_DOWN) from error


def clean_lookup_text(text: str) -> str:
    skip = f"{BOX}{CURSORS}{LOOKUP_BREAKS}"
    return "".join(ch for ch in text.replace("\u2029", "") if ch not in skip)


def _lookup_boundary(ch: str) -> bool:
    return ch in LOOKUP_BREAKS or ch in BOX or ch in CURSORS


def lookup_span(text: str, index: int) -> tuple[int, int]:
    if not text:
        return 0, 0
    if index >= len(text):
        index = len(text) - 1
    if index < 0:
        index = 0
    if _lookup_boundary(text[index]):
        if index > 0 and not _lookup_boundary(text[index - 1]):
            index -= 1
        else:
            return index, index
    start = index
    while start > 0 and not _lookup_boundary(text[start - 1]):
        start -= 1
    end = index + 1
    while end < len(text) and not _lookup_boundary(text[end]):
        end += 1
    return start, end


def lookup_term_at(text: str, index: int) -> str:
    start, end = lookup_span(text, index)
    return clean_lookup_text(text[start:end])


def scan_from(text: str, index: int) -> str:
    if not text:
        return ""
    if index >= len(text):
        index = max(0, len(text) - 1)
    if index < 0:
        index = 0
    chunk = text[index : index + SCAN_LENGTH].split("\n", 1)[0]
    return lookup_term_at(chunk, 0) or clean_lookup_text(chunk)


def tokens_from_tokenize(data: object) -> list[str]:
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not data:
        return []
    first = data[0]
    if not isinstance(first, dict):
        return []
    content = first.get("content")
    if not isinstance(content, list):
        return []
    tokens: list[str] = []
    for item in content:
        if isinstance(item, str):
            tokens.append(item)
        elif isinstance(item, dict) and isinstance(item.get("text"), str):
            tokens.append(item["text"])
        elif isinstance(item, list):
            parts = []
            for part in item:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    parts.append(part["text"])
                elif isinstance(part, str):
                    parts.append(part)
            tokens.append("".join(parts))
    return tokens


def token_at(tokens: list[str], text: str, index: int) -> str:
    if not tokens:
        return ""
    joined = "".join(tokens)
    if joined != text and clean_lookup_text(joined) != clean_lookup_text(text):
        # Token text can drop or keep spacing. Fall back when it cannot be lined up.
        if not text.startswith(joined) and joined not in text:
            return ""
    pos = 0
    if index >= len(text):
        index = max(0, len(text) - 1)
    for token in tokens:
        nxt = pos + len(token)
        if pos <= index < nxt or (index == len(text) and nxt == len(joined)):
            return clean_lookup_text(token)
        pos = nxt
    return ""


def _plain_text(node: object) -> str:
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        return str(node)
    if isinstance(node, list):
        return "".join(_plain_text(item) for item in node)
    if not isinstance(node, dict):
        return ""
    if node.get("tag") == "rt":
        return ""
    if "content" in node:
        return _plain_text(node.get("content"))
    if "text" in node:
        return _plain_text(node.get("text"))
    return ""


def _glossary_items(node: object) -> list[str]:
    found: list[str] = []
    if isinstance(node, list):
        for item in node:
            found.extend(_glossary_items(item))
        return found
    if not isinstance(node, dict):
        return found
    data = node.get("data")
    if isinstance(data, dict) and data.get("content") == "glossary":
        content = node.get("content")
        items = content if isinstance(content, list) else [content]
        for item in items:
            text = _plain_text(item).strip()
            if text:
                found.append(text)
        return found
    if "content" in node:
        found.extend(_glossary_items(node.get("content")))
    return found


def _glosses_from(node: object) -> list[str]:
    if isinstance(node, str):
        text = node.strip()
        return [text] if text else []
    if isinstance(node, list):
        glosses: list[str] = []
        for item in node:
            glosses.extend(_glosses_from(item))
        return glosses
    if not isinstance(node, dict):
        return []
    glossary = node.get("glossary")
    if isinstance(glossary, list):
        return [str(item).strip() for item in glossary if str(item).strip()]
    if isinstance(glossary, str) and glossary.strip():
        return [glossary.strip()]
    if "entries" in node:
        return _glosses_from(node.get("entries"))
    found = _glossary_items(node)
    if found:
        return found
    text = _plain_text(node).strip()
    return [text] if text else []


def _tag_names(tags: object) -> list[str]:
    names: list[str] = []
    if isinstance(tags, str) and tags.strip():
        return [tags.strip()]
    if not isinstance(tags, list):
        return names
    for tag in tags:
        if isinstance(tag, str) and tag.strip():
            names.append(tag.strip())
        elif isinstance(tag, dict):
            name = tag.get("name")
            if isinstance(name, str) and name.strip() and name.strip() not in names:
                names.append(name.strip())
    return names


def _frequency_labels(freqs: object) -> list[str]:
    labels: list[str] = []
    if not isinstance(freqs, list):
        return labels
    for item in freqs:
        if isinstance(item, str) and item.strip():
            labels.append(item.strip())
        elif isinstance(item, dict):
            display = item.get("displayValue")
            if isinstance(display, str) and display.strip():
                labels.append(display.strip())
            elif item.get("frequency") is not None:
                labels.append(str(item["frequency"]))
    return labels


class LookupHit(NamedTuple):
    term: str
    reading: str
    dictionary: str
    glosses: list[str]
    tags: list[str]
    frequencies: list[str]


def _parse_dictionary_entry(entry: object) -> LookupHit | None:
    if not isinstance(entry, dict):
        if isinstance(entry, str) and entry.strip():
            return LookupHit(entry.strip(), "", "", [entry.strip()], [], [])
        return None
    term = ""
    reading = ""
    tags: list[str] = []
    headwords = entry.get("headwords")
    if isinstance(headwords, list) and headwords:
        head = headwords[0] if isinstance(headwords[0], dict) else {}
        if isinstance(head, dict):
            if isinstance(head.get("term"), str):
                term = head["term"]
            if isinstance(head.get("reading"), str):
                reading = head["reading"]
            tags.extend(_tag_names(head.get("tags")))
    if not term and isinstance(entry.get("term"), str):
        term = entry["term"]
    if not reading and isinstance(entry.get("reading"), str):
        reading = entry["reading"]
    dictionary = ""
    glosses: list[str] = []
    definitions = entry.get("definitions")
    if isinstance(definitions, list):
        for definition in definitions:
            if isinstance(definition, dict):
                if not dictionary:
                    name = definition.get("dictionaryAlias") or definition.get("dictionary")
                    if isinstance(name, str):
                        dictionary = name
                tags.extend(name for name in _tag_names(definition.get("tags")) if name not in tags)
            glosses.extend(_glosses_from(definition))
    elif definitions is not None:
        glosses.extend(_glosses_from(definitions))
    if not glosses:
        glosses.extend(_glosses_from(entry.get("glossary")))
    if not dictionary:
        name = entry.get("dictionaryAlias") or entry.get("dictionary")
        if isinstance(name, str):
            dictionary = name
    tags.extend(name for name in _tag_names(entry.get("tags")) if name not in tags)
    frequencies = _frequency_labels(entry.get("frequencies"))
    if not term and not glosses:
        return None
    return LookupHit(term, reading, dictionary, glosses, tags, frequencies)


def parse_term_entries(data: object) -> list[LookupHit]:
    if isinstance(data, list):
        hits: list[LookupHit] = []
        for item in data:
            hits.extend(parse_term_entries(item))
        return hits
    if not isinstance(data, dict):
        return []
    entries = data.get("dictionaryEntries")
    if entries is None and ("headwords" in data or "definitions" in data or "term" in data):
        hit = _parse_dictionary_entry(data)
        return [hit] if hit is not None else []
    if not isinstance(entries, list):
        return []
    hits = []
    for entry in entries:
        hit = _parse_dictionary_entry(entry)
        if hit is not None:
            hits.append(hit)
    return hits


def format_lookup(query: str, hits: list[LookupHit]) -> str:
    if not hits:
        return f"No definition for {query}." if query else "Click a word to look it up."
    blocks = []
    for hit in hits:
        head = hit.term or query
        if hit.reading and hit.reading != head:
            head = f"{head}  {hit.reading}"
        lines = [head]
        meta = [part for part in (hit.dictionary, " ".join(hit.tags), " ".join(hit.frequencies)) if part]
        if meta:
            lines.append(" · ".join(meta))
        lines.extend(hit.glosses)
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def lookup_candidates(line: str, index: int, selected: str, url: str) -> list[str]:
    chosen = clean_lookup_text(selected)
    if chosen:
        return [chosen]
    terms: list[str] = []
    try:
        parsed = yomitan(
            "tokenize",
            {"text": line, "scanLength": SCAN_LENGTH, "parser": "scanning-parser"},
            url,
        )
        token = token_at(tokens_from_tokenize(parsed), line, index)
        if token:
            terms.append(token)
    except ConnectionError:
        raise
    except Exception:
        pass
    local = lookup_term_at(line, index)
    if local:
        terms.append(local)
    scanned = scan_from(line, index)
    if scanned:
        terms.append(scanned)
    seen: list[str] = []
    for term in terms:
        if term and term not in seen:
            seen.append(term)
    return seen


def lookup_word(line: str, index: int, selected: str, sentence: str, url: str) -> dict:
    terms = lookup_candidates(line, index, selected, url)
    hits: list[LookupHit] = []
    query = terms[0] if terms else ""
    for term in terms:
        data = yomitan("termEntries", {"term": term}, url)
        hits = parse_term_entries(data)
        query = term
        if hits:
            break
    first = hits[0] if hits else None
    return {
        "query": query,
        "term": (first.term if first and first.term else query),
        "reading": (first.reading if first and first.reading else query),
        "gloss": (first.glosses[0] if first and first.glosses else ""),
        "sentence": sentence,
        "text": format_lookup(query, hits),
        "found": bool(hits),
    }


class Lookup(QThread):
    result = pyqtSignal(int, str, object)

    def __init__(
        self,
        generation: int,
        line: str,
        index: int,
        selected: str,
        sentence: str,
        url: str,
    ) -> None:
        super().__init__()
        self._generation = generation
        self._line = line
        self._index = index
        self._selected = selected
        self._sentence = sentence
        self._url = url

    def run(self) -> None:
        try:
            payload = lookup_word(
                self._line, self._index, self._selected, self._sentence, self._url
            )
            self.result.emit(self._generation, "", payload)
        except Exception as error:
            self.result.emit(self._generation, str(error), None)


class CardDialog(QDialog):
    def __init__(
        self,
        word: str,
        reading: str,
        sentence: str,
        parent: QWidget | None = None,
        meaning: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Anki card")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setMinimumWidth(420)
        font = QFont("WenQuanYi Zen Hei Mono", 14)
        self.word = QLineEdit(word)
        self.reading = QLineEdit(reading)
        self.part = QComboBox()
        self.part.setEditable(True)
        self.part.addItems(
            ["", "noun", "verb", "い-adjective", "な-adjective", "adverb", "particle", "auxiliary", "expression", "conjunction", "interjection"]
        )
        self.part.setCurrentText("")
        self.meaning = QLineEdit(meaning)
        self.sentence = QLineEdit(sentence)
        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(72)
        for field in (self.word, self.reading, self.part, self.meaning, self.sentence, self.notes):
            field.setFont(font)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        form = QFormLayout()
        form.addRow("Word", self.word)
        form.addRow("Reading", self.reading)
        form.addRow("Part of speech", self.part)
        form.addRow("Meaning", self.meaning)
        form.addRow("Sentence", self.sentence)
        form.addRow("Notes", self.notes)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        add = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if add is not None:
            add.setText("Add")
        buttons.accepted.connect(self._add)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.message)
        layout.addWidget(buttons)

    def _add(self) -> None:
        reading = self.reading.text().strip()
        if not reading:
            self.message.setText("The reading is empty.")
            return
        word = self.word.text().strip() or reading
        try:
            existing = anki("findNotes", query=anki_query_reading(reading))
            if existing:
                self.message.setText("That reading is already in the Pokémon deck.")
                return
            anki(
                "addNote",
                note={
                    "deckName": POKEMON_DECK,
                    "modelName": "Pokemon",
                    "fields": {
                        "Word": word,
                        "Reading": reading,
                        "Part of speech": self.part.currentText().strip(),
                        "Meaning": self.meaning.text().strip(),
                        "Sentence": self.sentence.text().strip(),
                        "Notes": self.notes.toPlainText().strip(),
                        "Picture": "",
                        "Audio": "",
                    },
                    "options": {"allowDuplicate": False},
                    "tags": [],
                },
            )
        except ConnectionError as error:
            self.message.setText(str(error))
            return
        self.accept()


class Window(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SameBoy text")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.resize(520, 740)
        self._status = ""
        self._base_status = ""
        self._player: Player | None = None
        self._recorder: Recorder | None = None
        self._lookup_worker: Lookup | None = None
        self._lookups: list[Lookup] = []
        self._lookup_generation = 0
        self._lookup: dict | None = None
        self._clear_after_play = False
        self._playing: QPlainTextEdit | None = None
        self._focused: QPlainTextEdit | None = None
        self._in_battle: bool | None = None
        self.history = DialogueHistory()
        self.logs = PlayLogs(resolve_log_dir())
        self.side_views: list[QPlainTextEdit] = []
        saved, settings_warning = read_settings()
        self._yomitan_url = yomitan_url(saved)
        log_warning = " ".join(
            error for error in (self.logs.overworld.error, self.logs.battle.error) if error
        )
        self._file_notice = " ".join(
            part for part in (settings_warning, log_warning) if part
        )

        self.status = QLabel(self._file_notice or "Looking for RetroArch…")
        self.status.setWordWrap(True)
        self.dialogue_view = self._make_view()
        self._focused = self.dialogue_view
        self.side_host = QWidget()
        self.side_layout = QVBoxLayout(self.side_host)
        self.side_layout.setContentsMargins(0, 8, 0, 0)
        self.side_layout.setSpacing(8)
        self.side_host.hide()
        self.lookup_view = QPlainTextEdit()
        self.lookup_view.setReadOnly(True)
        self.lookup_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.lookup_view.setFont(QFont("WenQuanYi Zen Hei Mono", 14))
        self.lookup_view.setMinimumHeight(120)
        self.lookup_view.setPlaceholderText("Click a word to look it up.")

        ui_font = QFont("WenQuanYi Zen Hei Mono", 12)
        self.voice_box = QComboBox()
        self.style_box = QComboBox()
        self.voice_box.setFont(ui_font)
        self.style_box.setFont(ui_font)
        self._fill_voices(load_voices(), saved["speaker"])
        self.voice_box.currentIndexChanged.connect(self._voice_changed)
        self.style_box.currentIndexChanged.connect(self._save_voice)
        self.slow_box = QCheckBox("Slow")
        self.slow_box.setChecked(saved["slow"])
        self.slow_box.toggled.connect(self._save_voice)
        self.card_btn = QPushButton("Card")
        self.card_btn.clicked.connect(self.make_card)
        self.lookup_btn = QPushButton("Look up")
        self.lookup_btn.clicked.connect(self.look_up)
        self.lookup_card_btn = QPushButton("Card from lookup")
        self.lookup_card_btn.clicked.connect(self.card_from_lookup)
        self.lookup_card_btn.setEnabled(False)
        self.export_btn = QPushButton("Export")
        self.export_btn.clicked.connect(self.export_history)
        self.save_btn = QPushButton("Save mp3")
        self.save_btn.clicked.connect(self.save_mp3)
        self.play_btn = QPushButton("Play selection")
        self.play_btn.clicked.connect(self.play)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.clicked.connect(self.stop_audio)
        self.stop_btn.setEnabled(False)

        layout = QVBoxLayout(self)
        layout.addWidget(self.status)
        layout.addWidget(self.dialogue_view, 2)
        layout.addWidget(self.side_host, 1)
        layout.addWidget(self.lookup_view, 1)
        voices = QHBoxLayout()
        voices.addWidget(self.voice_box, 1)
        voices.addWidget(self.style_box, 1)
        voices.addWidget(self.slow_box)
        layout.addLayout(voices)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.lookup_btn)
        row.addWidget(self.lookup_card_btn)
        row.addWidget(self.card_btn)
        row.addWidget(self.export_btn)
        row.addWidget(self.save_btn)
        row.addWidget(self.play_btn)
        row.addWidget(self.stop_btn)
        layout.addLayout(row)

        app = QApplication.instance()
        if app is not None:
            app.focusChanged.connect(self._mark_focus)
        self._mark_focus()

        self.reader = Reader()
        self.reader.updated.connect(self.on_screen)
        self.reader.start()

    def eventFilter(self, obj, event) -> bool:
        if (
            event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
            and isinstance(obj, QPlainTextEdit)
            and obj in self._views()
        ):
            QTimer.singleShot(0, lambda view=obj: self._lookup_from_view(view))
        return super().eventFilter(obj, event)

    def _make_view(self) -> QPlainTextEdit:
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        view.setFont(QFont("WenQuanYi Zen Hei Mono", 18))
        view.setTabChangesFocus(True)
        view.setMinimumHeight(72)
        view.installEventFilter(self)
        return view

    def _views(self) -> list[QPlainTextEdit]:
        return [self.dialogue_view, *self.side_views]

    def _mark_focus(self, _old=None, new=None) -> None:
        # Play is a button, so the click moves focus off the text. Remember the box.
        if isinstance(new, QPlainTextEdit) and new in self._views():
            self._focused = new
        elif new is None:
            current = QApplication.focusWidget()
            if isinstance(current, QPlainTextEdit) and current in self._views():
                self._focused = current
        if self._focused not in self._views():
            self._focused = None
        chosen = (
            "QPlainTextEdit { border: 2px solid palette(highlight);"
            " background: palette(base); color: palette(text); }"
        )
        quiet = (
            "QPlainTextEdit { border: 1px solid palette(mid);"
            " background: palette(base); color: palette(text); }"
        )
        for view in self._views():
            style = chosen if view is self._focused else quiet
            if view.styleSheet() != style:
                view.setStyleSheet(style)

    def _replace(self, view: QPlainTextEdit, text: str) -> bool:
        if view.toPlainText() == text:
            return False
        cursor = view.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        point = cursor.position()
        view.setPlainText(text)
        limit = len(text)
        cursor = view.textCursor()
        if start != end:
            cursor.setPosition(min(start, limit))
            cursor.setPosition(min(end, limit), QTextCursor.MoveMode.KeepAnchor)
        else:
            cursor.setPosition(min(point, limit))
        view.setTextCursor(cursor)
        return True

    def _follow_live(self) -> None:
        # History stays on screen, so a new overworld line would sit below the fold
        # and Play would keep reading the old line the cursor was left on.
        offset = self.history.live_offset()
        view = self.dialogue_view
        if offset is None or view.textCursor().hasSelection():
            return
        cursor = view.textCursor()
        if cursor.position() < offset:
            cursor.setPosition(min(offset, len(view.toPlainText())))
            view.setTextCursor(cursor)
        view.verticalScrollBar().setValue(view.verticalScrollBar().maximum())

    def _show_sides(self, sides: list[list[str]]) -> None:
        texts = ["\n".join(lines) for lines in sides]
        if len(texts) != len(self.side_views):
            if self._focused in self.side_views:
                self._focused = None
            if self._playing in self.side_views:
                self._playing = None
            while self.side_layout.count():
                item = self.side_layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            self.side_views = []
            for text in texts:
                view = self._make_view()
                view.setPlainText(text)
                self.side_layout.addWidget(view)
                self.side_views.append(view)
        else:
            for view, text in zip(self.side_views, texts):
                self._replace(view, text)
        self.side_host.setVisible(bool(texts))

    def _fill_voices(self, voices: list[tuple[str, list[tuple[str, int]]]], speaker: int) -> None:
        self.voice_box.blockSignals(True)
        self.style_box.blockSignals(True)
        self.voice_box.clear()
        chosen = 0
        for index, (name, styles) in enumerate(voices):
            self.voice_box.addItem(name, styles)
            if any(sid == speaker for _style, sid in styles):
                chosen = index
        self.voice_box.setCurrentIndex(chosen)
        self.voice_box.blockSignals(False)
        self.style_box.blockSignals(False)
        self._fill_styles(speaker)

    def _fill_styles(self, prefer: int | None = None) -> None:
        styles = self.voice_box.currentData() or []
        current = self.style_box.currentText()
        self.style_box.blockSignals(True)
        self.style_box.clear()
        chosen = 0
        for index, (name, sid) in enumerate(styles):
            self.style_box.addItem(name, sid)
            if prefer is not None and sid == prefer:
                chosen = index
            elif prefer is None and name == current:
                chosen = index
        if self.style_box.count():
            self.style_box.setCurrentIndex(chosen)
        self.style_box.blockSignals(False)

    def _voice_changed(self) -> None:
        self._fill_styles()
        self._save_voice()

    def _speaker_id(self) -> int:
        speaker = self.style_box.currentData()
        return SPEAKER if speaker is None else int(speaker)

    def _save_voice(self, *_args: object) -> None:
        save_settings(self._speaker_id(), self.slow_box.isChecked())

    def _with_file_notice(self, status: str) -> str:
        if self._file_notice and self._file_notice not in status:
            return f"{self._file_notice} {status}".strip()
        return status

    def _set_base_status(self, status: str) -> None:
        status = self._with_file_notice(status)
        if status == self._base_status:
            return
        self._base_status = status
        self._status = status
        self.status.setText(status)

    def _set_status(self, status: str) -> None:
        self._status = status
        self.status.setText(status)

    def on_screen(self, status: str, got: Readout) -> None:
        if got.failed:
            self._set_base_status(status)
            return
        if got.in_battle is not None:
            if self._in_battle is not None and got.in_battle != self._in_battle:
                self.history.separate()
            self._in_battle = got.in_battle
        self.history.set_battle(got.in_battle)
        self._set_base_status(got.notice or status)
        self.history.note([] if got.dialogue is None else got.dialogue, time.monotonic())
        try:
            log_error = self.logs.update(self.history)
        except OSError as error:
            log_error = str(error)
        if log_error:
            self._file_notice = " ".join(
                part for part in (self._file_notice, log_error) if part and part not in self._file_notice
            )
            self._set_base_status(got.notice or status)
        main = self.history.text()
        sides = got.sides
        if not main and got.loose and not sides:
            main = "\n".join(got.loose)
        show_main = bool(main) or not sides
        self.dialogue_view.setVisible(show_main)
        if show_main and self._replace(self.dialogue_view, main):
            self._follow_live()
        self._show_sides(sides)
        if not show_main and self.side_views:
            focus = QApplication.focusWidget()
            if focus in (None, self.dialogue_view):
                self.side_views[0].setFocus()
        self._mark_focus()

    def _active(self) -> QPlainTextEdit:
        if self._focused in self._views() and self._focused.isVisible():
            return self._focused
        if self.dialogue_view.isVisible():
            return self.dialogue_view
        if self.side_views:
            return self.side_views[0]
        return self.dialogue_view

    def _busy(self) -> bool:
        return any(
            worker is not None and worker.isRunning()
            for worker in (self._player, self._recorder)
        )

    def _set_busy(self, busy: bool) -> None:
        self.play_btn.setEnabled(not busy)
        self.save_btn.setEnabled(not busy)
        self.stop_btn.setEnabled(busy)

    def _live_view(self, view: QPlainTextEdit | None) -> QPlainTextEdit | None:
        if view is None:
            return None
        for candidate in self._views():
            if candidate is view:
                return view
        return None

    def _chosen_lines(self) -> tuple[QPlainTextEdit, bool, list[str]] | None:
        view = self._active()
        cursor = view.textCursor()
        raw = cursor.selectedText()
        auto = not raw.strip()
        if auto:
            cursor.select(QTextCursor.SelectionType.LineUnderCursor)
            view.setTextCursor(cursor)
            raw = cursor.selectedText()
        lines = playback_groups(raw)
        if not lines:
            self._drop_auto_highlight(auto, view)
            self._set_status("Select the words to read.")
            return None
        return view, auto, lines

    def play(self) -> None:
        if self._busy():
            return
        chosen = self._chosen_lines()
        if chosen is None:
            return
        view, auto, lines = chosen
        self._clear_after_play = auto
        self._playing = view
        self._set_busy(True)
        self._player = Player(lines, self._speaker_id(), self.slow_box.isChecked())
        self._player.result.connect(self.on_played)
        self._player.start()

    def save_mp3(self) -> None:
        if self._busy():
            return
        chosen = self._chosen_lines()
        if chosen is None:
            return
        view, auto, lines = chosen
        path, _selected = QFileDialog.getSaveFileName(
            self,
            "Save mp3",
            save_start(load_settings().get("saveDir"), mp3_filename(lines)),
            "MP3 (*.mp3)",
        )
        if not path or self._busy():
            self._drop_auto_highlight(auto, view)
            return
        if Path(path).suffix.lower() != ".mp3":
            path += ".mp3"
        remember_save_dir(path)
        self._clear_after_play = auto
        self._playing = view
        self._set_busy(True)
        self._recorder = Recorder(lines, self._speaker_id(), self.slow_box.isChecked(), path)
        self._recorder.result.connect(self.on_saved)
        self._recorder.start()

    def _drop_auto_highlight(self, auto: bool, view: QPlainTextEdit | None = None) -> None:
        if not auto:
            return
        target = self._live_view(self._playing if view is None else view)
        if target is None:
            return
        cursor = target.textCursor()
        cursor.clearSelection()
        target.setTextCursor(cursor)

    def stop_audio(self) -> None:
        if self._player is not None and self._player.isRunning():
            self._player.stop()
        if self._recorder is not None and self._recorder.isRunning():
            self._recorder.stop()

    def _wait_worker(self, worker: QThread | None) -> None:
        if worker is not None:
            worker.wait()

    def _shutdown(self) -> None:
        self.stop_audio()
        if self._player is not None:
            try:
                self._player.result.disconnect(self.on_played)
            except TypeError:
                pass
        if self._recorder is not None:
            try:
                self._recorder.result.disconnect(self.on_saved)
            except TypeError:
                pass
        try:
            self.reader.updated.disconnect(self.on_screen)
        except TypeError:
            pass
        self.reader.stop()
        self._wait_worker(self._player)
        self._wait_worker(self._recorder)
        for worker in self._lookups:
            try:
                worker.result.disconnect(self._on_lookup)
            except TypeError:
                pass
            self._wait_worker(worker)
        self._wait_worker(self.reader)

    def _finish_audio(self, error: str, done: str = "") -> None:
        self._set_busy(False)
        self._drop_auto_highlight(self._clear_after_play)
        self._clear_after_play = False
        self._playing = None
        if error or done:
            self._set_status(error or done)

    def on_played(self, error: str) -> None:
        self._finish_audio(error)

    def on_saved(self, error: str) -> None:
        self._finish_audio(error, "Saved the mp3.")

    def _selection(self) -> tuple[str, str] | None:
        view = self._active()
        cursor = view.textCursor()
        if not cursor.hasSelection():
            return None
        start = min(cursor.selectionStart(), cursor.selectionEnd())
        end = max(cursor.selectionStart(), cursor.selectionEnd())
        lines = []
        block = view.document().findBlock(start)
        while block.isValid() and block.position() < end:
            lines.append(block.text())
            block = block.next()
        return card_from_lines(cursor.selectedText(), lines)

    def make_card(self) -> None:
        fields = self._selection()
        if fields is None:
            self._set_status("Select a word to make a card.")
            return
        reading, sentence = fields
        dialog = CardDialog(reading, reading, sentence, self)
        if dialog.exec():
            self._set_status("Added the card.")

    def look_up(self) -> None:
        self._lookup_from_view(self._active())

    def _lookup_from_view(self, view: QPlainTextEdit | None) -> None:
        view = self._live_view(view)
        if view is None:
            return
        text = view.toPlainText()
        if not text.strip():
            return
        cursor = view.textCursor()
        selected = cursor.selectedText() if cursor.hasSelection() else ""
        position = cursor.selectionStart() if cursor.hasSelection() else cursor.position()
        block = view.document().findBlock(min(position, max(0, len(text) - 1)))
        line = block.text() if block.isValid() else text
        index = position - block.position() if block.isValid() else position
        if selected:
            query = clean_lookup_text(selected)
        else:
            query = lookup_term_at(line, index)
        if not query:
            return
        lines = []
        start = min(cursor.selectionStart(), cursor.selectionEnd()) if cursor.hasSelection() else block.position()
        end = max(cursor.selectionStart(), cursor.selectionEnd()) if cursor.hasSelection() else block.position() + len(line)
        current = view.document().findBlock(start)
        while current.isValid() and current.position() < end:
            lines.append(current.text())
            current = current.next()
        sentence = "".join(utterance(speakable(part)) for part in lines) or utterance(speakable(line))
        self._start_lookup(line, index, selected, sentence)

    def _start_lookup(self, line: str, index: int, selected: str, sentence: str) -> None:
        self._lookup_generation += 1
        generation = self._lookup_generation
        self.lookup_view.setPlainText("Looking up…")
        self.lookup_card_btn.setEnabled(False)
        worker = Lookup(generation, line, index, selected, sentence, self._yomitan_url)
        worker.result.connect(self._on_lookup)
        self._lookup_worker = worker
        self._lookups.append(worker)
        worker.start()

    def _on_lookup(self, generation: int, error: str, payload: object) -> None:
        self._lookups = [worker for worker in self._lookups if worker.isRunning()]
        if generation != self._lookup_generation:
            return
        if error:
            self._lookup = None
            self.lookup_card_btn.setEnabled(False)
            self.lookup_view.setPlainText(error)
            self._set_status(error)
            return
        if not isinstance(payload, dict):
            self._lookup = None
            self.lookup_card_btn.setEnabled(False)
            self.lookup_view.setPlainText("No definition.")
            return
        self._lookup = payload
        self.lookup_view.setPlainText(str(payload.get("text") or ""))
        found = bool(payload.get("found"))
        self.lookup_card_btn.setEnabled(found)
        if not found:
            query = str(payload.get("query") or "")
            self._set_status(f"No definition for {query}." if query else "Click a word to look it up.")

    def card_from_lookup(self) -> None:
        if not self._lookup or not self._lookup.get("found"):
            self._set_status("Look up a word to make a card.")
            return
        dialog = CardDialog(
            str(self._lookup.get("term") or ""),
            str(self._lookup.get("reading") or ""),
            str(self._lookup.get("sentence") or ""),
            self,
            str(self._lookup.get("gloss") or ""),
        )
        if dialog.exec():
            self._set_status("Added the card.")

    def export_history(self) -> None:
        text = self.history.text()
        if not text.strip():
            self._set_status("No dialogue to export.")
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            "Export dialogue",
            str(Path.home() / "sameboy-dialogue.txt"),
            "Text (*.txt)",
        )
        if not path:
            return
        Path(path).write_text(text + "\n", encoding="utf-8")
        self._set_status("Exported the dialogue.")

    def closeEvent(self, event) -> None:
        self._shutdown()
        try:
            self.logs.update(self.history)
        except OSError:
            pass
        super().closeEvent(event)


def self_test() -> None:
    screen = bytearray(WIDTH * HEIGHT)
    screen[5 * WIDTH + 2] = 0xE5
    screen[6 * WIDTH + 1] = 0x7C
    screen[6 * WIDTH + 2] = 0xB6
    screen[6 * WIDTH + 3] = 0xC2
    screen[6 * WIDTH + 4] = 0x7C
    lines = visible_lines(bytes(screen))
    assert lines == ["│がつ│"], lines
    assert speakable("\n".join(lines)) == "がつ"
    # やせいのポッポが　とびだしてきた！
    # ポ is ホ with ゜ above, が is か with ゛ above, び is ひ with ゛ above,
    # and だ is the direct voiced tile.
    wild = bytearray(WIDTH * HEIGHT)
    wild[8 * WIDTH + 4] = 0xE4
    wild[8 * WIDTH + 6] = 0xE4
    wild[8 * WIDTH + 7] = 0xE5
    wild[8 * WIDTH + 10] = 0xE5
    text_row = [
        0xD4, 0xBE, 0xB2, 0xC9, 0x9C, 0xAC, 0x9C, 0xB6,
        0x7F, 0xC4, 0xCB, 0x30, 0xBC, 0xC3, 0xB7, 0xC0, 0xE7,
    ]
    for index, code in enumerate(text_row):
        wild[9 * WIDTH + index] = code
    got = speakable("\n".join(visible_lines(bytes(wild))))
    assert got == "やせいのポッポが　とびだしてきた！", got
    # A map tile 0x2C is じ only inside a text box. Outside one, it stays blank.
    boxed = bytearray(WIDTH * HEIGHT)
    boxed[0 * WIDTH + 4] = 0x79
    boxed[0 * WIDTH + 5] = 0x7A
    boxed[0 * WIDTH + 6] = 0x7B
    boxed[1 * WIDTH + 4] = 0x7C
    boxed[1 * WIDTH + 5] = 0xB1
    boxed[1 * WIDTH + 6] = 0x7C
    boxed[2 * WIDTH + 4] = 0x7D
    boxed[2 * WIDTH + 5] = 0x7A
    boxed[2 * WIDTH + 6] = 0x7E
    boxed[1 * WIDTH + 0] = 0x2C
    boxed[1 * WIDTH + 1] = 0x40
    assert speakable("\n".join(visible_lines(bytes(boxed)))) == "あ"
    # The box on top covers the right edge of the one underneath.
    under = bytearray(WIDTH * HEIGHT)
    under[0 * WIDTH + 0] = 0x79
    under[0 * WIDTH + 1] = 0x7A
    under[0 * WIDTH + 2] = 0x7A
    under[0 * WIDTH + 3] = 0x7B
    under[1 * WIDTH + 0] = 0x7C
    under[1 * WIDTH + 1] = 0xC2
    under[1 * WIDTH + 2] = 0xC2
    under[1 * WIDTH + 3] = 0x7C
    under[2 * WIDTH + 0] = 0x7C
    under[2 * WIDTH + 3] = 0x79
    under[2 * WIDTH + 4] = 0x7A
    under[2 * WIDTH + 5] = 0x7B
    under[3 * WIDTH + 0] = 0x7C
    under[3 * WIDTH + 3] = 0x7C
    under[3 * WIDTH + 4] = 0xCA
    under[3 * WIDTH + 5] = 0x7C
    under[4 * WIDTH + 0] = 0x7D
    under[4 * WIDTH + 1] = 0x7A
    under[4 * WIDTH + 2] = 0x7A
    under[4 * WIDTH + 3] = 0x7D
    under[4 * WIDTH + 4] = 0x7A
    under[4 * WIDTH + 5] = 0x7E
    assert speakable("\n".join(visible_lines(bytes(under)))) == "つつ\nは"
    assert speakable("▶ポケモン　にげる") == "ポケモン　にげる"
    assert utterance("やせいの　ポッポが　とびだしてきた！") == "やせいのポッポがとびだしてきた！"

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

    # The fight menu covers the message box, corner included. The menu is not dialogue.
    fight = bytearray(WIDTH * HEIGHT)
    put_box(fight, 0, 12, 19, 17)
    put_box(fight, 9, 12, 19, 17)
    for index, code in enumerate((0xC0, 0xC0, 0xB6, 0xB3)):
        fight[14 * WIDTH + 11 + index] = code
    fight[16 * WIDTH + 10] = 0xED
    fight[16 * WIDTH + 11] = 0x9C
    got = readout(bytes(fight))
    assert got.dialogue == [], got
    assert got.sides == [["たたかう", "▶ホ"]], got.sides

    # The mart list sits on the message box's top edge. The clerk's line stays.
    shop = bytearray(WIDTH * HEIGHT)
    put_box(shop, 0, 12, 19, 17)
    put_box(shop, 4, 2, 19, 12)
    greeting = (0xD5, 0xDF, 0xB8, 0xD8, 0x7F, 0xBA, 0xD7, 0xDE, 0xC6, 0xC5, 0xDF, 0xC3, 0x7F, 0xB8, 0xC0, 0xBB, 0xB2)
    for index, code in enumerate(greeting):
        shop[14 * WIDTH + 1 + index] = code
    shop[13 * WIDTH + 6] = 0xE5
    shop[13 * WIDTH + 15] = 0xE5
    shop[4 * WIDTH + 6] = 0xA1
    got = readout(bytes(shop))
    assert got.dialogue == ["ゆっくり　ごらんになって　ください"], got.dialogue
    assert got.sides == [["モ"]], got.sides

    # The move list starts at row 8. The type box shares its right edge. Neither is dialogue.
    moves = bytearray(WIDTH * HEIGHT)
    put_box(moves, 0, 8, 9, 17)
    put_box(moves, 9, 12, 19, 17)
    moves[10 * WIDTH + 2] = 0xC0
    moves[14 * WIDTH + 11] = 0x80
    got = readout(bytes(moves))
    assert got.dialogue is None, got
    assert got.sides == [["た"], ["ア"]], got.sides

    speech = bytearray(WIDTH * HEIGHT)
    put_box(speech, 0, 12, 19, 17)
    speech[14 * WIDTH + 1] = 0xB1
    got = readout(bytes(speech))
    assert got.dialogue == ["あ"], got
    assert got.sides == []

    history = DialogueHistory()
    history.note(["か"], 0.0)
    history.note(["が"], 0.2)
    history.note(["がつ"], 0.4)
    history.note(["がつ"], 0.6)
    assert history.text() == "がつ", history.text()
    history.note(["がつ", "つぎ"], 0.8)
    history.note(["がつ", "つぎ"], 1.0)
    history.note([], 1.2)
    history.note(["つぎのページ"], 1.6)
    assert history.text() == "がつ\nつぎ\nつぎのページ", history.text()
    history.note(["つぎのページ"], 1.8)
    history.note([], 2.0)
    history.note(["あたらしい"], 3.2)
    assert history.text() == "がつ\nつぎ\nつぎのページ\n\nあたらしい", history.text()

    scrolled = DialogueHistory()
    scrolled.note(["うえ", "した"], 0.0)
    scrolled.note(["うえ", "した"], 0.2)
    scrolled.note(["した", "つづき"], 0.4)
    scrolled.note(["した", "つづき"], 0.6)
    assert scrolled.text() == "うえ\nした\nつづき", scrolled.text()

    # The box scrolls through a broken frame. The line that stays is kept once.
    sign = DialogueHistory()
    sign_pages = [
        ["……　おとくな　けいじばん！", "とにかく　ポケモンを　つかまえて"],
        ["とにかく　ポケモンを　つかまえて", "ドンドン　ふやそう！"],
        ["ドンドン　ふやそう！", "トレーナーとの　しょうぶも"],
        ["トレーナーとの　しょうぶも", "たくさん　もってると　ゆうり！"],
    ]
    moment = 0.0
    for index, page in enumerate(sign_pages):
        if index:
            sign.note(["くずれた"], moment)
            moment += 0.2
        sign.note(page, moment)
        moment += 0.2
        sign.note(page, moment)
        moment += 0.2
    assert sign.text().splitlines() == [
        "……　おとくな　けいじばん！",
        "とにかく　ポケモンを　つかまえて",
        "ドンドン　ふやそう！",
        "トレーナーとの　しょうぶも",
        "たくさん　もってると　ゆうり！",
    ], sign.text()

    blinked = DialogueHistory()
    blinked.note(["そのまま"], 0.0)
    blinked.note(["そのまま"], 0.2)
    blinked.note([], 0.4)
    blinked.note(["そのまま"], 0.6)
    assert blinked.text() == "そのまま", blinked.text()

    skipped = DialogueHistory()
    skipped.note(["とちゅう"], 0.0)
    skipped.note(["おわり"], 0.2)
    assert skipped.text() == "おわり", skipped.text()

    # The mart list covers the message box before the line can sit still.
    mart = DialogueHistory()
    mart.note(["ゆっくり　ごらんになって　ください"], 0.0)
    mart.note([], 0.2)
    assert mart.text() == "ゆっくり　ごらんになって　ください", mart.text()
    mart.note([], 0.4)
    assert mart.text() == "ゆっくり　ごらんになって　ください", mart.text()
    partial = DialogueHistory()
    partial.note(["ゆっく"], 0.0)
    partial.note(["ゆっく"], 0.2)
    partial.note(["ゆっくり　ごらんになって　ください"], 0.4)
    partial.note([], 0.6)
    assert partial.text() == "ゆっくり　ごらんになって　ください", partial.text()
    junk = DialogueHistory()
    junk.note(["ほんぶん"], 0.0)
    junk.note(["ほんぶん"], 0.2)
    junk.note(["くずれた"], 0.4)
    junk.note([], 0.6)
    assert junk.text() == "ほんぶん", junk.text()

    held = DialogueHistory()
    held.note(readout(bytes(fight)).dialogue or [], 0.0)
    held.note(readout(bytes(fight)).dialogue or [], 0.2)
    assert held.text() == ""

    kept = DialogueHistory()
    kept.note(["たたかう"], 0.0)
    kept.note(["たたかう"], 0.2)
    kept.note([], 0.4)
    kept._empty_since = 0.0
    kept.note(["けいじばん"], SPEECH_GAP + 1)
    assert kept.text() == "たたかう\n\nけいじばん", kept.text()
    assert kept.live_offset() == kept.text().index("けいじばん"), kept.live_offset()
    kept.note(["けいじばん", "つぎ"], SPEECH_GAP + 1.2)
    assert kept.live_offset() == kept.text().index("けいじばん"), kept.live_offset()

    place = DialogueHistory()
    place.note(["けいじばん"], 0.0)
    place.note(["けいじばん"], 0.2)
    place.separate()
    place.note(["けいじばん"], 0.4)
    place.note(["やせいの　ポッポが"], 0.6)
    place.note(["やせいの　ポッポが"], 0.8)
    assert place.text() == "けいじばん\n\nやせいの　ポッポが", place.text()

    cleared = DialogueHistory()
    cleared.note(["けいじばん"], 0.0)
    cleared.note(["けいじばん"], 0.2)
    cleared.separate()
    cleared.note([], 0.4)
    cleared.note([], 0.6)
    cleared.note(["ポッポ"], 0.8)
    cleared.note(["ポッポ"], 1.0)
    assert cleared.text() == "けいじばん\n\nポッポ", cleared.text()

    split = DialogueHistory()
    split.set_battle(False)
    split.note(["けいじばん"], 0.0)
    split.note(["けいじばん"], 0.2)
    split.separate()
    split.set_battle(True)
    split.note(["やせいの　ポッポが"], 0.4)
    split.note(["やせいの　ポッポが"], 0.6)
    over, over_open = split.logged(False)
    battle, battle_open = split.logged(True)
    assert over == [["けいじばん"]] and not over_open, (over, over_open)
    assert battle == [["やせいの　ポッポが"]] and battle_open, (battle, battle_open)
    assert split.text() == "けいじばん\n\nやせいの　ポッポが", split.text()

    # The fight flag flipped while the line was still growing. It stays overworld.
    growing = DialogueHistory()
    growing.set_battle(False)
    growing.note(["やせい"], 0.0)
    growing.note(["やせい"], 0.2)
    growing.separate()
    growing.set_battle(True)
    growing.note(["やせいの"], 0.4)
    growing.note(["やせいの"], 0.6)
    assert growing.logged(False) == ([["やせいの"]], True), growing.logged(False)
    assert growing.logged(True) == ([], False), growing.logged(True)
    growing.note(["ポッポが"], 0.8)
    growing.note(["ポッポが"], 1.0)
    assert growing.logged(False) == ([["やせいの"]], False), growing.logged(False)
    assert growing.logged(True) == ([["ポッポが"]], True), growing.logged(True)

    long = DialogueHistory()
    long.set_battle(False)
    moment = 0.0
    for index in range(70):
        page = [f"ぎょう{index}"]
        long.note(page, moment)
        moment += 0.2
        long.note(page, moment)
        moment += 0.2
    assert "ぎょう0" not in long.text()
    kept, _open = long.logged(False)
    flat = [line for speech in kept for line in speech]
    assert flat[0] == "ぎょう0" and flat[-1] == "ぎょう69", flat[0] + " " + flat[-1]

    with tempfile.TemporaryDirectory() as folder:
        folder_path = Path(folder)
        logs = PlayLogs(folder_path)
        logs.update(split)
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        assert (folder_path / "battle.txt").read_text(encoding="utf-8") == "やせいの　ポッポが\n"
        # The same open battle line is already on screen after a restart.
        again = PlayLogs(folder_path)
        resumed = DialogueHistory()
        resumed.set_battle(True)
        resumed.note(["やせいの　ポッポが"], 0.0)
        resumed.note(["やせいの　ポッポが"], 0.2)
        again.update(resumed)
        assert (folder_path / "battle.txt").read_text(encoding="utf-8") == "やせいの　ポッポが\n"
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        resumed.note(["やせいの　ポッポが　とびだした"], 0.4)
        resumed.note(["やせいの　ポッポが　とびだした"], 0.6)
        again.update(resumed)
        assert (folder_path / "battle.txt").read_text(encoding="utf-8") == (
            "やせいの　ポッポが　とびだした\n"
        )
        # A scroll after restart keeps the line that had already left the box.
        open_page = DialogueHistory()
        open_page.set_battle(False)
        open_page.note(["うえ", "した"], 0.0)
        open_page.note(["うえ", "した"], 0.2)
        fresh = PlayLogs(Path(folder) / "scroll")
        fresh.update(open_page)
        continued = DialogueHistory()
        continued.set_battle(False)
        continued.note(["した", "つづき"], 0.0)
        continued.note(["した", "つづき"], 0.2)
        PlayLogs(Path(folder) / "scroll").update(continued)
        assert (Path(folder) / "scroll" / "overworld.txt").read_text(encoding="utf-8") == (
            "うえ\nした\nつづき\n"
        )
        # A finished speech is closed, so the same line seen again is kept again.
        closed = PlayLogs(folder_path)
        repeat = DialogueHistory()
        repeat.set_battle(False)
        repeat.note(["けいじばん"], 0.0)
        repeat.note(["けいじばん"], 0.2)
        closed.update(repeat)
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == (
            "けいじばん\n\nけいじばん\n"
        )

    assert utterance("やせいの　ポッポが", slow=True) == "やせいの　ポッポが"
    assert playback_groups("ヒトカゲの\nすばやさが　さがった！") == [
        "ヒトカゲのすばやさが　さがった！"
    ]
    assert utterance(playback_groups("ヒトカゲの\nすばやさが　さがった！")[0]) == (
        "ヒトカゲのすばやさがさがった！"
    )
    assert playback_groups("とびだしてきた！\nヒトカゲの\nすばやさが　さがった！") == [
        "とびだしてきた！",
        "ヒトカゲのすばやさが　さがった！",
    ]
    assert playback_groups("けいじばん\n\nポケモンを　えらんで　ください") == [
        "けいじばん",
        "ポケモンを　えらんで　ください",
    ]
    assert card_from_lines("▶ポケモンを　えらんで", ["ポケモンを　えらんで　ください"]) == (
        "ポケモンをえらんで",
        "ポケモンをえらんでください",
    )
    assert anki_query_reading("さいしょ") == (
        'deck:"ポケモンブルー (gen 1)" note:Pokemon Reading:"さいしょ"'
    )

    party = bytearray(WIDTH * HEIGHT)
    put_box(party, 0, 12, 19, 17)
    party[0 * WIDTH + 11] = 0x62
    party[0 * WIDTH + 18] = 0x6C
    party[1 * WIDTH + 3] = 0x84
    party[1 * WIDTH + 8] = 0x6E
    party[1 * WIDTH + 9] = 0xFA
    assert choosing_pokemon(bytes(party))
    enemy = bytearray(WIDTH * HEIGHT)
    put_box(enemy, 0, 12, 19, 17)
    enemy[1 * WIDTH + 4] = 0x6E
    enemy[1 * WIDTH + 5] = 0xFB
    enemy[2 * WIDTH + 2] = 0x62
    enemy[2 * WIDTH + 10] = 0x6C
    assert not choosing_pokemon(bytes(enemy))
    assert not choosing_pokemon(bytes(fight))

    # Accept opens とりかえる / つよさをみる / キャンセル over the prompt.
    # The message box is covered, then the same line is printed again.
    menu = bytearray(WIDTH * HEIGHT)
    put_box(menu, 0, 12, 19, 17)
    put_box(menu, 11, 11, 19, 17)
    for index, code in enumerate((0xC4, 0xD8, 0xB6, 0xB4, 0xD9)):
        menu[12 * WIDTH + 13 + index] = code
    covered = readout(bytes(menu))
    assert covered.dialogue is None, covered
    assert speakable("\n".join(covered.sides[0])) == "とりかえる", covered.sides

    held_prompt = DialogueHistory()
    prompt = ["ポケモンを　えらんで　ください"]
    held_prompt.note(["けいじばん"], 0.0)
    held_prompt.note(["けいじばん"], 0.2)
    held_prompt.note([], 1.0)
    held_prompt.note([], 1.2)
    held_prompt.note(prompt, 2.0)
    held_prompt.note(prompt, 2.2)
    held_prompt.note([], 10.0)
    held_prompt.note([], 10.2)
    held_prompt.note(prompt, 12.0)
    held_prompt.note([], 13.0)
    held_prompt.note([], 13.2)
    held_prompt.note(prompt, 15.0)
    assert held_prompt.text() == "けいじばん\n\nポケモンを　えらんで　ください", held_prompt.text()

    # The same words after a long empty stretch are a new speech.
    repeated = DialogueHistory()
    repeated.set_battle(False)
    repeated.note(["はい"], 0.0)
    repeated.note(["はい"], 0.2)
    repeated.note([], 1.0)
    repeated.note([], 1.2)
    repeated.note(["はい"], 11.2)
    repeated.note(["はい"], 11.4)
    assert repeated.text() == "はい\n\nはい", repeated.text()
    assert repeated.logged(False) == ([["はい"], ["はい"]], True), repeated.logged(False)

    # The same words opening a fight stay in the overworld log as well.
    crossed = DialogueHistory()
    crossed.set_battle(False)
    crossed.note(["うえ"], 0.0)
    crossed.note(["うえ"], 0.2)
    crossed.note([], 0.4)
    crossed.note([], 0.6)
    crossed.separate()
    crossed.set_battle(True)
    crossed.note(["うえ"], 0.8)
    crossed.note(["うえ"], 1.0)
    assert crossed.logged(False) == ([["うえ"]], False), crossed.logged(False)
    assert crossed.logged(True) == ([["うえ"]], True), crossed.logged(True)
    assert crossed.text() == "うえ\n\nうえ", crossed.text()

    with tempfile.TemporaryDirectory() as folder:
        folder_path = Path(folder)
        PlayLogs(folder_path).update(repeated)
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == "はい\n\nはい\n"
        PlayLogs(folder_path / "battle-cross").update(crossed)
        assert (folder_path / "battle-cross" / "overworld.txt").read_text(encoding="utf-8") == (
            "うえ\n\n"
        )
        assert (folder_path / "battle-cross" / "battle.txt").read_text(encoding="utf-8") == "うえ\n"
        first = DialogueHistory()
        first.set_battle(False)
        first.note(["はい"], 0.0)
        first.note(["はい"], 0.2)
        PlayLogs(folder_path / "restart").update(first)
        assert (folder_path / "restart" / "overworld.txt").read_text(encoding="utf-8") == "はい\n"
        second = DialogueHistory()
        second.set_battle(False)
        second.note(["はい、わかりました"], 0.0)
        second.note(["はい、わかりました"], 0.2)
        PlayLogs(folder_path / "restart").update(second)
        assert (folder_path / "restart" / "overworld.txt").read_text(encoding="utf-8") == (
            "はい\n\nはい、わかりました\n"
        )

    def tone(nframes: int, rate: int = 1000) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as dst:
            dst.setnchannels(1)
            dst.setsampwidth(2)
            dst.setframerate(rate)
            dst.writeframes(b"\x01\x00" * nframes)
        return buf.getvalue()

    joined = join_wavs([tone(100), tone(50)])
    with wave.open(io.BytesIO(joined)) as src:
        assert abs(src.getnframes() - 150 - round(LINE_GAP * 1000)) == 0
    with wave.open(io.BytesIO(join_wavs([tone(100)]))) as src:
        assert src.getnframes() == 100
    assert mp3_filename(["ヒトカゲのすばやさが　さがった！"]) == "ヒトカゲのすばやさがさがった！.mp3"
    assert save_start(None, "a.mp3") == str(Path.home() / "a.mp3")
    assert save_start("/no/such/sameboy-dir", "a.mp3") == str(Path.home() / "a.mp3")
    assert save_start(str(Path.home()), "a.mp3") == str(Path.home() / "a.mp3")

    with tempfile.TemporaryDirectory() as folder:
        settings_path = Path(folder) / "settings.json"
        missing, warning = read_settings(settings_path)
        assert missing == default_settings() and warning == "", (missing, warning)
        settings_path.write_text("[]", encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == SPEAKER and loaded["slow"] is False, loaded
        assert warning, warning
        settings_path.write_bytes(b"\xff\xfe not utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded == default_settings() and warning, (loaded, warning)
        settings_path.write_text("{", encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded == default_settings() and warning, (loaded, warning)
        settings_path.write_text(
            '{"speaker": "nope", "slow": "yes", "saveDir": 1}',
            encoding="utf-8",
        )
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == SPEAKER and loaded["slow"] is False, loaded
        assert "saveDir" not in loaded, loaded
        assert loaded["yomitanUrl"] == YOMITAN, loaded
        assert "speaker" in warning and "slow" in warning and "saveDir" in warning, warning
        settings_path.write_text('{"speaker": true}', encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == SPEAKER and warning, (loaded, warning)
        settings_path.write_text('{"yomitanUrl": 1}', encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded["yomitanUrl"] == YOMITAN and "yomitanUrl" in warning, (loaded, warning)
        settings_path.write_text(
            '{"speaker": 3, "slow": true, "saveDir": "/tmp", "yomitanUrl": "http://127.0.0.1:19633/", "keep": 1}',
            encoding="utf-8",
        )
        loaded, warning = read_settings(settings_path)
        assert loaded == {
            "speaker": 3,
            "slow": True,
            "saveDir": "/tmp",
            "yomitanUrl": "http://127.0.0.1:19633",
            "keep": 1,
        }, loaded
        assert warning == "", warning
        _write_settings({"speaker": 8, "slow": True}, settings_path)
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == 8 and loaded["slow"] is True and warning == "", loaded
        assert not Path(str(settings_path) + ".tmp").exists()

        legacy = Path(folder) / "legacy"
        dest = Path(folder) / "state" / APP_ID
        legacy.mkdir()
        (legacy / "overworld.txt").write_text("けいじばん\n\n", encoding="utf-8")
        resolved = resolve_log_dir(legacy, dest)
        assert resolved == dest
        assert (dest / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        (legacy / "overworld.txt").write_text("べつの\n\n", encoding="utf-8")
        resolve_log_dir(legacy, dest)
        assert (dest / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        (dest / "battle.txt").write_bytes(b"\xff")
        broken = PlayLogs(dest)
        assert broken.battle.error
        spoken = DialogueHistory()
        spoken.set_battle(True)
        spoken.note(["やせいの　ポッポが"], 0.0)
        spoken.note(["やせいの　ポッポが"], 0.2)
        assert broken.update(spoken)
        blocked = Path(folder) / "blocked"
        blocked.write_text("x", encoding="utf-8")
        assert PlayLogs(blocked).update(spoken)

    old_state = os.environ.get("XDG_STATE_HOME")
    try:
        os.environ["XDG_STATE_HOME"] = "/tmp/sameboy-state-test"
        assert state_dir() == Path("/tmp/sameboy-state-test") / APP_ID
        os.environ["XDG_STATE_HOME"] = "relative-state"
        assert state_dir() == Path.home() / ".local" / "state" / APP_ID
        os.environ["XDG_STATE_HOME"] = ""
        assert state_dir() == Path.home() / ".local" / "state" / APP_ID
    finally:
        if old_state is None:
            os.environ.pop("XDG_STATE_HOME", None)
        else:
            os.environ["XDG_STATE_HOME"] = old_state
    encoded = encode_mp3(tone(1000))
    with tempfile.NamedTemporaryFile(prefix="sameboy-text-", suffix=".mp3") as handle:
        handle.write(encoded)
        handle.flush()
        probed = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "csv=p=0", handle.name,
            ],
            capture_output=True,
            check=True,
            text=True,
        )
    assert 0.9 < float(probed.stdout) < 1.3, probed.stdout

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

    real_socket = socket.socket
    try:
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A0, b"\x01\x02"))
        assert read_core_memory(0xC3A0, 2) == b"\x01\x02"
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A0, b"\x01"))
        try:
            read_core_memory(0xC3A0, 2)
        except ConnectionError:
            pass
        else:
            raise AssertionError("short reply was accepted")
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A0, b"\x01\x02\x03"))
        try:
            read_core_memory(0xC3A0, 2)
        except ConnectionError:
            pass
        else:
            raise AssertionError("long reply was accepted")
        socket.socket = lambda *_args, **_kwargs: ReplySock(memory_packet(0xC3A1, b"\x01\x02"))
        try:
            read_core_memory(0xC3A0, 2)
        except ConnectionError:
            pass
        else:
            raise AssertionError("mismatched address was accepted")
    finally:
        socket.socket = real_socket

    # A failed poll leaves the open speech, log, and side panels as they are.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    seen: list[tuple[str, Readout]] = []
    original_tilemap = read_tilemap

    def boom() -> bytes:
        raise ConnectionError("RetroArch could not read the screen.")

    globals()["read_tilemap"] = boom
    reader = Reader()
    reader.updated.connect(lambda status, got: seen.append((status, got)))
    try:
        reader.start()
        waited = 0
        while not seen and waited < 40:
            app.processEvents()
            reader.msleep(50)
            waited += 1
        reader.stop()
        reader.wait(1000)
        app.processEvents()
    finally:
        globals()["read_tilemap"] = original_tilemap
    assert seen, "reader did not report the failed read"
    assert seen[0][1].failed, seen[0]
    assert seen[0][0] == "RetroArch could not read the screen.", seen[0]

    window = Window()
    window.reader.stop()
    window.reader.updated.disconnect(window.on_screen)
    window.reader.wait(1000)
    with tempfile.TemporaryDirectory() as folder:
        window.logs = PlayLogs(Path(folder))
        shown = Readout(["そのまま"], [["たたかう"]], [], in_battle=False)
        window.on_screen("Select the words, then Play.", shown)
        window.on_screen("Select the words, then Play.", shown)
        kept = window.history.text()
        sides = window.side_views[0].toPlainText()
        log_before = (Path(folder) / "overworld.txt").read_text(encoding="utf-8")
        missed = Readout(None, [], [], failed=True)
        window.on_screen("RetroArch could not read the screen.", missed)
        window.on_screen("RetroArch could not read the screen.", missed)
        assert window.history.text() == kept, window.history.text()
        assert window.side_views and window.side_views[0].toPlainText() == sides
        assert not window.side_host.isHidden()
        assert window.status.text() == "RetroArch could not read the screen."
        log_after = (Path(folder) / "overworld.txt").read_text(encoding="utf-8")
        assert log_after == log_before, log_after
        assert not log_after.endswith("\n\n"), log_after
    window.close()

    played: list[str] = []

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

    spoken: list[str] = []

    def fake_synthesize(text: str, speaker: int = SPEAKER) -> bytes:
        spoken.append(text)
        return tone(20)

    real_synthesize = synthesize
    real_popen = subprocess.Popen
    globals()["synthesize"] = fake_synthesize
    subprocess.Popen = FakePlay  # type: ignore[misc, assignment]
    try:
        player = Player(["いち", "に"], SPEAKER, False)
        player.start()
        deadline = time.monotonic() + 2
        while not played and time.monotonic() < deadline:
            time.sleep(0.01)
        assert played, "pw-play did not start"
        player.stop()
        player.wait()
        assert not player.isRunning()
        assert len(played) == 1, played
        assert spoken == ["いち", "に"], spoken

        spoken.clear()
        saved = Path(tempfile.mkdtemp()) / "stopped.mp3"

        def slow_synthesize(text: str, speaker: int = SPEAKER) -> bytes:
            spoken.append(text)
            time.sleep(0.12)
            return tone(20)

        globals()["synthesize"] = slow_synthesize
        recorder = Recorder(["あ", "い", "う"], SPEAKER, False, str(saved))
        recorder.start()
        time.sleep(0.05)
        recorder.stop()
        recorder.wait()
        assert not recorder.isRunning()
        assert spoken, spoken
        assert len(spoken) < 3, spoken
        assert not saved.exists()
    finally:
        globals()["synthesize"] = real_synthesize
        subprocess.Popen = real_popen

    from PyQt6.QtCore import QCoreApplication, QEvent

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    window = Window()
    window.show()
    app.processEvents()
    assert window.stop_btn.text() == "Stop"
    assert not window.stop_btn.isEnabled()
    window._show_sides([["たたかう"], ["にげる"]])
    side = window.side_views[0]
    cursor = side.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    side.setTextCursor(cursor)
    window._playing = side
    window._clear_after_play = True
    window._focused = side
    window._show_sides([["どうぐ"]])
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    window._finish_audio("")
    window._drop_auto_highlight(True, side)

    window._show_sides([["たたかう"], ["にげる"]])
    side = window.side_views[0]
    window.side_views[0].setFocus()
    window._focused = side
    cursor = side.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    side.setTextCursor(cursor)

    def cancel_save(*_args: object, **_kwargs: object) -> tuple[str, str]:
        window._show_sides([])
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        return "", ""

    real_dialog = QFileDialog.getSaveFileName
    QFileDialog.getSaveFileName = cancel_save  # type: ignore[method-assign, assignment]
    try:
        window.save_mp3()
    finally:
        QFileDialog.getSaveFileName = real_dialog

    spoken.clear()
    played.clear()
    globals()["synthesize"] = fake_synthesize
    subprocess.Popen = FakePlay  # type: ignore[misc, assignment]
    try:
        window.dialogue_view.setPlainText("あいう")
        window._focused = window.dialogue_view
        window.play()
        assert window._busy()
        assert window.stop_btn.isEnabled()
        deadline = time.monotonic() + 2
        while not played and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert played, "playback did not start"
        window.close()
        app.processEvents()
        assert not window.reader.isRunning()
        assert window._player is not None and not window._player.isRunning()
        if window._recorder is not None:
            assert not window._recorder.isRunning()
    finally:
        globals()["synthesize"] = real_synthesize
        subprocess.Popen = real_popen
        if window.reader.isRunning():
            window.close()
            app.processEvents()

    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading

    fixture = {
        "index": 0,
        "dictionaryEntries": [
            {
                "type": "term",
                "isPrimary": True,
                "score": 200,
                "headwords": [
                    {
                        "index": 0,
                        "term": "分かる",
                        "reading": "わかる",
                        "tags": [],
                        "wordClasses": ["v5"],
                    }
                ],
                "definitions": [
                    {
                        "dictionary": "Jitendex.org [2025-05-13]",
                        "dictionaryAlias": "Jitendex.org [2025-05-13]",
                        "tags": [
                            {"name": "priority form", "category": "frequent"},
                            {"name": "★", "category": "popular"},
                        ],
                        "entries": [
                            {
                                "type": "structured-content",
                                "content": [
                                    {
                                        "tag": "ul",
                                        "content": [
                                            {
                                                "tag": "li",
                                                "content": [
                                                    {"tag": "span", "content": "5-dan"},
                                                    {
                                                        "tag": "ul",
                                                        "data": {"content": "glossary"},
                                                        "content": [
                                                            {"tag": "li", "content": "to understand"},
                                                            {"tag": "li", "content": "to comprehend"},
                                                            {"tag": "li", "content": "to grasp"},
                                                        ],
                                                    },
                                                ],
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
                "frequencies": [
                    {
                        "dictionary": "JPDBv2㋕",
                        "frequency": 455,
                        "displayValue": "455㋕",
                    }
                ],
            }
        ],
        "originalTextLength": 3,
    }
    hits = parse_term_entries(fixture)
    assert hits and hits[0].term == "分かる" and hits[0].reading == "わかる", hits
    assert "to understand" in hits[0].glosses, hits[0].glosses
    assert hits[0].dictionary.startswith("Jitendex"), hits[0].dictionary
    assert "★" in hits[0].tags and "455㋕" in hits[0].frequencies, hits[0]
    shown = format_lookup("わかる", hits)
    assert "分かる" in shown and "to understand" in shown and "455㋕" in shown, shown
    assert parse_term_entries({"index": 0, "dictionaryEntries": []}) == []
    assert lookup_term_at("やせいの　ポッポが　とびだしてきた！", 5) == "ポッポが"
    assert lookup_term_at("わかる", 1) == "わかる"
    tokens = tokens_from_tokenize(
        [
            {
                "content": [
                    [{"text": "やせいの", "reading": ""}],
                    [{"text": "　", "reading": ""}],
                    [{"text": "ポッポが", "reading": ""}],
                    [{"text": "　", "reading": ""}],
                    [{"text": "とびだしてきた！", "reading": ""}],
                ]
            }
        ]
    )
    assert token_at(tokens, "やせいの　ポッポが　とびだしてきた！", 5) == "ポッポが"

    class YomitanMock(BaseHTTPRequestHandler):
        hits = 0

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            try:
                body = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                body = {}
            path = self.path.split("?", 1)[0]
            if path == "/tokenize":
                payload = [
                    {
                        "id": "scan",
                        "source": "scanning-parser",
                        "dictionary": None,
                        "index": 0,
                        "content": [
                            [{"text": "やせいの", "reading": ""}],
                            [{"text": "　", "reading": ""}],
                            [{"text": "ポッポが", "reading": ""}],
                            [{"text": "　", "reading": ""}],
                            [{"text": "とびだしてきた！", "reading": ""}],
                        ],
                    }
                ]
            elif path == "/termEntries":
                term = body.get("term") if isinstance(body, dict) else ""
                YomitanMock.hits += 1
                if term in ("わかる", "分かる"):
                    payload = fixture
                else:
                    payload = {"index": 0, "dictionaryEntries": [], "originalTextLength": 0}
            elif path == "/yomitanVersion":
                payload = {"version": "0.0.0.0"}
            else:
                self.send_error(404)
                return
            data = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args: object) -> None:
            return None

    server = ThreadingHTTPServer(("127.0.0.1", 0), YomitanMock)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    mock_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        found = lookup_word("わかる", 0, "わかる", "わかる", mock_url)
        assert found["found"] and found["term"] == "分かる" and found["reading"] == "わかる", found
        assert "to understand" in found["text"], found
        empty = lookup_word("xxxx", 0, "xxxx", "xxxx", mock_url)
        assert not empty["found"] and empty["text"] == "No definition for xxxx.", empty
        clicked = lookup_word("やせいの　ポッポが　とびだしてきた！", 5, "", "やせいのポッポがとびだしてきた！", mock_url)
        assert not clicked["found"], clicked
        try:
            lookup_word("わかる", 0, "わかる", "わかる", "http://127.0.0.1:1")
        except ConnectionError as error:
            assert str(error) == YOMITAN_DOWN, error
        else:
            raise AssertionError("unreachable Yomitan was accepted")

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        window = Window()
        window.reader.stop()
        window.reader.updated.disconnect(window.on_screen)
        window.reader.wait(1000)
        window._yomitan_url = mock_url
        window.dialogue_view.setPlainText("わかる")
        window._focused = window.dialogue_view
        cursor = window.dialogue_view.textCursor()
        cursor.setPosition(1)
        window.dialogue_view.setTextCursor(cursor)
        window.look_up()
        deadline = time.monotonic() + 3
        while window.lookup_view.toPlainText() in ("", "Looking up…") and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        text = window.lookup_view.toPlainText()
        assert "分かる" in text and "to understand" in text, text
        assert window.lookup_card_btn.isEnabled()
        window._yomitan_url = "http://127.0.0.1:1"
        window.look_up()
        deadline = time.monotonic() + 3
        while window.lookup_view.toPlainText() in ("", "Looking up…", text) and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window.status.text() == YOMITAN_DOWN, window.status.text()
        assert YOMITAN_DOWN in window.lookup_view.toPlainText()
        window._yomitan_url = mock_url
        window.dialogue_view.setPlainText("xxxx")
        window.look_up()
        deadline = time.monotonic() + 3
        while "No definition" not in window.lookup_view.toPlainText() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window.lookup_view.toPlainText() == "No definition for xxxx.", window.lookup_view.toPlainText()
        window.close()
        app.processEvents()
    finally:
        server.shutdown()
        server.server_close()
    print("ok")


def main() -> None:
    if "--self-test" in sys.argv:
        self_test()
        return
    app = QApplication(sys.argv)
    app.setApplicationName("sameboy-text")
    app.setDesktopFileName("sameboy-text")
    window = Window()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
