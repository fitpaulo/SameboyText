from sameboy_text.decoder import HEIGHT, WIDTH, readout
from sameboy_text.history import SPEECH_GAP, DialogueHistory

from tests.helpers import put_box


def _fight_screen() -> bytes:
    fight = bytearray(WIDTH * HEIGHT)
    put_box(fight, 0, 12, 19, 17)
    put_box(fight, 9, 12, 19, 17)
    for index, code in enumerate((0xC0, 0xC0, 0xB6, 0xB3)):
        fight[14 * WIDTH + 11 + index] = code
    fight[16 * WIDTH + 10] = 0xED
    fight[16 * WIDTH + 11] = 0x9C
    return bytes(fight)


def test_dialogue_history() -> None:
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

    fight = _fight_screen()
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
