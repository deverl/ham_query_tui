"""Query-time labels, matching Ham Radio Lookup."""

from __future__ import annotations

import math


def timing_label(seconds: float) -> str:
    if not math.isfinite(seconds) or seconds < 0:
        return ""
    milliseconds = _round_half_away(seconds * 1000)
    if milliseconds < 1:
        return "< 1 ms"
    if milliseconds < 1000:
        return f"{milliseconds} ms"
    scaled = _round_half_away(seconds * 10)
    whole = scaled // 10
    fraction = abs(scaled % 10)
    if fraction == 0:
        return "1 second" if whole == 1 else f"{whole} seconds"
    return f"{whole}.{fraction} seconds"


def result_summary(
    *,
    total: int,
    shown: int,
    seconds: float | None,
    filtered: bool,
) -> str | None:
    """Summary for a search that returned rows. Empty results are handled by the caller."""
    if total <= 0:
        return None
    timing = f" in {timing_label(seconds)}" if seconds is not None else ""
    if filtered:
        noun = "record" if total == 1 else "records"
        return f"Showing {shown} of {total} {noun}{timing}"
    if total == 1:
        return f"Found 1 matching record{timing}"
    return f"Found {total} matching records{timing}"


def _round_half_away(value: float) -> int:
    if value >= 0:
        return int(math.floor(value + 0.5))
    return int(math.ceil(value - 0.5))
