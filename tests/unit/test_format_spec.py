from yoink.core.format_spec import build_ytdl_opts
from yoink.core.models import FormatKind, FormatSpec, RateLimit


def _rate() -> RateLimit:
    return RateLimit(sleep_min=0, sleep_max=0, retries=3)


def test_video_mp4_1080p():
    fmt = FormatSpec(kind=FormatKind.VIDEO, video_quality="1080p")
    opts = build_ytdl_opts(fmt, _rate(), "/tmp/%(title)s.%(ext)s", None)
    assert "bestvideo[height<=1080]" in opts["format"]
    assert opts["merge_output_format"] == "mp4"


def test_video_best():
    fmt = FormatSpec(kind=FormatKind.VIDEO, video_quality="best")
    opts = build_ytdl_opts(fmt, _rate(), "/tmp/%(title)s.%(ext)s", None)
    assert "bestvideo" in opts["format"]


def test_audio_mp3():
    fmt = FormatSpec(kind=FormatKind.AUDIO, audio_format="mp3")
    opts = build_ytdl_opts(fmt, _rate(), "/tmp/%(title)s.%(ext)s", None)
    pps = opts.get("postprocessors", [])
    extract = next((p for p in pps if p.get("key") == "FFmpegExtractAudio"), None)
    assert extract is not None
    assert extract["preferredcodec"] == "mp3"


def test_audio_m4a():
    fmt = FormatSpec(kind=FormatKind.AUDIO, audio_format="m4a")
    opts = build_ytdl_opts(fmt, _rate(), "/tmp/%(title)s.%(ext)s", None)
    pps = opts.get("postprocessors", [])
    extract = next((p for p in pps if p.get("key") == "FFmpegExtractAudio"), None)
    assert extract is not None
    assert extract["preferredcodec"] == "m4a"


def test_no_thumbnail_no_embed(tmp_path):
    fmt = FormatSpec(kind=FormatKind.VIDEO, embed_thumbnail=False, embed_metadata=False)
    opts = build_ytdl_opts(fmt, _rate(), str(tmp_path / "%(title)s.%(ext)s"), None)
    pps = opts.get("postprocessors", [])
    assert not any(p.get("key") == "EmbedThumbnail" for p in pps)


def test_rate_limit_bps():
    rate = RateLimit(retries=3, limit_rate_bps=1024 * 1024)
    fmt = FormatSpec(kind=FormatKind.VIDEO)
    opts = build_ytdl_opts(fmt, rate, "/tmp/%(title)s.%(ext)s", None)
    assert opts["ratelimit"] == 1024 * 1024
