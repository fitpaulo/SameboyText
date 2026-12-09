# SameBoy text

A small window that reads the Japanese text on a Pokémon Blue screen running in RetroArch’s SameBoy core, and can speak a selection of it.

The game keeps the screen’s letters in memory as kana codes. This reads that tile map. It does not look at the pixels.

## What it does

`watch.py` polls the 20×18 tile map and shows the kana it finds.

- When a text box is on screen, only the letters inside the box are shown. A map tile outside the box can share a byte with a kana, and those were showing up as extra words.
- Two boxes can be open at once, as on the fight screen. The one drawn on top may cover the other’s edge. Both are still read. Their lines are stacked in the one window for now.
- ゛ and ゜ sit on the row above the kana and are folded into the letter, so か with ゛ above is shown as が.
- The menu arrow is a sprite, so it is not one of these letters. The window does not follow the game cursor. Click the line you want.
- Highlight some words and press **Play selection** to hear them. With nothing highlighted, Play reads the line under the cursor and then clears that highlight. A highlight you dragged stays.
- Several lines are spoken one at a time, with a short gap. Nothing is spoken on its own.
- Wait until a dialogue box finishes typing. Playing early reads the half-written line.

Launch it from Meta+P as **SameBoy text**, or run `./watch.py`.

## What it needs

- RetroArch, with the SameBoy core, and a Japanese Generation I game. The letter table is Pokémon Blue’s.
- RetroArch’s network command port, UDP `55355` on this machine. `READ_CORE_MEMORY` is how the tile map is read. The port also accepts other commands. On this machine it is turned on by `/usr/local/bin/retroarch`, which starts `/usr/bin/retroarch` with `~/.config/retroarch/sameboy-text.cfg`. A RetroArch that is already open does not listen until it is quit and opened again.
- Python 3 and PyQt6.
- The VOICEVOX engine on `127.0.0.1:50021`. Play uses No.7, speaker 29.
- `pw-play`, to play the wav VOICEVOX returns.
- A Japanese monospace font. The window asks for WenQuanYi Zen Hei Mono.

## Roadmap

Next, when we come back to it:

- Show the two text boxes apart from each other, and read whichever one is selected.
- Keep a history of the main dialogue box, so a speech that takes two or three boxes can be heard again as a whole. The move list and the type box are not that history.

Sometime later, only if it is still worth it:

- Counts and the play-time clock. A menu once showed 6ひき where ぴき was never drawn, and the 6 was spoken ろく. プレイじかん 5:22 was spoken as the digits ご, then にじゅうに, rather than ごじかんにじゅうにふん.
- Names, levels, and HP that are drawn outside a text box. On the battle screen that includes the opposing Pokémon’s name.
