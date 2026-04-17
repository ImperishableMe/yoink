from __future__ import annotations

import signal
import time


class InterruptFlag:
    """Registers SIGINT handler. First hit sets .requested; second re-raises."""

    GRACE_SECONDS = 2.0

    def __init__(self) -> None:
        self.requested = False
        self._first_hit: float | None = None
        self._original: signal.Handlers = signal.SIG_DFL
        self._installed = False

    def install(self) -> None:
        self._original = signal.signal(signal.SIGINT, self._handler)
        self._installed = True

    def restore(self) -> None:
        if self._installed:
            signal.signal(signal.SIGINT, self._original)
            self._installed = False

    def _handler(self, signum: int, frame: object) -> None:
        now = time.monotonic()
        if self._first_hit is None:
            self._first_hit = now
            self.requested = True
            print(
                "\n[yoink] Interrupt received — finishing current video then stopping. "
                "Press Ctrl+C again to force-quit."
            )
        elif now - self._first_hit < self.GRACE_SECONDS:
            raise KeyboardInterrupt
        else:
            # Reset: treat as first hit again (spam protection)
            self._first_hit = now
            self.requested = True
