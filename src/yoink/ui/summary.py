from __future__ import annotations

from ..core.models import RunResult


def print_summary(result: RunResult) -> None:
    try:
        from rich.console import Console
        from rich.table import Table

        console = Console()
        table = Table(title="Run Summary", show_header=True, header_style="bold cyan")
        table.add_column("Outcome", style="bold")
        table.add_column("Count", justify="right")
        table.add_row("[green]Done[/green]", str(result.done))
        table.add_row("[dim]Skipped[/dim]", str(result.skipped))
        table.add_row("[red]Failed[/red]", str(result.failed))
        table.add_row("[yellow]Unavailable[/yellow]", str(result.unavailable))
        table.add_row("Elapsed", f"{result.elapsed_seconds:.1f}s")
        console.print(table)
    except ImportError:
        print(
            f"\nSummary: done={result.done} skipped={result.skipped} "
            f"failed={result.failed} unavailable={result.unavailable} "
            f"elapsed={result.elapsed_seconds:.1f}s"
        )
