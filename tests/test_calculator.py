from __future__ import annotations

from datetime import datetime, timedelta, time, timezone

import pytest

from custom_components.dynamic_tariff_analyzer.calculator import analyze
from custom_components.dynamic_tariff_analyzer.models import ConsumptionInterval, MarketPriceInterval
from custom_components.dynamic_tariff_analyzer.tariff import CurrentTariff, DynamicTariff

UTC = timezone.utc


def intervals(start: datetime, values: list[float]) -> list[ConsumptionInterval]:
    return [ConsumptionInterval(start + timedelta(hours=i), start + timedelta(hours=i + 1), value) for i, value in enumerate(values)]


def prices(start: datetime, values: list[float]) -> list[MarketPriceInterval]:
    return [MarketPriceInterval(start + timedelta(hours=i), start + timedelta(hours=i + 1), value) for i, value in enumerate(values)]


def current_flat(price: float = 0.30, base: float = 0.0) -> CurrentTariff:
    return CurrentTariff("flat", price, price, price, time(0), time(0), base)


def dynamic(variable: float = 0.0, markup: float = 0.0, base: float = 0.0) -> DynamicTariff:
    return DynamicTariff(1.0, variable, markup, base)


def run(cons, market, current=None, dyn=None, tz="Europe/Berlin"):
    return analyze(
        consumption=cons,
        prices=market,
        current_tariff=current or current_flat(),
        dynamic_tariff=dyn or dynamic(),
        requested_start=cons[0].start,
        requested_end=cons[-1].end,
        timezone=tz,
        resolution="hour",
    )


def test_timestamp_weighted_dynamic_cost():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    result = run(intervals(start, [1, 1, 1]), prices(start, [0.20, 0.10, 0.50]))
    assert result.dynamic_cost_eur == pytest.approx(0.80)


def test_flat_reference_tariff():
    start = datetime(2026, 2, 1, tzinfo=UTC)
    result = run(intervals(start, [1, 2]), prices(start, [0.1, 0.1]), current=current_flat(0.30))
    assert result.current_cost_eur == pytest.approx(0.90)


def test_day_night_reference_tariff():
    # UTC 00:00 is 01:00 local in Berlin in January: night, UTC 08:00 is 09:00 local: day.
    a = ConsumptionInterval(datetime(2026, 1, 1, 0, tzinfo=UTC), datetime(2026, 1, 1, 1, tzinfo=UTC), 1)
    b = ConsumptionInterval(datetime(2026, 1, 1, 8, tzinfo=UTC), datetime(2026, 1, 1, 9, tzinfo=UTC), 1)
    p = [MarketPriceInterval(a.start, a.end, 0.2), MarketPriceInterval(b.start, b.end, 0.2)]
    tariff = CurrentTariff("day_night", 0.3, 0.30, 0.19, time(0), time(5), 0)
    result = analyze(consumption=[a, b], prices=p, current_tariff=tariff, dynamic_tariff=dynamic(), requested_start=a.start, requested_end=b.end, timezone="Europe/Berlin", resolution="hour")
    assert result.current_cost_eur == pytest.approx(0.49)


def test_negative_market_price_is_preserved():
    start = datetime(2026, 4, 1, tzinfo=UTC)
    result = run(intervals(start, [1]), prices(start, [-0.05]), dyn=dynamic(variable=0.10, markup=0.02))
    assert result.dynamic_cost_eur == pytest.approx(0.07)


def test_base_fee_prorated():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    cons = intervals(start, [1] * 24)
    result = run(cons, prices(start, [0.2] * 24), current=current_flat(0.30, base=30.436875), dyn=dynamic(base=0))
    assert result.current_cost_eur == pytest.approx(24 * 0.30 + 1.0, abs=1e-6)


def test_missing_price_interval_reduces_coverage():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    cons = intervals(start, [1, 1, 1])
    market = prices(start, [0.2, 0.2])
    result = run(cons, market)
    assert result.interval_count == 2
    assert result.missing_interval_count == 1
    assert result.coverage_percent == pytest.approx(66.666666, rel=1e-4)


def test_weighted_average_dynamic_price():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    result = run(intervals(start, [1, 3]), prices(start, [0.10, 0.30]))
    assert result.market_avg_eur_kwh == pytest.approx(0.25)


def test_savings_percent():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    result = run(intervals(start, [10]), prices(start, [0.20]), current=current_flat(0.40))
    assert result.savings_eur == pytest.approx(2.0)
    assert result.savings_percent == pytest.approx(50.0)


def test_month_boundary_creates_two_months():
    a = ConsumptionInterval(datetime(2026, 1, 31, 23, tzinfo=UTC), datetime(2026, 2, 1, 0, tzinfo=UTC), 1)
    b = ConsumptionInterval(datetime(2026, 2, 1, 0, tzinfo=UTC), datetime(2026, 2, 1, 1, tzinfo=UTC), 1)
    p = [MarketPriceInterval(a.start, a.end, 0.1), MarketPriceInterval(b.start, b.end, 0.1)]
    result = analyze(consumption=[a,b], prices=p, current_tariff=current_flat(), dynamic_tariff=dynamic(), requested_start=a.start, requested_end=b.end, timezone="UTC", resolution="hour")
    assert set(result.monthly) == {"2026-01", "2026-02"}


def test_year_boundary_creates_two_months():
    a = ConsumptionInterval(datetime(2025, 12, 31, 23, tzinfo=UTC), datetime(2026, 1, 1, 0, tzinfo=UTC), 1)
    b = ConsumptionInterval(datetime(2026, 1, 1, 0, tzinfo=UTC), datetime(2026, 1, 1, 1, tzinfo=UTC), 1)
    p = [MarketPriceInterval(a.start, a.end, 0.1), MarketPriceInterval(b.start, b.end, 0.1)]
    result = analyze(consumption=[a,b], prices=p, current_tariff=current_flat(), dynamic_tariff=dynamic(), requested_start=a.start, requested_end=b.end, timezone="UTC", resolution="hour")
    assert set(result.monthly) == {"2025-12", "2026-01"}
    assert "winter" in result.seasonal


def test_dst_spring_day_has_23_real_hours():
    # Europe/Berlin DST starts 2026-03-29; local midnight-to-midnight spans 23 UTC hours.
    start = datetime(2026, 3, 28, 23, tzinfo=UTC)
    cons = intervals(start, [1] * 23)
    result = run(cons, prices(start, [0.2] * 23))
    assert result.interval_count == 23
    assert result.coverage_percent == pytest.approx(100.0)


def test_dst_autumn_day_has_25_real_hours():
    # Europe/Berlin DST ends 2026-10-25; local midnight-to-midnight spans 25 UTC hours.
    start = datetime(2026, 10, 24, 22, tzinfo=UTC)
    cons = intervals(start, [1] * 25)
    result = run(cons, prices(start, [0.2] * 25))
    assert result.interval_count == 25
    assert result.coverage_percent == pytest.approx(100.0)


def test_zero_consumption_still_counts_as_coverage():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    result = run(intervals(start, [0, 0, 1]), prices(start, [0.2, 0.2, 0.2]))
    assert result.coverage_percent == pytest.approx(100.0)
    assert result.energy_kwh == pytest.approx(1.0)
