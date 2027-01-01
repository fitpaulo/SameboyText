# Settings file and XDG state/log paths.

from __future__ import annotations

import json
import os
from pathlib import Path

SPEAKER = 29
YOMITAN = "http://127.0.0.1:19633"
APP_ID = "sameboy-text"
CONFIG = Path.home() / ".config" / APP_ID / "settings.json"
# Logs used to live beside watch.py. Keep looking there for a one-time copy.
LEGACY_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_NAMES = ("overworld.txt", "battle.txt")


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


def _valid_yomitan_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    return text.startswith("http://") or text.startswith("https://")
