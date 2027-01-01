from sameboy_text.decoder import (
    HEIGHT,
    WIDTH,
    choosing_pokemon,
    readout,
    speakable,
    utterance,
    visible_lines,
)

from tests.helpers import put_box


def test_visible_lines_and_boxes() -> None:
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
