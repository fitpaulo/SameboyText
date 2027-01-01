# Main window, dialogs, and Qt worker threads.

from __future__ import annotations

import time
from pathlib import Path

from PyQt6.QtCore import QEvent, QTimer, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .anki import POKEMON_DECK, anki, anki_query_reading, card_from_lines
from .audio import Player, Recorder, load_voices, mp3_filename
from .decoder import (
    CHOOSING_POKEMON,
    Readout,
    choosing_pokemon,
    playback_groups,
    readout,
    speakable,
    utterance,
)
from .history import DialogueHistory, PlayLogs
from .retroarch import BATTLE_FLAG, read_core_memory, read_tilemap
from .settings import (
    SPEAKER,
    load_settings,
    read_settings,
    remember_save_dir,
    resolve_log_dir,
    save_settings,
    save_start,
)
from .yomitan import clean_lookup_text, lookup_term_at, lookup_word, yomitan_url


class Reader(QThread):
    updated = pyqtSignal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self._run = True

    def stop(self) -> None:
        self._run = False

    def run(self) -> None:
        while self._run:
            try:
                screen = read_tilemap()
                in_battle = bool(read_core_memory(BATTLE_FLAG, 1)[0])
                got = readout(screen)._replace(
                    in_battle=in_battle,
                    notice=CHOOSING_POKEMON if in_battle and choosing_pokemon(screen) else "",
                )
                if got.dialogue is not None or got.sides or got.loose:
                    status = "Select the words, then Play."
                else:
                    status = "Connected. No text on the screen."
            except ConnectionError as error:
                status = str(error)
                got = Readout(None, [], [], failed=True)
            except Exception as error:
                status = str(error)
                got = Readout(None, [], [], failed=True)
            self.updated.emit(status, got)
            self.msleep(250)


class Lookup(QThread):
    result = pyqtSignal(int, str, object)

    def __init__(
        self,
        generation: int,
        line: str,
        index: int,
        selected: str,
        sentence: str,
        url: str,
    ) -> None:
        super().__init__()
        self._generation = generation
        self._line = line
        self._index = index
        self._selected = selected
        self._sentence = sentence
        self._url = url

    def run(self) -> None:
        try:
            payload = lookup_word(
                self._line, self._index, self._selected, self._sentence, self._url
            )
            self.result.emit(self._generation, "", payload)
        except Exception as error:
            self.result.emit(self._generation, str(error), None)


class CardDialog(QDialog):
    def __init__(
        self,
        word: str,
        reading: str,
        sentence: str,
        parent: QWidget | None = None,
        meaning: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Anki card")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setMinimumWidth(420)
        font = QFont("WenQuanYi Zen Hei Mono", 14)
        self.word = QLineEdit(word)
        self.reading = QLineEdit(reading)
        self.part = QComboBox()
        self.part.setEditable(True)
        self.part.addItems(
            ["", "noun", "verb", "い-adjective", "な-adjective", "adverb", "particle", "auxiliary", "expression", "conjunction", "interjection"]
        )
        self.part.setCurrentText("")
        self.meaning = QLineEdit(meaning)
        self.sentence = QLineEdit(sentence)
        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(72)
        for field in (self.word, self.reading, self.part, self.meaning, self.sentence, self.notes):
            field.setFont(font)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        form = QFormLayout()
        form.addRow("Word", self.word)
        form.addRow("Reading", self.reading)
        form.addRow("Part of speech", self.part)
        form.addRow("Meaning", self.meaning)
        form.addRow("Sentence", self.sentence)
        form.addRow("Notes", self.notes)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        add = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if add is not None:
            add.setText("Add")
        buttons.accepted.connect(self._add)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.message)
        layout.addWidget(buttons)

    def _add(self) -> None:
        reading = self.reading.text().strip()
        if not reading:
            self.message.setText("The reading is empty.")
            return
        word = self.word.text().strip() or reading
        try:
            existing = anki("findNotes", query=anki_query_reading(reading))
            if existing:
                self.message.setText("That reading is already in the Pokémon deck.")
                return
            anki(
                "addNote",
                note={
                    "deckName": POKEMON_DECK,
                    "modelName": "Pokemon",
                    "fields": {
                        "Word": word,
                        "Reading": reading,
                        "Part of speech": self.part.currentText().strip(),
                        "Meaning": self.meaning.text().strip(),
                        "Sentence": self.sentence.text().strip(),
                        "Notes": self.notes.toPlainText().strip(),
                        "Picture": "",
                        "Audio": "",
                    },
                    "options": {"allowDuplicate": False},
                    "tags": [],
                },
            )
        except ConnectionError as error:
            self.message.setText(str(error))
            return
        self.accept()


class Window(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SameBoy text")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.resize(520, 740)
        self._status = ""
        self._base_status = ""
        self._player: Player | None = None
        self._recorder: Recorder | None = None
        self._lookup_worker: Lookup | None = None
        self._lookups: list[Lookup] = []
        self._lookup_generation = 0
        self._lookup: dict | None = None
        self._clear_after_play = False
        self._playing: QPlainTextEdit | None = None
        self._focused: QPlainTextEdit | None = None
        self._in_battle: bool | None = None
        self.history = DialogueHistory()
        self.logs = PlayLogs(resolve_log_dir())
        self.side_views: list[QPlainTextEdit] = []
        saved, settings_warning = read_settings()
        self._yomitan_url = yomitan_url(saved)
        log_warning = " ".join(
            error for error in (self.logs.overworld.error, self.logs.battle.error) if error
        )
        self._file_notice = " ".join(
            part for part in (settings_warning, log_warning) if part
        )

        self.status = QLabel(self._file_notice or "Looking for RetroArch…")
        self.status.setWordWrap(True)
        self.dialogue_view = self._make_view()
        self._focused = self.dialogue_view
        self.side_host = QWidget()
        self.side_layout = QVBoxLayout(self.side_host)
        self.side_layout.setContentsMargins(0, 8, 0, 0)
        self.side_layout.setSpacing(8)
        self.side_host.hide()
        self.lookup_view = QPlainTextEdit()
        self.lookup_view.setReadOnly(True)
        self.lookup_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.lookup_view.setFont(QFont("WenQuanYi Zen Hei Mono", 14))
        self.lookup_view.setMinimumHeight(120)
        self.lookup_view.setPlaceholderText("Click a word to look it up.")

        ui_font = QFont("WenQuanYi Zen Hei Mono", 12)
        self.voice_box = QComboBox()
        self.style_box = QComboBox()
        self.voice_box.setFont(ui_font)
        self.style_box.setFont(ui_font)
        self._fill_voices(load_voices(), saved["speaker"])
        self.voice_box.currentIndexChanged.connect(self._voice_changed)
        self.style_box.currentIndexChanged.connect(self._save_voice)
        self.slow_box = QCheckBox("Slow")
        self.slow_box.setChecked(saved["slow"])
        self.slow_box.toggled.connect(self._save_voice)
        self.card_btn = QPushButton("Card")
        self.card_btn.clicked.connect(self.make_card)
        self.lookup_btn = QPushButton("Look up")
        self.lookup_btn.clicked.connect(self.look_up)
        self.lookup_card_btn = QPushButton("Card from lookup")
        self.lookup_card_btn.clicked.connect(self.card_from_lookup)
        self.lookup_card_btn.setEnabled(False)
        self.export_btn = QPushButton("Export")
        self.export_btn.clicked.connect(self.export_history)
        self.save_btn = QPushButton("Save mp3")
        self.save_btn.clicked.connect(self.save_mp3)
        self.play_btn = QPushButton("Play selection")
        self.play_btn.clicked.connect(self.play)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.clicked.connect(self.stop_audio)
        self.stop_btn.setEnabled(False)

        layout = QVBoxLayout(self)
        layout.addWidget(self.status)
        layout.addWidget(self.dialogue_view, 2)
        layout.addWidget(self.side_host, 1)
        layout.addWidget(self.lookup_view, 1)
        voices = QHBoxLayout()
        voices.addWidget(self.voice_box, 1)
        voices.addWidget(self.style_box, 1)
        voices.addWidget(self.slow_box)
        layout.addLayout(voices)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.lookup_btn)
        row.addWidget(self.lookup_card_btn)
        row.addWidget(self.card_btn)
        row.addWidget(self.export_btn)
        row.addWidget(self.save_btn)
        row.addWidget(self.play_btn)
        row.addWidget(self.stop_btn)
        layout.addLayout(row)

        app = QApplication.instance()
        if app is not None:
            app.focusChanged.connect(self._mark_focus)
        self._mark_focus()

        self.reader = Reader()
        self.reader.updated.connect(self.on_screen)
        self.reader.start()

    def _view_for(self, obj) -> QPlainTextEdit | None:
        # Mouse events are delivered to the viewport of the text box.
        if isinstance(obj, QPlainTextEdit) and obj in self._views():
            return obj
        for view in self._views():
            if obj is view.viewport():
                return view
        return None

    def eventFilter(self, obj, event) -> bool:
        if (
            event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            view = self._view_for(obj)
            if view is not None:
                QTimer.singleShot(0, lambda view=view: self._lookup_from_view(view))
        return super().eventFilter(obj, event)

    def _make_view(self) -> QPlainTextEdit:
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        view.setFont(QFont("WenQuanYi Zen Hei Mono", 18))
        view.setTabChangesFocus(True)
        view.setMinimumHeight(72)
        view.installEventFilter(self)
        view.viewport().installEventFilter(self)
        return view

    def _views(self) -> list[QPlainTextEdit]:
        return [self.dialogue_view, *self.side_views]

    def _mark_focus(self, _old=None, new=None) -> None:
        # Play is a button, so the click moves focus off the text. Remember the box.
        if isinstance(new, QPlainTextEdit) and new in self._views():
            self._focused = new
        elif new is None:
            current = QApplication.focusWidget()
            if isinstance(current, QPlainTextEdit) and current in self._views():
                self._focused = current
        if self._focused not in self._views():
            self._focused = None
        chosen = (
            "QPlainTextEdit { border: 2px solid palette(highlight);"
            " background: palette(base); color: palette(text); }"
        )
        quiet = (
            "QPlainTextEdit { border: 1px solid palette(mid);"
            " background: palette(base); color: palette(text); }"
        )
        for view in self._views():
            style = chosen if view is self._focused else quiet
            if view.styleSheet() != style:
                view.setStyleSheet(style)

    def _replace(self, view: QPlainTextEdit, text: str) -> bool:
        if view.toPlainText() == text:
            return False
        cursor = view.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        point = cursor.position()
        view.setPlainText(text)
        limit = len(text)
        cursor = view.textCursor()
        if start != end:
            cursor.setPosition(min(start, limit))
            cursor.setPosition(min(end, limit), QTextCursor.MoveMode.KeepAnchor)
        else:
            cursor.setPosition(min(point, limit))
        view.setTextCursor(cursor)
        return True

    def _follow_live(self) -> None:
        # History stays on screen, so a new overworld line would sit below the fold
        # and Play would keep reading the old line the cursor was left on.
        offset = self.history.live_offset()
        view = self.dialogue_view
        if offset is None or view.textCursor().hasSelection():
            return
        cursor = view.textCursor()
        if cursor.position() < offset:
            cursor.setPosition(min(offset, len(view.toPlainText())))
            view.setTextCursor(cursor)
        view.verticalScrollBar().setValue(view.verticalScrollBar().maximum())

    def _show_sides(self, sides: list[list[str]]) -> None:
        texts = ["\n".join(lines) for lines in sides]
        if len(texts) != len(self.side_views):
            if self._focused in self.side_views:
                self._focused = None
            if self._playing in self.side_views:
                self._playing = None
            while self.side_layout.count():
                item = self.side_layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            self.side_views = []
            for text in texts:
                view = self._make_view()
                view.setPlainText(text)
                self.side_layout.addWidget(view)
                self.side_views.append(view)
        else:
            for view, text in zip(self.side_views, texts):
                self._replace(view, text)
        self.side_host.setVisible(bool(texts))

    def _fill_voices(self, voices: list[tuple[str, list[tuple[str, int]]]], speaker: int) -> None:
        self.voice_box.blockSignals(True)
        self.style_box.blockSignals(True)
        self.voice_box.clear()
        chosen = 0
        for index, (name, styles) in enumerate(voices):
            self.voice_box.addItem(name, styles)
            if any(sid == speaker for _style, sid in styles):
                chosen = index
        self.voice_box.setCurrentIndex(chosen)
        self.voice_box.blockSignals(False)
        self.style_box.blockSignals(False)
        self._fill_styles(speaker)

    def _fill_styles(self, prefer: int | None = None) -> None:
        styles = self.voice_box.currentData() or []
        current = self.style_box.currentText()
        self.style_box.blockSignals(True)
        self.style_box.clear()
        chosen = 0
        for index, (name, sid) in enumerate(styles):
            self.style_box.addItem(name, sid)
            if prefer is not None and sid == prefer:
                chosen = index
            elif prefer is None and name == current:
                chosen = index
        if self.style_box.count():
            self.style_box.setCurrentIndex(chosen)
        self.style_box.blockSignals(False)

    def _voice_changed(self) -> None:
        self._fill_styles()
        self._save_voice()

    def _speaker_id(self) -> int:
        speaker = self.style_box.currentData()
        return SPEAKER if speaker is None else int(speaker)

    def _save_voice(self, *_args: object) -> None:
        save_settings(self._speaker_id(), self.slow_box.isChecked())

    def _with_file_notice(self, status: str) -> str:
        if self._file_notice and self._file_notice not in status:
            return f"{self._file_notice} {status}".strip()
        return status

    def _set_base_status(self, status: str) -> None:
        status = self._with_file_notice(status)
        if status == self._base_status:
            return
        self._base_status = status
        self._status = status
        self.status.setText(status)

    def _set_status(self, status: str) -> None:
        self._status = status
        self.status.setText(status)

    def on_screen(self, status: str, got: Readout) -> None:
        if got.failed:
            self._set_base_status(status)
            return
        if got.in_battle is not None:
            if self._in_battle is not None and got.in_battle != self._in_battle:
                self.history.separate()
            self._in_battle = got.in_battle
        self.history.set_battle(got.in_battle)
        self._set_base_status(got.notice or status)
        self.history.note([] if got.dialogue is None else got.dialogue, time.monotonic())
        try:
            log_error = self.logs.update(self.history)
        except OSError as error:
            log_error = str(error)
        if log_error:
            self._file_notice = " ".join(
                part for part in (self._file_notice, log_error) if part and part not in self._file_notice
            )
            self._set_base_status(got.notice or status)
        main = self.history.text()
        sides = got.sides
        if not main and got.loose and not sides:
            main = "\n".join(got.loose)
        show_main = bool(main) or not sides
        self.dialogue_view.setVisible(show_main)
        if show_main and self._replace(self.dialogue_view, main):
            self._follow_live()
        self._show_sides(sides)
        if not show_main and self.side_views:
            focus = QApplication.focusWidget()
            if focus in (None, self.dialogue_view):
                self.side_views[0].setFocus()
        self._mark_focus()

    def _active(self) -> QPlainTextEdit:
        if self._focused in self._views() and self._focused.isVisible():
            return self._focused
        if self.dialogue_view.isVisible():
            return self.dialogue_view
        if self.side_views:
            return self.side_views[0]
        return self.dialogue_view

    def _busy(self) -> bool:
        return any(
            worker is not None and worker.isRunning()
            for worker in (self._player, self._recorder)
        )

    def _set_busy(self, busy: bool) -> None:
        self.play_btn.setEnabled(not busy)
        self.save_btn.setEnabled(not busy)
        self.stop_btn.setEnabled(busy)

    def _live_view(self, view: QPlainTextEdit | None) -> QPlainTextEdit | None:
        if view is None:
            return None
        for candidate in self._views():
            if candidate is view:
                return view
        return None

    def _chosen_lines(self) -> tuple[QPlainTextEdit, bool, list[str]] | None:
        view = self._active()
        cursor = view.textCursor()
        raw = cursor.selectedText()
        auto = not raw.strip()
        if auto:
            cursor.select(QTextCursor.SelectionType.LineUnderCursor)
            view.setTextCursor(cursor)
            raw = cursor.selectedText()
        lines = playback_groups(raw)
        if not lines:
            self._drop_auto_highlight(auto, view)
            self._set_status("Select the words to read.")
            return None
        return view, auto, lines

    def play(self) -> None:
        if self._busy():
            return
        chosen = self._chosen_lines()
        if chosen is None:
            return
        view, auto, lines = chosen
        self._clear_after_play = auto
        self._playing = view
        self._set_busy(True)
        self._player = Player(lines, self._speaker_id(), self.slow_box.isChecked())
        self._player.result.connect(self.on_played)
        self._player.start()

    def save_mp3(self) -> None:
        if self._busy():
            return
        chosen = self._chosen_lines()
        if chosen is None:
            return
        view, auto, lines = chosen
        path, _selected = QFileDialog.getSaveFileName(
            self,
            "Save mp3",
            save_start(load_settings().get("saveDir"), mp3_filename(lines)),
            "MP3 (*.mp3)",
        )
        if not path or self._busy():
            self._drop_auto_highlight(auto, view)
            return
        if Path(path).suffix.lower() != ".mp3":
            path += ".mp3"
        remember_save_dir(path)
        self._clear_after_play = auto
        self._playing = view
        self._set_busy(True)
        self._recorder = Recorder(lines, self._speaker_id(), self.slow_box.isChecked(), path)
        self._recorder.result.connect(self.on_saved)
        self._recorder.start()

    def _drop_auto_highlight(self, auto: bool, view: QPlainTextEdit | None = None) -> None:
        if not auto:
            return
        target = self._live_view(self._playing if view is None else view)
        if target is None:
            return
        cursor = target.textCursor()
        cursor.clearSelection()
        target.setTextCursor(cursor)

    def stop_audio(self) -> None:
        if self._player is not None and self._player.isRunning():
            self._player.stop()
        if self._recorder is not None and self._recorder.isRunning():
            self._recorder.stop()

    def _wait_worker(self, worker: QThread | None) -> None:
        if worker is not None:
            worker.wait()

    def _shutdown(self) -> None:
        self.stop_audio()
        if self._player is not None:
            try:
                self._player.result.disconnect(self.on_played)
            except TypeError:
                pass
        if self._recorder is not None:
            try:
                self._recorder.result.disconnect(self.on_saved)
            except TypeError:
                pass
        try:
            self.reader.updated.disconnect(self.on_screen)
        except TypeError:
            pass
        self.reader.stop()
        self._wait_worker(self._player)
        self._wait_worker(self._recorder)
        for worker in self._lookups:
            try:
                worker.result.disconnect(self._on_lookup)
            except TypeError:
                pass
            self._wait_worker(worker)
        self._wait_worker(self.reader)

    def _finish_audio(self, error: str, done: str = "") -> None:
        self._set_busy(False)
        self._drop_auto_highlight(self._clear_after_play)
        self._clear_after_play = False
        self._playing = None
        if error or done:
            self._set_status(error or done)

    def on_played(self, error: str) -> None:
        self._finish_audio(error)

    def on_saved(self, error: str) -> None:
        self._finish_audio(error, "Saved the mp3.")

    def _selection(self) -> tuple[str, str] | None:
        view = self._active()
        cursor = view.textCursor()
        if not cursor.hasSelection():
            return None
        start = min(cursor.selectionStart(), cursor.selectionEnd())
        end = max(cursor.selectionStart(), cursor.selectionEnd())
        lines = []
        block = view.document().findBlock(start)
        while block.isValid() and block.position() < end:
            lines.append(block.text())
            block = block.next()
        return card_from_lines(cursor.selectedText(), lines)

    def make_card(self) -> None:
        fields = self._selection()
        if fields is None:
            self._set_status("Select a word to make a card.")
            return
        reading, sentence = fields
        dialog = CardDialog(reading, reading, sentence, self)
        if dialog.exec():
            self._set_status("Added the card.")

    def look_up(self) -> None:
        self._lookup_from_view(self._active())

    def _lookup_from_view(self, view: QPlainTextEdit | None) -> None:
        view = self._live_view(view)
        if view is None:
            return
        text = view.toPlainText()
        if not text.strip():
            return
        cursor = view.textCursor()
        selected = cursor.selectedText() if cursor.hasSelection() else ""
        position = cursor.selectionStart() if cursor.hasSelection() else cursor.position()
        block = view.document().findBlock(min(position, max(0, len(text) - 1)))
        line = block.text() if block.isValid() else text
        index = position - block.position() if block.isValid() else position
        if selected:
            query = clean_lookup_text(selected)
        else:
            query = lookup_term_at(line, index)
        if not query:
            return
        lines = []
        start = min(cursor.selectionStart(), cursor.selectionEnd()) if cursor.hasSelection() else block.position()
        end = max(cursor.selectionStart(), cursor.selectionEnd()) if cursor.hasSelection() else block.position() + len(line)
        current = view.document().findBlock(start)
        while current.isValid() and current.position() < end:
            lines.append(current.text())
            current = current.next()
        sentence = "".join(utterance(speakable(part)) for part in lines) or utterance(speakable(line))
        self._start_lookup(line, index, selected, sentence)

    def _start_lookup(self, line: str, index: int, selected: str, sentence: str) -> None:
        self._lookup_generation += 1
        generation = self._lookup_generation
        self.lookup_view.setPlainText("Looking up…")
        self.lookup_card_btn.setEnabled(False)
        worker = Lookup(generation, line, index, selected, sentence, self._yomitan_url)
        worker.result.connect(self._on_lookup)
        self._lookup_worker = worker
        self._lookups.append(worker)
        worker.start()

    def _on_lookup(self, generation: int, error: str, payload: object) -> None:
        self._lookups = [worker for worker in self._lookups if worker.isRunning()]
        if generation != self._lookup_generation:
            return
        if error:
            self._lookup = None
            self.lookup_card_btn.setEnabled(False)
            self.lookup_view.setPlainText(error)
            self._set_status(error)
            return
        if not isinstance(payload, dict):
            self._lookup = None
            self.lookup_card_btn.setEnabled(False)
            self.lookup_view.setPlainText("No definition.")
            return
        self._lookup = payload
        self.lookup_view.setPlainText(str(payload.get("text") or ""))
        found = bool(payload.get("found"))
        self.lookup_card_btn.setEnabled(found)
        if not found:
            query = str(payload.get("query") or "")
            self._set_status(f"No definition for {query}." if query else "Click a word to look it up.")

    def card_from_lookup(self) -> None:
        if not self._lookup or not self._lookup.get("found"):
            self._set_status("Look up a word to make a card.")
            return
        dialog = CardDialog(
            str(self._lookup.get("term") or ""),
            str(self._lookup.get("reading") or ""),
            str(self._lookup.get("sentence") or ""),
            self,
            str(self._lookup.get("gloss") or ""),
        )
        if dialog.exec():
            self._set_status("Added the card.")

    def export_history(self) -> None:
        text = self.history.text()
        if not text.strip():
            self._set_status("No dialogue to export.")
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            "Export dialogue",
            str(Path.home() / "sameboy-dialogue.txt"),
            "Text (*.txt)",
        )
        if not path:
            return
        Path(path).write_text(text + "\n", encoding="utf-8")
        self._set_status("Exported the dialogue.")

    def closeEvent(self, event) -> None:
        self._shutdown()
        try:
            self.logs.update(self.history)
        except OSError:
            pass
        super().closeEvent(event)
