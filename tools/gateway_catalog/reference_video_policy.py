"""Reviewed December pricing; invoked by reimport, never applied on import.

Public identity is the billing boundary. Long Doubao names retain their live
prices and output-only contract even when they share an upstream with SD names.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, ROUND_CEILING
from sd26_models import UPDATED_PRICES

DESCRIPTION = "参考视频输出同价"
TARGET_PRICES = {
    "sd-2-0-480p": "0.15", "sd-2-0-fast-480p": "0.10",
    "sd-2-0-mini-480p": "0.10", "sd-2-0-fast": "0.20",
    "sd-2-0-mini": "0.19", "sd-2-0": "0.34", "sd-2-0-1080p": "0.80",
    "sd-2-0-4k": "2.10", "sd-2-5-480p": "0.30", "sd-2-5": "0.60",
    "sd-2-5-1080p": "1.60", "sd-2-5-4k": "2.80",
    "sd-2-5-flash-480p": "0.204", "sd-2-5-flash": "0.40",
    "kling-4.0": "0.24", "kling-4.0-1080p": "0.46",
    "vidu-q4-540p": "0.20", "vidu-q4": "0.40",
    "happywan-480p": "0.15", "happywan": "0.28", "happywan-1080p": "0.56",
    "magi-2-1080p": "0.30",
}

# Later explicit final tariffs supersede the historical discount-derived prices.
FINAL_PUBLIC_PRICES = {"kling-4.0": 0.40, "kling-4.0-1080p": 0.65, **UPDATED_PRICES}

# Vidu Q4 currently accepts images/audio only. The user deferred reference-video
# billing until an actual video-reference route and supported limit are available.
# MiniMax was explicitly withdrawn from this price revision and stays untouched.
# Omni accepts reference videos, but their input duration is not billed.
OUTPUT_ONLY_MODELS = {"vidu-q4", "vidu-q4-540p", "omni-flash-1.2"}


def reverse_price(value):
    return float((Decimal(str(value)) / Decimal("0.85")).quantize(Decimal("0.01"), rounding=ROUND_CEILING))


def public_price(model):
    return FINAL_PUBLIC_PRICES.get(model, reverse_price(TARGET_PRICES[model]))


def legacy_doubao(name):
    return str(name).lower().startswith("doubao-seedance-")


def reference_enabled(name, vendor=""):
    if legacy_doubao(name):
        return False
    name = str(name).lower()
    return name == "muse-video-2" or name in {'pixverse-v7','pixverse-v7-480p','pixverse-v7-1080p','pixverse-v7-2k'} or name in {"magi-2-1080p", "magi-2.5-1080p"} or name.startswith("sd-2-") or name.startswith("kling-4.0") or (
        name.startswith("happywan") and str(vendor).lower() == "alibaba")


# Aggregate reference-video durations, never output duration or per-file limits.
# Seedance/Wan/HappyWan follow the maintained provider reference_limits catalog.
# Per-model configuration can override these when a routed provider expands limits.
REFERENCE_TOTAL_SECONDS = (
    ("muse-video-2", 30),
    ("pixverse-v7", 30),
    ("sd-2-0", 15), ("sd-2-5", 30), ("sd-2-6", 30), ("happywan", 45),
    ("wan-3.0", 15), ("happyhorse-1.0", 15), ("happyhorse-1.1", 15),
    # https://kling.ai/document-api/api/usage-guide/kling-4-0
    # Five video references share a combined 30-second limit.
    ("kling-4.0", 30),
    ("magi-2-1080p", 30), ("magi-2.5-1080p", 30),
)


def reference_rule(name="sd-2-0", configured=None):
    configured = configured or {}
    maximum = configured.get("max_seconds")
    if maximum is None:
        maximum = next((seconds for prefix, seconds in REFERENCE_TOTAL_SECONDS
                        if name == prefix or name.startswith(prefix + "-")), None)
    if maximum is None:
        raise ValueError(f"Reference-video total-duration limit is not configured for {name}")
    maximum = Decimal(str(maximum))
    if not maximum.is_finite() or not 0 < maximum <= 3600:
        raise ValueError("Reference-video total-duration limit must be between 0 and 3600")
    # Keep default_seconds equal to max_seconds for older compatible consumers.
    return {"mode": "same_output", "default_seconds": float(maximum), "max_seconds": float(maximum)}


def apply_config(config, vendor_for):
    pricing = config.setdefault("pricing", {})
    overrides = pricing.setdefault("model_price_by_group_overrides", {})
    descriptions = config.setdefault("model_description_overrides", {})
    for model, target in TARGET_PRICES.items():
        price = public_price(model)
        current = overrides.setdefault(model, {}).get("default") or {}
        reference = current.get("reference_video")
        overrides[model]["default"] = {
            **current, "billing_mode": "per_second", "base_price": price,
            "dimensions": {"mode": "per_second", "price": price},
        }
        if reference is not None:
            overrides[model]["default"]["reference_video"] = reference
    names = set(overrides) | set(descriptions) | set(config.get("include_models", []))
    for name in names:
        enabled = reference_enabled(name, vendor_for(name))
        if (legacy_doubao(name) or name in OUTPUT_ONLY_MODELS) and isinstance(descriptions.get(name), str):
            descriptions[name] = descriptions[name].replace("；" + DESCRIPTION + "。", "").replace(DESCRIPTION, "")
        if not enabled and name not in OUTPUT_ONLY_MODELS and not legacy_doubao(name):
            continue
        for group, rule in (overrides.get(name) or {}).items():
            if not isinstance(rule, dict):
                continue
            if not enabled or rule.get("billing_mode") != "per_second":
                rule.pop("reference_video", None)
                continue
            if "reference_video" in rule:
                # Explicit null is a group-specific opt-out, not a missing default.
                if rule["reference_video"] is not None:
                    rule["reference_video"] = reference_rule(name, rule["reference_video"])
            elif group == "default":
                rule["reference_video"] = reference_rule(name)
        if enabled and isinstance(descriptions.get(name), str):
            if DESCRIPTION not in descriptions[name]:
                descriptions[name] = descriptions[name].rstrip("。；; ") + "；" + DESCRIPTION + "。"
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
        if name in OUTPUT_ONLY_MODELS:
            for rule in (after.get(name) or {}).values():
                if isinstance(rule, dict):
                    rule.pop("reference_video", None)
            continue
        if not reference_enabled(name, vendor_for(name)):
            continue
        previous_groups = before.get(name) or {}
        for group, rule in (after.get(name) or {}).items():
            if not isinstance(rule, dict):
                continue
            if rule.get("billing_mode") != "per_second":
                rule.pop("reference_video", None)
                continue
            previous = previous_groups.get(group)
            if isinstance(previous, dict) and "reference_video" in previous:
                # ModelPriceByGroup is the live authority: a price refresh must
                # preserve its explicit on/off choice and reference duration cap.
                rule["reference_video"] = deepcopy(previous["reference_video"])
            elif group != "default" and group in previous_groups:
                rule.pop("reference_video", None)
                continue
            elif "reference_video" not in rule and group == "default":
                rule["reference_video"] = reference_rule(name)
            if isinstance(rule.get("reference_video"), dict):
                rule["reference_video"] = reference_rule(name, rule["reference_video"])


def preserve_legacy_prices(after, before):
    for name in set(after) | set(before):
        if legacy_doubao(name):
            if name in before:
                after[name] = deepcopy(before[name])
            else:
                after.pop(name, None)


def enable_reference_option(rules, model, group="default"):
    """Enable only one reference rule; retain every existing price and group."""
    updated = deepcopy(rules)
    selected = (updated.get(model) or {}).get(group)
    if not isinstance(selected, dict) or selected.get("billing_mode") != "per_second":
        raise ValueError("An existing per-second model/group rule is required")
    selected["reference_video"] = reference_rule(model)
    return updated
