from datetime import datetime
from pathlib import Path

import pytest

from yoink.core.lock import AlreadyLocked
from yoink.core.models import FormatKind, SourceRecord, VideoRecord, VideoStatus
from yoink.core.state_store import StateStore


def make_video(video_id: str = "v1", source_url: str = "https://yt.be/v1") -> VideoRecord:
    return VideoRecord(
        video_id=video_id,
        format_kind=FormatKind.VIDEO,
        source_url=source_url,
        title=f"Video {video_id}",
    )


def make_source(url: str = "https://yt.be/v1") -> SourceRecord:
    return SourceRecord(
        url=url,
        fetched_at=datetime.utcnow(),
        kind="video",
        title=None,
        video_ids=["v1"],
    )


# ── round-trip ────────────────────────────────────────────────────────────────

def test_state_roundtrip(tmp_path: Path) -> None:
    rec = make_video()
    with StateStore(tmp_path) as store:
        store.upsert_video(rec)
        loaded = store.get_video(rec.video_id, rec.format_kind, rec.source_url)
    assert loaded is not None
    assert loaded.video_id == "v1"
    assert loaded.status == VideoStatus.PENDING


def test_source_roundtrip(tmp_path: Path) -> None:
    src = make_source()
    with StateStore(tmp_path) as store:
        store.add_source(src)
        sources = store.load_sources()
    assert len(sources) == 1
    assert sources[0].url == src.url


# ── filesystem reconciliation ─────────────────────────────────────────────────

def test_reconcile_marks_pending_when_file_missing(tmp_path: Path) -> None:
    rec = make_video()
    rec.status = VideoStatus.DONE
    rec.output_path_rel = "some_video.mp4"
    with StateStore(tmp_path) as store:
        store.upsert_video(rec)
        flipped = store.reconcile_with_filesystem()
        reloaded = store.get_video(rec.video_id, rec.format_kind, rec.source_url)
    assert flipped == 1
    assert reloaded is not None
    assert reloaded.status == VideoStatus.PENDING


def test_reconcile_keeps_done_when_file_present(tmp_path: Path) -> None:
    (tmp_path / "video.mp4").write_text("fake")
    rec = make_video()
    rec.status = VideoStatus.DONE
    rec.output_path_rel = "video.mp4"
    with StateStore(tmp_path) as store:
        store.upsert_video(rec)
        flipped = store.reconcile_with_filesystem()
    assert flipped == 0


# ── source merge semantics ────────────────────────────────────────────────────

def test_source_merge_adds_new(tmp_path: Path) -> None:
    src1 = make_source("https://yt.be/pl1")
    src2 = make_source("https://yt.be/pl2")
    with StateStore(tmp_path) as store:
        store.add_source(src1)
        store.add_source(src2)
        sources = store.load_sources()
    urls = {s.url for s in sources}
    assert "https://yt.be/pl1" in urls
    assert "https://yt.be/pl2" in urls


def test_source_merge_overwrites_same_url(tmp_path: Path) -> None:
    src1 = make_source("https://yt.be/pl1")
    src2 = SourceRecord(
        url="https://yt.be/pl1",
        fetched_at=datetime.utcnow(),
        kind="playlist",
        title="Updated",
        video_ids=["a", "b"],
    )
    with StateStore(tmp_path) as store:
        store.add_source(src1)
        store.add_source(src2)
        sources = store.load_sources()
    assert len(sources) == 1
    assert sources[0].title == "Updated"


# ── duplicate video across two playlists ─────────────────────────────────────

def test_duplicate_video_two_playlists(tmp_path: Path) -> None:
    rec1 = make_video("vid42", "https://yt.be/pl1")
    rec2 = make_video("vid42", "https://yt.be/pl2")
    with StateStore(tmp_path) as store:
        store.upsert_video(rec1)
        store.upsert_video(rec2)
        all_videos = store.load_videos()
    assert len(all_videos) == 2
    keys = {v.key for v in all_videos}
    assert ("vid42", FormatKind.VIDEO, "https://yt.be/pl1") in keys
    assert ("vid42", FormatKind.VIDEO, "https://yt.be/pl2") in keys


# ── directory lock ────────────────────────────────────────────────────────────

def test_second_store_raises_already_locked(tmp_path: Path) -> None:
    with StateStore(tmp_path):
        with pytest.raises(AlreadyLocked):
            StateStore(tmp_path).__enter__()
