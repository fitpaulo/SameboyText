# Decode the kana on the SameBoy screen.

from __future__ import annotations

from typing import NamedTuple

WIDTH = 20
HEIGHT = 18
CHOOSING_POKEMON = (
    "Choosing a Pokémon. The names, levels, and HP are written on the game screen."
)
BOX = "┌─┐│└┘"
CURSORS = "▶▷▼"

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
