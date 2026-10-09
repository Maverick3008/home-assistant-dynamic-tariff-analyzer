"""Resolve analysis date ranges."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .const import *


def resolve_period(config: dict, now: datetime, timezone: str) -> tuple[datetime, datetime]:
    tz = ZoneInfo(timezone)
    local_now = now.astimezone(tz)
    end_local = local_now
    period = config.get(CONF_PERIOD, DEFAULT_PERIOD)
    days_map = {PERIOD_7: 7, PERIOD_30: 30, PERIOD_90: 90, PERIOD_180: 180, PERIOD_365: 365}
    if period in days_map:
        start_local = end_local - timedelta(days=days_map[period])
    elif period == PERIOD_CURRENT_YEAR:
        start_local = datetime(local_now.year, 1, 1, tzinfo=tz)
    elif period == PERIOD_PREVIOUS_YEAR:
        start_local = datetime(local_now.year - 1, 1, 1, tzinfo=tz)
        end_local = datetime(local_now.year, 1, 1, tzinfo=tz)
    elif period == PERIOD_CUSTOM:
        raw_start = config.get(CONF_CUSTOM_START)
        raw_end = config.get(CONF_CUSTOM_END)
        start_date = date.fromisoformat(str(raw_start))
        end_date = date.fromisoformat(str(raw_end))
        start_local = datetime.combine(start_date, time.min, tzinfo=tz)
        end_local = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tz)
    else:
        start_local = end_local - timedelta(days=365)
    return start_local.astimezone(ZoneInfo("UTC")), end_local.astimezone(ZoneInfo("UTC"))
