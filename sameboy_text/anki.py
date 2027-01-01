# AnkiConnect client and card field helpers.

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .decoder import speakable, utterance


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
