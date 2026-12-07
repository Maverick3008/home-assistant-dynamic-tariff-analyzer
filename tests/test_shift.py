"""Daily flexibility scenarios using Berlin local time."""
from datetime import UTC, datetime, timedelta
from unittest import TestCase

from custom_components.dynamic_tariff_analyzer.calculator import analyze
from custom_components.dynamic_tariff_analyzer.models import ConsumptionInterval, MarketPriceInterval
from custom_components.dynamic_tariff_analyzer.tariff import CurrentTariff, DynamicTariff


def simulate(load, rates, percent=0, hour=0, base=0):
    start = datetime(2026, 1, 1, hour, tzinfo=UTC)

    def rows(cls, values):
        return [cls(start + timedelta(hours=i), start + timedelta(hours=i+1), v)
                for i, v in enumerate(values)]

    return analyze(
        consumption=rows(ConsumptionInterval, load),
        prices=rows(MarketPriceInterval, rates),
        current_tariff=CurrentTariff("flat", .3, .3, .3, start.time(), start.time(), 0),
        dynamic_tariff=DynamicTariff(1, 0, 0, base),
        requested_start=start, requested_end=start + timedelta(hours=len(load)),
        timezone="Europe/Berlin", resolution="hour", shift_percent=percent,
    )


class ShiftTests(TestCase):
    def test_highest_first(self):
        r = simulate([2, 3, 5], [.4, .3, .1], 30)
        self.assertEqual(r.shifted_kwh, 3)
        self.assertAlmostEqual(r.shift_savings_eur, .8)
        self.assertAlmostEqual(r.dynamic_cost_eur, 2.2)
        self.assertAlmostEqual(r.shifted_cost_eur, 1.4)
        self.assertAlmostEqual(r.current_cost_eur, 3)

    def test_midnight(self):
        r = simulate([5, 2, 0], [.6, .2, -.1], 50, hour=22)
        self.assertEqual(r.shifted_kwh, 1)
        self.assertAlmostEqual(r.shift_savings_eur, .3)

    def test_ties_and_base(self):
        original = simulate([1, 2, 3], [.4, .1, .1], base=12)
        self.assertEqual(original.shifted_cost_eur, original.dynamic_cost_eur)
        r = simulate([1, 2, 3], [.4, .1, .1], 100, base=12)
        self.assertEqual(r.shifted_kwh, 1)
        self.assertAlmostEqual(r.shifted_cost_eur, original.dynamic_cost_eur - .3)

    def test_missing_price(self):
        r = simulate([2, 0, 10], [.4, .1], 50)
        self.assertEqual(r.shifted_kwh, 1)
        self.assertEqual(r.missing_interval_count, 1)

    def test_invalid(self):
        for n in (-1, 101, float("nan")):
            with self.assertRaises(ValueError):
                simulate([1], [.2], n)
