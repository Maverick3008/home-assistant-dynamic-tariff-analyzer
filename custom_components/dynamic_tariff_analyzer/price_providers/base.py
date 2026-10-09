"""Price provider interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from homeassistant.core import HomeAssistant

from ..models import MarketPriceInterval


class PriceProvider(ABC):
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    @abstractmethod
    async def async_prices(self, start: datetime, end: datetime, resolution: str = "hour") -> list[MarketPriceInterval]:
        """Return market prices covering the requested period."""
