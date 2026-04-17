from pathlib import Path

from yoink.core.filename import build_outtmpl
from yoink.core.models import FormatKind, FormatSpec


def test_playlist_outtmpl():
    fmt = FormatSpec(kind=FormatKind.VIDEO)
    tmpl = build_outtmpl(Path("/downloads"), fmt, "My Playlist")
    assert "My Playlist" in tmpl
    assert "%(playlist_index)02d" in tmpl


def test_standalone_outtmpl():
    fmt = FormatSpec(kind=FormatKind.VIDEO)
    tmpl = build_outtmpl(Path("/downloads"), fmt, None)
    assert "%(title)s" in tmpl
    assert "playlist_index" not in tmpl


def test_audio_ext_in_standalone():
    fmt = FormatSpec(kind=FormatKind.AUDIO, audio_format="mp3")
    tmpl = build_outtmpl(Path("/downloads"), fmt, None)
    assert "mp3" in tmpl


def test_unsafe_chars_sanitized():
    fmt = FormatSpec(kind=FormatKind.VIDEO)
    tmpl = build_outtmpl(Path("/downloads"), fmt, "A: B/C")
    assert ":" not in tmpl.split("/downloads/")[1].split("/")[0]
