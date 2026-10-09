"""Read historical consumption from Home Assistant recorder statistics."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .models import ConsumptionInterval


async def async_load_consumption(
    hass: HomeAssistant,
    statistic_id: str,
    start: datetime,
    end: datetime,
    requested_resolution: str,
) -> tuple[list[ConsumptionInterval], str]:
    """Load energy changes from recorder, falling back to hourly statistics."""
    resolutions = ["5minute", "hour"] if requested_resolution == "auto" else [requested_resolution]
    for period in resolutions:
        rows = await get_instance(hass).async_add_executor_job(
            statistics_during_period,
            hass,
            dt_util.as_utc(start),
            dt_util.as_utc(end),
            {statistic_id},
            period,
            {},
            {"change", "sum"},
        )
        data = rows.get(statistic_id, [])
        intervals: list[ConsumptionInterval] = []
        previous_sum: float | None = None
        for row in data:
            row_start = datetime.fromtimestamp(float(row["start"]), tz=timezone.utc)
            row_end = datetime.fromtimestamp(float(row["end"]), tz=timezone.utc)
            change = row.get("change")
            if change is None and row.get("sum") is not None:
                current_sum = float(row["sum"])
                if previous_sum is not None:
                    change = current_sum - previous_sum
                previous_sum = current_sum
            if change is None:
                continue
            kwh = max(0.0, float(change))
            intervals.append(ConsumptionInterval(row_start, row_end, kwh))
        # 5-minute statistics are short-term; only use them if they substantially cover the request.
        covered = sum((x.end - x.start).total_seconds() for x in intervals)
        requested = max(1.0, (end - start).total_seconds())
        if intervals and (period != "5minute" or covered / requested >= 0.95):
            return intervals, period
    return [], resolutions[-1]
