import importlib.util
import sys
from pathlib import Path


def load_importer_module():
    path = Path(__file__).resolve().parent / "importer.py"
    spec = importlib.util.spec_from_file_location("litellm_newapi_importer_importer_nano_banana", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class DummyDB:
    kind = "postgres"
    placeholder = "%s"

    def __init__(self):
        self.options = {
            "ModelPrice": "{}",
            "ModelRatio": "{}",
            "ModelPriceByGroup": "{}",
        }

    def query_one(self, _sql, params):
        key = params[0]
        if key not in self.options:
            return None
        return {"key": key, "value": self.options[key]}


def test_build_nano_banana_resolution_pricing_cny():
    importer = load_importer_module()

    pricing = importer._build_nano_banana_resolution_pricing_cny(
        importer._NANO_BANANA_YWAPI_PROFILES["nano-banana-2"]["resolution_unit_prices"],
        unit_per_cny=2,
        scale=1.0,
    )
    assert pricing["resolution_prices"]["512"] == 0.0555
    assert pricing["resolution_prices"]["1k"] == 0.083
    assert pricing["resolution_prices"]["2k"] == 0.083
    assert pricing["resolution_prices"]["4k"] == 0.148

    scaled = importer._build_nano_banana_resolution_pricing_cny(
        importer._NANO_BANANA_YWAPI_PROFILES["nano-banana-pro"]["resolution_unit_prices"],
        unit_per_cny=2,
        scale=3.0,
    )
    assert scaled["resolution_prices"]["1k"] == 0.7425
    assert scaled["resolution_prices"]["2k"] == 0.7425
    assert scaled["resolution_prices"]["4k"] == 1.329


def test_preferred_nano_banana_resolution():
    importer = load_importer_module()
    resolution_prices = {"512": 0.0555, "1k": 0.083, "2k": 0.083, "4k": 0.148}

    assert importer._preferred_nano_banana_resolution("nano-banana-2", resolution_prices) == "1k"
    assert importer._preferred_nano_banana_resolution("nano-banana-2-2k", resolution_prices) == "2k"
    assert importer._preferred_nano_banana_resolution("nano-banana-2-4k", resolution_prices) == "4k"


def test_build_nano_banana_group_trace_applies_markup():
    importer = load_importer_module()

    class FakeLookup:
        def find_model(self, candidate, group=None, exact=True):
            if str(candidate).strip().lower() != "gemini-3.1-flash-image-preview":
                return {"matches": []}
            rule_by_group = {
                "default": {"group_key": "default", "final_cny": 0.1655},
                "stable": {"group_key": "优质gemini", "final_cny": 0.24825},
                "official": {"group_key": "官转gemini", "final_cny": 0.4965},
            }
            selected = rule_by_group.get(group or "default")
            return {
                "matches": [
                    {
                        "source_channel": "ywapi",
                        "source_kind": "ywapi",
                        "model": "gemini-3.1-flash-image-preview",
                        "unit_per_cny": 2,
                        "rules": [selected],
                    }
                ]
            }

    trace = importer._build_nano_banana_group_trace_from_lookup(
        lookup=FakeLookup(),
        model_name="nano-banana-2",
        search_aliases=["nano-banana-2"],
        model_name_to_upstream={"nano-banana-2": "gemini-3.1-flash-image-preview"},
        pricing_config={},
        markup=1.5,
    )
    assert trace["default"]["pricing_cny"]["resolution_prices"]["1k"] == 0.1245
    assert trace["default"]["base_price"] == 0.1245
    assert trace["stable"]["pricing_cny"]["resolution_prices"]["1k"] == 0.18675
    assert trace["official"]["pricing_cny"]["resolution_prices"]["1k"] == 0.3735


def test_nano_banana_source_rule_prefers_ywapi():
    importer = load_importer_module()

    pricing_config = {
        "lookup_model_aliases": {
            "nano-banana": {"ywapi": ["gemini-2.5-flash-image-preview"]},
        },
        "lookup_source_priority_rules": [
            {"prefix": "nano-banana", "providers": ["ywapi"], "exclusive": True},
        ],
    }

    aliases = importer._resolve_lookup_aliases(
        pricing_config,
        "nano-banana",
        "nano-banana",
    )
    assert "gemini-2.5-flash-image-preview" in aliases

    source_rule = importer._resolve_source_rule(pricing_config, "nano-banana")
    assert source_rule["providers"] == ["ywapi"]
    assert source_rule["exclusive"] is True


def test_nano_banana_default_prices_are_configured_for_reimport():
    importer = load_importer_module()
    cfg = importer.load_config(Path(__file__).resolve().parent / "config.yaml")

    expected = {
        "nano-banana-2": 0.1,
        "nano-banana-2-2k": 0.1,
        "nano-banana-2-4k": 0.2,
        "nano-banana-pro": 0.15,
        "nano-banana-pro-2k": 0.15,
        "nano-banana-pro-4k": 0.3,
    }
    overrides = cfg["pricing"]["model_price_by_group_overrides"]

    for model_name, price in expected.items():
        rule = overrides[model_name]["default"]
        assert rule["billing_mode"] == "per_call"
        assert rule["base_price"] == price
        assert rule["dimensions"] == {"mode": "per_call", "price": price}


def test_build_billing_plan_uses_nano_banana_explicit_default_prices():
    importer = load_importer_module()
    cfg = importer.load_config(Path(__file__).resolve().parent / "config.yaml")

    expected = {
        "nano-banana-2": 0.1,
        "nano-banana-2-2k": 0.1,
        "nano-banana-2-4k": 0.2,
        "nano-banana-pro": 0.15,
        "nano-banana-pro-2k": 0.15,
        "nano-banana-pro-4k": 0.3,
    }
    pricing_trace = {
        "by_model_group": {
            model_name: {
                "default": {
                    "billing_mode": "per_call",
                    "final_price": 9.99,
                    "pricing_cny": {"mode": "resolution", "resolution_prices": {"1k": 9.99}},
                }
            }
            for model_name in expected
        }
    }

    plan = importer.build_billing_plan(
        DummyDB(),
        {
            "default": {"billing_mode": "per_call"},
            "stable": {"billing_mode": "per_second"},
            "official": {"billing_mode": "per_second"},
        },
        list(expected),
        cfg["pricing"],
        pricing_trace=pricing_trace,
        group_ratio_map={"default": 1, "stable": 1, "official": 5},
    )

    for model_name, price in expected.items():
        rule = plan["model_price_by_group_after"][model_name]["default"]
        assert rule["billing_mode"] == "per_call"
        assert rule["base_price"] == price
        assert rule["dimensions"] == {"mode": "per_call", "price": price}
        assert rule["ignore_other_ratios"] is True
        assert plan["model_price_after"][model_name] == price
