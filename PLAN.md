# `yoink` — v1 Implementation Plan

## Context

The user wants a cross-platform CLI tool for downloading YouTube content (single videos, playlists, channels) with a polished UX. The defining pain points behind this project:

- **Rate-limit avoidance on long playlists** — `yt-dlp` out-of-the-box rips through a playlist with zero delay between videos, which YouTube blocks. Users want a tool that trades speed for reliability.
- **Resumability** — if a download run is interrupted (crash, Ctrl+C, network drop, YouTube block), the next run must skip already-finished videos and pick up where it left off. This is the single most important feature.
- **Self-contained distribution** — users should not need to install Python, `yt-dlp`, or FFmpeg. A downloaded executable must "just work."

The outcome is `yoink`: a Python-based CLI wrapping `yt-dlp` as a library (not subprocess), rendering a beautiful `rich`-powered progress UI, tracking per-video state in a hidden folder inside the output directory, and shipping as PyInstaller-built `--onefile` binaries for macOS (ARM64) and Linux (x86_64) via GitHub Actions. The primary user is the author on macOS; Linux is a second-class-but-supported target. Windows, Homebrew, and Snap distribution are explicitly deferred post-v1.

## Scope — v1 Features (locked)

| Area | Decision |
|---|---|
| **Name** | `yoink` |
| **Runtime** | Python 3.11+; `yt-dlp` used as a library |
| **Platforms** | macOS ARM64 and Linux x86_64. No Windows. |
| **Distribution** | PyInstaller `--onefile` binaries on GitHub Releases. No Homebrew, no Snap, no .deb, no signing. |
| **Input types** | Single videos, playlists, channels, multiple URLs in one command — auto-detected via `yt-dlp`'s `extract_info()._type` |
| **Subcommands** | `download`, `resume`, `list`, `retry-failed`, `clean` (git-style) |
| **Default mode** | Video + audio merged, MP4, max 1080p, metadata + thumbnail embedded |
| **Audio mode** (`--audio`) | M4A default (no transcode); `--audio-format {mp3,m4a,opus}`, `--audio-quality` overrides; metadata + cover art embedded |
| **File layout** | Playlist: `<OUTDIR>/<playlist_title>/NN - <title>.<ext>`. Standalone: `<OUTDIR>/<title>.<ext>` |
| **State storage** | `<OUTDIR>/.yt-dl/` containing `state.json`, `sources.json`, `playlist-cache/`, `logs/`. Dotfile convention hides it on both target OSes — no platform-specific hidden-attribute code needed. |
| **State merge semantics** | Running `yoink download URL_B` on a folder already tracking URL_A unions sources — the folder becomes a library |
| **Duplicate videos across playlists** | Download twice, one copy per playlist folder. State key = `(video_id, format_kind, source_url)` |
| **Concurrency** | Strictly serial. No `--concurrent` flag. |
| **Rate limiting defaults** | 5–15s random sleep between videos, 1–3s between metadata requests, 10 retries, unlimited bandwidth. Flags: `--sleep "5-15"`, `--retries N`, `--limit-rate RATE` |
| **Interrupt** | First Ctrl+C = finish current video + save state + exit. Second Ctrl+C = force-kill (yt-dlp `.part` file resumed next run) |
| **Progress UI** | `rich.progress.Progress` single-task view + bottom counter line. Non-TTY falls back to plain log lines. End-of-run summary table. |
| **macOS Gatekeeper** | No signing/notarization. README documents `xattr -dr com.apple.quarantine ./yoink` one-liner. |
| **yt-dlp staleness** | Bi-weekly scheduled CI release bumping `yt-dlp`. Startup warning if bundled build is >30 days old. |

## Module Layout

```
youtube-downloader/
├── pyproject.toml
├── README.md
├── LICENSE
├── .github/workflows/
│   ├── test.yml
│   ├── release.yml
│   └── bump-ytdlp.yml
├── packaging/
│   └── pyinstaller/yoink.spec
├── tests/
│   ├── unit/        # no network; monkeypatched adapter
│   ├── integration/ # pytest-httpserver fake endpoints
│   └── fixtures/
└── src/yoink/
    ├── __init__.py              # __version__, BUILD_DATE
    ├── __main__.py
    ├── cli.py                   # Typer app
    ├── commands/
    │   ├── download.py
    │   ├── resume.py
    │   ├── list_.py
    │   ├── retry_failed.py
    │   └── clean.py
    ├── core/
    │   ├── models.py            # VideoRecord, SourceRecord, FormatSpec, RateLimit, RunConfig
    │   ├── state_store.py       # atomic JSON I/O, filesystem reconciliation
    │   ├── sources.py           # merge semantics, URL classification
    │   ├── resolver.py          # URL -> [ResolvedVideo] via yt-dlp extract_info
    │   ├── runner.py            # DownloadRunner: serial orchestration loop
    │   ├── format_spec.py       # FormatSpec -> yt-dlp opts dict
    │   ├── filename.py          # outtmpl builders
    │   ├── lock.py              # fcntl advisory lock on .yt-dl/.lock (POSIX only)
    │   ├── interrupts.py        # SIGINT soft/hard handling
    │   └── staleness.py         # BUILD_DATE vs today
    ├── ui/
    │   ├── progress.py          # Rich wrapper + yt-dlp hook adapter
    │   ├── logger.py            # TTY/non-TTY split + per-run file log
    │   └── summary.py           # end-of-run table
    ├── platform_utils/
    │   └── ffmpeg.py            # locate bundled ffmpeg next to sys.executable
    └── ytdlp_adapter.py         # the ONLY module that imports yt_dlp
```

Notes:
- No `packaging/inno/` (Windows dropped)
- No `platform/hidden.py` (dotfile convention sufficient)
- `platform/` renamed to `platform_utils/` to avoid shadowing stdlib `platform` module
- `core/lock.py` uses only `fcntl` (POSIX) — no `msvcrt` branch

## Key Models (`core/models.py`)

```python
class VideoStatus(str, Enum):
    PENDING, DOWNLOADING, DONE, FAILED, UNAVAILABLE

class FormatKind(str, Enum):
    AUDIO, VIDEO

@dataclass
class FormatSpec:
    kind: FormatKind
    video_quality: str | None = None     # "480p"..."2160p"|"best"
    video_container: str = "mp4"
    audio_format: str = "m4a"            # mp3|m4a|opus
    audio_quality: str = "best"
    embed_metadata: bool = True
    embed_thumbnail: bool = True

@dataclass
class RateLimit:
    sleep_min: float = 5.0
    sleep_max: float = 15.0
    sleep_req_min: float = 1.0
    sleep_req_max: float = 3.0
    retries: int = 10
    limit_rate_bps: int | None = None

@dataclass
class SourceRecord:
    url: str
    fetched_at: datetime
    kind: str                    # video|playlist|channel|multi
    title: str | None
    video_ids: list[str]
    last_refreshed_at: datetime | None

@dataclass
class VideoRecord:
    video_id: str
    format_kind: FormatKind
    source_url: str              # part of composite key (duplicates per source)
    title: str
    status: VideoStatus = VideoStatus.PENDING
    attempts: int = 0
    last_error: str | None = None
    last_attempt_at: datetime | None = None
    output_path_rel: str | None = None   # relative to OUTDIR for portability
    filesize: int | None = None
    playlist_id: str | None = None
    playlist_index: int | None = None

    @property
    def key(self) -> tuple[str, FormatKind, str]:
        return (self.video_id, self.format_kind, self.source_url)
```

## Key Module APIs

- **`ytdlp_adapter.YtdlpAdapter`** — owns all `yt_dlp` imports. Methods: `extract_info(url, download=False)`, `download_one(rv, fmt, outtmpl) -> DownloadOutcome`. Translates yt-dlp exceptions into `UnavailableVideo`, `TransientError`, `PermanentError`.
- **`core.state_store.StateStore`** — context manager acquiring `.yt-dl/.lock`. Methods: `load_sources/add_source/remove_source`, `load_videos/upsert_video/get_video`, `reconcile_with_filesystem()` (flip DONE→PENDING if file missing), `cache_playlist/load_cached_playlist`, `new_run_log_path()`, `wipe()`. All writes atomic (temp + `os.replace`).
- **`core.runner.DownloadRunner.run()`** — resolve URLs → iterate serially → respect `InterruptFlag` between videos → call adapter → persist after each video → return `RunResult(done, failed, unavailable, skipped, elapsed_seconds)`.
- **`core.format_spec.build_ytdl_opts(fmt, rate, outtmpl, ffmpeg_location, progress_hooks, logger) -> dict`** — pure function producing the `YoutubeDL(...)` config.
- **`core.interrupts.InterruptFlag`** — registers SIGINT handler. First hit sets `.requested`; second within grace re-raises `KeyboardInterrupt`. Runner checks `.requested` between videos only (yt-dlp itself doesn't honor cancellation mid-download; documented tradeoff).
- **`core.lock.DirectoryLock`** — `fcntl.flock` advisory lock on `.yt-dl/.lock`; raises `AlreadyLocked` with the holder PID.
- **`platform_utils.ffmpeg.bundled_ffmpeg_path()`** — under PyInstaller `--onefile` returns `Path(sys._MEIPASS) / "ffmpeg" / "ffmpeg"`. In dev (not frozen), returns `None` so yt-dlp uses system FFmpeg.
- **`ui.progress.ProgressUI`** — context manager. `start_video(rv)`, `ytdlp_hook(d)` (plug into yt-dlp `progress_hooks`), `finish_video(status)`, `update_counters(...)`. Non-TTY fallback to `ui.logger`.

## Dependencies (`pyproject.toml`)

**Runtime:**
- `yt-dlp >=2025.1.0,<2026` — wide floor because of bi-weekly bumps
- `typer >=0.12,<0.15` — subcommand CLI
- `rich >=13.7,<14` — progress bars + tables

**Dev/build:**
- `pytest >=8,<9`, `pytest-mock >=3.12`, `pytest-httpserver >=1.0`
- `pyinstaller >=6.6,<7`
- `ruff >=0.5`, `mypy >=1.10`

**Not added:** `requests` (yt-dlp has its own HTTP), `pydantic` (dataclasses are enough), `mutagen` (yt-dlp postprocessors handle metadata via FFmpeg), `tqdm` (rich replaces), `platformdirs` (no user-level config in v1).

**FFmpeg** is not a pip dep — downloaded per-platform in CI from pinned mirrors (evermeet.cx for macOS ARM64, johnvansickle.com for Linux static), SHA-verified, copied into the PyInstaller bundle under `ffmpeg/ffmpeg`.

## CI / Release Workflows

**`.github/workflows/test.yml`** — push/PR. Matrix `{ubuntu-latest, macos-14} × {py3.11, py3.12}`. Runs `ruff`, `mypy`, unit tests, integration tests (fake HTTP server). Does NOT hit YouTube.

**`.github/workflows/release.yml`** — triggers on `v*` tags. Parallel jobs:
- `build-linux` on `ubuntu-latest`: download + SHA-verify Linux static FFmpeg → bake `BUILD_DATE` into `src/yoink/__init__.py` → run `pyinstaller --onefile packaging/pyinstaller/yoink.spec` → produces `dist/yoink`. Rename to `yoink-<version>-linux-x86_64`.
- `build-macos-arm` on `macos-14`: same flow with macOS ARM64 FFmpeg. Produces `yoink-<version>-macos-arm64`.
- Final `publish` job: collect both binaries, create GitHub Release, generate SHA256SUMS file, upload.

**`.github/workflows/bump-ytdlp.yml`** — `schedule: cron '0 6 */14 * *'`. Fetches latest `yt-dlp` from PyPI, updates pin in `pyproject.toml`, runs unit tests, opens PR. Manual-merge (yt-dlp API drift is real and human review catches it). On merge → tag → `release.yml` triggers.

**No code signing in v1.** README documents macOS workaround: `xattr -dr com.apple.quarantine ./yoink` to remove Gatekeeper quarantine flag. Linux has no equivalent friction.

## Critical Risk Mitigations

1. **yt-dlp API churn** — all `yt_dlp` imports isolated to `ytdlp_adapter.py`; domain exception types insulate callers. Weekly scheduled smoke test against a stable CC0 public video.
2. **Concurrent invocations on the same OUTDIR** — `DirectoryLock` via `fcntl.flock`; fails fast with clear message and PID of holder.
3. **Filesystem reconciliation** — `output_path_rel` stored relative to OUTDIR so users can move the whole folder. On startup, `reconcile_with_filesystem()` flips DONE→PENDING for any record whose file is missing.
4. **Interrupt race** — yt-dlp does not honor mid-download cancellation. First Ctrl+C waits for the current video to finish (documented in README). Second Ctrl+C force-kills; yt-dlp `.part` file used for byte-level resume on next run.
5. **Age-restricted / private videos** — recorded as `UNAVAILABLE`, logged with reason, skipped. No `--cookies-from-browser` in v1.
6. **Error taxonomy for retry** — network/429/timeout → `FAILED` (retriable). Video removed/private/geoblocked/age-restricted → `UNAVAILABLE` (excluded from `retry-failed`). Disk full / permission → `FAILED` with clear message.
7. **Playlist-cache invalidation** — `yoink download <url>` always re-fetches. `yoink resume` uses cache if <24h old. `--refresh` flag forces.
8. **Binary size (~150–250 MB)** — accepted for v1; documented in README.
9. **`yoink clean`** — deletes only `.yt-dl/`, never user content. Confirmation prompt.
10. **`--onefile` self-extract** — unpacks to `$TMPDIR/_MEI*` on each run; PyInstaller cleans up on normal exit; stale dirs may linger after `kill -9`. README notes this under troubleshooting.

## Implementation Order

1. `src/yoink/core/models.py` — all dataclasses + enums
2. `src/yoink/core/state_store.py` — atomic JSON + reconciliation + lock integration
3. `src/yoink/ytdlp_adapter.py` — the yt-dlp isolation boundary
4. `src/yoink/core/format_spec.py` — FormatSpec → yt-dlp opts
5. `src/yoink/core/runner.py` — orchestration loop
6. `src/yoink/core/resolver.py` — URL expansion
7. `src/yoink/ui/progress.py` — Rich integration
8. `src/yoink/cli.py` + `src/yoink/commands/` — Typer app
9. `packaging/pyinstaller/yoink.spec` + FFmpeg vendoring
10. `.github/workflows/release.yml` — Linux + macOS ARM build matrix

## Post-v1 / Deferred

- Windows support
- Homebrew tap (viable for both macOS and Linux in one formula)
- Snap Store publishing (Linux)
- Apple Developer ID signing + notarization
- `pip install yoink` on PyPI
- Custom-compiled slim FFmpeg (smaller binary)
- `--cookies-from-browser` for age-restricted content
- Self-updating yt-dlp at runtime

## Verification Plan

**Unit tests** (no network, monkeypatched adapter):
- `StateStore` round-trip, filesystem reconciliation, source merge semantics
- Duplicate video across two playlists → two separate `VideoRecord`s
- `FormatSpec → ytdl opts` (audio MP3, video MP4@1080p)
- Outtmpl builders (playlist vs standalone)
- Rate-limit flag parsing (`--sleep "5-15"`, `--sleep 10`, `--sleep 0`)
- Directory lock: second context raises `AlreadyLocked`

**Integration tests** (`pytest-httpserver` fake HLS endpoint, no YouTube):
- Full download flow via adapter
- `state.json` on disk matches expected after simulated run

**Weekly smoke test** (scheduled CI): one short CC0 YouTube video; allowed to flake.

**Manual end-to-end before v1 release:**
1. Download a 10-video playlist → verify folder structure + state.json
2. Ctrl+C mid-download → verify graceful message + state persisted
3. Resume → verify already-done videos skipped
4. Delete one downloaded file → verify it re-downloads on resume
5. Add a second playlist to the same OUTDIR → verify sources.json merges
6. `--audio` mode → verify M4A files with embedded thumbnails
7. `yoink list`, `yoink retry-failed`, `yoink clean` subcommands
8. Build binary (`pyinstaller --onefile`) on macOS ARM → run end-to-end
9. Linux binary via GitHub Actions → run on Linux container
