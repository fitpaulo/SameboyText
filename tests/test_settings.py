import os
import tempfile
from pathlib import Path

from sameboy_text.history import DialogueHistory, PlayLogs
from sameboy_text.settings import (
    APP_ID,
    SPEAKER,
    YOMITAN,
    _write_settings,
    default_settings,
    read_settings,
    resolve_log_dir,
    save_start,
    state_dir,
)


def test_save_start() -> None:
    assert save_start(None, "a.mp3") == str(Path.home() / "a.mp3")
    assert save_start("/no/such/sameboy-dir", "a.mp3") == str(Path.home() / "a.mp3")
    assert save_start(str(Path.home()), "a.mp3") == str(Path.home() / "a.mp3")


def test_settings_and_state() -> None:
    with tempfile.TemporaryDirectory() as folder:
        settings_path = Path(folder) / "settings.json"
        missing, warning = read_settings(settings_path)
        assert missing == default_settings() and warning == "", (missing, warning)
        settings_path.write_text("[]", encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == SPEAKER and loaded["slow"] is False, loaded
        assert warning, warning
        settings_path.write_bytes(b"\xff\xfe not utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded == default_settings() and warning, (loaded, warning)
        settings_path.write_text("{", encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded == default_settings() and warning, (loaded, warning)
        settings_path.write_text(
            '{"speaker": "nope", "slow": "yes", "saveDir": 1}',
            encoding="utf-8",
        )
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == SPEAKER and loaded["slow"] is False, loaded
        assert "saveDir" not in loaded, loaded
        assert loaded["yomitanUrl"] == YOMITAN, loaded
        assert "speaker" in warning and "slow" in warning and "saveDir" in warning, warning
        settings_path.write_text('{"speaker": true}', encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == SPEAKER and warning, (loaded, warning)
        settings_path.write_text('{"yomitanUrl": 1}', encoding="utf-8")
        loaded, warning = read_settings(settings_path)
        assert loaded["yomitanUrl"] == YOMITAN and "yomitanUrl" in warning, (loaded, warning)
        settings_path.write_text(
            '{"speaker": 3, "slow": true, "saveDir": "/tmp", "yomitanUrl": "http://127.0.0.1:19633/", "keep": 1}',
            encoding="utf-8",
        )
        loaded, warning = read_settings(settings_path)
        assert loaded == {
            "speaker": 3,
            "slow": True,
            "saveDir": "/tmp",
            "yomitanUrl": "http://127.0.0.1:19633",
            "keep": 1,
        }, loaded
        assert warning == "", warning
        _write_settings({"speaker": 8, "slow": True}, settings_path)
        loaded, warning = read_settings(settings_path)
        assert loaded["speaker"] == 8 and loaded["slow"] is True and warning == "", loaded
        assert not Path(str(settings_path) + ".tmp").exists()

        legacy = Path(folder) / "legacy"
        dest = Path(folder) / "state" / APP_ID
        legacy.mkdir()
        (legacy / "overworld.txt").write_text("けいじばん\n\n", encoding="utf-8")
        resolved = resolve_log_dir(legacy, dest)
        assert resolved == dest
        assert (dest / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        (legacy / "overworld.txt").write_text("べつの\n\n", encoding="utf-8")
        resolve_log_dir(legacy, dest)
        assert (dest / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        (dest / "battle.txt").write_bytes(b"\xff")
        broken = PlayLogs(dest)
        assert broken.battle.error
        spoken = DialogueHistory()
        spoken.set_battle(True)
        spoken.note(["やせいの　ポッポが"], 0.0)
        spoken.note(["やせいの　ポッポが"], 0.2)
        assert broken.update(spoken)
        blocked = Path(folder) / "blocked"
        blocked.write_text("x", encoding="utf-8")
        assert PlayLogs(blocked).update(spoken)

    old_state = os.environ.get("XDG_STATE_HOME")
    try:
        os.environ["XDG_STATE_HOME"] = "/tmp/sameboy-state-test"
        assert state_dir() == Path("/tmp/sameboy-state-test") / APP_ID
        os.environ["XDG_STATE_HOME"] = "relative-state"
        assert state_dir() == Path.home() / ".local" / "state" / APP_ID
        os.environ["XDG_STATE_HOME"] = ""
        assert state_dir() == Path.home() / ".local" / "state" / APP_ID
    finally:
        if old_state is None:
            os.environ.pop("XDG_STATE_HOME", None)
        else:
            os.environ["XDG_STATE_HOME"] = old_state
