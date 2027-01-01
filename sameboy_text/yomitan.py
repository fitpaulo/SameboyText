# Yomitan API client and lookup parsing.

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import NamedTuple

from .decoder import BOX, CURSORS
from .settings import YOMITAN, _valid_yomitan_url, load_settings

YOMITAN_DOWN = (
    "Yomitan is not answering. Open the browser with Yomitan, "
    "and enable the Yomitan API."
)
# Yomitan's scanning parser looks this far ahead of the click.
SCAN_LENGTH = 16
LOOKUP_BREAKS = " 　\t\r\n\u2029。！？…．．，、・「」『』（）()[]【】!?.,"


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


_SKIP_CONTENT = {
    "extra-info",
    "example-sentence",
    "example-sentence-a",
    "example-sentence-b",
    "forms",
    "attribution",
    "sense-note",
}


def _content_kind(node: object) -> str:
    if not isinstance(node, dict):
        return ""
    data = node.get("data")
    if isinstance(data, dict) and isinstance(data.get("content"), str):
        return data["content"]
    return ""


def _part_labels(node: object) -> list[str]:
    found: list[str] = []

    def walk(item: object) -> None:
        if isinstance(item, list):
            for child in item:
                walk(child)
            return
        if not isinstance(item, dict):
            return
        kind = _content_kind(item)
        if kind in _SKIP_CONTENT or item.get("tag") == "rt":
            return
        if kind == "part-of-speech-info":
            text = _plain_text(item.get("content")).strip()
            if text and text not in found:
                found.append(text)
            return
        if "content" in item:
            walk(item.get("content"))

    walk(node)
    return found


def _senses_from(node: object) -> list[LookupSense]:
    senses: list[LookupSense] = []

    def add_sense(parts: list[str], glosses: list[str]) -> None:
        cleaned = [text for text in glosses if text]
        if cleaned:
            senses.append(LookupSense(list(parts), cleaned))

    def walk(item: object, parts: list[str]) -> None:
        if isinstance(item, list):
            local = list(parts)
            for child in item:
                if isinstance(child, dict) and _content_kind(child) == "part-of-speech-info":
                    text = _plain_text(child.get("content")).strip()
                    if text and text not in local:
                        local.append(text)
                else:
                    walk(child, local)
            return
        if isinstance(item, str):
            return
        if not isinstance(item, dict):
            return
        kind = _content_kind(item)
        if kind in _SKIP_CONTENT or item.get("tag") == "rt":
            return
        if kind == "part-of-speech-info":
            return
        if kind == "sense-group":
            group = _part_labels(item) or list(parts)
            walk(item.get("content"), group)
            return
        if kind == "sense":
            add_sense(parts, _glossary_items(item))
            return
        if kind == "glossary":
            add_sense(parts, _glossary_items(item))
            return
        if "entries" in item:
            walk(item.get("entries"), parts)
            return
        if "content" in item:
            walk(item.get("content"), parts)

    if isinstance(node, list) and node and all(isinstance(item, str) for item in node):
        add_sense([], [item.strip() for item in node if isinstance(item, str)])
        return senses
    if isinstance(node, str) and node.strip():
        add_sense([], [node.strip()])
        return senses
    walk(node, [])
    return senses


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


class LookupSense(NamedTuple):
    parts: list[str]
    glosses: list[str]


class LookupHit(NamedTuple):
    term: str
    reading: str
    dictionary: str
    glosses: list[str]
    tags: list[str]
    frequencies: list[str]
    senses: list[LookupSense] = []
    match_length: int = 0
    parts: list[str] = []


def _parse_dictionary_entry(entry: object) -> LookupHit | None:
    if not isinstance(entry, dict):
        if isinstance(entry, str) and entry.strip():
            sense = LookupSense([], [entry.strip()])
            return LookupHit(entry.strip(), "", "", [entry.strip()], [], [], [sense])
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
    senses: list[LookupSense] = []
    definitions = entry.get("definitions")
    if isinstance(definitions, list):
        for definition in definitions:
            if isinstance(definition, dict):
                if not dictionary:
                    name = definition.get("dictionaryAlias") or definition.get("dictionary")
                    if isinstance(name, str):
                        dictionary = name
                tags.extend(name for name in _tag_names(definition.get("tags")) if name not in tags)
            found = _senses_from(definition)
            if found:
                senses.extend(found)
            else:
                glosses.extend(_glosses_from(definition))
    elif definitions is not None:
        found = _senses_from(definitions)
        if found:
            senses.extend(found)
        else:
            glosses.extend(_glosses_from(definitions))
    if not senses and not glosses:
        glosses.extend(_glosses_from(entry.get("glossary")))
    if senses:
        glosses = [text for sense in senses for text in sense.glosses]
    elif glosses:
        senses = [LookupSense(_part_labels(definitions), glosses)]
    if not dictionary:
        name = entry.get("dictionaryAlias") or entry.get("dictionary")
        if isinstance(name, str):
            dictionary = name
    tags.extend(name for name in _tag_names(entry.get("tags")) if name not in tags)
    frequencies = _frequency_labels(entry.get("frequencies"))
    parts: list[str] = []
    for sense in senses:
        for part in sense.parts:
            if part not in parts:
                parts.append(part)
    match_length = entry.get("maxOriginalTextLength")
    if not isinstance(match_length, int):
        match_length = 0
    if not term and not glosses:
        return None
    return LookupHit(
        term, reading, dictionary, glosses, tags, frequencies, senses, match_length, parts
    )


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


def best_hits(hits: list[LookupHit]) -> list[LookupHit]:
    lengths = [hit.match_length for hit in hits if hit.match_length > 0]
    if not lengths:
        return hits
    longest = max(lengths)
    kept = [hit for hit in hits if hit.match_length == longest]
    return kept or hits


def _dictionary_label(name: str) -> str:
    text = name.strip()
    if text.endswith("]") and " [" in text:
        text = text[: text.rfind(" [")]
    if text.endswith(".org"):
        text = text[: -len(".org")]
    return text


def _group_spellings(hits: list[LookupHit]) -> list[LookupHit]:
    grouped: list[LookupHit] = []
    for hit in hits:
        if (
            grouped
            and grouped[-1].reading == hit.reading
            and grouped[-1].glosses == hit.glosses
            and grouped[-1].parts == hit.parts
            and hit.term
            and hit.term not in grouped[-1].term.split(" / ")
        ):
            previous = grouped[-1]
            grouped[-1] = previous._replace(term=f"{previous.term} / {hit.term}")
        else:
            grouped.append(hit)
    return grouped


def format_lookup(query: str, hits: list[LookupHit]) -> str:
    if not hits:
        return f"No definition for {query}." if query else "Click a word to look it up."
    blocks = []
    for hit in _group_spellings(best_hits(hits)):
        head = hit.term or query
        if hit.reading and hit.reading != head:
            head = f"{head}  {hit.reading}"
        lines = [head]
        senses = hit.senses or [LookupSense(hit.parts, hit.glosses)]
        numbered = sum(1 for sense in senses if sense.glosses) > 1
        sense_no = 0
        shown_parts: list[str] | None = None
        body: list[str] = []
        for sense in senses:
            if not sense.glosses:
                continue
            if sense.parts and sense.parts != shown_parts:
                if body:
                    body.append("")
                body.append(" · ".join(sense.parts))
                shown_parts = list(sense.parts)
            sense_no += 1
            if numbered:
                body.append(f"{sense_no}. {sense.glosses[0]}")
                body.extend(f"   {gloss}" for gloss in sense.glosses[1:])
            else:
                body.extend(sense.glosses)
        if not any(sense.parts for sense in senses):
            label = _dictionary_label(hit.dictionary)
            if label:
                lines.append(label)
        elif hit.dictionary:
            lines.append(_dictionary_label(hit.dictionary))
        if body:
            lines.append("")
            lines.extend(body)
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
        hits = best_hits(parse_term_entries(data))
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
