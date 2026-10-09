"""Base entities."""
from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, VERSION
from .coordinator import DynamicTariffAnalyzerCoordinator


class DynamicTariffAnalyzerEntity(CoordinatorEntity[DynamicTariffAnalyzerCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: DynamicTariffAnalyzerCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, coordinator.entry.entry_id)},
            "name": coordinator.entry.title,
            "manufacturer": "Dynamic Tariff Analyzer",
            "model": "Historical tariff comparison",
            "sw_version": VERSION,
        }
