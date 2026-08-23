"""Shared planners for reserved normal-source sequences."""

from __future__ import annotations

from datetime import date

from source_simulator.public.clock import next_sim_date


def after_fact_date(change_date: date) -> date:
    """The next simulated day, when the warehouse-visible after-fact lands."""
    nxt = next_sim_date(change_date)
    if nxt is None:
        raise RuntimeError(
            f"no following day after {change_date.isoformat()} for the after-fact"
        )
    return nxt


def plan_sequence_dates(
    rng,
    calendar: tuple[date, ...],
    count: int,
) -> tuple[tuple[date, date], ...]:
    if count < 1:
        raise ValueError("sequence count must be positive")
    # Leave the last calendar day free so every change has a tomorrow order.
    eligible = calendar[:-1]
    if len(eligible) < 2 * count:
        raise RuntimeError("calendar is too short for planned sequences")
    chosen = sorted(rng.sample(list(eligible), 2 * count))
    return tuple((chosen[index], chosen[index + count]) for index in range(count))
