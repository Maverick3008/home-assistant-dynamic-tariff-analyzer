"""Tariff setup paths, custom dates and battery constraints."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from custom_components.dynamic_tariff_analyzer import config_flow as f


def test_configuration():
    asyncio.run(check_configuration())


async def check_configuration():
    flow = f.DynamicTariffAnalyzerConfigFlow()
    flow.async_show_form = lambda **kw: kw
    flow.async_create_entry = lambda **kw: kw
    flow.async_set_unique_id = AsyncMock()
    flow._abort_if_unique_id_configured = Mock()
    source = {f.CONF_ENERGY_ENTITY: "sensor.energy"}
    assert (await flow.async_step_user())["step_id"] == "user"
    flow.hass = Mock()
    with patch.object(f.SmardPriceProvider, "async_check_index", new_callable=AsyncMock) as check:
        flow.hass.states.get.return_value = None
        assert (await flow.async_step_user(source))["errors"][f.CONF_ENERGY_ENTITY] == "missing_source"
        check.assert_not_called()
        flow.hass.states.get.return_value = object()
        check.side_effect = [TimeoutError(), False, True]
        for _ in range(2):
            assert (await flow.async_step_user(source))["errors"]["base"] == "cannot_connect"
        assert (await flow.async_step_user(source))["step_id"] == "current_type"
    flow.async_set_unique_id.assert_awaited_with(f.DOMAIN)
    flow._abort_if_unique_id_configured.assert_called()
    for tariff in (f.TARIFF_FLAT, f.TARIFF_DAY_NIGHT):
        assert (await flow.async_step_current_type({f.CONF_CURRENT_TARIFF_TYPE: tariff}))["step_id"] == "current_tariff"
    assert (await flow.async_step_current_tariff({}))["step_id"] == "dynamic"
    assert (await flow.async_step_dynamic({}))["step_id"] == "optimization"
    battery = {f.CONF_HOUSE_ENERGY_ENTITY: "sensor.house", f.CONF_PV_ENERGY_ENTITY: "sensor.pv",
               f.CONF_BATTERY_MIN_SOC: 10, f.CONF_BATTERY_MAX_SOC: 90, f.CONF_BATTERY_INITIAL_SOC: 50}
    for ev, bat in [(False, False), (True, False), (False, True), (True, True)]:
        result = await flow.async_step_optimization({f.CONF_EV_ENABLED: ev, f.CONF_BATTERY_ENABLED: bat})
        if ev:
            assert result["step_id"] == "ev"
            result = await flow.async_step_ev({f.CONF_EV_ENERGY_ENTITY: "sensor.ev"})
        if bat:
            assert result["step_id"] == "battery"
            bad = {**battery, f.CONF_BATTERY_MIN_SOC: 90}
            assert (await flow.async_step_battery(bad))["errors"]["base"] == "battery_soc_order"
            result = await flow.async_step_battery(battery)
        assert result["data"][f.CONF_ENERGY_ENTITY] == "sensor.energy"
    custom = {f.CONF_PERIOD: f.PERIOD_CUSTOM, f.CONF_CUSTOM_START: "2026-02-01", f.CONF_CUSTOM_END: "2026-01-01"}
    flow._data.update(custom)
    assert (await flow._next_after_optimization())["step_id"] == "custom_period"
    assert (await flow.async_step_custom_period(custom))["errors"]["base"] == "invalid_date_range"
    assert "data" in await flow.async_step_custom_period({**custom, f.CONF_CUSTOM_END: "2026-03-01"})
    entry = SimpleNamespace(data=source, options={})
    opt = flow.async_get_options_flow(entry)
    opt.async_show_form = flow.async_show_form
    opt.async_create_entry = flow.async_create_entry
    assert (await opt.async_step_init())["step_id"] == "init"
    entry.options = battery
    for values, code in [
        (custom, "invalid_date_range"),
        ({f.CONF_PERIOD: f.PERIOD_CUSTOM}, "invalid_date_range"),
        ({f.CONF_EV_ENABLED: True}, "ev_entity_required"),
        ({f.CONF_BATTERY_ENABLED: True}, "battery_entities_required"),
        ({**battery, f.CONF_BATTERY_ENABLED: True, f.CONF_BATTERY_INITIAL_SOC: 95}, "battery_initial_soc"),
    ]:
        assert (await opt.async_step_init(values))["errors"]["base"] == code
    valid = {**custom, f.CONF_CUSTOM_END: "2026-03-01"}
    assert (await opt.async_step_init(valid))["data"] == valid
    flexible = {**source, f.CONF_SHIFT_PERCENT: 20}
    assert (await opt.async_step_init(flexible))["data"] == flexible
    assert (await opt.async_step_init(source))["data"] == source
    f._select(["flat"])
    f._number(0, 100, 1)


def test_price_index_resolutions():
    from custom_components.dynamic_tariff_analyzer.price_providers import smard

    async def check_index():
        session = Mock()
        response = Mock()
        response.json = AsyncMock(side_effect=[{"timestamps": [1]}, {"timestamps": []}])
        session.get.return_value = AsyncMock()
        session.get.return_value.__aenter__.return_value = response
        with patch.object(smard, "async_get_clientsession", return_value=session):
            provider = smard.SmardPriceProvider(Mock())
            assert await provider.async_check_index(f.RESOLUTION_5MIN)
            assert session.get.call_args.args[0].endswith("index_quarterhour.json")
            assert not await provider.async_check_index(f.RESOLUTION_HOUR)
            assert session.get.call_args.args[0].endswith("index_hour.json")

    asyncio.run(check_index())
