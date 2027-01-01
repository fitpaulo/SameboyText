import io
import subprocess
import tempfile
import wave
from pathlib import Path

from sameboy_text.audio import LINE_GAP, encode_mp3, join_wavs, mp3_filename
from sameboy_text.decoder import playback_groups, utterance

from tests.helpers import tone


def test_playback_text() -> None:
    assert utterance("やせいの　ポッポが", slow=True) == "やせいの　ポッポが"
    assert playback_groups("ヒトカゲの\nすばやさが　さがった！") == [
        "ヒトカゲのすばやさが　さがった！"
    ]
    assert utterance(playback_groups("ヒトカゲの\nすばやさが　さがった！")[0]) == (
        "ヒトカゲのすばやさがさがった！"
    )
    assert playback_groups("とびだしてきた！\nヒトカゲの\nすばやさが　さがった！") == [
        "とびだしてきた！",
        "ヒトカゲのすばやさが　さがった！",
    ]
    assert playback_groups("けいじばん\n\nポケモンを　えらんで　ください") == [
        "けいじばん",
        "ポケモンを　えらんで　ください",
    ]


def test_wav_and_mp3() -> None:
    joined = join_wavs([tone(100), tone(50)])
    with wave.open(io.BytesIO(joined)) as src:
        assert abs(src.getnframes() - 150 - round(LINE_GAP * 1000)) == 0
    with wave.open(io.BytesIO(join_wavs([tone(100)]))) as src:
        assert src.getnframes() == 100
    assert mp3_filename(["ヒトカゲのすばやさが　さがった！"]) == "ヒトカゲのすばやさがさがった！.mp3"

    encoded = encode_mp3(tone(1000))
    with tempfile.NamedTemporaryFile(prefix="sameboy-text-", suffix=".mp3") as handle:
        handle.write(encoded)
        handle.flush()
        probed = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "csv=p=0", handle.name,
            ],
            capture_output=True,
            check=True,
            text=True,
        )
    assert 0.9 < float(probed.stdout) < 1.3, probed.stdout
