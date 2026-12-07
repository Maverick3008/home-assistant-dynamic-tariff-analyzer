"""Sensors for Dynamic Tariff Analyzer."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import DynamicTariffAnalyzerCoordinator
from .entity import DynamicTariffAnalyzerEntity


@dataclass(frozen=True, kw_only=True)
class AnalyzerSensorDescription(SensorEntityDescription):
    value_fn: Callable[[Any], Any]


DESCRIPTIONS = (
    AnalyzerSensorDescription(key="shifted_cost", translation_key="shifted_cost", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.shifted_cost_eur, 2)),
    AnalyzerSensorDescription(key="shift_savings", translation_key="shift_savings", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.shift_savings_eur, 2)),
    AnalyzerSensorDescription(key="shifted_energy", translation_key="shifted_energy", native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY, value_fn=lambda r: round(r.shifted_kwh, 3)),
    AnalyzerSensorDescription(key="current_cost", translation_key="current_cost", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.current_cost_eur, 2)),
    AnalyzerSensorDescription(key="dynamic_cost", translation_key="dynamic_cost", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.dynamic_cost_eur, 2)),
    AnalyzerSensorDescription(key="savings", translation_key="savings", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.savings_eur, 2)),
    AnalyzerSensorDescription(key="savings_percent", translation_key="savings_percent", native_unit_of_measurement="%", value_fn=lambda r: None if r.savings_percent is None else round(r.savings_percent, 2)),
    AnalyzerSensorDescription(key="analyzed_energy", translation_key="analyzed_energy", native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY, value_fn=lambda r: round(r.energy_kwh, 3)),
    AnalyzerSensorDescription(key="analyzed_days", translation_key="analyzed_days", native_unit_of_measurement="d", value_fn=lambda r: round(r.covered_hours / 24.0, 2)),
    AnalyzerSensorDescription(key="coverage", translation_key="coverage", native_unit_of_measurement="%", value_fn=lambda r: round(r.coverage_percent, 2)),
    AnalyzerSensorDescription(key="current_average", translation_key="current_average", native_unit_of_measurement="€/kWh", value_fn=lambda r: None if r.current_avg_eur_kwh is None else round(r.current_avg_eur_kwh, 4)),
    AnalyzerSensorDescription(key="dynamic_average", translation_key="dynamic_average", native_unit_of_measurement="€/kWh", value_fn=lambda r: None if r.dynamic_avg_eur_kwh is None else round(r.dynamic_avg_eur_kwh, 4)),
    AnalyzerSensorDescription(key="market_average", translation_key="market_average", native_unit_of_measurement="€/kWh", value_fn=lambda r: None if r.market_avg_eur_kwh is None else round(r.market_avg_eur_kwh, 4)),
    AnalyzerSensorDescription(key="winter_savings", translation_key="winter_savings", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.seasonal.get("winter", {}).get("current_cost_eur", 0) - r.seasonal.get("winter", {}).get("dynamic_cost_eur", 0), 2)),
    AnalyzerSensorDescription(key="optimized_dynamic_cost", translation_key="optimized_dynamic_cost", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: None if r.optimization.optimized_dynamic_cost_eur is None else round(r.optimization.optimized_dynamic_cost_eur, 2)),
    AnalyzerSensorDescription(key="optimized_savings", translation_key="optimized_savings", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.optimization.optimized_savings_vs_current_eur, 2)),
    AnalyzerSensorDescription(key="optimized_savings_percent", translation_key="optimized_savings_percent", native_unit_of_measurement="%", value_fn=lambda r: None if r.optimization.optimized_savings_vs_current_percent is None else round(r.optimization.optimized_savings_vs_current_percent, 2)),
    AnalyzerSensorDescription(key="ev_savings", translation_key="ev_savings", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.optimization.ev_savings_eur, 2)),
    AnalyzerSensorDescription(key="battery_savings", translation_key="battery_savings", native_unit_of_measurement="EUR", device_class=SensorDeviceClass.MONETARY, value_fn=lambda r: round(r.optimization.battery_savings_eur, 2)),
    AnalyzerSensorDescription(key="shifted_ev_energy", translation_key="shifted_ev_energy", native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY, value_fn=lambda r: round(r.optimization.ev_shifted_kwh, 3)),
    AnalyzerSensorDescription(key="optimized_grid_import", translation_key="optimized_grid_import", native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY, value_fn=lambda r: None if r.optimization.optimized_grid_import_kwh is None else round(r.optimization.optimized_grid_import_kwh, 3)),
    AnalyzerSensorDescription(key="battery_cycles", translation_key="battery_cycles", value_fn=lambda r: round(r.optimization.battery_equivalent_cycles, 2)),
    AnalyzerSensorDescription(key="optimization_mode", translation_key="optimization_mode", value_fn=lambda r: r.optimization.mode),
    AnalyzerSensorDescription(key="suitability", translation_key="suitability", value_fn=lambda r: r.suitability),
    AnalyzerSensorDescription(key="resolution", translation_key="resolution", value_fn=lambda r: r.resolution),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: DynamicTariffAnalyzerCoordinator = entry.runtime_data
    async_add_entities([DynamicTariffAnalyzerSensor(coordinator, description) for description in DESCRIPTIONS])


class DynamicTariffAnalyzerSensor(DynamicTariffAnalyzerEntity, SensorEntity):
    entity_description: AnalyzerSensorDescription

    def __init__(self, coordinator: DynamicTariffAnalyzerCoordinator, description: AnalyzerSensorDescription) -> None:
        DynamicTariffAnalyzerEntity.__init__(self, coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        result = self.coordinator.data
        if self.entity_description.key == "shifted_cost":
            return {
                "shift_percent": result.shift_percent,
                "savings_vs_current_eur": round(result.current_cost_eur - result.shifted_cost_eur, 2),
                "unshifted_dynamic_cost_eur": round(result.dynamic_cost_eur, 2),
            }
        if self.entity_description.key == "winter_savings":
            winter = result.seasonal.get("winter", {})
            return {
                "savings_percent": winter.get("savings_percent"),
                "energy_kwh": winter.get("energy_kwh"),
                "current_cost_eur": winter.get("current_cost_eur"),
                "dynamic_cost_eur": winter.get("dynamic_cost_eur"),
            }
        if self.entity_description.key == "optimized_dynamic_cost":
            return result.optimization.as_dict()
        if self.entity_description.key == "savings":
            return {
                "monthly": result.monthly,
                "seasonal": result.seasonal,
                "time_bands": result.time_bands,
                "requested_start": result.requested_start.isoformat(),
                "requested_end": result.requested_end.isoformat(),
                "actual_start": result.actual_start.isoformat() if result.actual_start else None,
                "actual_end": result.actual_end.isoformat() if result.actual_end else None,
                "interval_count": result.interval_count,
                "missing_interval_count": result.missing_interval_count,
                "cheap_consumption_share_percent": result.cheap_consumption_share_percent,
                "expensive_consumption_share_percent": result.expensive_consumption_share_percent,
                "cheapest_market_price_eur_kwh": result.cheapest_market_price_eur_kwh,
                "most_expensive_market_price_eur_kwh": result.most_expensive_market_price_eur_kwh,
                "median_market_price_eur_kwh": result.median_market_price_eur_kwh,
            }
        return None
