# Dynamic Tariff Analyzer for Home Assistant

A standalone Home Assistant custom integration that compares historical electricity costs under your current tariff and a dynamic tariff, with optional historical optimization of flexible loads such as an EV and a home battery.

It is a real Home Assistant integration under `custom_components/dynamic_tariff_analyzer` — **not a helper, not a YAML package, and not connected to any other project**.

## Simulate load shifting

In **Configure → Flexible share of daily grid import**, choose 0–100% (default 0%). The model moves up to that share from the highest priced intervals to the cheapest interval on the same local day. With 10 kWh imported and 20% flexibility, moving 2 kWh from €0.40 to €0.10 per kWh saves €0.60.

Three sensors show shifted dynamic cost including base fees, savings against the unshifted dynamic tariff and energy actually moved. The cost sensor also reports `savings_vs_current_eur`. Only metered intervals with full price coverage participate. This idealized scenario assumes unlimited power and runs independently of EV and battery simulations. Savings may overlap. No devices are controlled.

## Three scenarios

The analyzer calculates:

1. **Current tariff** — cost of the measured historical grid import.
2. **Dynamic, unchanged** — the exact same grid import matched to the historical dynamic price of each interval.
3. **Dynamic, optimized** — historical cost after shifting configured flexible loads to cheaper intervals.

The unchanged scenario remains the reference, while the optimized scenario estimates the value of flexibility.

## Interval-accurate calculation

The analyzer never calculates `annual kWh × average market price`. Every consumption interval is matched to the corresponding historical market-price interval.

## EV optimization

Optionally select a cumulative wallbox/vehicle energy meter and configure:

- maximum charging power
- earliest charging time
- latest charging time

Historical charging sessions keep the same energy demand but are allocated to the cheapest available intervals inside the configured charging window. Maximum charging power is respected.

In the grid-only EV scenario, only EV energy actually visible in historical grid import is shifted, preventing PV- or battery-supplied charging from being subtracted twice.

## Battery optimization

Accurate battery optimization requires more than historical grid import, because grid import already contains the effect of the historical battery strategy.

The full battery backtest therefore requires:

- whole-home consumption energy (consumer load, excluding battery charging as ordinary load)
- PV generation energy

The analyzer reconstructs net demand without the historical battery, then runs a day-ahead cost optimization with:

- battery capacity
- min/max SOC
- daily start/end SOC
- charge/discharge power limits
- charge/discharge efficiency
- optional battery degradation cost
- optional grid charging
- optional feed-in opportunity value
- historical dynamic prices
- PV generation
- household demand
- optionally optimized EV charging

The simulated battery must return to the configured start SOC at the end of every local day, preventing artificial savings from free initial energy.

The model does not intentionally discharge the battery for grid-export arbitrage.

## Features

- full GUI configuration
- 7 / 30 / 90 / 180 / 365 days
- current / previous calendar year
- custom period
- flat or day/night reference tariff
- prorated base fees
- historical DE/LU day-ahead prices from SMARD
- negative market prices preserved
- monthly, seasonal and time-band analysis
- weighted average prices and data coverage
- optional EV shifting backtest
- optional battery dispatch backtest
- separate EV and battery savings
- simulated equivalent battery cycles
- local price cache
- diagnostics
- English and German UI

## Resolution

With `Auto`, the analyzer first tries 5-minute Recorder statistics and only uses them when at least 95% of the requested range is covered. Otherwise it falls back to hourly long-term statistics.

- 5-minute consumption → quarter-hour market prices
- hourly consumption → hourly market prices

Optional energy meters are loaded at the same resolution as grid import.

## HACS installation

Add this repository as a custom HACS repository of type **Integration**:

`https://github.com/Maverick3008/home-assistant-dynamic-tariff-analyzer`

Then download **Dynamic Tariff Analyzer**, restart Home Assistant and add it under **Settings → Devices & services → Add integration**.

No YAML configuration is required.

## Main entities

Base comparison:

- Current tariff cost
- Dynamic tariff cost
- Dynamic tariff savings
- Dynamic tariff savings percent
- Analyzed grid import
- Data coverage
- Effective current/dynamic prices
- Consumption-weighted market price
- Winter savings
- Dynamic tariff suitability

Optimization:

- Optimized dynamic cost
- Optimized dynamic savings
- Optimized dynamic savings percent
- EV shifting savings
- Additional battery savings
- Optimized EV charging energy
- Optimized grid import
- Simulated battery full cycles
- Optimization mode

The optimized-cost sensor exposes additional attributes for grid/PV battery charging, discharge, degradation cost, model baselines and data-quality notes.

## Data quality

Missing data is never invented.

- The base comparison exposes its coverage.
- EV optimization is skipped when EV statistics are too incomplete.
- Battery optimization only runs when home-consumption and PV statistics cover at least 95% of the grid-import intervals.

The normal tariff comparison remains available if an optional optimization cannot be calculated.

## Privacy

Personal energy data remains local in Home Assistant. Only public historical market prices are fetched from SMARD. No consumption data or telemetry is transmitted.

## Limitations in v0.2.0

- Germany / DE-LU only
- accuracy depends on Recorder resolution and sensor quality
- EV optimization currently uses a configured daily charging window rather than historical plug-in state
- the home-consumption sensor used for battery simulation must represent actual consumer load correctly
- battery optimization is performed per local day with the same configured start/end SOC
- tariff-specific price caps or special negative-price rules are not modeled yet
- analysis only; no device control

## License

MIT


## Removing the integration

In Settings → Devices & services, select Dynamic Tariff Analyzer and delete the entry from its menu. Remove dependent automations or update their references before uninstalling the custom component in HACS. Restart Home Assistant after uninstalling.
