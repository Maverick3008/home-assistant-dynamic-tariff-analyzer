# Contributing

Bug reports and focused pull requests are welcome.

Please keep the integration independent from battery/EV control integrations. Dynamic Tariff Analyzer is intentionally a historical tariff-analysis integration.

Before opening a pull request:

```bash
pytest -q
python -m compileall custom_components/dynamic_tariff_analyzer
```
