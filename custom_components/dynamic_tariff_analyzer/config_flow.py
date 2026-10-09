"""Config flow for Dynamic Tariff Analyzer."""
from __future__ import annotations

from datetime import date, time
from typing import Any

import probatio as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import *


def _number(minimum: float, maximum: float, step: float, unit: str | None = None):
    cfg: dict[str, Any] = {"min": minimum, "max": maximum, "step": step, "mode": selector.NumberSelectorMode.BOX}
    if unit:
        cfg["unit_of_measurement"] = unit
    return selector.NumberSelector(cfg)


def _select(values: list[str], translation_key: str | None = None):
    cfg: dict[str, Any] = {"options": values, "mode": selector.SelectSelectorMode.DROPDOWN}
    if translation_key:
        cfg["translation_key"] = translation_key
    return selector.SelectSelector(cfg)


def _entity():
    return selector.EntitySelector({"domain": ["sensor"]})


class DynamicTariffAnalyzerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._data.update(user_input)
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            return await self.async_step_current_type()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_ENERGY_ENTITY): _entity(),
                vol.Required(CONF_PERIOD, default=DEFAULT_PERIOD): _select(PERIODS, "period"),
                vol.Required(CONF_RESOLUTION, default=DEFAULT_RESOLUTION): _select([RESOLUTION_AUTO, RESOLUTION_HOUR, RESOLUTION_5MIN], "resolution"),
            }),
        )

    async def async_step_current_type(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_current_tariff()
        return self.async_show_form(
            step_id="current_type",
            data_schema=vol.Schema({
                vol.Required(CONF_CURRENT_TARIFF_TYPE, default=DEFAULT_CURRENT_TARIFF_TYPE): _select([TARIFF_FLAT, TARIFF_DAY_NIGHT], "current_tariff_type"),
            }),
        )

    async def async_step_current_tariff(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_dynamic()
        tariff_type = self._data.get(CONF_CURRENT_TARIFF_TYPE, DEFAULT_CURRENT_TARIFF_TYPE)
        fields: dict[Any, Any] = {
            vol.Required(CONF_CURRENT_BASE_FEE, default=DEFAULT_CURRENT_BASE_FEE): _number(0, 100, 0.01, "€/month"),
        }
        if tariff_type == TARIFF_DAY_NIGHT:
            fields.update({
                vol.Required(CONF_CURRENT_DAY_PRICE, default=DEFAULT_DAY_PRICE): _number(0, 2, 0.001, "€/kWh"),
                vol.Required(CONF_CURRENT_NIGHT_PRICE, default=DEFAULT_NIGHT_PRICE): _number(0, 2, 0.001, "€/kWh"),
                vol.Required(CONF_NIGHT_START, default=time.fromisoformat(DEFAULT_NIGHT_START)): selector.TimeSelector(),
                vol.Required(CONF_NIGHT_END, default=time.fromisoformat(DEFAULT_NIGHT_END)): selector.TimeSelector(),
            })
        else:
            fields[vol.Required(CONF_CURRENT_PRICE, default=DEFAULT_CURRENT_PRICE)] = _number(0, 2, 0.001, "€/kWh")
        return self.async_show_form(step_id="current_tariff", data_schema=vol.Schema(fields))

    async def async_step_dynamic(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._data.update(user_input)
            if self._data.get(CONF_PERIOD) == PERIOD_CUSTOM:
                return await self.async_step_custom_period()
            return self._finish()
        return self.async_show_form(
            step_id="dynamic",
            data_schema=vol.Schema({
                vol.Required(CONF_PROVIDER, default=DEFAULT_PROVIDER): _select([PROVIDER_SMARD], "provider"),
                vol.Required(CONF_MARKET_AREA, default=DEFAULT_MARKET_AREA): _select(["DE-LU"], "market_area"),
                vol.Required(CONF_SPOT_MULTIPLIER, default=DEFAULT_SPOT_MULTIPLIER): _number(0, 3, 0.01),
                vol.Required(CONF_DYNAMIC_VARIABLE_COST, default=DEFAULT_DYNAMIC_VARIABLE_COST): _number(-1, 2, 0.001, "€/kWh"),
                vol.Required(CONF_DYNAMIC_PROVIDER_MARKUP, default=DEFAULT_DYNAMIC_PROVIDER_MARKUP): _number(-1, 2, 0.001, "€/kWh"),
                vol.Required(CONF_DYNAMIC_BASE_FEE, default=DEFAULT_DYNAMIC_BASE_FEE): _number(0, 100, 0.01, "€/month"),
            }),
        )

    async def async_step_custom_period(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            start = user_input[CONF_CUSTOM_START]
            end = user_input[CONF_CUSTOM_END]
            if str(start) > str(end):
                errors["base"] = "invalid_date_range"
            else:
                self._data.update(user_input)
                return self._finish()
        return self.async_show_form(
            step_id="custom_period",
            data_schema=vol.Schema({
                vol.Required(CONF_CUSTOM_START, default=date.today().replace(month=1, day=1)): selector.DateSelector(),
                vol.Required(CONF_CUSTOM_END, default=date.today()): selector.DateSelector(),
            }),
            errors=errors,
        )

    def _finish(self):
        return self.async_create_entry(title=DEFAULT_NAME, data=self._data)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        return DynamicTariffAnalyzerOptionsFlow(config_entry)


class DynamicTariffAnalyzerOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        current = {**self._entry.data, **self._entry.options}
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_ENERGY_ENTITY, default=current.get(CONF_ENERGY_ENTITY)): _entity(),
                vol.Required(CONF_PERIOD, default=current.get(CONF_PERIOD, DEFAULT_PERIOD)): _select(PERIODS, "period"),
                vol.Required(CONF_RESOLUTION, default=current.get(CONF_RESOLUTION, DEFAULT_RESOLUTION)): _select([RESOLUTION_AUTO, RESOLUTION_HOUR, RESOLUTION_5MIN], "resolution"),
                vol.Required(CONF_CURRENT_TARIFF_TYPE, default=current.get(CONF_CURRENT_TARIFF_TYPE, DEFAULT_CURRENT_TARIFF_TYPE)): _select([TARIFF_FLAT, TARIFF_DAY_NIGHT], "current_tariff_type"),
                vol.Required(CONF_CURRENT_PRICE, default=current.get(CONF_CURRENT_PRICE, DEFAULT_CURRENT_PRICE)): _number(0, 2, 0.001, "€/kWh"),
                vol.Required(CONF_CURRENT_DAY_PRICE, default=current.get(CONF_CURRENT_DAY_PRICE, DEFAULT_DAY_PRICE)): _number(0, 2, 0.001, "€/kWh"),
                vol.Required(CONF_CURRENT_NIGHT_PRICE, default=current.get(CONF_CURRENT_NIGHT_PRICE, DEFAULT_NIGHT_PRICE)): _number(0, 2, 0.001, "€/kWh"),
                vol.Required(CONF_NIGHT_START, default=current.get(CONF_NIGHT_START, time.fromisoformat(DEFAULT_NIGHT_START))): selector.TimeSelector(),
                vol.Required(CONF_NIGHT_END, default=current.get(CONF_NIGHT_END, time.fromisoformat(DEFAULT_NIGHT_END))): selector.TimeSelector(),
                vol.Required(CONF_CURRENT_BASE_FEE, default=current.get(CONF_CURRENT_BASE_FEE, DEFAULT_CURRENT_BASE_FEE)): _number(0, 100, 0.01, "€/month"),
                vol.Required(CONF_SPOT_MULTIPLIER, default=current.get(CONF_SPOT_MULTIPLIER, DEFAULT_SPOT_MULTIPLIER)): _number(0, 3, 0.01),
                vol.Required(CONF_DYNAMIC_VARIABLE_COST, default=current.get(CONF_DYNAMIC_VARIABLE_COST, DEFAULT_DYNAMIC_VARIABLE_COST)): _number(-1, 2, 0.001, "€/kWh"),
                vol.Required(CONF_DYNAMIC_PROVIDER_MARKUP, default=current.get(CONF_DYNAMIC_PROVIDER_MARKUP, DEFAULT_DYNAMIC_PROVIDER_MARKUP)): _number(-1, 2, 0.001, "€/kWh"),
                vol.Required(CONF_DYNAMIC_BASE_FEE, default=current.get(CONF_DYNAMIC_BASE_FEE, DEFAULT_DYNAMIC_BASE_FEE)): _number(0, 100, 0.01, "€/month"),
                vol.Optional(CONF_CUSTOM_START, default=current.get(CONF_CUSTOM_START, date.today().replace(month=1, day=1))): selector.DateSelector(),
                vol.Optional(CONF_CUSTOM_END, default=current.get(CONF_CUSTOM_END, date.today())): selector.DateSelector(),
            }),
        )
