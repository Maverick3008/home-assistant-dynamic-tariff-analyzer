"""Tariff calculations."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time


def in_time_window(value: time, start: time, end: time) -> bool:
    """Return whether a local time is within a possibly overnight window."""
    if start == end:
        return True
    if start < end:
        return start <= value < end
    return value >= start or value < end


@dataclass(slots=True, frozen=True)
class CurrentTariff:
    kind: str
    flat_price: float
    day_price: float
    night_price: float
    night_start: time
    night_end: time
    monthly_base_fee: float

    def price_at(self, local_dt: datetime) -> float:
        if self.kind == "day_night":
            return self.night_price if in_time_window(local_dt.timetz().replace(tzinfo=None), self.night_start, self.night_end) else self.day_price
        return self.flat_price


@dataclass(slots=True, frozen=True)
class DynamicTariff:
    spot_multiplier: float
    variable_cost: float
    provider_markup: float
    monthly_base_fee: float

    def retail_price(self, market_price_eur_kwh: float) -> float:
        """Calculate end-customer variable price without clipping negative prices."""
        return market_price_eur_kwh * self.spot_multiplier + self.variable_cost + self.provider_markup


def prorated_base_fee(monthly_fee: float, start: datetime, end: datetime) -> float:
    """Prorate monthly fixed fee using the mean Gregorian month length."""
    days = max(0.0, (end - start).total_seconds() / 86400.0)
    return monthly_fee * days / 30.436875
