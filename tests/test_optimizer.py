from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

import pytest

from custom_components.dynamic_tariff_analyzer.models import ConsumptionInterval, MarketPriceInterval
from custom_components.dynamic_tariff_analyzer.optimizer import (
    BatterySettings,
    optimize_ev_and_battery,
    optimize_ev_on_grid,
)
from custom_components.dynamic_tariff_analyzer.tariff import DynamicTariff

UTC = timezone.utc


def energy(start: datetime, values: list[float]) -> list[ConsumptionInterval]:
    return [
        ConsumptionInterval(start + timedelta(hours=i), start + timedelta(hours=i + 1), value)
        for i, value in enumerate(values)
    ]


def market(start: datetime, values: list[float]) -> list[MarketPriceInterval]:
    return [
        MarketPriceInterval(start + timedelta(hours=i), start + timedelta(hours=i + 1), value)
        for i, value in enumerate(values)
    ]


def tariff() -> DynamicTariff:
    return DynamicTariff(1.0, 0.0, 0.0, 0.0)


def test_ev_is_shifted_to_cheapest_allowed_slot():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    grid = [0.2] * 24
    grid[18] = 2.2
    ev = [0.0] * 24
    ev[18] = 2.0
    prices = [0.30] * 24
    prices[18] = 0.50
    prices[22] = 0.10

    optimized, summary = optimize_ev_on_grid(
        grid_import=energy(start, grid),
        ev_energy=energy(start, ev),
        prices=market(start, prices),
        dynamic_tariff=tariff(),
        timezone="UTC",
        window_start=time(18),
        window_end=time(23, 59),
        max_charge_kw=2.0,
    )

    values = {item.start.hour: item.kwh for item in optimized}
    assert values[18] == pytest.approx(0.2)
    assert values[22] == pytest.approx(2.2)
    assert summary.ev_savings_eur == pytest.approx(0.8)


def test_ev_power_limit_spreads_energy_across_slots():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    grid = [0.0] * 24
    grid[18] = 4.0
    ev = [0.0] * 24
    ev[18] = 4.0
    prices = [0.40] * 24
    prices[20] = 0.10
    prices[21] = 0.20

    optimized, _ = optimize_ev_on_grid(
        grid_import=energy(start, grid),
        ev_energy=energy(start, ev),
        prices=market(start, prices),
        dynamic_tariff=tariff(),
        timezone="UTC",
        window_start=time(18),
        window_end=time(23),
        max_charge_kw=2.0,
    )
    values = {item.start.hour: item.kwh for item in optimized}
    assert values[20] == pytest.approx(2.0)
    assert values[21] == pytest.approx(2.0)


def test_battery_arbitrage_uses_cheap_grid_energy_for_expensive_load():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    house = [1.0] * 24
    pv = [0.0] * 24
    prices = [0.30] * 24
    prices[1] = 0.10
    prices[18] = 0.50
    prices[19] = 0.50
    settings = BatterySettings(
        capacity_kwh=2.0,
        min_soc_percent=0,
        max_soc_percent=100,
        initial_soc_percent=0,
        max_charge_kw=2.0,
        max_discharge_kw=2.0,
        charge_efficiency=1.0,
        discharge_efficiency=1.0,
        degradation_eur_per_kwh=0.0,
        allow_grid_charge=True,
    )

    _, summary = optimize_ev_and_battery(
        reference_intervals=energy(start, house),
        house_consumption=energy(start, house),
        pv_generation=energy(start, pv),
        ev_energy=None,
        prices=market(start, prices),
        dynamic_tariff=tariff(),
        timezone="UTC",
        ev_window_start=time(18),
        ev_window_end=time(7),
        ev_max_charge_kw=11,
        battery=settings,
    )

    # With zero degradation the optimizer may profitably cycle more than once
    # (0.10 -> 0.30 and 0.30 -> 0.50). The total saving remains physically valid.
    assert summary.battery_grid_charge_kwh >= 2.0
    assert summary.battery_discharge_kwh >= 2.0
    assert summary.battery_savings_eur == pytest.approx(0.8, abs=0.06)


def test_battery_uses_pv_surplus_when_grid_charging_disabled():
    start = datetime(2026, 6, 1, tzinfo=UTC)
    house = [1.0] * 24
    pv = [0.0] * 24
    pv[12] = 3.0
    prices = [0.25] * 24
    prices[18] = 0.50
    settings = BatterySettings(
        capacity_kwh=2.0,
        min_soc_percent=0,
        max_soc_percent=100,
        initial_soc_percent=0,
        max_charge_kw=2.0,
        max_discharge_kw=2.0,
        charge_efficiency=1.0,
        discharge_efficiency=1.0,
        degradation_eur_per_kwh=0.0,
        allow_grid_charge=False,
    )

    _, summary = optimize_ev_and_battery(
        reference_intervals=energy(start, house),
        house_consumption=energy(start, house),
        pv_generation=energy(start, pv),
        ev_energy=None,
        prices=market(start, prices),
        dynamic_tariff=tariff(),
        timezone="UTC",
        ev_window_start=time(18),
        ev_window_end=time(7),
        ev_max_charge_kw=11,
        battery=settings,
    )

    assert summary.battery_grid_charge_kwh == pytest.approx(0.0)
    assert summary.battery_pv_charge_kwh >= 0.95
    assert summary.battery_discharge_kwh >= 0.95


def test_battery_degradation_blocks_unprofitable_arbitrage():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    house = [1.0] * 24
    pv = [0.0] * 24
    prices = [0.30] * 24
    prices[1] = 0.29
    prices[18] = 0.31
    settings = BatterySettings(
        capacity_kwh=2.0,
        min_soc_percent=0,
        max_soc_percent=100,
        initial_soc_percent=0,
        max_charge_kw=2.0,
        max_discharge_kw=2.0,
        charge_efficiency=1.0,
        discharge_efficiency=1.0,
        degradation_eur_per_kwh=0.05,
        allow_grid_charge=True,
    )

    _, summary = optimize_ev_and_battery(
        reference_intervals=energy(start, house),
        house_consumption=energy(start, house),
        pv_generation=energy(start, pv),
        ev_energy=None,
        prices=market(start, prices),
        dynamic_tariff=tariff(),
        timezone="UTC",
        ev_window_start=time(18),
        ev_window_end=time(7),
        ev_max_charge_kw=11,
        battery=settings,
    )

    assert summary.battery_grid_charge_kwh == pytest.approx(0.0)
    assert summary.battery_discharge_kwh == pytest.approx(0.0)
