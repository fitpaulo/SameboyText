from sameboy_text.anki import anki_query_reading, card_from_lines


def test_card_fields() -> None:
    assert card_from_lines("▶ポケモンを　えらんで", ["ポケモンを　えらんで　ください"]) == (
        "ポケモンをえらんで",
        "ポケモンをえらんでください",
    )
    assert anki_query_reading("さいしょ") == (
        'deck:"ポケモンブルー (gen 1)" note:Pokemon Reading:"さいしょ"'
    )
