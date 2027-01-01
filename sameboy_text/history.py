# Keep dialogue history and the overworld/battle log files.

from __future__ import annotations

from pathlib import Path

from .decoder import DAKUTEN, HANDAKUTEN, spoken_lines

# A page clear lasts about a third of a second. A menu stays up longer.
SPEECH_GAP = 0.8
# The same page coming back after this long is a new speech, not a menu.
MENU_GAP = 5.0


def _plain(lines: list[str]) -> list[str]:
    return spoken_lines("\n".join(lines))


def _continues(old: str, new: str) -> bool:
    if new.startswith(old):
        return True
    if not old or len(new) < len(old) or not new.startswith(old[:-1]):
        return False
    changed = new[len(old) - 1]
    base = old[-1]
    return DAKUTEN.get(base) == changed or HANDAKUTEN.get(base) == changed


def _grew(old: list[str], new: list[str]) -> bool:
    # Still the same page: existing lines only lengthen, and a line may gain ゛ or ゜.
    if not old or len(new) < len(old):
        return False
    return all(_continues(before, after) for before, after in zip(old, new))


def _departed(old: list[str], new: list[str]) -> list[str]:
    # A scroll leaves the bottom line on screen. Anything above it has gone.
    if not new:
        return old
    overlap = min(len(old), len(new))
    for size in range(overlap, 0, -1):
        if old[-size:] == new[:size]:
            return old[:-size]
    return old


class DialogueHistory:
    def __init__(self) -> None:
        self._pages: list[list[str]] = []
        self._gaps: list[bool] = []
        self._settled: list[str] = []
        self._live: list[str] = []
        self._repeats = 0
        self._empty_since: float | None = None
        self._restore_ok = False
        self._gap_next = False
        self._pending_gap = False
        self._battle: bool | None = None
        self._battle_now: bool | None = None
        # Every kept page, including ones the window has dropped.
        self._archive: list[tuple[bool | None, bool, list[str]]] = []

    def set_battle(self, in_battle: bool | None) -> None:
        # The latest fight flag. A speech already on screen keeps the flag it started with.
        if in_battle is None:
            return
        self._battle_now = in_battle
        if self._battle is None:
            self._battle = in_battle

    def _same_kept_page(self, lines: list[str]) -> bool:
        # A page kept in the other log is a new speech, even when the words match.
        return bool(
            lines
            and self._pages
            and lines == self._pages[-1]
            and self._archive
            and self._archive[-1][0] == self._battle
        )

    def _short_return(self, now: float) -> bool:
        return self._empty_since is not None and now - self._empty_since < MENU_GAP

    def _uncover(self, lines: list[str], now: float) -> bool:
        # The switch menu covers the message box, so the line looks like it left.
        # When the same line comes back soon, it is still the one already kept.
        if (
            self._same_kept_page(lines)
            and not self._live
            and not self._settled
            and self._short_return(now)
        ):
            self._pop_kept()
            self._settled = list(lines)
            self._live = list(lines)
            self._repeats = 1
            self._empty_since = None
            self._restore_ok = False
            return True
        return False

    def separate(self) -> None:
        # Overworld and battle are different speeches. The next new line starts one.
        self._pending_gap = True

    def _apply_separate(self, lines: list[str]) -> None:
        if not self._pending_gap or not lines:
            return
        previous = self._live or self._settled
        if previous and _grew(previous, lines):
            return
        if previous:
            page = self._live or self._settled
            if page and not (self._pages and self._pages[-1] == page):
                # Keep the gap this page already had. The fight break is the next speech.
                self._push(page)
            self._settled = []
        if self._pages or self._settled:
            self._gap_next = True
        self._pending_gap = False
        # The page stored above stays in the log it started in. The next speech switches.
        if self._battle_now is not None:
            self._battle = self._battle_now

    def note(self, lines: list[str], now: float) -> None:
        lines = _plain(lines)
        # The mart list is drawn on the message box's top edge, so the box
        # vanishes on the next poll. The line just finished has not sat still,
        # and without this it leaves the window.
        if (
            not lines
            and self._live
            and self._live != self._settled
            and (not self._settled or _grew(self._settled, self._live))
        ):
            self._settled = list(self._live)
        if lines != self._live:
            self._apply_separate(lines)
            if self._uncover(lines, now):
                return
        if lines == self._live:
            self._repeats += 1
        else:
            self._live = lines
            self._repeats = 0
        if not lines:
            if self._empty_since is None:
                self._empty_since = now
        elif self._empty_since is not None:
            # The page is kept only after it sits still, so remember whether
            # this return was soon enough to be the same speech.
            self._restore_ok = self._short_return(now)
            if now - self._empty_since >= SPEECH_GAP and (self._pages or self._settled):
                self._gap_next = True
            self._empty_since = None
        # A scroll passes through a broken frame. Wait until the text sits still
        # before keeping what left, or that frame is stored as its own page.
        if self._repeats < 1 or lines == self._settled:
            return
        self._commit(lines, self._restore_ok)
        self._restore_ok = False

    def _commit(self, lines: list[str], restore: bool = False) -> None:
        old = self._settled
        if restore and not old and self._same_kept_page(lines):
            # The box only blinked, or a menu covered it. The same page came back.
            self._pop_kept()
            self._settled = lines
            return
        if old and not lines:
            self._push(old)
        elif old and not _grew(old, lines):
            left = _departed(old, lines)
            if left:
                self._push(left)
        self._settled = lines

    def _bridge(self) -> list[str]:
        # Lines that have left the box but have not been kept yet.
        old = self._settled
        live = self._live
        if not old or old == live:
            return []
        if live and _grew(old, live):
            return []
        if not live:
            return old
        return _departed(old, live)

    def _push(self, lines: list[str]) -> None:
        if self._pages and self._pages[-1] == lines and not self._gap_next:
            return
        self._pages.append(lines)
        self._gaps.append(self._gap_next)
        self._archive.append((self._battle, self._gap_next, list(lines)))
        self._gap_next = False
        while sum(len(page) for page in self._pages) > 60 and len(self._pages) > 1:
            self._pages.pop(0)
            self._gaps.pop(0)
        if self._gaps:
            self._gaps[0] = False

    def _head(self) -> list[str]:
        kept: list[str] = []
        for gap, page in zip(self._gaps, self._pages):
            if gap and kept:
                kept.append("")
            kept.extend(page)
        kept.extend(self._bridge())
        return kept

    def text(self) -> str:
        out = self._head()
        if self._live:
            if self._gap_next and out:
                out.append("")
            out.extend(self._live)
        return "\n".join(out)

    def live_offset(self) -> int | None:
        # The live page is the one still on the game screen. Older pages sit above it.
        if not self._live:
            return None
        head = self._head()
        if not head:
            return 0
        gap = 2 if self._gap_next else 1
        return len("\n".join(head)) + gap

    def _pop_kept(self) -> None:
        self._pages.pop()
        self._gap_next = self._gaps.pop()
        self._archive.pop()

    def logged(self, in_battle: bool) -> tuple[list[list[str]], bool]:
        # Speeches for one play log, and whether the last one is still on screen.
        speeches: list[list[str]] = []

        def add(page: list[str], gap: bool) -> None:
            if not page:
                return
            if gap or not speeches:
                speeches.append(list(page))
            else:
                speeches[-1].extend(page)

        for battle, gap, page in self._archive:
            if battle is in_battle:
                add(page, gap)
        open_now = False
        if self._battle is in_battle:
            bridge = self._bridge()
            if bridge:
                add(bridge, False)
                open_now = True
            if self._live:
                add(self._live, bool(self._gap_next) and bool(speeches))
                open_now = True
        return speeches, open_now


def render_log(speeches: list[list[str]], last_open: bool) -> str:
    # A trailing blank line means the last speech has left the box. While it is
    # still on screen the file ends on that speech, so a restart continues it.
    parts = ["\n".join(speech) for speech in speeches if speech]
    if not parts:
        return ""
    text = "\n\n".join(parts) + "\n"
    if not last_open:
        text += "\n"
    return text


def parse_log(text: str) -> tuple[list[list[str]], list[str] | None]:
    if not text:
        return [], None
    closed = text.endswith("\n\n")
    body = text[:-2] if closed else text[:-1] if text.endswith("\n") else text
    if not body:
        return [], None
    speeches = [block.split("\n") for block in body.split("\n\n")]
    if closed:
        return speeches, None
    return speeches[:-1], speeches[-1]


def _overlap_tail(old: list[str], new: list[str]) -> int:
    for size in range(min(len(old), len(new)), 0, -1):
        if old[-size:] == new[:size]:
            return size
    return 0


def _same_open_speech(old: list[str], new: list[str], continued: bool = False) -> bool:
    # After a restart the open line may still be on screen, or it may have
    # scrolled. A new speech that only starts with the old text is not that line.
    # Once this session has continued it, later typing can still lengthen it.
    if old == new or _overlap_tail(old, new) > 0:
        return True
    return continued and _grew(old, new)


def _merge_open(old: list[str], new: list[str]) -> list[str]:
    if _grew(old, new):
        return list(new)
    size = _overlap_tail(old, new)
    if size and len(new) > size:
        return old[:-size] + list(new)
    if size:
        return list(old)
    return list(new)


class LogFile:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.error = ""
        self.raw = ""
        self._speeches: list[list[str]] = []
        self._open: list[str] | None = None
        try:
            if path.is_file():
                self.raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            self.error = f"Could not read {path.name}: {error}"
            return
        self._speeches, self._open = parse_log(self.raw)
        self._continued = False

    def update(self, speeches: list[list[str]], last_open: bool) -> None:
        if self.error:
            return
        pending = [speech for speech in speeches if speech]
        if not pending:
            return
        text = self._compose(pending, last_open)
        if text == self.raw:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(str(self.path) + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(self.path)
        self.raw = text

    def _compose(self, speeches: list[list[str]], last_open: bool) -> str:
        base = [list(speech) for speech in self._speeches]
        pending = [list(speech) for speech in speeches]
        if self._open is not None:
            if _same_open_speech(self._open, pending[0], self._continued):
                pending[0] = _merge_open(self._open, pending[0])
                self._continued = True
            else:
                base.append(list(self._open))
        return render_log(base + pending, last_open)


class PlayLogs:
    def __init__(self, folder: Path) -> None:
        self.overworld = LogFile(folder / "overworld.txt")
        self.battle = LogFile(folder / "battle.txt")

    def update(self, history: DialogueHistory) -> str:
        errors: list[str] = []
        for in_battle, log in ((False, self.overworld), (True, self.battle)):
            speeches, last_open = history.logged(in_battle)
            try:
                log.update(speeches, last_open)
            except OSError as error:
                log.error = f"Could not write {log.path.name}: {error}"
            if log.error:
                errors.append(log.error)
        return " ".join(errors)
