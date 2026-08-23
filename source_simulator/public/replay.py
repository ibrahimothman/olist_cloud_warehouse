"""Replay CLI helpers. One committed day is the safe default."""

from __future__ import annotations


def resolve_max_days(*, days: int | None, until_done: bool) -> int | None:
    if until_done and days is not None:
        raise ValueError("use either --days or --until-done")
    if until_done:
        return None
    if days is None:
        return 1
    if days < 1:
        raise ValueError("--days must be a positive integer")
    return days
