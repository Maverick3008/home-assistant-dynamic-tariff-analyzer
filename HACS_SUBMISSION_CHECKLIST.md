# HACS / GitHub checklist

The repository itself is prepared for HACS custom-repository installation.

Before adding the URL to HACS, configure these repository settings on GitHub:

- Repository name: `home-assistant-dynamic-tariff-analyzer`
- Visibility: Public
- Description: `Home Assistant integration for backtesting dynamic electricity tariffs with historical consumption, EV charging and battery optimization.`
- Issues: Enabled
- Suggested topics:
  - `home-assistant`
  - `hacs`
  - `energy`
  - `electricity`
  - `dynamic-tariff`
  - `smard`
  - `energy-prices`

HACS custom repository URL:

`https://github.com/Maverick3008/home-assistant-dynamic-tariff-analyzer`

Category: **Integration**

## Validation

The repository contains:

- exactly one directory below `custom_components/`
- `manifest.json` with domain, name, version, documentation, issue tracker and code owner
- `hacs.json`
- local `brand/icon.png`
- `README.md` and `info.md`
- HACS validation GitHub Action
- Hassfest GitHub Action

GitHub Releases are optional for HACS. A small workflow is included so pushing a tag such as `v0.2.0` creates a release automatically.
