import threading
from http.server import ThreadingHTTPServer

from sameboy_text.yomitan import (
    YOMITAN_DOWN,
    format_lookup,
    lookup_term_at,
    lookup_word,
    parse_term_entries,
    token_at,
    tokens_from_tokenize,
)

from tests.yomitan_fixture import FIXTURE, YomitanMock


def test_lookup_parsing() -> None:
    fixture = FIXTURE
    hits = parse_term_entries(fixture)
    assert hits and hits[0].term == "分かる" and hits[0].reading == "わかる", hits
    assert "to understand" in hits[0].glosses, hits[0].glosses
    assert hits[0].dictionary.startswith("Jitendex"), hits[0].dictionary
    assert "★" in hits[0].tags and "455㋕" in hits[0].frequencies, hits[0]
    shown = format_lookup("わかる", hits)
    assert "分かる" in shown and "to understand" in shown and "5-dan" in shown, shown
    assert "\n\n" in shown, shown
    assert "455㋕" not in shown, shown
    alt = hits[0]._replace(term="解る")
    grouped = format_lookup("わかる", [hits[0], alt])
    assert "分かる / 解る" in grouped, grouped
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


def test_lookup_word_against_mock() -> None:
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
    finally:
        server.shutdown()
        server.server_close()
