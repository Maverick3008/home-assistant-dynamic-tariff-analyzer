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

    def compact_dict(self) -> dict[str, Any]:
        return {
            "requested_start": self.requested_start.isoformat(),
            "requested_end": self.requested_end.isoformat(),
            "actual_start": self.actual_start.isoformat() if self.actual_start else None,
            "actual_end": self.actual_end.isoformat() if self.actual_end else None,
            "energy_kwh": round(self.energy_kwh, 3),
            "current_cost_eur": round(self.current_cost_eur, 2),
            "dynamic_cost_eur": round(self.dynamic_cost_eur, 2),
            "savings_eur": round(self.savings_eur, 2),
            "savings_percent": None if self.savings_percent is None else round(self.savings_percent, 2),
            "coverage_percent": round(self.coverage_percent, 2),
            "resolution": self.resolution,
            "suitability": self.suitability,
            "monthly": self.monthly,
            "seasonal": self.seasonal,
            "time_bands": self.time_bands,
        }
