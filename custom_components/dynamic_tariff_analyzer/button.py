"""Buttons for Dynamic Tariff Analyzer."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import DynamicTariffAnalyzerCoordinator
from .entity import DynamicTariffAnalyzerEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: DynamicTariffAnalyzerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        RecalculateButton(coordinator),
        RefreshPricesButton(coordinator),
    ])


class RecalculateButton(DynamicTariffAnalyzerEntity, ButtonEntity):
    _attr_translation_key = "recalculate"

    def __init__(self, coordinator: DynamicTariffAnalyzerCoordinator) -> None:
        DynamicTariffAnalyzerEntity.__init__(self, coordinator, "recalculate")

    async def async_press(self) -> None:
        await self.coordinator.async_recalculate()


class RefreshPricesButton(DynamicTariffAnalyzerEntity, ButtonEntity):
    _attr_translation_key = "refresh_prices"

    def __init__(self, coordinator: DynamicTariffAnalyzerCoordinator) -> None:
        DynamicTariffAnalyzerEntity.__init__(self, coordinator, "refresh_prices")

    async def async_press(self) -> None:
        await self.coordinator.async_force_refresh_prices()
