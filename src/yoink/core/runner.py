from __future__ import annotations

import random
import time
from datetime import datetime
from pathlib import Path

from ..ytdlp_adapter import DownloadOutcome, PermanentError, TransientError, UnavailableVideo, YtdlpAdapter
from .format_spec import build_ytdl_opts
from .filename import build_outtmpl
from .interrupts import InterruptFlag
from .models import FormatKind, FormatSpec, RateLimit, RunResult, VideoRecord, VideoStatus
from .state_store import StateStore


class DownloadRunner:
    def __init__(
        self,
        store: StateStore,
        outdir: Path,
        fmt: FormatSpec,
        rate: RateLimit,
        adapter: YtdlpAdapter | None = None,
        progress_ui: object | None = None,
        ffmpeg_location: str | None = None,
        logger: object | None = None,
    ) -> None:
        self._store = store
        self._outdir = outdir
        self._fmt = fmt
        self._rate = rate
        self._adapter = adapter or YtdlpAdapter()
        self._ui = progress_ui
        self._ffmpeg = ffmpeg_location
        self._logger = logger

    def run(self, records: list[VideoRecord]) -> RunResult:
        result = RunResult()
        interrupt = InterruptFlag()
        interrupt.install()
        start = time.monotonic()

        try:
            for i, rec in enumerate(records):
                if interrupt.requested:
                    break

                # Skip already done
                existing = self._store.get_video(rec.video_id, rec.format_kind, rec.source_url)
                if existing and existing.status == VideoStatus.DONE:
                    result.skipped += 1
                    self._notify_counters(result)
                    continue

                self._download_record(rec, result)
                self._notify_counters(result)

                # Sleep between videos (not after last)
                if i < len(records) - 1 and not interrupt.requested:
                    sleep_s = random.uniform(self._rate.sleep_min, self._rate.sleep_max)
                    time.sleep(sleep_s)

        finally:
            interrupt.restore()
            result.elapsed_seconds = time.monotonic() - start

        return result

    def _download_record(self, rec: VideoRecord, result: RunResult) -> None:
        rec.status = VideoStatus.DOWNLOADING
        rec.attempts += 1
        rec.last_attempt_at = datetime.utcnow()
        self._store.upsert_video(rec)

        if self._ui:
            getattr(self._ui, "start_video", lambda r: None)(rec)

        outtmpl = build_outtmpl(self._outdir, self._fmt, rec.playlist_id)
        ytdl_opts = build_ytdl_opts(
            self._fmt,
            self._rate,
            outtmpl,
            self._ffmpeg,
            progress_hooks=[self._ui.ytdlp_hook] if self._ui and hasattr(self._ui, "ytdlp_hook") else None,
            logger=self._logger,
        )

        try:
            outcome: DownloadOutcome = self._adapter.download_one(rec.source_url, ytdl_opts)
            if outcome.success:
                rec.status = VideoStatus.DONE
                if outcome.output_path:
                    try:
                        rel = outcome.output_path.relative_to(self._outdir)
                        rec.output_path_rel = str(rel)
                    except ValueError:
                        rec.output_path_rel = str(outcome.output_path)
                rec.filesize = outcome.filesize
                result.done += 1
                if self._ui:
                    getattr(self._ui, "finish_video", lambda s: None)(VideoStatus.DONE)
            else:
                rec.status = VideoStatus.FAILED
                rec.last_error = outcome.error
                result.failed += 1
                if self._ui:
                    getattr(self._ui, "finish_video", lambda s: None)(VideoStatus.FAILED)

        except UnavailableVideo as e:
            rec.status = VideoStatus.UNAVAILABLE
            rec.last_error = str(e)
            result.unavailable += 1
            if self._ui:
                getattr(self._ui, "finish_video", lambda s: None)(VideoStatus.UNAVAILABLE)

        except (TransientError, PermanentError) as e:
            rec.status = VideoStatus.FAILED
            rec.last_error = str(e)
            result.failed += 1
            if self._ui:
                getattr(self._ui, "finish_video", lambda s: None)(VideoStatus.FAILED)

        finally:
            self._store.upsert_video(rec)

    def _notify_counters(self, result: RunResult) -> None:
        if self._ui and hasattr(self._ui, "update_counters"):
            self._ui.update_counters(
                done=result.done,
                failed=result.failed,
                unavailable=result.unavailable,
                skipped=result.skipped,
            )
