"""Pure historical tariff comparison engine."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from statistics import median
from zoneinfo import ZoneInfo

from .models import AnalysisResult, BucketResult, ConsumptionInterval, MarketPriceInterval
from .tariff import CurrentTariff, DynamicTariff

TIME_BANDS = (
    ("00-06", 0, 6),
    ("06-10", 6, 10),
    ("10-16", 10, 16),
    ("16-21", 16, 21),
    ("21-24", 21, 24),
)


def _season(month: int) -> str:
    if month in (11, 12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


def _time_band(hour: int) -> str:
    for name, start, end in TIME_BANDS:
        if start <= hour < end:
            return name
    return "21-24"


def _weighted_market_price(interval: ConsumptionInterval, prices: list[MarketPriceInterval]) -> tuple[float | None, float]:
    total_seconds = 0.0
    weighted = 0.0
    for price in prices:
        overlap_start = max(interval.start, price.start)
        overlap_end = min(interval.end, price.end)
        if overlap_end <= overlap_start:
            continue
        seconds = (overlap_end - overlap_start).total_seconds()
        total_seconds += seconds
        weighted += seconds * price.eur_per_kwh
    duration = max(1.0, (interval.end - interval.start).total_seconds())
    if total_seconds <= 0:
        return None, 0.0
    return weighted / total_seconds, min(1.0, total_seconds / duration)


def _market_price_map(
    intervals: list[ConsumptionInterval],
    prices: list[MarketPriceInterval],
) -> dict[datetime, tuple[float, float]]:
    """Match consumption intervals to market prices in linear time."""
    result: dict[datetime, tuple[float, float]] = {}
    ordered_intervals = sorted(intervals, key=lambda row: row.start)
    ordered_prices = sorted(prices, key=lambda row: row.start)
    price_idx = 0
    for interval in ordered_intervals:
        while price_idx < len(ordered_prices) and ordered_prices[price_idx].end <= interval.start:
            price_idx += 1
        idx = price_idx
        total_seconds = 0.0
        weighted = 0.0
        while idx < len(ordered_prices) and ordered_prices[idx].start < interval.end:
            price = ordered_prices[idx]
            overlap_start = max(interval.start, price.start)
            overlap_end = min(interval.end, price.end)
            if overlap_end > overlap_start:
                seconds = (overlap_end - overlap_start).total_seconds()
                total_seconds += seconds
                weighted += seconds * price.eur_per_kwh
            idx += 1
        duration = max(1.0, (interval.end - interval.start).total_seconds())
        if total_seconds > 0:
            result[interval.start] = (weighted / total_seconds, min(1.0, total_seconds / duration))
    return result


def _suitability(savings_percent: float | None, expensive_share: float | None) -> str:
    if savings_percent is None:
        return "unknown"
    if savings_percent >= 15:
        return "very_good"
    if savings_percent >= 5:
        return "good"
    if savings_percent >= -5:
        return "neutral"
    if expensive_share is not None and expensive_share > 40:
        return "poor"
    return "poor"


def analyze(
    *,
    consumption: list[ConsumptionInterval],
    prices: list[MarketPriceInterval],
    current_tariff: CurrentTariff,
    dynamic_tariff: DynamicTariff,
    requested_start: datetime,
    requested_end: datetime,
    timezone: str,
    resolution: str,
    shift_percent: float = 0.0,
) -> AnalysisResult:
    """Calculate historical costs by matching consumption and prices by timestamp."""
    if not 0 <= shift_percent <= 100:
        raise ValueError("shift_percent must be between 0 and 100")
    daily_loads: dict[date, list[tuple[float, float]]] = defaultdict(list)
    tz = ZoneInfo(timezone)
    prices = sorted(prices, key=lambda item: item.start)
    result = AnalysisResult(
        requested_start=requested_start,
        requested_end=requested_end,
        requested_hours=max(0.0, (requested_end - requested_start).total_seconds() / 3600.0),
        resolution=resolution,
    )
    month_buckets: dict[str, BucketResult] = defaultdict(BucketResult)
    season_buckets: dict[str, BucketResult] = defaultdict(BucketResult)
    band_buckets: dict[str, BucketResult] = defaultdict(BucketResult)
    month_seconds: dict[str, float] = defaultdict(float)
    season_seconds: dict[str, float] = defaultdict(float)
    market_prices: list[float] = []
    weighted_market = 0.0
    covered_energy = 0.0
    covered_seconds = 0.0
    interval_market_values: list[tuple[float, float]] = []
    market_map = _market_price_map(consumption, prices)

    for item in sorted(consumption, key=lambda row: row.start):
        if item.end <= item.start:
            continue
        kwh = max(0.0, item.kwh)
        matched = market_map.get(item.start)
        if matched is None:
            result.missing_interval_count += 1
            continue
        market, coverage = matched
        if coverage < 0.999:
            result.missing_interval_count += 1
            continue
        local = item.start.astimezone(tz)
        current_price = current_tariff.price_at(local)
        dynamic_price = dynamic_tariff.retail_price(market)
        current_cost = kwh * current_price
        if shift_percent:
            daily_loads[local.date()].append((dynamic_price, kwh))
        dynamic_cost = kwh * dynamic_price
        market_cost = kwh * market

        result.interval_count += 1
        result.energy_kwh += kwh
        result.current_cost_eur += current_cost
        result.dynamic_cost_eur += dynamic_cost
        result.dynamic_market_cost_eur += market_cost
        weighted_market += market_cost
        covered_energy += kwh
        covered_seconds += (item.end - item.start).total_seconds()
        market_prices.append(market)
        interval_market_values.append((market, kwh))
        result.actual_start = item.start if result.actual_start is None else min(result.actual_start, item.start)
        result.actual_end = item.end if result.actual_end is None else max(result.actual_end, item.end)

        month_key = local.strftime("%Y-%m")
        season_key = _season(local.month)
        band_key = _time_band(local.hour)
        for bucket in (month_buckets[month_key], season_buckets[season_key], band_buckets[band_key]):
            bucket.energy_kwh += kwh
            bucket.current_cost_eur += current_cost
            bucket.dynamic_cost_eur += dynamic_cost
            bucket.market_cost_eur += market_cost
        interval_seconds = (item.end - item.start).total_seconds()
        month_seconds[month_key] += interval_seconds
        season_seconds[season_key] += interval_seconds

    # Independent idealized scenario. Keep the original profile, EV and storage
    # models untouched. Only fully priced intervals can receive or supply load.
    result.shift_percent = shift_percent
    for loads in daily_loads.values():
        cheapest = min(price for price, _ in loads)
        remaining = sum(energy for _, energy in loads) * shift_percent / 100
        for price, energy in sorted(loads, reverse=True):
            if remaining <= 0 or price <= cheapest:
                break
            moved = min(remaining, energy)
            result.shifted_kwh += moved
            result.shift_savings_eur += moved * (price - cheapest)
            remaining -= moved

    covered_days = covered_seconds / 86400.0
    current_base = current_tariff.monthly_base_fee * covered_days / 30.436875
    dynamic_base = dynamic_tariff.monthly_base_fee * covered_days / 30.436875
    result.current_cost_eur += current_base
    result.dynamic_cost_eur += dynamic_base

    # Split fixed fees according to covered time so monthly/seasonal comparisons include them.
    if covered_seconds > 0:
        for key, bucket in month_buckets.items():
            share = month_seconds[key] / covered_seconds
            bucket.current_cost_eur += current_base * share
            bucket.dynamic_cost_eur += dynamic_base * share
        for key, bucket in season_buckets.items():
            share = season_seconds[key] / covered_seconds
            bucket.current_cost_eur += current_base * share
            bucket.dynamic_cost_eur += dynamic_base * share

    result.covered_hours = covered_seconds / 3600.0
    result.coverage_percent = 0.0 if result.requested_hours <= 0 else min(100.0, result.covered_hours / result.requested_hours * 100.0)
    result.savings_eur = result.current_cost_eur - result.dynamic_cost_eur
    result.savings_percent = None if result.current_cost_eur == 0 else result.savings_eur / result.current_cost_eur * 100.0
    result.current_avg_eur_kwh = None if covered_energy <= 0 else result.current_cost_eur / covered_energy
    result.dynamic_avg_eur_kwh = None if covered_energy <= 0 else result.dynamic_cost_eur / covered_energy
    result.market_avg_eur_kwh = None if covered_energy <= 0 else weighted_market / covered_energy

    if market_prices:
        result.cheapest_market_price_eur_kwh = min(market_prices)
        result.most_expensive_market_price_eur_kwh = max(market_prices)
        result.median_market_price_eur_kwh = median(market_prices)
        ordered = sorted(market_prices)
        low_cut = ordered[max(0, int(len(ordered) * 0.25) - 1)]
        high_cut = ordered[min(len(ordered) - 1, int(len(ordered) * 0.75))]
        cheap_energy = sum(kwh for price, kwh in interval_market_values if price <= low_cut)
        expensive_energy = sum(kwh for price, kwh in interval_market_values if price >= high_cut)
        result.cheap_consumption_share_percent = cheap_energy / covered_energy * 100.0 if covered_energy else None
        result.expensive_consumption_share_percent = expensive_energy / covered_energy * 100.0 if covered_energy else None

    result.suitability = _suitability(result.savings_percent, result.expensive_consumption_share_percent)
    result.monthly = {key: value.as_dict() for key, value in sorted(month_buckets.items())}
    result.seasonal = {key: value.as_dict() for key, value in season_buckets.items()}
    result.time_bands = {}
    for name, _, _ in TIME_BANDS:
        bucket = band_buckets[name]
        data = bucket.as_dict()
        data["share_percent"] = round(bucket.energy_kwh / result.energy_kwh * 100.0, 2) if result.energy_kwh else 0.0
        data["avg_dynamic_eur_kwh"] = round(bucket.dynamic_cost_eur / bucket.energy_kwh, 4) if bucket.energy_kwh else None
        result.time_bands[name] = data
    return result
