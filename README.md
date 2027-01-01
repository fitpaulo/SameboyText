# SameBoy text

A small window that reads the Japanese text on a Pokémon Blue screen running in RetroArch’s SameBoy core, and can speak a selection of it.

The game keeps the screen’s letters in memory as kana codes. This reads that tile map. It does not look at the pixels.

## What it does

The window polls the 20×18 tile map and shows the kana it finds. The code lives in the `sameboy_text` package: `decoder.py` reads the tile map, `retroarch.py` talks to RetroArch, `history.py` keeps the dialogue and log files, `audio.py` speaks and saves speech, `anki.py` and `yomitan.py` talk to those apps, `settings.py` holds the settings and state paths, and `ui.py` is the window.

- When a text box is on screen, only the letters inside the box are shown. A map tile outside the box can share a byte with a kana, and those were showing up as extra words.
- Two boxes can be open at once, as on the fight screen, or a question with はい and いいえ. Each box has its own area. Click the one you want. The one drawn on top may cover the other’s edge, and both are still read.
- The main dialogue box keeps what it has already shown. A speech that takes two or three boxes stays in the window, so the lines can be selected and heard again as a whole. The move list and the type box stay in their own areas and are not kept. After a short pause, the next speech is set apart from the one before it. Entering a battle does the same, and so does leaving one. The first line of the fight starts under a blank line.
- ゛ and ゜ sit on the row above the kana and are folded into the letter, so か with ゛ above is shown as が.
- The menu arrow on the map is a sprite, so it is not one of these letters. In a battle the arrow is a tile, and it is shown. It is left out of the words that are spoken. The window does not follow the game cursor. Click the line you want.
- Highlight some words and press **Play selection** to hear them. With nothing highlighted, Play reads the line under the cursor in the box you clicked, and then clears that highlight. The cursor rests on the newest dialogue line until you click another. A highlight you dragged stays. **Stop** ends playback, including a line that is already speaking.
- Several lines are spoken one at a time, with a short gap. A highlight that crosses a line break is spoken as one stretch when there is no punctuation there, as in ヒトカゲの / すばやさが　さがった！ A blank line, or punctuation, keeps the gap. The blank between words is spacing, and it is left out of what is spoken. **Slow** leaves those blanks in, so the speech pauses between words. Nothing is spoken on its own. **Save mp3** writes that same speech to an mp3 file. The gap between stretches is silence in the file. A wav of the same speech shows a length of zero on Preply, so the saved file is an mp3. The next save opens in the folder used last time.
- The two dropdowns are the VOICEVOX speaker and the style. Play uses the one that is selected. No.7, ノーマル, is the one it starts on. The voice, Slow, the last save folder, and the Yomitan API address are remembered in `~/.config/sameboy-text/settings.json`. If that file is unreadable or a value is the wrong type, the window starts on the defaults and says so in the status line.
- **Card** sends a highlighted word to the ポケモンブルー (gen 1) deck in Anki. The reading is the kana you highlighted, the word starts as that kana, and the sentence is the line it sits on. Part of speech, meaning, and notes are left for you to fill in. Anki has to be open. Anki already reads the reading aloud, so the card has no sound file. **Export** saves the dialogue history as a text file.
- Click a word in the dialogue or a side box to look it up. A highlight is looked up as well. **Look up** does the same for the word at the cursor. The definitions come from Yomitan: the headword, the reading, the part of speech, the dictionary name, and the glosses, with a blank line before the definitions. Shorter leftover matches are left out when a longer match is found. The lookup runs in the background, so the screen keeps being read. **Card from lookup** opens the same Anki card, with the headword, reading, first gloss, and sentence already filled in. If Yomitan is not answering, the status line says to open the browser with Yomitan and enable the Yomitan API. The API address is `yomitanUrl` in the settings file, and it starts as `http://127.0.0.1:19633`.
- On the screen where you choose a Pokémon, the status line says so. The names, levels, and HP are written on the game screen and are not read. The box’s line stays in the dialogue.
- Wait until a dialogue box finishes typing. Playing early reads the half-written line. A page is kept once it has settled and then leaves the box. A line the box closes on is kept as well. A menu that covers the box does not count as the line leaving, so the same line is not kept again.

The main dialogue is also written to two files under the XDG state directory, `$XDG_STATE_HOME/sameboy-text/` or `~/.local/state/sameboy-text/` when that variable is unset: `overworld.txt` and `battle.txt`. A speech goes into the battle file while a fight is going on, and into the overworld file the rest of the time. A line that is still being typed stays in the file where it started. The files keep every settled speech, including after the window is closed and opened again, with a blank line between speeches. The window still shows the recent lines. If older logs sit in `logs/` beside this program, they are copied into the state directory the first time they are needed. A log that cannot be read or written is reported in the status line.

Run `sameboy-text` after installing the package, `python3 -m sameboy_text`, or `./watch.py`. Tests: `pip install '.[dev]'` and then `pytest`. From this folder, `python3 watch.py --self-test` still runs those same tests and needs pytest. `ffprobe` is used by the mp3 test.

## What it needs

- RetroArch, with the SameBoy core, and a Japanese Generation I game. The letter table is Pokémon Blue’s.
- RetroArch’s network command interface. In `retroarch.cfg`, set `network_cmd_enable = "true"` and `network_cmd_port = "55355"`. `READ_CORE_MEMORY` is how the tile map is read. The port also accepts other commands. A RetroArch that is already open does not listen until it is quit and opened again.
- Python 3.10 or later, and PyQt6. From this folder, `pip install .` installs both the library and the `sameboy-text` command. `pip install PyQt6` is enough to run `./watch.py` or `python3 -m sameboy_text` from this folder.
- The VOICEVOX engine on `127.0.0.1:50021`. Play uses No.7, speaker 29.
- Anki, with the AnkiConnect add-on, listening on `127.0.0.1:8765`. Anki has to be open to make a card.
- Yomitan, for looking up a word. Install [yomitan-api](https://github.com/yomidevs/yomitan-api): download that repository, run `python install_yomitan_api.py`, then in the Yomitan settings turn on advanced options, open **General**, and enable **Enable Yomitan API**. The browser with Yomitan has to stay open. The API listens on `127.0.0.1:19633` unless `yomitanUrl` is changed.
- PipeWire’s `pw-play`, to play the wav VOICEVOX returns. `ffmpeg`, to save that speech as an mp3. `ffprobe`, from the same ffmpeg package, is used by the tests.
- A Japanese monospace font. The window asks for WenQuanYi Zen Hei Mono.

One machine starts RetroArch from `/usr/local/bin/retroarch`, which launches `/usr/bin/retroarch` with `~/.config/retroarch/sameboy-text.cfg`, and opens this window from Meta+P as **SameBoy text**. That launcher is optional.

## Roadmap

Sometime later, only if it is still worth it:

- Counts and the play-time clock. A menu once showed 6ひき where ぴき was never drawn, and the 6 was spoken ろく. プレイじかん 5:22 was spoken as the digits ご, then にじゅうに, rather than ごじかんにじゅうにふん.
- Names, levels, and HP that are drawn outside a text box. On the battle screen that includes the opposing Pokémon’s name. Choosing the next Pokémon is called out in the status line, and the list itself is still not read.
