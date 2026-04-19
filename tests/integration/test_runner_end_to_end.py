"""End-to-end runner test with a fake YtdlpAdapter — no network."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from yoink.core.models import FormatKind, FormatSpec, RateLimit, VideoRecord, VideoStatus
from yoink.core.runner import DownloadRunner
from yoink.core.state_store import StateStore
from yoink.ytdlp_adapter import DownloadOutcome, UnavailableVideo


class FakeAdapter:
    """Deterministic adapter that writes a dummy output file per record."""

    def __init__(self, outdir: Path, fail_ids: set[str] | None = None) -> None:
        self._outdir = outdir
        self._fail = fail_ids or set()

    def download_one(
        self,
        url: str,
        ytdl_opts: dict[str, Any],
        progress_hooks: list[Any] | None = None,
    ) -> DownloadOutcome:
        vid = url.rsplit("/", 1)[-1]
        if vid in self._fail:
            raise UnavailableVideo(f"{vid} is private")
        out = self._outdir / f"{vid}.mp4"
        out.write_bytes(b"fake video payload")
        return DownloadOutcome(output_path=out, filesize=out.stat().st_size)


@pytest.fixture
def outdir(tmp_path: Path) -> Path:
    return tmp_path


def _make_record(vid: str) -> VideoRecord:
    return VideoRecord(
        video_id=vid,
        format_kind=FormatKind.VIDEO,
        source_url=f"https://yt.be/watch/{vid}",
        title=f"Video {vid}",
    )


def test_full_run_persists_state(outdir: Path) -> None:
    records = [_make_record("a"), _make_record("b"), _make_record("c")]
    rate = RateLimit(sleep_min=0.0, sleep_max=0.0)
    fmt = FormatSpec(kind=FormatKind.VIDEO)

    with StateStore(outdir) as store:
        for r in records:
            store.upsert_video(r)
        runner = DownloadRunner(
            store=store,
            outdir=outdir,
            fmt=fmt,
            rate=rate,
            adapter=FakeAdapter(outdir),  # type: ignore[arg-type]
        )
        result = runner.run(records)

    assert result.done == 3
    assert result.failed == 0
    assert result.unavailable == 0

    state = json.loads((outdir / ".yt-dl" / "state.json").read_text("utf-8"))
    assert len(state) == 3
    for entry in state.values():
        assert entry["status"] == VideoStatus.DONE.value
        assert entry["filesize"] == len(b"fake video payload")
        assert entry["output_path_rel"] is not None


def test_unavailable_videos_do_not_fail_run(outdir: Path) -> None:
    records = [_make_record("a"), _make_record("b")]
    rate = RateLimit(sleep_min=0.0, sleep_max=0.0)
    fmt = FormatSpec(kind=FormatKind.VIDEO)

    with StateStore(outdir) as store:
        for r in records:
            store.upsert_video(r)
        runner = DownloadRunner(
            store=store,
            outdir=outdir,
            fmt=fmt,
            rate=rate,
            adapter=FakeAdapter(outdir, fail_ids={"b"}),  # type: ignore[arg-type]
        )
        result = runner.run(records)

    assert result.done == 1
    assert result.unavailable == 1

    by_id = {
        json.loads((outdir / ".yt-dl" / "state.json").read_text("utf-8"))[k]["video_id"]: v
        for k, v in json.loads((outdir / ".yt-dl" / "state.json").read_text("utf-8")).items()
    }
    assert by_id["a"]["status"] == VideoStatus.DONE.value
    assert by_id["b"]["status"] == VideoStatus.UNAVAILABLE.value


def test_resume_skips_done_records(outdir: Path) -> None:
    records = [_make_record("a"), _make_record("b")]
    rate = RateLimit(sleep_min=0.0, sleep_max=0.0)
    fmt = FormatSpec(kind=FormatKind.VIDEO)

    with StateStore(outdir) as store:
        store.upsert_video(records[0])
        done = _make_record("b")
        done.status = VideoStatus.DONE
        done.output_path_rel = "b.mp4"
        (outdir / "b.mp4").write_bytes(b"already here")
        store.upsert_video(done)

        runner = DownloadRunner(
            store=store,
            outdir=outdir,
            fmt=fmt,
            rate=rate,
            adapter=FakeAdapter(outdir),  # type: ignore[arg-type]
        )
        result = runner.run([records[0], done])

    assert result.done == 1
    assert result.skipped == 1
