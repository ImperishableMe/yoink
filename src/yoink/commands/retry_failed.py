from __future__ import annotations

from pathlib import Path

from ..core.models import FormatSpec, RateLimit, VideoStatus
from ..core.runner import DownloadRunner
from ..core.state_store import StateStore
from ..platform_utils.ffmpeg import bundled_ffmpeg_path
from ..ui.logger import YtdlpLoggerAdapter, build_logger
from ..ui.progress import ProgressUI
from ..ui.summary import print_summary
from ..ytdlp_adapter import YtdlpAdapter


def run_retry_failed(outdir: Path, fmt: FormatSpec, rate: RateLimit, verbose: bool = False) -> None:
    with StateStore(outdir) as store:
        failed = list(store.iter_failed(fmt.kind))

    if not failed:
        print("[yoink] No failed downloads to retry.")
        return

    with StateStore(outdir) as store:
        log_path = store.new_run_log_path()
        logger = build_logger(log_path, verbose=verbose)
        ytdlp_logger = YtdlpLoggerAdapter(logger)
        ffmpeg = bundled_ffmpeg_path()

        # Reset status to PENDING so runner will pick them up
        for rec in failed:
            rec.status = VideoStatus.PENDING
            store.upsert_video(rec)

        with ProgressUI(total=len(failed), verbose=verbose) as ui:
            runner = DownloadRunner(
                store=store,
                outdir=outdir,
                fmt=fmt,
                rate=rate,
                adapter=YtdlpAdapter(),
                progress_ui=ui,
                ffmpeg_location=str(ffmpeg) if ffmpeg else None,
                logger=ytdlp_logger,
            )
            result = runner.run(failed)

        print_summary(result)
