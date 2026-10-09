"""Diagnostics for Dynamic Tariff Analyzer."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, VERSION


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    result = coordinator.data
    return {
        "version": VERSION,
        "provider": coordinator.config.get("provider"),
        "market_area": coordinator.config.get("market_area"),
        "energy_entity": coordinator.config.get("energy_entity"),
        "requested_start": result.requested_start.isoformat(),
        "requested_end": result.requested_end.isoformat(),
        "coverage_percent": result.coverage_percent,
        "interval_count": result.interval_count,
        "missing_interval_count": result.missing_interval_count,
        "resolution": result.resolution,
        "last_price_update": coordinator.store_data.get("last_price_update"),
        "last_analysis": coordinator.store_data.get("last_analysis"),
        "optimization": result.optimization.as_dict(),
        "ev_enabled": coordinator.config.get("ev_enabled", False),
        "battery_enabled": coordinator.config.get("battery_enabled", False),
        "last_error": coordinator.last_error,
    }
