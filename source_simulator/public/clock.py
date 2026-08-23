"""Simulation calendar and dual clocks for ops_olist writes."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

START_DATE = date(2018, 10, 18)
END_DATE = date(2019, 1, 15)
DURATION_DAYS = 90
GENERATOR_VERSION = "1.0.0"
BASELINE_LOADED_AT = datetime(2018, 10, 17, 23, 59, 59, tzinfo=timezone.utc)


def simulated_dates(
    start: date = START_DATE,
    end: date = END_DATE,
) -> tuple[date, ...]:
    if end < start:
        raise ValueError("end date is before start date")
    days = (end - start).days + 1
    return tuple(start + timedelta(days=offset) for offset in range(days))


def assert_calendar() -> None:
    dates = simulated_dates()
    if len(dates) != DURATION_DAYS:
        raise ValueError(
            f"expected {DURATION_DAYS} simulated days, found {len(dates)}"
        )
    if dates[0] != START_DATE or dates[-1] != END_DATE:
        raise ValueError("simulated calendar does not match the public spec")


def next_sim_date(last_completed: date | None) -> date | None:
    """Return the next date to simulate, or None if the run is finished."""
    if last_completed is None:
        return START_DATE
    nxt = last_completed + timedelta(days=1)
    if nxt > END_DATE:
        return None
    return nxt


def business_datetime(
    sim_date: date,
    *,
    hour: int = 12,
    minute: int = 0,
    second: int = 0,
) -> datetime:
    """Naive timestamp for purchase, address_effective_at, and milestones."""
    return datetime.combine(sim_date, time(hour, minute, second))


def technical_datetime(sim_date: date) -> datetime:
    """UTC midnight used for created_at / updated_at on that simulated day."""
    return datetime(
        sim_date.year,
        sim_date.month,
        sim_date.day,
        tzinfo=timezone.utc,
    )


def extract_cutoff(last_completed: date | None) -> datetime:
    """Inclusive extract cutoff for the last committed simulated day.

    Day 0 (no simulated day committed) uses the baseline load timestamp.
    """
    if last_completed is None:
        return BASELINE_LOADED_AT
    return technical_datetime(last_completed)


assert_calendar()
