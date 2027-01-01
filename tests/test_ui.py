import os
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog

import sameboy_text.audio as audio
import sameboy_text.ui as ui
from sameboy_text.audio import Player, Recorder
from sameboy_text.decoder import Readout
from sameboy_text.history import PlayLogs
from sameboy_text.settings import SPEAKER
from sameboy_text.ui import Reader, Window
from sameboy_text.yomitan import YOMITAN_DOWN

from tests.helpers import FakePlay, fake_synthesize, played, spoken, tone
from tests.yomitan_fixture import YomitanMock


def test_failed_poll_keeps_window_state() -> None:
    # A failed poll leaves the open speech, log, and side panels as they are.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    seen: list[tuple[str, Readout]] = []
    original_tilemap = ui.read_tilemap

    def boom() -> bytes:
        raise ConnectionError("RetroArch could not read the screen.")

    ui.read_tilemap = boom
    reader = Reader()
    reader.updated.connect(lambda status, got: seen.append((status, got)))
    try:
        reader.start()
        waited = 0
        while not seen and waited < 40:
            app.processEvents()
            reader.msleep(50)
            waited += 1
        reader.stop()
        reader.wait(1000)
        app.processEvents()
    finally:
        ui.read_tilemap = original_tilemap
    assert seen, "reader did not report the failed read"
    assert seen[0][1].failed, seen[0]
    assert seen[0][0] == "RetroArch could not read the screen.", seen[0]

    window = Window()
    window.reader.stop()
    window.reader.updated.disconnect(window.on_screen)
    window.reader.wait(1000)
    with tempfile.TemporaryDirectory() as folder:
        window.logs = PlayLogs(Path(folder))
        shown = Readout(["そのまま"], [["たたかう"]], [], in_battle=False)
        window.on_screen("Select the words, then Play.", shown)
        window.on_screen("Select the words, then Play.", shown)
        kept = window.history.text()
        sides = window.side_views[0].toPlainText()
        log_before = (Path(folder) / "overworld.txt").read_text(encoding="utf-8")
        missed = Readout(None, [], [], failed=True)
        window.on_screen("RetroArch could not read the screen.", missed)
        window.on_screen("RetroArch could not read the screen.", missed)
        assert window.history.text() == kept, window.history.text()
        assert window.side_views and window.side_views[0].toPlainText() == sides
        assert not window.side_host.isHidden()
        assert window.status.text() == "RetroArch could not read the screen."
        log_after = (Path(folder) / "overworld.txt").read_text(encoding="utf-8")
        assert log_after == log_before, log_after
        assert not log_after.endswith("\n\n"), log_after
    window.close()


def test_player_and_recorder_stop() -> None:
    played.clear()
    spoken.clear()

    def slow_synthesize(text: str, speaker: int = SPEAKER) -> bytes:
        spoken.append(text)
        time.sleep(0.12)
        return tone(20)

    real_synthesize = audio.synthesize
    real_popen = subprocess.Popen
    audio.synthesize = fake_synthesize
    subprocess.Popen = FakePlay  # type: ignore[misc, assignment]
    try:
        player = Player(["いち", "に"], SPEAKER, False)
        player.start()
        deadline = time.monotonic() + 2
        while not played and time.monotonic() < deadline:
            time.sleep(0.01)
        assert played, "pw-play did not start"
        player.stop()
        player.wait()
        assert not player.isRunning()
        assert len(played) == 1, played
        assert spoken == ["いち", "に"], spoken

        spoken.clear()
        saved = Path(tempfile.mkdtemp()) / "stopped.mp3"

        audio.synthesize = slow_synthesize
        recorder = Recorder(["あ", "い", "う"], SPEAKER, False, str(saved))
        recorder.start()
        time.sleep(0.05)
        recorder.stop()
        recorder.wait()
        assert not recorder.isRunning()
        assert spoken, spoken
        assert len(spoken) < 3, spoken
        assert not saved.exists()
    finally:
        audio.synthesize = real_synthesize
        subprocess.Popen = real_popen


def test_window_playback_and_deleted_sides() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    window = Window()
    window.show()
    app.processEvents()
    assert window.stop_btn.text() == "Stop"
    assert not window.stop_btn.isEnabled()
    window._show_sides([["たたかう"], ["にげる"]])
    side = window.side_views[0]
    cursor = side.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    side.setTextCursor(cursor)
    window._playing = side
    window._clear_after_play = True
    window._focused = side
    window._show_sides([["どうぐ"]])
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    window._finish_audio("")
    window._drop_auto_highlight(True, side)

    window._show_sides([["たたかう"], ["にげる"]])
    side = window.side_views[0]
    window.side_views[0].setFocus()
    window._focused = side
    cursor = side.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    side.setTextCursor(cursor)

    def cancel_save(*_args: object, **_kwargs: object) -> tuple[str, str]:
        window._show_sides([])
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        return "", ""

    real_dialog = QFileDialog.getSaveFileName
    QFileDialog.getSaveFileName = cancel_save  # type: ignore[method-assign, assignment]
    try:
        window.save_mp3()
    finally:
        QFileDialog.getSaveFileName = real_dialog

    spoken.clear()
    played.clear()
    real_synthesize = audio.synthesize
    real_popen = subprocess.Popen
    audio.synthesize = fake_synthesize
    subprocess.Popen = FakePlay  # type: ignore[misc, assignment]
    try:
        window.dialogue_view.setPlainText("あいう")
        window._focused = window.dialogue_view
        window.play()
        assert window._busy()
        assert window.stop_btn.isEnabled()
        deadline = time.monotonic() + 2
        while not played and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert played, "playback did not start"
        window.close()
        app.processEvents()
        assert not window.reader.isRunning()
        assert window._player is not None and not window._player.isRunning()
        if window._recorder is not None:
            assert not window._recorder.isRunning()
    finally:
        audio.synthesize = real_synthesize
        subprocess.Popen = real_popen
        if window.reader.isRunning():
            window.close()
            app.processEvents()


def test_window_lookup() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), YomitanMock)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    mock_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        window = Window()
        window.reader.stop()
        window.reader.updated.disconnect(window.on_screen)
        window.reader.wait(1000)
        window._yomitan_url = mock_url
        window.show()
        window.dialogue_view.setPlainText("わかる")
        window._focused = window.dialogue_view
        cursor = window.dialogue_view.textCursor()
        cursor.setPosition(1)
        window.dialogue_view.setTextCursor(cursor)
        window.look_up()
        deadline = time.monotonic() + 3
        while window.lookup_view.toPlainText() in ("", "Looking up…") and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        text = window.lookup_view.toPlainText()
        assert "分かる" in text and "to understand" in text, text
        assert window.lookup_card_btn.isEnabled()
        window._yomitan_url = "http://127.0.0.1:1"
        window.look_up()
        deadline = time.monotonic() + 3
        while window.lookup_view.toPlainText() in ("", "Looking up…", text) and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window.status.text() == YOMITAN_DOWN, window.status.text()
        assert YOMITAN_DOWN in window.lookup_view.toPlainText()
        window._yomitan_url = mock_url
        window.dialogue_view.setPlainText("xxxx")
        window.look_up()
        deadline = time.monotonic() + 3
        while "No definition" not in window.lookup_view.toPlainText() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window.lookup_view.toPlainText() == "No definition for xxxx.", window.lookup_view.toPlainText()
        window.dialogue_view.setPlainText("わかる")
        window.lookup_view.setPlainText("")
        app.processEvents()
        QTest.mouseClick(
            window.dialogue_view.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(12, 12),
        )
        deadline = time.monotonic() + 3
        while window.lookup_view.toPlainText() in ("", "Looking up…") and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        clicked = window.lookup_view.toPlainText()
        assert "分かる" in clicked and "to understand" in clicked, clicked
        window.lookup_view.setPlainText("")
        cursor = window.dialogue_view.textCursor()
        cursor.setPosition(0)
        cursor.setPosition(3, QTextCursor.MoveMode.KeepAnchor)
        window.dialogue_view.setTextCursor(cursor)
        QTest.mouseRelease(
            window.dialogue_view.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(20, 12),
        )
        deadline = time.monotonic() + 3
        while window.lookup_view.toPlainText() in ("", "Looking up…") and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        highlighted = window.lookup_view.toPlainText()
        assert "分かる" in highlighted and "to understand" in highlighted, highlighted
        window.close()
        app.processEvents()
    finally:
        server.shutdown()
        server.server_close()
