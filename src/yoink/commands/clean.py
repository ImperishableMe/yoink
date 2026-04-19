from __future__ import annotations

from pathlib import Path

import typer

from ..core.state_store import StateStore


def run_clean(outdir: Path, yes: bool = False) -> None:
    state_dir = outdir / StateStore.STATE_DIR
    if not state_dir.exists():
        print(f"[yoink] No state directory found at {state_dir}")
        return

    if not yes:
        confirmed = typer.confirm(f"Delete {state_dir}? This removes all tracking state but NOT your downloaded files.")
        if not confirmed:
            print("[yoink] Aborted.")
            return

    with StateStore(outdir) as store:
        store.wipe()
    print(f"[yoink] Deleted {state_dir}")
