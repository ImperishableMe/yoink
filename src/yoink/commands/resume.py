from __future__ import annotations

from pathlib import Path

from ..core.models import FormatKind, FormatSpec, RateLimit, VideoStatus
from ..core.runner import DownloadRunner
from ..core.state_store import StateStore
from ..platform_utils.ffmpeg import bundled_ffmpeg_path
from ..ui.logger import YtdlpLoggerAdapter, build_logger
from ..ui.progress import ProgressUI
from ..ui.summary import print_summary
from ..ytdlp_adapter import YtdlpAdapter


def run_resume(
    outdir: Path,
    fmt: FormatSpec,
    rate: RateLimit,
    retry_failed: bool = False,
    verbose: bool = False,
) -> None:
    with StateStore(outdir) as store:
        flipped = store.reconcile_with_filesystem()
        if flipped:
            print(f"[yoink] {flipped} file(s) missing — re-queued.")

        log_path = store.new_run_log_path()
        logger = build_logger(log_path, verbose=verbose)
        ytdlp_logger = YtdlpLoggerAdapter(logger)

        pending = list(store.iter_pending(fmt.kind))
        if retry_failed:
            pending.extend(store.iter_failed(fmt.kind))

        if not pending:
            print("[yoink] Nothing to resume.")
            return

        ffmpeg = bundled_ffmpeg_path()
        with ProgressUI(total=len(pending), verbose=verbose) as ui:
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
            result = runner.run(pending)

        print_summary(result)
