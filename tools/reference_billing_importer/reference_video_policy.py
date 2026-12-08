"""Reviewed December pricing; invoked by reimport, never applied on import.

Public identity is the billing boundary. Long Doubao names retain their live
prices and output-only contract even when they share an upstream with SD names.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, ROUND_CEILING

DESCRIPTION = "参考视频输出同价"
TARGET_PRICES = {
    "sd-2-0-480p": "0.15", "sd-2-0-fast-480p": "0.10",
    "sd-2-0-mini-480p": "0.10", "sd-2-0-fast": "0.20",
    "sd-2-0-mini": "0.19", "sd-2-0": "0.34", "sd-2-0-1080p": "0.80",
    "sd-2-0-4k": "2.10", "sd-2-5-480p": "0.30", "sd-2-5": "0.60",
    "sd-2-5-1080p": "1.60", "sd-2-5-4k": "2.80",
    "sd-2-5-flash-480p": "0.20", "sd-2-5-flash": "0.40",
    "magi-2-1080p": "0.30", "happywan-480p": "0.15",
    "happywan": "0.30", "happywan-1080p": "0.56",
}


def reverse_price(value):
    return float((Decimal(str(value)) / Decimal("0.85")).quantize(Decimal("0.01"), rounding=ROUND_CEILING))


def legacy_doubao(name):
    return str(name).lower().startswith("doubao-seedance-")


def reference_enabled(name, vendor=""):
    if legacy_doubao(name):
        return False
    return str(name).lower().startswith("sd-2-") or str(vendor).lower() == "alibaba"


def reference_rule():
    # An absent caller estimate reserves fifteen seconds. Final usage is trusted,
    # independently measured, and capped. Explicit zero remains a valid estimate.
    return {"mode": "same_output", "default_seconds": 15, "max_seconds": 3600}


def apply_config(config, vendor_for):
    pricing = config.setdefault("pricing", {})
    overrides = pricing.setdefault("model_price_by_group_overrides", {})
    descriptions = config.setdefault("model_description_overrides", {})
    for model, target in TARGET_PRICES.items():
        price = reverse_price(target)
        overrides.setdefault(model, {})["default"] = {
            "billing_mode": "per_second", "base_price": price,
            "dimensions": {"mode": "per_second", "price": price},
        }
    names = set(overrides) | set(descriptions) | set(config.get("include_models", []))
    for name in names:
        enabled = reference_enabled(name, vendor_for(name))
        if legacy_doubao(name) and isinstance(descriptions.get(name), str):
            descriptions[name] = descriptions[name].replace("；" + DESCRIPTION + "。", "").replace(DESCRIPTION, "")
        for rule in (overrides.get(name) or {}).values():
            if not isinstance(rule, dict):
                continue
            rule.pop("reference_video", None)
            if enabled and rule.get("billing_mode") == "per_second":
                rule["reference_video"] = reference_rule()
        if enabled and isinstance(descriptions.get(name), str):
            if DESCRIPTION not in descriptions[name]:
                descriptions[name] = descriptions[name].rstrip() + "；" + DESCRIPTION + "。"
    return config


def apply_plan_rules(after, before, models, vendor_for):
    """Select by the caller-facing name after aliases and group pricing resolve."""
    for name in set(models) | set(after):
        if legacy_doubao(name):
            if name in before:
                after[name] = deepcopy(before[name])
                # Preserve every live price/unknown extension, remove only the
                # new reference-video policy if accidentally present.
                for rule in after[name].values():
                    if isinstance(rule, dict):
                        rule.pop("reference_video", None)
            else:
                after.pop(name, None)
            continue
        if not reference_enabled(name, vendor_for(name)):
            continue
        for rule in (after.get(name) or {}).values():
            if isinstance(rule, dict) and rule.get("billing_mode") == "per_second":
                rule["reference_video"] = reference_rule()


def preserve_legacy_prices(after, before):
    for name in set(after) | set(before):
        if legacy_doubao(name):
            if name in before:
                after[name] = deepcopy(before[name])
            else:
                after.pop(name, None)
