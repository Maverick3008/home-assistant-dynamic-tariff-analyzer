"""SMARD/Bundesnetzagentur historical DE/LU market-price provider."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import SMARD_FILTER_MARKET_PRICE, SMARD_REGION
from ..models import MarketPriceInterval
from .base import PriceProvider

_LOGGER = logging.getLogger(__name__)
BASE = "https://www.smard.de/app/chart_data"


class SmardPriceProvider(PriceProvider):
    """Download historical DE/LU day-ahead prices from SMARD."""

    async def async_check_index(self, resolution: str) -> bool:
        """Check the public index without downloading a full price history."""
        session = async_get_clientsession(self.hass)
        interval = "quarterhour" if resolution in ("quarterhour", "5minute") else "hour"
        url = f"{BASE}/{SMARD_FILTER_MARKET_PRICE}/{SMARD_REGION}/index_{interval}.json"
        async with session.get(url, timeout=10) as response:
            response.raise_for_status()
            data = await response.json()
        return isinstance(data, dict) and bool(data.get("timestamps"))

    async def async_prices(self, start: datetime, end: datetime, resolution: str = "hour") -> list[MarketPriceInterval]:
        session = async_get_clientsession(self.hass)
        if resolution not in {"hour", "quarterhour"}:
            resolution = "hour"
        index_url = f"{BASE}/{SMARD_FILTER_MARKET_PRICE}/{SMARD_REGION}/index_{resolution}.json"
        async with session.get(index_url, timeout=30) as response:
            response.raise_for_status()
            index = await response.json()
        timestamps = sorted(int(value) for value in index.get("timestamps", []))
        if not timestamps:
            return []

        start_ms = int(start.timestamp() * 1000)
        end_ms = int(end.timestamp() * 1000)
        selected = [ts for ts in timestamps if start_ms <= ts <= end_ms]
        previous = [ts for ts in timestamps if ts < start_ms]
        if previous:
            selected.insert(0, previous[-1])
        # A SMARD chart window covers multiple days. Include one future window boundary to avoid edge gaps.
        future = [ts for ts in timestamps if ts > end_ms]
        if future:
            selected.append(future[0])

        points: dict[int, float] = {}
        for ts in dict.fromkeys(selected):
            url = f"{BASE}/{SMARD_FILTER_MARKET_PRICE}/{SMARD_REGION}/{SMARD_FILTER_MARKET_PRICE}_{SMARD_REGION}_{resolution}_{ts}.json"
            try:
                async with session.get(url, timeout=30) as response:
                    if response.status == 404:
                        continue
                    response.raise_for_status()
                    payload = await response.json()
                for row in payload.get("series", []):
                    if not isinstance(row, list) or len(row) < 2 or row[1] is None:
                        continue
                    stamp = int(row[0])
                    if start_ms - 3600000 <= stamp < end_ms:
                        # SMARD market prices are EUR/MWh; convert to EUR/kWh.
                        points[stamp] = float(row[1]) / 1000.0
            except Exception as err:  # continue with partial data
                _LOGGER.warning("SMARD window %s could not be loaded: %s", ts, err)

        result: list[MarketPriceInterval] = []
        for stamp, value in sorted(points.items()):
            dt_start = datetime.fromtimestamp(stamp / 1000.0, tz=timezone.utc)
            dt_end = dt_start + (timedelta(minutes=15) if resolution == "quarterhour" else timedelta(hours=1))
            if dt_end <= start or dt_start >= end:
                continue
            result.append(MarketPriceInterval(dt_start, dt_end, value))
        return result
