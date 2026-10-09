# Dynamic Tariff Analyzer for Home Assistant

[![HACS validation](https://github.com/Maverick3008/home-assistant-dynamic-tariff-analyzer/actions/workflows/validate.yml/badge.svg)](https://github.com/Maverick3008/home-assistant-dynamic-tariff-analyzer/actions/workflows/validate.yml)

A standalone Home Assistant custom integration that answers one question with your real historical data:

> **What would my actual electricity consumption have cost on a dynamic tariff?**

Dynamic Tariff Analyzer reads historical grid-import statistics from Home Assistant Recorder, downloads historical German day-ahead prices from SMARD (Bundesnetzagentur), aligns both series by timestamp, and compares the result with your current tariff.

This is a real Home Assistant integration. It is **not a helper**, does not require YAML, and is fully standalone.

## Core principle

The integration never multiplies annual consumption by one average spot price. Every consumption interval is matched against the market price for the same time interval.

Example:

| Time | Consumption | Dynamic retail price | Cost |
|---|---:|---:|---:|
| 01:00 | 1.0 kWh | €0.20/kWh | €0.20 |
| 12:00 | 1.0 kWh | €0.10/kWh | €0.10 |
| 19:00 | 1.0 kWh | €0.50/kWh | €0.50 |

Dynamic cost = **€0.80**, not 3 kWh multiplied by an unweighted daily average.

## Features

- Home Assistant Config Flow; no YAML configuration
- historical periods: 7, 30, 90, 180 or 365 days
- current calendar year and previous calendar year
- custom start/end date
- flat current tariff or configurable day/night tariff
- monthly base fees for both tariffs
- historical DE/LU day-ahead prices from SMARD
- configurable dynamic tariff formula:
  - market price multiplier
  - variable taxes/levies/grid costs
  - provider markup
  - monthly base fee
- negative wholesale prices are preserved
- consumption-weighted average prices
- data coverage calculation; missing price periods are never invented
- monthly comparison
- seasonal comparison including November-February winter result
- time-of-day consumption analysis
- suitability indicator based on the actual historical outcome
- local cache for historical market prices
- diagnostics
- German and English UI

## Data resolution

Home Assistant Recorder provides long-term energy statistics at hourly resolution. Recent short-term statistics may also be available in 5-minute periods.

With **Auto** resolution the integration first tries 5-minute consumption data. It only uses that resolution when at least 95% of the requested period is available; otherwise it automatically falls back to hourly long-term statistics.

- 5-minute consumption → SMARD quarter-hour prices
- hourly consumption → SMARD hourly prices

This avoids pretending that a year-old consumption history has quarter-hour accuracy when Home Assistant only retained hourly long-term statistics.

## Requirements

The selected grid-import sensor should normally be an energy sensor with:

- unit `kWh`
- `device_class: energy`
- `state_class: total_increasing` or another statistic-compatible total state class
- Recorder statistics enabled

The entity ID is used as the Recorder statistic ID.

## Installation with HACS

1. Open **HACS → Integrations**.
2. Open the menu and choose **Custom repositories**.
3. Add:

   `https://github.com/Maverick3008/home-assistant-dynamic-tariff-analyzer`

4. Select category **Integration**.
5. Install **Dynamic Tariff Analyzer**.
6. Restart Home Assistant.
7. Open **Settings → Devices & services → Add integration**.
8. Search for **Dynamic Tariff Analyzer**.

## Setup

### 1. Historical electricity data

Choose the Home Assistant sensor that represents cumulative grid import in kWh.

Choose the analysis period and Recorder resolution.

### 2. Current tariff

Choose either:

- flat energy price, or
- day/night tariff

For day/night tariffs, configure day price, night price and the night time window.

A monthly base fee can be included.

### 3. Dynamic tariff

Version 0.1.0 supports the German DE/LU market with SMARD data.

Dynamic retail price is calculated as:

```text
market price × multiplier
+ variable taxes / levies / grid costs
+ provider markup
= dynamic retail energy price
```

The integration does **not** clip a negative wholesale price to zero.

Enter the fixed monthly fee separately.

### 4. Custom period

If `Custom period` is selected, choose start and end dates.

## Created entities

### Cost and savings

- Current tariff cost
- Dynamic tariff cost
- Dynamic tariff savings
- Dynamic tariff savings percentage
- Winter savings

### Consumption and data quality

- Analyzed grid import
- Data coverage
- Calculation resolution

### Effective prices

- Effective current tariff price
- Effective dynamic tariff price
- Consumption-weighted market price

### Assessment

- Dynamic tariff suitability

The **Dynamic tariff savings** sensor also exposes compact attributes for monthly results, seasonal results, time bands, missing interval count and wholesale-price statistics.

### Buttons

- Recalculate analysis
- Refresh historical prices

## Monthly and seasonal result

Monthly data includes:

- analyzed energy
- current-tariff cost
- dynamic-tariff cost
- savings in EUR
- savings in percent

Seasons:

- Winter: November-February
- Spring: March-May
- Summer: June-August
- Autumn: September-October

This makes it possible to answer the specific question: **Would a dynamic tariff also have been cheaper for me during winter?**

## Time-of-day analysis

Consumption is grouped into:

- 00:00-06:00
- 06:00-10:00
- 10:00-16:00
- 16:00-21:00
- 21:00-24:00

Each bucket includes consumption, consumption share and dynamic costs. This gives an indication whether the household already has a dynamic-tariff-friendly load profile without any active automation.

## Data coverage

If price data or Recorder statistics are missing, the integration does not fabricate values. The Data Coverage sensor shows how much of the requested time span was successfully matched.

The monthly base fee is prorated only across evaluated intervals, so missing historical data does not silently create a misleading full-period variable-cost comparison.

## SMARD

The German provider uses the public SMARD data service operated by Bundesnetzagentur. Filter `4169` is used for the Germany/Luxembourg wholesale market price. SMARD returns market prices in EUR/MWh; the integration converts them to EUR/kWh.

No API key is required.

## Privacy

Consumption data remains inside Home Assistant. Only public electricity-market data is downloaded from SMARD. Your household consumption is never uploaded to SMARD or any other service.

No telemetry is included.

## Known limitations in v0.1.0

- only Germany / DE-LU is implemented as a market-price provider
- historical result accuracy cannot exceed the resolution retained by Home Assistant Recorder
- tariff-specific rules such as caps/floors on negative prices are not yet modeled
- taxes and grid fees must currently be entered as one configurable variable-cost component
- the integration analyzes history; it does not control a battery, EV charger or household loads

## Development

The repository includes pure calculation tests plus GitHub validation workflows for HACS and Hassfest.

```bash
pytest -q
python -m compileall custom_components/dynamic_tariff_analyzer
```

## License

MIT
