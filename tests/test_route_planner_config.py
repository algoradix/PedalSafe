import importlib
import sys


def test_route_planner_imports_without_a_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    sys.modules.pop("scripts.route_planner", None)
    importlib.import_module("scripts.route_planner")
