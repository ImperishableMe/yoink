"""The ONLY module that imports yt_dlp. All callers use domain exception types."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class UnavailableVideo(Exception):
    """Video is private, removed, geo-blocked, or age-restricted."""


class TransientError(Exception):
    """Network failure, 429, timeout — worth retrying."""


class PermanentError(Exception):
    """Disk full, permission denied, codec error — do not retry."""


@dataclass
class DownloadOutcome:
    output_path: Path | None = None
    filesize: int | None = None


ProgressHook = Callable[[dict[str, Any]], None]


class YtdlpAdapter:
    """Thin wrapper around yt_dlp that translates its exceptions."""

    def extract_info(self, url: str, *, download: bool = False) -> dict[str, Any]:
        yt_dlp = self._import_ytdlp()

        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": not download,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            return self._run(ydl.extract_info, url, download=download)  # type: ignore[no-any-return]

    def download_one(
        self,
        url: str,
        ytdl_opts: dict[str, Any],
        progress_hooks: list[ProgressHook] | None = None,
    ) -> DownloadOutcome:
        yt_dlp = self._import_ytdlp()

        opts = dict(ytdl_opts)
        if progress_hooks:
            opts.setdefault("progress_hooks", []).extend(progress_hooks)

        collected: dict[str, Any] = {}

        def _post_hook(d: dict[str, Any]) -> None:
            if d.get("status") == "finished":
                collected["filename"] = (
                    d.get("filename") or d.get("info_dict", {}).get("_filename")
                )
                collected["filesize"] = (
                    d.get("total_bytes") or d.get("total_bytes_estimate")
                )

        opts.setdefault("progress_hooks", []).append(_post_hook)

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = self._run(ydl.extract_info, url, download=True)
        except (UnavailableVideo, TransientError, PermanentError):
            raise
        except Exception as exc:
            raise PermanentError(f"unexpected failure in download_one: {exc}") from exc

        requested = info.get("requested_downloads") or []
        path_str = collected.get("filename") or (
            requested[0].get("filepath") if requested else None
        )
        path = Path(path_str) if path_str else None
        return DownloadOutcome(output_path=path, filesize=collected.get("filesize"))

    def _import_ytdlp(self) -> Any:
        try:
            import yt_dlp  # noqa: PLC0415
        except ImportError as e:
            raise PermanentError("yt-dlp is not installed") from e
        return yt_dlp

    def _run(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        yt_dlp = self._import_ytdlp()
        try:
            return fn(*args, **kwargs)
        except yt_dlp.utils.UnavailableVideoError as e:
            raise UnavailableVideo(str(e)) from e
        except yt_dlp.utils.DownloadError as e:
            msg = str(e).lower()
            if any(
                k in msg
                for k in (
                    "private",
                    "unavailable",
                    "removed",
                    "age-restricted",
                    "age restricted",
                    "geographic",
                )
            ):
                raise UnavailableVideo(str(e)) from e
            if any(k in msg for k in ("no space", "permission denied", "read-only")):
                raise PermanentError(str(e)) from e
            raise TransientError(str(e)) from e
        except yt_dlp.utils.ExtractorError as e:
            raise UnavailableVideo(str(e)) from e
        except OSError as e:
            raise PermanentError(str(e)) from e
        except Exception as e:
            raise TransientError(str(e)) from e
