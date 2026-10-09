"""Coordinator for Dynamic Tariff Analyzer."""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .calculator import analyze
from .const import *
from .models import AnalysisResult, MarketPriceInterval
from .period import resolve_period
from .price_providers import SmardPriceProvider
from .statistics import async_load_consumption
from .tariff import CurrentTariff, DynamicTariff

_LOGGER = logging.getLogger(__name__)


def _as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_time(value: Any, default: str) -> time:
    if isinstance(value, time):
        return value
    try:
        return time.fromisoformat(str(value))
    except (TypeError, ValueError):
        return time.fromisoformat(default)


class DynamicTariffAnalyzerCoordinator(DataUpdateCoordinator[AnalysisResult]):
    """Load historical data and calculate the tariff comparison."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.config = {**entry.data, **entry.options}
        self.store = Store(hass, STORE_VERSION, f"{STORE_KEY_PREFIX}_{entry.entry_id}")
        self.store_data: dict[str, Any] = {}
        self.last_price_update: str | None = None
        self.last_analysis: str | None = None
        self.last_error: str | None = None
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(hours=UPDATE_INTERVAL_HOURS),
        )

    async def async_initialize(self) -> None:
        self.store_data = await self.store.async_load() or {"prices_hour": {}, "prices_quarterhour": {}}
        await self.async_config_entry_first_refresh()

    async def async_force_refresh_prices(self) -> None:
        self.store_data["prices_hour"] = {}
        self.store_data["prices_quarterhour"] = {}
        await self.store.async_save(self.store_data)
        await self.async_request_refresh()

    async def async_recalculate(self) -> None:
        await self.async_request_refresh()

    def _current_tariff(self) -> CurrentTariff:
        return CurrentTariff(
            kind=str(self.config.get(CONF_CURRENT_TARIFF_TYPE, DEFAULT_CURRENT_TARIFF_TYPE)),
            flat_price=_as_float(self.config.get(CONF_CURRENT_PRICE), DEFAULT_CURRENT_PRICE),
            day_price=_as_float(self.config.get(CONF_CURRENT_DAY_PRICE), DEFAULT_DAY_PRICE),
            night_price=_as_float(self.config.get(CONF_CURRENT_NIGHT_PRICE), DEFAULT_NIGHT_PRICE),
            night_start=_as_time(self.config.get(CONF_NIGHT_START), DEFAULT_NIGHT_START),
            night_end=_as_time(self.config.get(CONF_NIGHT_END), DEFAULT_NIGHT_END),
            monthly_base_fee=_as_float(self.config.get(CONF_CURRENT_BASE_FEE), DEFAULT_CURRENT_BASE_FEE),
        )

    def _dynamic_tariff(self) -> DynamicTariff:
        return DynamicTariff(
            spot_multiplier=_as_float(self.config.get(CONF_SPOT_MULTIPLIER), DEFAULT_SPOT_MULTIPLIER),
            variable_cost=_as_float(self.config.get(CONF_DYNAMIC_VARIABLE_COST), DEFAULT_DYNAMIC_VARIABLE_COST),
            provider_markup=_as_float(self.config.get(CONF_DYNAMIC_PROVIDER_MARKUP), DEFAULT_DYNAMIC_PROVIDER_MARKUP),
            monthly_base_fee=_as_float(self.config.get(CONF_DYNAMIC_BASE_FEE), DEFAULT_DYNAMIC_BASE_FEE),
        )

    def _cached_prices(self, start: datetime, end: datetime, price_resolution: str) -> list[MarketPriceInterval]:
        cached = self.store_data.get(f"prices_{price_resolution}", {})
        result: list[MarketPriceInterval] = []
        for stamp, value in cached.items():
            try:
                dt_start = datetime.fromtimestamp(int(stamp), tz=timezone.utc)
                dt_end = dt_start + (timedelta(minutes=15) if price_resolution == "quarterhour" else timedelta(hours=1))
                if dt_end > start and dt_start < end:
                    result.append(MarketPriceInterval(dt_start, dt_end, float(value)))
            except (TypeError, ValueError, OverflowError):
                continue
        return sorted(result, key=lambda item: item.start)

    async def _async_prices(self, start: datetime, end: datetime, price_resolution: str) -> list[MarketPriceInterval]:
        cached = self._cached_prices(start, end, price_resolution)
        # Cache is considered sufficient if it nearly spans the request. Missing individual
        # hours are intentionally kept visible as incomplete coverage by the calculator.
        if cached and cached[0].start <= start + timedelta(hours=1) and cached[-1].end >= end - timedelta(hours=2):
            return cached

        provider = SmardPriceProvider(self.hass)
        fetch_start = start
        if cached:
            fetch_start = max(start, cached[-1].start - timedelta(hours=2))
        fresh = await provider.async_prices(fetch_start, end, price_resolution)
        merged: dict[int, float] = {int(p.start.timestamp()): p.eur_per_kwh for p in cached}
        merged.update({int(p.start.timestamp()): p.eur_per_kwh for p in fresh})
        # Keep at most roughly two years of prices.
        cutoff = int((datetime.now(timezone.utc) - timedelta(days=740)).timestamp())
        self.store_data[f"prices_{price_resolution}"] = {str(k): v for k, v in merged.items() if k >= cutoff}
        self.last_price_update = datetime.now(timezone.utc).isoformat()
        self.store_data["last_price_update"] = self.last_price_update
        await self.store.async_save(self.store_data)
        return self._cached_prices(start, end, price_resolution)

    async def _async_update_data(self) -> AnalysisResult:
        try:
            self.config = {**self.entry.data, **self.entry.options}
            start, end = resolve_period(self.config, datetime.now(timezone.utc), self.hass.config.time_zone)
            consumption, resolution = await async_load_consumption(
                self.hass,
                str(self.config[CONF_ENERGY_ENTITY]),
                start,
                end,
                str(self.config.get(CONF_RESOLUTION, DEFAULT_RESOLUTION)),
            )
            if not consumption:
                raise UpdateFailed("No recorder energy statistics available for the selected period")
            price_resolution = "quarterhour" if resolution == "5minute" else "hour"
            prices = await self._async_prices(start, end, price_resolution)
            if not prices:
                raise UpdateFailed("No historical SMARD market prices available for the selected period")
            result = analyze(
                consumption=consumption,
                prices=prices,
                current_tariff=self._current_tariff(),
                dynamic_tariff=self._dynamic_tariff(),
                requested_start=start,
                requested_end=end,
                timezone=self.hass.config.time_zone,
                resolution=resolution,
            )
            self.last_analysis = datetime.now(timezone.utc).isoformat()
            self.last_error = None
            self.store_data["last_analysis"] = self.last_analysis
            self.store_data["last_result"] = result.compact_dict()
            await self.store.async_save(self.store_data)
            return result
        except UpdateFailed:
            raise
        except Exception as err:
            self.last_error = str(err)
            _LOGGER.exception("Historical tariff analysis failed")
            raise UpdateFailed(str(err)) from err
