# Yomitan mock and fixture copied from the original watch.py self-test.

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler

FIXTURE = {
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
                                                {
                                                    "tag": "span",
                                                    "data": {
                                                        "class": "tag",
                                                        "code": "v5",
                                                        "content": "part-of-speech-info",
                                                    },
                                                    "content": "5-dan",
                                                },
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
            "maxOriginalTextLength": 3,
        }
    ],
    "originalTextLength": 3,
}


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
                payload = FIXTURE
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
