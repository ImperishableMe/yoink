from datetime import datetime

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
        source_url="https://youtube.com/playlist?list=X",
        title="Test",
    )
    assert rec.key == ("abc123", FormatKind.VIDEO, "https://youtube.com/playlist?list=X")


def test_format_spec_defaults():
    fmt = FormatSpec(kind=FormatKind.VIDEO)
    assert fmt.video_container == "mp4"
    assert fmt.audio_format == "m4a"
    assert fmt.embed_metadata is True
    assert fmt.embed_thumbnail is True


def test_rate_limit_defaults():
    rate = RateLimit()
    assert rate.sleep_min == 5.0
    assert rate.sleep_max == 15.0
    assert rate.retries == 10
    assert rate.limit_rate_bps is None


def test_run_result_defaults():
    r = RunResult()
    assert r.done == r.failed == r.unavailable == r.skipped == 0


def test_video_status_values():
    assert VideoStatus.DONE.value == "done"
    assert VideoStatus.PENDING.value == "pending"
    assert VideoStatus.FAILED.value == "failed"
    assert VideoStatus.UNAVAILABLE.value == "unavailable"
