#!/usr/bin/python
# Show the kana on the SameBoy screen. Play speaks the current text.

from __future__ import annotations

import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

PORT = 55355
TILEMAP = 0xC3A0
WIDTH = 20
HEIGHT = 18
SPEAKER = 29
ENGINE = "http://127.0.0.1:50021"
BOX = "┌─┐│└┘"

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


def text_boxes(rows: list[bytes]) -> list[tuple[int, int, int, int]]:
    # Inclusive corners. A box drawn on top may cover the right edge of the one under it.
    found: list[tuple[int, int, int, int]] = []
    bars = _top_bars(rows)
    for overlap in (False, True):
        for x, y, x2 in bars:
            if any(bx == x and by == y and bx2 == x2 for bx, by, bx2, _by2 in found):
                continue
            box = _finish_box(rows, x, y, x2, found, overlap)
            if box:
                found.append(box)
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


def spoken_lines(text: str) -> list[str]:
    lines = []
    for line in text.replace("\u2029", "\n").splitlines():
        cleaned = "".join(ch for ch in line if ch not in BOX).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


def speakable(text: str) -> str:
    return "\n".join(spoken_lines(text))


def read_tilemap() -> bytes:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.4)
    try:
        sock.sendto(f"READ_CORE_MEMORY {TILEMAP:X} {WIDTH * HEIGHT}\n".encode(), ("127.0.0.1", PORT))
        packet = sock.recv(8192)
    except TimeoutError:
        raise ConnectionError(WAITING) from None
    finally:
        sock.close()
    reply = packet.decode("ascii", "replace").strip()
    if not reply.startswith("READ_CORE_MEMORY"):
        raise ConnectionError(reply or WAITING)
    payload = reply[len("READ_CORE_MEMORY"):].strip()
    _addr, _, rest = payload.partition(" ")
    if rest.startswith("-1") or not rest:
        detail = rest.removeprefix("-1").strip()
        if "memory map" in detail or "descriptor" in detail:
            raise ConnectionError("RetroArch is up. Load the game.")
        raise ConnectionError(detail or "RetroArch could not read the screen.")
    data = bytes(int(part, 16) for part in rest.split())
    if len(data) < WIDTH * HEIGHT:
        data = data.ljust(WIDTH * HEIGHT, b"\x00")
    return data[: WIDTH * HEIGHT]


def synthesize(text: str) -> bytes:
    query_url = (
        ENGINE
        + "/audio_query?speaker="
        + str(SPEAKER)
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
                ENGINE + "/synthesis?speaker=" + str(SPEAKER),
                data=query,
                headers={"Content-Type": "application/json"},
                method="POST",
            ),
            timeout=60,
        ).read()
    except urllib.error.URLError as error:
        raise ConnectionError("VOICEVOX is not answering.") from error


class Reader(QThread):
    updated = pyqtSignal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self._run = True

    def stop(self) -> None:
        self._run = False

    def run(self) -> None:
        while self._run:
            try:
                lines = visible_lines(read_tilemap())
                text = "\n".join(lines)
                status = "Select the words, then Play." if text else "Connected. No text on the screen."
            except ConnectionError as error:
                status = str(error)
                text = ""
            except Exception as error:
                status = str(error)
                text = ""
            self.updated.emit(status, text)
            self.msleep(250)


class Player(QThread):
    result = pyqtSignal(str)

    def __init__(self, lines: list[str]) -> None:
        super().__init__()
        self._lines = lines

    def run(self) -> None:
        paths: list[str] = []
        try:
            for line in self._lines:
                wav = synthesize(line)
                handle = tempfile.NamedTemporaryFile(prefix="sameboy-text-", suffix=".wav", delete=False)
                handle.write(wav)
                handle.close()
                paths.append(handle.name)
            for index, path in enumerate(paths):
                subprocess.run(["pw-play", path], check=True)
                if index + 1 < len(paths):
                    time.sleep(0.45)
            self.result.emit("")
        except Exception as error:
            self.result.emit(str(error))
        finally:
            for path in paths:
                Path(path).unlink(missing_ok=True)


class Window(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SameBoy text")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.resize(520, 420)
        self._text = ""
        self._status = ""
        self._player: Player | None = None
        self._clear_after_play = False

        self.status = QLabel("Looking for RetroArch…")
        self.status.setWordWrap(True)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.view.setFont(QFont("WenQuanYi Zen Hei Mono", 18))
        self.play_btn = QPushButton("Play selection")
        self.play_btn.clicked.connect(self.play)

        layout = QVBoxLayout(self)
        layout.addWidget(self.status)
        layout.addWidget(self.view, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.play_btn)
        layout.addLayout(row)

        self.reader = Reader()
        self.reader.updated.connect(self.on_screen)
        self.reader.start()

    def on_screen(self, status: str, text: str) -> None:
        if status != self._status:
            self._status = status
            self.status.setText(status)
        if text != self._text:
            self._text = text
            self.view.setPlainText(text)

    def play(self) -> None:
        cursor = self.view.textCursor()
        raw = cursor.selectedText()
        auto = not raw.strip()
        if auto:
            cursor.select(QTextCursor.SelectionType.LineUnderCursor)
            self.view.setTextCursor(cursor)
            raw = cursor.selectedText()
        lines = spoken_lines(raw)
        if not lines:
            self._drop_auto_highlight(auto)
            self.status.setText("Select the words to read.")
            self._status = "Select the words to read."
            return
        if self._player and self._player.isRunning():
            return
        self._clear_after_play = auto
        self.play_btn.setEnabled(False)
        self._player = Player(lines)
        self._player.result.connect(self.on_played)
        self._player.start()

    def _drop_auto_highlight(self, auto: bool) -> None:
        if not auto:
            return
        cursor = self.view.textCursor()
        cursor.clearSelection()
        self.view.setTextCursor(cursor)

    def on_played(self, error: str) -> None:
        self.play_btn.setEnabled(True)
        self._drop_auto_highlight(self._clear_after_play)
        self._clear_after_play = False
        if error:
            self.status.setText(error)
            self._status = error

    def closeEvent(self, event) -> None:
        self.reader.stop()
        self.reader.wait(1000)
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
