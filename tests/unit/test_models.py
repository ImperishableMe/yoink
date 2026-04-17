from datetime import datetime, timezone

from yoink.core.models import (
    FormatKind,
    FormatSpec,
    RateLimit,
    RunResult,
    SourceRecord,
    VideoRecord,
    VideoStatus,
)


def test_video_record_key():
    rec = VideoRecord(
        video_id="abc123",
        format_kind=FormatKind.VIDEO,
        source_url="https://youtube.com/playlist?list=PL1",
        title="Test Video",
    )
    assert rec.key == ("abc123", FormatKind.VIDEO, "https://youtube.com/playlist?list=PL1")


def test_video_record_defaults():
    rec = VideoRecord(
        video_id="xyz",
        format_kind=FormatKind.AUDIO,
        source_url="https://youtube.com/watch?v=xyz",
        title="Audio Only",
    )
    assert rec.status is VideoStatus.PENDING
    assert rec.attempts == 0
    assert rec.last_error is None
    assert rec.output_path_rel is None


def test_format_spec_video_defaults():
    spec = FormatSpec(kind=FormatKind.VIDEO)
    assert spec.video_container == "mp4"
    assert spec.embed_metadata is True
    assert spec.embed_thumbnail is True
    assert spec.video_quality is None  # means "best" when unset


def test_format_spec_audio_defaults():
    spec = FormatSpec(kind=FormatKind.AUDIO)
    assert spec.audio_format == "m4a"
    assert spec.audio_quality == "best"


def test_rate_limit_defaults():
    rl = RateLimit()
    assert rl.sleep_min == 5.0
    assert rl.sleep_max == 15.0
    assert rl.retries == 10
    assert rl.limit_rate_bps is None


def test_source_record_video_ids_default():
    sr = SourceRecord(
        url="https://youtube.com/watch?v=abc",
        fetched_at=datetime.now(timezone.utc),
        kind="video",
        title="My Video",
    )
    assert sr.video_ids == []
    assert sr.last_refreshed_at is None


def test_duplicate_video_different_sources():
    """Same video_id under two source URLs produces distinct keys."""
    url_a = "https://youtube.com/playlist?list=PL1"
    url_b = "https://youtube.com/playlist?list=PL2"
    rec_a = VideoRecord(video_id="v1", format_kind=FormatKind.VIDEO, source_url=url_a, title="T")
    rec_b = VideoRecord(video_id="v1", format_kind=FormatKind.VIDEO, source_url=url_b, title="T")
    assert rec_a.key != rec_b.key


def test_video_status_enum_values():
    assert VideoStatus.PENDING == "pending"
    assert VideoStatus.DONE == "done"
    assert VideoStatus.FAILED == "failed"
    assert VideoStatus.UNAVAILABLE == "unavailable"


def test_format_kind_enum_values():
    assert FormatKind.AUDIO == "audio"
    assert FormatKind.VIDEO == "video"


def test_run_result_defaults():
    result = RunResult()
    assert result.done == 0
    assert result.failed == 0
    assert result.unavailable == 0
    assert result.skipped == 0
    assert result.elapsed_seconds == 0.0
