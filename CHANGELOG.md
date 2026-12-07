# Changelog

## 0.3.0

- Add optional daily load shifting from 0 to 100% with separate cost, savings and shifted energy sensors. Existing profiles default to 0%.

## 0.2.2

- Validate the energy meter and check the SMARD index before setup. Report connection failures without creating an entry.

## 0.2.1

- Validate custom dates when editing options, translate option errors and reject invalid initial charge values. Preserve existing statistics and caches.

## 0.2.0

- Add optional historical EV charging optimization.
- Detect historical EV charging sessions and move the same energy to the cheapest configured charging slots.
- Respect EV charging-window and maximum-power constraints.
- Add optional full home-battery backtest based on household consumption and PV generation statistics.
- Add day-ahead battery dispatch optimizer with SOC, power, efficiency, degradation and feed-in opportunity constraints.
- Require the simulated battery to return to its configured daily start SOC to avoid free initial-energy bias.
- Add optimized dynamic cost, optimized savings, EV savings, battery savings, optimized grid import and equivalent-cycle sensors.
- Add explicit data-quality safeguards for optional EV, household-load and PV statistics.
- Expand diagnostics, translations and documentation for flexible-load simulation.
- Add five optimizer tests; full calculation test suite now contains 18 tests.

## 0.1.0

- Initial release.
- Historical grid-import comparison between current and dynamic tariffs.
- SMARD DE/LU historical market prices.
- Flat and day/night reference tariffs.
- Monthly, seasonal and time-band analysis.
- Data coverage, weighted prices and diagnostics.
