"""Sealed anomaly schedule. Do not copy into warehouse-facing docs."""

from __future__ import annotations

from datetime import date
from functools import lru_cache

from source_simulator.public.clock import simulated_dates
from source_simulator.public.rng import (
    STREAM_BACKDATED_SCHEDULE,
    STREAM_BACKFILLED_SCHEDULE,
    STREAM_DUPLICATE_SCHEDULE,
    STREAM_SCHEMA_DRIFT_SCHEDULE,
    STREAM_STALE_SCHEDULE,
    schedule_rng,
)

SCENARIO_BACKDATED_ADDRESS = "backdated_address"
SCENARIO_BACKFILLED_ORDER = "backfilled_order"
SCENARIO_DUPLICATE_IDENTITY = "duplicate_identity"
SCENARIO_STALE_UPDATED_AT = "stale_updated_at"
SCENARIO_SCHEMA_DRIFT = "schema_drift"

ANOMALY_EVENT_COUNT = 3
SCHEDULE_HEAD_DAYS = 1
# Retires calendars that existed as readable literals.
SCHEDULE_GENERATION = 3

BACKDATED_EVENT_COUNT = ANOMALY_EVENT_COUNT
BACKDATED_HEAD_DAYS = SCHEDULE_HEAD_DAYS
BACKDATED_TAIL_DAYS = 7
SCHEMA_DRIFT_EVENT_COUNT = 1
SCHEMA_DRIFT_HEAD_DAYS = 14
SCHEMA_DRIFT_TAIL_DAYS = 14

# code, stream, head_days, tail_days, count
# Draw schema drift last so the recurring classes keep their windows.
_CLASS_SPECS = (
    (SCENARIO_BACKDATED_ADDRESS, STREAM_BACKDATED_SCHEDULE, BACKDATED_HEAD_DAYS, BACKDATED_TAIL_DAYS, BACKDATED_EVENT_COUNT),
    (SCENARIO_BACKFILLED_ORDER, STREAM_BACKFILLED_SCHEDULE, SCHEDULE_HEAD_DAYS, 0, ANOMALY_EVENT_COUNT),
    (SCENARIO_DUPLICATE_IDENTITY, STREAM_DUPLICATE_SCHEDULE, SCHEDULE_HEAD_DAYS, 0, ANOMALY_EVENT_COUNT),
    (SCENARIO_STALE_UPDATED_AT, STREAM_STALE_SCHEDULE, SCHEDULE_HEAD_DAYS, 0, ANOMALY_EVENT_COUNT),
    (SCENARIO_SCHEMA_DRIFT, STREAM_SCHEMA_DRIFT_SCHEDULE, SCHEMA_DRIFT_HEAD_DAYS, SCHEMA_DRIFT_TAIL_DAYS, SCHEMA_DRIFT_EVENT_COUNT),
)


def _schedule_material(seed_ref: str) -> str:
    return f"{seed_ref}|{SCHEDULE_GENERATION}"


def _eligible_dates(
    calendar: tuple[date, ...],
    head_days: int,
    tail_days: int,
    occupied: set[date],
) -> list[date]:
    end = len(calendar) - tail_days if tail_days else len(calendar)
    window = calendar[head_days:end]
    return [sim_date for sim_date in window if sim_date not in occupied]


@lru_cache(maxsize=8)
def _schedules(seed_ref: str) -> dict[str, frozenset[date]]:
    calendar = simulated_dates()
    occupied: set[date] = set()
    result: dict[str, frozenset[date]] = {}
    material = _schedule_material(seed_ref)
    for code, stream, head_days, tail_days, count in _CLASS_SPECS:
        eligible = _eligible_dates(calendar, head_days, tail_days, occupied)
        if len(eligible) < count:
            raise RuntimeError(f"not enough dates for {code} schedule")
        rng = schedule_rng(material, stream)
        chosen = frozenset(rng.sample(eligible, count))
        occupied.update(chosen)
        result[code] = chosen
    return result


def scenario_dates(scenario_code: str, seed_ref: str) -> frozenset[date]:
    schedules = _schedules(seed_ref)
    if scenario_code not in schedules:
        raise ValueError(f"unknown anomaly scenario {scenario_code}")
    return schedules[scenario_code]


def backdated_address_dates(seed_ref: str) -> frozenset[date]:
    return scenario_dates(SCENARIO_BACKDATED_ADDRESS, seed_ref)


def backfilled_order_dates(seed_ref: str) -> frozenset[date]:
    return scenario_dates(SCENARIO_BACKFILLED_ORDER, seed_ref)


def duplicate_identity_dates(seed_ref: str) -> frozenset[date]:
    return scenario_dates(SCENARIO_DUPLICATE_IDENTITY, seed_ref)


def stale_updated_at_dates(seed_ref: str) -> frozenset[date]:
    return scenario_dates(SCENARIO_STALE_UPDATED_AT, seed_ref)


def schema_drift_dates(seed_ref: str) -> frozenset[date]:
    return scenario_dates(SCENARIO_SCHEMA_DRIFT, seed_ref)


def scheduled_scenarios(
    sim_date: date,
    seed_ref: str = "public-dev",
) -> tuple[str, ...]:
    codes = [
        code
        for code, _, _, _, _ in _CLASS_SPECS
        if sim_date in _schedules(seed_ref)[code]
    ]
    return tuple(codes)
