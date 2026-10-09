# Dynamic Tariff Analyzer v0.2.0

Version 0.2.0 adds historical flexibility simulation on top of the existing interval-accurate tariff backtest.

## New

- Optional EV charging optimization using historical EV energy, configurable charging window and maximum charging power.
- Optional battery optimization using whole-home consumption and PV generation.
- Battery model includes SOC limits, daily start/end SOC, power limits, efficiencies, optional degradation cost, optional grid charging and feed-in opportunity value.
- Separate results for unchanged dynamic tariff, EV shifting, and full EV + battery optimization.
- New optimization entities and diagnostics.

The integration remains analysis-only and does not control any Home Assistant devices.
