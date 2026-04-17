from __future__ import annotations

from pathlib import Path

from ..core.format_spec import build_ytdl_opts
from ..core.models import FormatKind, FormatSpec, RateLimit
from ..core.resolver import resolve_urls
from ..core.runner import DownloadRunner
from ..core.state_store import StateStore
from ..platform_utils.ffmpeg import bundled_ffmpeg_path
from ..ui.logger import YtdlpLoggerAdapter, build_logger
from ..ui.progress import ProgressUI
from ..ui.summary import print_summary
from ..ytdlp_adapter import YtdlpAdapter


def run_download(
    urls: list[str],
    outdir: Path,
    fmt: FormatSpec,
    rate: RateLimit,
    refresh: bool = False,
    verbose: bool = False,
) -> None:
    adapter = YtdlpAdapter()

    with StateStore(outdir) as store:
        # Reconcile filesystem before downloading
        flipped = store.reconcile_with_filesystem()
        if flipped:
            print(f"[yoink] {flipped} file(s) missing on disk — re-queued for download.")

        log_path = store.new_run_log_path()
        logger = build_logger(log_path, verbose=verbose)
        ytdlp_logger = YtdlpLoggerAdapter(logger)

        # Resolve all URLs to VideoRecord list
        records = resolve_urls(
            urls,
            format_kind=fmt.kind,
            adapter=adapter,
            sleep_req_min=rate.sleep_req_min,
            sleep_req_max=rate.sleep_req_max,
        )

        # Upsert new records (skip if already tracked)
        for rec in records:
            existing = store.get_video(rec.video_id, rec.format_kind, rec.source_url)
            if existing is None:
                store.upsert_video(rec)

        # Update source records
        from ..core.sources import build_source_record
        for url in urls:
            src = build_source_record(url, records, adapter)
            store.add_source(src)

        # Only download pending/failed
        from ..core.models import VideoStatus
        to_download = [
            r for r in records
            if store.get_video(r.video_id, r.format_kind, r.source_url) is None
            or store.get_video(r.video_id, r.format_kind, r.source_url).status
            in (VideoStatus.PENDING, VideoStatus.FAILED)
        ]

        if not to_download:
            print("[yoink] Nothing to download — all videos already done.")
            return

        ffmpeg = bundled_ffmpeg_path()
        with ProgressUI(total=len(to_download), verbose=verbose) as ui:
            runner = DownloadRunner(
                store=store,
                outdir=outdir,
                fmt=fmt,
                rate=rate,
                adapter=adapter,
                progress_ui=ui,
                ffmpeg_location=str(ffmpeg) if ffmpeg else None,
                logger=ytdlp_logger,
            )
            result = runner.run(to_download)

        print_summary(result)
