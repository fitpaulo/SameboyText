import tempfile
from pathlib import Path

from sameboy_text.history import DialogueHistory, PlayLogs


def _split_history() -> DialogueHistory:
    split = DialogueHistory()
    split.set_battle(False)
    split.note(["けいじばん"], 0.0)
    split.note(["けいじばん"], 0.2)
    split.separate()
    split.set_battle(True)
    split.note(["やせいの　ポッポが"], 0.4)
    split.note(["やせいの　ポッポが"], 0.6)
    return split


def _repeated_history() -> DialogueHistory:
    repeated = DialogueHistory()
    repeated.set_battle(False)
    repeated.note(["はい"], 0.0)
    repeated.note(["はい"], 0.2)
    repeated.note([], 1.0)
    repeated.note([], 1.2)
    repeated.note(["はい"], 11.2)
    repeated.note(["はい"], 11.4)
    return repeated


def _crossed_history() -> DialogueHistory:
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
    return crossed


def test_play_logs() -> None:
    split = _split_history()
    with tempfile.TemporaryDirectory() as folder:
        folder_path = Path(folder)
        logs = PlayLogs(folder_path)
        logs.update(split)
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        assert (folder_path / "battle.txt").read_text(encoding="utf-8") == "やせいの　ポッポが\n"
        # The same open battle line is already on screen after a restart.
        again = PlayLogs(folder_path)
        resumed = DialogueHistory()
        resumed.set_battle(True)
        resumed.note(["やせいの　ポッポが"], 0.0)
        resumed.note(["やせいの　ポッポが"], 0.2)
        again.update(resumed)
        assert (folder_path / "battle.txt").read_text(encoding="utf-8") == "やせいの　ポッポが\n"
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == "けいじばん\n\n"
        resumed.note(["やせいの　ポッポが　とびだした"], 0.4)
        resumed.note(["やせいの　ポッポが　とびだした"], 0.6)
        again.update(resumed)
        assert (folder_path / "battle.txt").read_text(encoding="utf-8") == (
            "やせいの　ポッポが　とびだした\n"
        )
        # A scroll after restart keeps the line that had already left the box.
        open_page = DialogueHistory()
        open_page.set_battle(False)
        open_page.note(["うえ", "した"], 0.0)
        open_page.note(["うえ", "した"], 0.2)
        fresh = PlayLogs(Path(folder) / "scroll")
        fresh.update(open_page)
        continued = DialogueHistory()
        continued.set_battle(False)
        continued.note(["した", "つづき"], 0.0)
        continued.note(["した", "つづき"], 0.2)
        PlayLogs(Path(folder) / "scroll").update(continued)
        assert (Path(folder) / "scroll" / "overworld.txt").read_text(encoding="utf-8") == (
            "うえ\nした\nつづき\n"
        )
        # A finished speech is closed, so the same line seen again is kept again.
        closed = PlayLogs(folder_path)
        repeat = DialogueHistory()
        repeat.set_battle(False)
        repeat.note(["けいじばん"], 0.0)
        repeat.note(["けいじばん"], 0.2)
        closed.update(repeat)
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == (
            "けいじばん\n\nけいじばん\n"
        )

    repeated = _repeated_history()
    crossed = _crossed_history()
    with tempfile.TemporaryDirectory() as folder:
        folder_path = Path(folder)
        PlayLogs(folder_path).update(repeated)
        assert (folder_path / "overworld.txt").read_text(encoding="utf-8") == "はい\n\nはい\n"
        PlayLogs(folder_path / "battle-cross").update(crossed)
        assert (folder_path / "battle-cross" / "overworld.txt").read_text(encoding="utf-8") == (
            "うえ\n\n"
        )
        assert (folder_path / "battle-cross" / "battle.txt").read_text(encoding="utf-8") == "うえ\n"
        first = DialogueHistory()
        first.set_battle(False)
        first.note(["はい"], 0.0)
        first.note(["はい"], 0.2)
        PlayLogs(folder_path / "restart").update(first)
        assert (folder_path / "restart" / "overworld.txt").read_text(encoding="utf-8") == "はい\n"
        second = DialogueHistory()
        second.set_battle(False)
        second.note(["はい、わかりました"], 0.0)
        second.note(["はい、わかりました"], 0.2)
        PlayLogs(folder_path / "restart").update(second)
        assert (folder_path / "restart" / "overworld.txt").read_text(encoding="utf-8") == (
            "はい\n\nはい、わかりました\n"
        )
