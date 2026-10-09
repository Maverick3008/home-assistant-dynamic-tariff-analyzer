from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUSTOM = ROOT / "custom_components"
PACKAGE = CUSTOM / "dynamic_tariff_analyzer"

custom_components = types.ModuleType("custom_components")
custom_components.__path__ = [str(CUSTOM)]
sys.modules.setdefault("custom_components", custom_components)

pkg = types.ModuleType("custom_components.dynamic_tariff_analyzer")
pkg.__path__ = [str(PACKAGE)]
sys.modules.setdefault("custom_components.dynamic_tariff_analyzer", pkg)
