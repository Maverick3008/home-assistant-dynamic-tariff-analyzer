"""Data models for Dynamic Tariff Analyzer."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any


@dataclass(slots=True, frozen=True)
class ConsumptionInterval:
    start: datetime
    end: datetime
    kwh: float


@dataclass(slots=True, frozen=True)
class MarketPriceInterval:
    start: datetime
    end: datetime
    eur_per_kwh: float


@dataclass(slots=True)
class BucketResult:
    energy_kwh: float = 0.0
    current_cost_eur: float = 0.0
    dynamic_cost_eur: float = 0.0
    market_cost_eur: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        data = {k: round(v, 4) for k, v in asdict(self).items()}
        savings = self.current_cost_eur - self.dynamic_cost_eur
        data["savings_eur"] = round(savings, 4)
        data["savings_percent"] = round(savings / self.current_cost_eur * 100.0, 2) if self.current_cost_eur else None
        return data


@dataclass(slots=True)
class OptimizationSummary:
    """Summary of historical flexible-load optimization."""

    mode: str = "disabled"
    optimized_dynamic_cost_eur: float | None = None
    optimized_grid_import_kwh: float | None = None
    model_baseline_dynamic_cost_eur: float | None = None
    model_ev_optimized_cost_eur: float | None = None
    ev_shifted_kwh: float = 0.0
    ev_savings_eur: float = 0.0
    battery_savings_eur: float = 0.0
    optimized_savings_vs_current_eur: float = 0.0
    optimized_savings_vs_current_percent: float | None = None
    battery_grid_charge_kwh: float = 0.0
    battery_pv_charge_kwh: float = 0.0
    battery_discharge_kwh: float = 0.0
    battery_wear_cost_eur: float = 0.0
    battery_equivalent_cycles: float = 0.0
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "optimized_dynamic_cost_eur": None if self.optimized_dynamic_cost_eur is None else round(self.optimized_dynamic_cost_eur, 2),
            "optimized_grid_import_kwh": None if self.optimized_grid_import_kwh is None else round(self.optimized_grid_import_kwh, 3),
            "model_baseline_dynamic_cost_eur": None if self.model_baseline_dynamic_cost_eur is None else round(self.model_baseline_dynamic_cost_eur, 2),
            "model_ev_optimized_cost_eur": None if self.model_ev_optimized_cost_eur is None else round(self.model_ev_optimized_cost_eur, 2),
            "ev_shifted_kwh": round(self.ev_shifted_kwh, 3),
            "ev_savings_eur": round(self.ev_savings_eur, 2),
            "battery_savings_eur": round(self.battery_savings_eur, 2),
            "optimized_savings_vs_current_eur": round(self.optimized_savings_vs_current_eur, 2),
            "optimized_savings_vs_current_percent": None if self.optimized_savings_vs_current_percent is None else round(self.optimized_savings_vs_current_percent, 2),
            "battery_grid_charge_kwh": round(self.battery_grid_charge_kwh, 3),
            "battery_pv_charge_kwh": round(self.battery_pv_charge_kwh, 3),
            "battery_discharge_kwh": round(self.battery_discharge_kwh, 3),
            "battery_wear_cost_eur": round(self.battery_wear_cost_eur, 2),
            "battery_equivalent_cycles": round(self.battery_equivalent_cycles, 2),
            "notes": list(self.notes),
        }


@dataclass(slots=True)
class AnalysisResult:
    requested_start: datetime
    requested_end: datetime
    actual_start: datetime | None = None
    actual_end: datetime | None = None
    requested_hours: float = 0.0
    covered_hours: float = 0.0
    energy_kwh: float = 0.0
    current_cost_eur: float = 0.0
    dynamic_cost_eur: float = 0.0
    dynamic_market_cost_eur: float = 0.0
    savings_eur: float = 0.0
    savings_percent: float | None = None
    current_avg_eur_kwh: float | None = None
    dynamic_avg_eur_kwh: float | None = None
    market_avg_eur_kwh: float | None = None
    coverage_percent: float = 0.0
    interval_count: int = 0
    missing_interval_count: int = 0
    resolution: str = "hour"
    cheapest_market_price_eur_kwh: float | None = None
    most_expensive_market_price_eur_kwh: float | None = None
    median_market_price_eur_kwh: float | None = None
    cheap_consumption_share_percent: float | None = None
    expensive_consumption_share_percent: float | None = None
    suitability: str = "unknown"
    monthly: dict[str, dict[str, Any]] = field(default_factory=dict)
    seasonal: dict[str, dict[str, Any]] = field(default_factory=dict)
    time_bands: dict[str, dict[str, Any]] = field(default_factory=dict)
    optimization: OptimizationSummary = field(default_factory=OptimizationSummary)

    shift_percent: float = 0.0
    shifted_kwh: float = 0.0
    shift_savings_eur: float = 0.0

    @property
    def shifted_cost_eur(self) -> float:
        return self.dynamic_cost_eur - self.shift_savings_eur

    def compact_dict(self) -> dict[str, Any]:
        return {
            "requested_start": self.requested_start.isoformat(),
            "requested_end": self.requested_end.isoformat(),
            "actual_start": self.actual_start.isoformat() if self.actual_start else None,
            "actual_end": self.actual_end.isoformat() if self.actual_end else None,
            "energy_kwh": round(self.energy_kwh, 3),
            "current_cost_eur": round(self.current_cost_eur, 2),
            "dynamic_cost_eur": round(self.dynamic_cost_eur, 2),
            "shift_percent": self.shift_percent,
            "shifted_kwh": round(self.shifted_kwh, 3),
            "shifted_cost_eur": round(self.shifted_cost_eur, 2),
            "shift_savings_eur": round(self.shift_savings_eur, 2),
            "savings_eur": round(self.savings_eur, 2),
            "savings_percent": None if self.savings_percent is None else round(self.savings_percent, 2),
            "coverage_percent": round(self.coverage_percent, 2),
            "resolution": self.resolution,
            "suitability": self.suitability,
            "monthly": self.monthly,
            "seasonal": self.seasonal,
            "time_bands": self.time_bands,
            "optimization": self.optimization.as_dict(),
        }
