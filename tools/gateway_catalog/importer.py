
#!/usr/bin/env python3
"""
LiteLLM fallback importer for new-api.

This tool is intentionally independent from the new-api codebase. It reads a
LiteLLM YAML config, discovers public fallback model groups, and syncs the
supported subset of that configuration into a new-api database.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import html
import hashlib
import importlib.util
import json
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse
from tripo_models import MODELS as TRIPO_MODELS, endpoints as tripo_endpoints
from december_models import PRICES as DECEMBER_PRICES, VIDEO_PRICES as DECEMBER_VIDEO_PRICES, DESCRIPTIONS as DECEMBER_DESCRIPTIONS, group_trace as december_group_trace

try:
    import yaml  # type: ignore
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Missing dependency: PyYAML. Install with `pip install -r requirements.txt`."
    ) from exc


from video_model_descriptions import enrich_video_description

from reference_video_policy import (apply_config as apply_reference_config, apply_plan_rules,
    preserve_legacy_prices, reference_enabled, legacy_doubao, TARGET_PRICES, DESCRIPTION as REFERENCE_DESCRIPTION)


IMPORTER_NAMESPACE = "litellm_newapi_importer"
MANAGED_TAG_DEFAULT = "litellm,fallback"
DEFAULT_GROUPS = ("default", "stable", "official")
DEFAULT_VENDOR_RULES = [
    {"prefix": "magi-2", "vendor": "SandAI"},
    {"prefix": "claude", "vendor": "Anthropic"},
    {"prefix": "gpt", "vendor": "OpenAI"},
    {"prefix": "sora", "vendor": "OpenAI"},
    {"prefix": "veo", "vendor": "Google"},
    {"prefix": "gemini", "vendor": "Google"},
    {"prefix": "omni-flash", "vendor": "Google"},
    {"prefix": "nano-banana", "vendor": "Google"},
    {"prefix": "doubao-seedance", "vendor": "ByteDance"},
    {"prefix": "sd-2-0", "vendor": "ByteDance"},
    {"prefix": "sd-2-5", "vendor": "ByteDance"},
    {"prefix": "sd-2-6", "vendor": "ByteDance"},
    {"prefix": "seedream-", "vendor": "ByteDance"},
    {"prefix": "doubao-seedream", "vendor": "ByteDance"},
    {"prefix": "wan-3.0", "vendor": "Alibaba"},
    {"prefix": "happyhorse", "vendor": "Alibaba"},
    {"prefix": "happywan", "vendor": "Alibaba"},
    {"prefix": "vidu", "vendor": "Vidu"},
    {"prefix": "grok", "vendor": "xAI"},
    {"prefix": "kling", "vendor": "Kling(可灵)"},
    {"prefix": "minimax-h3", "vendor": "MiniMax"},
    {"prefix": "hailuo", "vendor": "MiniMax"},
    {"prefix": "muse-", "vendor": "Meta"},
]
DEFAULT_VENDOR_DESCRIPTIONS = {
    "Anthropic": "Managed by LiteLLM fallback importer",
    "OpenAI": "Managed by LiteLLM fallback importer",
    "Google": "Managed by LiteLLM fallback importer",
    "ByteDance": "Managed by LiteLLM fallback importer",
    "Alibaba": "Managed by LiteLLM fallback importer",
    "Vidu": "Managed by LiteLLM fallback importer",
    "xAI": "Managed by LiteLLM fallback importer",
    "Kling(可灵)": "Managed by LiteLLM fallback importer",
    "MiniMax": "Managed by LiteLLM fallback importer",
    "Meta": "Meta Muse image and video generation models",
    "PixVerse": "PixVerse video generation models",
    "Midjourney": "Midjourney image generation models",
    "Kling": "Kling video generation models",
}
VENDOR_ICON_MAP = {
    "Sand AI": "SandAI",
    "SandAI": "SandAI",
    "Anthropic": "Claude.Color",
    "OpenAI": "OpenAI.Color",
    "Google": "Gemini.Color",
    "ByteDance": "Doubao.Color",
    "Alibaba": "AlibabaCloud.Color",
    "Vidu": "Vidu",
    "xAI": "XAI.Color",
    "Kling(可灵)": "Kling.Color",
    "MiniMax": "Minimax.Color",
    "Meta": "Meta.Color",
    "PixVerse": "PixVerse.Color",
    "Midjourney": "Midjourney",
    "Kling": "Kling.Color",
}
ALLOWED_MODEL_TAGS = ("对话", "绘画", "音频", "视频", "音乐", "3D")
CHANNEL_NAME_BY_GROUP = {
    "default": "出海营LLM-default",
    "stable": "出海营LLM-stable",
    "official": "出海营LLM-official",
}
GROUP_ALIAS_MAP = {
    "svip": "stable",
    "vip": "official",
}


def now_timestamp() -> int:
    return int(dt.datetime.now(dt.timezone.utc).timestamp())


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def normalize_url(raw: Optional[str]) -> str:
    if raw is None:
        return ""
    return raw.strip().rstrip("/").lower()


def split_csv(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def dedupe_keep_order(items: Iterable[str]) -> List[str]:
    seen = set()
    result: List[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def load_yaml(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML root must be an object: {path}")
    return data


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def quote_ident(kind: str, name: str) -> str:
    return f'"{name}"' if kind == 'postgres' else f'`{name}`'


def parse_json_object(raw: Optional[str]) -> Dict[str, Any]:
    if raw is None:
        return {}
    raw = raw.strip()
    if not raw:
        return {}
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Expected JSON object")
    return value


def parse_json_string_map(raw: Optional[str]) -> Dict[str, str]:
    parsed = parse_json_object(raw)
    result: Dict[str, str] = {}
    for key, value in parsed.items():
        if not isinstance(key, str) or value is None:
            continue
        result[key.strip()] = str(value).strip()
    return result


def config_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("1", "true", "t", "yes", "y", "on"):
            return True
        if lowered in ("0", "false", "f", "no", "n", "off", ""):
            return False
    return default


def resolve_database_url(config_path: Path, dsn: str) -> str:
    lowered = dsn.lower()
    if lowered.startswith('sqlite:///') or lowered.startswith('sqlite://'):
        prefix = 'sqlite:///' if lowered.startswith('sqlite:///') else 'sqlite://'
        raw_path = dsn[len(prefix):]
        db_path = Path(unquote(raw_path))
        if not db_path.is_absolute():
            db_path = (config_path.parent / db_path).resolve()
        return prefix + str(db_path).replace('\\', '/')
    return dsn



SD_PUBLIC_MODEL_ALIASES = {
    "doubao-seedance-2-0-260128": "sd-2-0",
    "doubao-seedance-2-0-260128-480p": "sd-2-0-480p",
    "doubao-seedance-2-0-260128-1080p": "sd-2-0-1080p",
    "doubao-seedance-2-0-260128-4k": "sd-2-0-4k",
    "doubao-seedance-2-0-fast-260128": "sd-2-0-fast",
    "doubao-seedance-2-0-fast-260128-480p": "sd-2-0-fast-480p",
    "doubao-seedance-2-0-mini-260615": "sd-2-0-mini",
    "doubao-seedance-2-0-mini-260615-480p": "sd-2-0-mini-480p",
}


def sd_public_model_name(model_name: str) -> str:
    """Canonicalize only the reviewed SD identities and public group suffixes."""
    for legacy, public in SD_PUBLIC_MODEL_ALIASES.items():
        if model_name == legacy:
            return public
        for suffix in ("-stable", "-official"):
            if model_name == legacy + suffix:
                return public + suffix
    return model_name


def sd_legacy_model_name(model_name: str) -> str:
    """Retain the native upstream identity for existing price-source lookup."""
    for legacy, public in SD_PUBLIC_MODEL_ALIASES.items():
        if model_name == public:
            return legacy
        for suffix in ("-stable", "-official"):
            if model_name == public + suffix:
                return legacy + suffix
    return model_name


def _apply_sd_short_name_config_policy(config: Dict[str, Any]) -> Dict[str, Any]:
    """New public names inherit selectors, without rewriting upstream targets.

    Legacy keys remain usable for old configs and historical billing. Explicit
    short-name settings win so later deliberate pricing edits stay possible.
    This policy does not create model routes or retire old settlement keys.
    """
    def inherit_keys(values: Any) -> None:
        if not isinstance(values, dict):
            return
        for name, value in list(values.items()):
            public = sd_public_model_name(str(name))
            if public != name:
                values.setdefault(public, copy.deepcopy(value))
            else:
                legacy = sd_legacy_model_name(str(name))
                if legacy != name and values is config.get("model_description_overrides"):
                    description = str(value).replace("；" + REFERENCE_DESCRIPTION + "。", "").replace(REFERENCE_DESCRIPTION, "")
                    values.setdefault(legacy, description)

    inherit_keys(config.get("model_description_overrides"))
    rules = config.setdefault("vendor_rules", [])
    if isinstance(rules, list) and not any(
        isinstance(rule, dict) and rule.get("prefix") == "sd-2-0"
        for rule in rules
    ):
        rules.append({"prefix": "sd-2-0", "vendor": "ByteDance"})
    pricing = config.setdefault("pricing", {})
    for key in ("model_price_overrides", "model_price_by_group_overrides",
                "model_ratio_overrides", "price_markup_ratio_overrides",
                "lookup_model_aliases"):
        inherit_keys(pricing.get(key))
    source_rules = pricing.get("lookup_source_priority_rules")
    if isinstance(source_rules, list):
        inherited = []
        for rule in source_rules:
            if not isinstance(rule, dict):
                continue
            updated = copy.deepcopy(rule)
            for key in ("match", "prefix"):
                if isinstance(updated.get(key), str):
                    updated[key] = sd_public_model_name(updated[key])
                    if key == "prefix" and updated[key] == "doubao-seedance-":
                        updated[key] = "sd-2-0"
            if updated != rule and updated not in source_rules and updated not in inherited:
                inherited.append(updated)
        # Existing relative priority is retained; each new selector has the
        # identical group/source semantics of its legacy selector.
        pricing["lookup_source_priority_rules"] = source_rules + inherited
    for key in ("include_models", "exclude_models"):
        if isinstance(config.get(key), list):
            config[key] = dedupe_keep_order(sd_public_model_name(str(name)) for name in config[key])
    return config


def load_config(path: Path) -> Dict[str, Any]:
    config = load_yaml(path)
    raw_config_keys = set(config.keys()) if isinstance(config, dict) else set()
    raw_pricing = config.get("pricing") if isinstance(config.get("pricing"), dict) else {}
    raw_pricing_keys = set(raw_pricing.keys()) if isinstance(raw_pricing, dict) else set()
    # If running with a generated/minimal config (e.g. out/tmp_reimport_cfg.yaml),
    # inherit lookup settings from nearest parent config.yaml as baseline so
    # upstream price matching still uses maintained alias mappings.
    sibling_config: Dict[str, Any] = {}
    candidate_dirs = [path.parent, path.parent.parent, path.parent.parent.parent]
    for d in candidate_dirs:
        cfg_path = d / "config.yaml"
        if not cfg_path.exists():
            continue
        if cfg_path.resolve() == path.resolve():
            continue
        try:
            sibling_config = load_yaml(cfg_path)
            break
        except Exception:
            sibling_config = {}
            continue

    config.setdefault("groups", {})
    config.setdefault("vendor_rules", DEFAULT_VENDOR_RULES)
    config.setdefault("litellm_base_urls", [])
    config.setdefault("managed_tag", MANAGED_TAG_DEFAULT)
    config.setdefault("channel_model_sync_mode", "initialize_empty")
    config.setdefault("include_models", [])
    config.setdefault("announcements_apply", False)
    config.setdefault("announcements_source_file", "../newapi_admin_seed/assets/公告内容.txt")
    config.setdefault("model_description_overrides", {})
    config.setdefault("pricing", {})
    config["groups"].setdefault("default", {"billing_mode": "per_call"})
    config["groups"].setdefault("stable", {"billing_mode": "per_second"})
    config["groups"].setdefault("official", {"billing_mode": "per_second"})
    config.setdefault("exclude_model_prefixes", ["sora2-", "kolors-"])
    config.setdefault("exclude_models", [])
    config.setdefault("retire_models", [])
    pricing = config["pricing"]
    pricing.setdefault("model_price_overrides", {})
    pricing.setdefault("model_price_by_group_overrides", {})
    pricing.setdefault("model_ratio_overrides", {})
    pricing.setdefault("task_price_patch_models", [])
    pricing.setdefault("auto_lookup_price", True)
    pricing.setdefault("lookup_script", "./pricing_lookup.py")
    pricing.setdefault("lookup_inputs_dir", "../../docs/upstream_prices")
    pricing.setdefault("price_markup_ratio", 1.5)
    pricing.setdefault("price_markup_ratio_source_overrides", {"hmapi": 3.0, "aiapi": 1.5})
    pricing.setdefault("price_markup_ratio_overrides", {})
    pricing.setdefault("price_markup_ratio_prefix_overrides", {})
    pricing.setdefault("price_markup_ratio_regex_overrides", {})
    pricing.setdefault("lookup_model_aliases", {})
    pricing.setdefault("lookup_source_priority_rules", [])

    sibling_pricing = (
        sibling_config.get("pricing")
        if isinstance(sibling_config.get("pricing"), dict)
        else {}
    )
    if isinstance(sibling_pricing, dict):
        # Merge lookup_model_aliases: local config wins on conflicts.
        sibling_aliases = sibling_pricing.get("lookup_model_aliases") or {}
        if isinstance(sibling_aliases, dict):
            local_aliases = pricing.get("lookup_model_aliases") or {}
            if not isinstance(local_aliases, dict):
                local_aliases = {}
            merged_aliases = copy.deepcopy(sibling_aliases)
            for model_name, mapping in local_aliases.items():
                if not isinstance(mapping, dict):
                    merged_aliases[model_name] = mapping
                    continue
                base_mapping = merged_aliases.get(model_name)
                if isinstance(base_mapping, dict):
                    merged_model_mapping = copy.deepcopy(base_mapping)
                    merged_model_mapping.update(mapping)
                    merged_aliases[model_name] = merged_model_mapping
                else:
                    merged_aliases[model_name] = mapping
            pricing["lookup_model_aliases"] = merged_aliases

        # Fill optional lookup knobs from sibling config when omitted.
        for key in (
            "lookup_source_priority_rules",
            "lookup_script",
            "lookup_inputs_dir",
            "auto_lookup_price",
            "price_markup_ratio",
            "price_markup_ratio_source_overrides",
            "price_markup_ratio_overrides",
            "price_markup_ratio_prefix_overrides",
            "price_markup_ratio_regex_overrides",
        ):
            if key not in raw_pricing_keys and key in sibling_pricing:
                pricing[key] = sibling_pricing[key]
    if "include_models" not in raw_config_keys:
        sibling_include_models = sibling_config.get("include_models")
        if isinstance(sibling_include_models, list):
            config["include_models"] = [
                str(item).strip()
                for item in sibling_include_models
                if str(item).strip()
            ]
    sibling_description_overrides = sibling_config.get("model_description_overrides")
    if isinstance(sibling_description_overrides, dict):
        local_description_overrides = config.get("model_description_overrides")
        if not isinstance(local_description_overrides, dict):
            local_description_overrides = {}
        merged_description_overrides = copy.deepcopy(sibling_description_overrides)
        merged_description_overrides.update(local_description_overrides)
        config["model_description_overrides"] = merged_description_overrides
    config = _apply_sd_short_name_config_policy(_apply_kling_4_config_policy(config))
    return apply_reference_config(config, lambda name: resolve_vendor(name, config["vendor_rules"]))


RELATIVE_TIME_PATTERN = re.compile(r"^\d+\s*(小时|天|周|个月|年)前$")
DATETIME_LINE_PATTERN = re.compile(r"^\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{1,2}:\d{1,2}$")


def _looks_like_relative_time(text: str) -> bool:
    return bool(RELATIVE_TIME_PATTERN.match(text.strip()))


def _parse_announcement_datetime(text: str) -> Optional[dt.datetime]:
    raw = text.strip()
    try:
        parsed = dt.datetime.strptime(raw, "%Y/%m/%d %H:%M:%S")
    except ValueError:
        return None
    return parsed.replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))


def _load_announcements_from_text(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    raw = path.read_text(encoding="utf-8-sig")
    lines = [line.rstrip() for line in raw.splitlines()]
    datetime_indexes = [idx for idx, line in enumerate(lines) if DATETIME_LINE_PATTERN.match(line.strip())]
    items: List[Tuple[dt.datetime, Dict[str, Any]]] = []
    for pos, idx in enumerate(datetime_indexes):
        next_idx = datetime_indexes[pos + 1] if pos + 1 < len(datetime_indexes) else len(lines)
        ts = _parse_announcement_datetime(lines[idx])
        if ts is None:
            continue
        block = [line.strip() for line in lines[idx + 1 : next_idx]]
        while block and not block[0]:
            block.pop(0)
        while block and not block[-1]:
            block.pop()
        while block and _looks_like_relative_time(block[-1]):
            block.pop()
        content = "\n".join([line for line in block if line]).strip()
        if not content:
            continue
        items.append(
            (
                ts,
                {
                    "content": content,
                    "publishDate": ts.isoformat(),
                    "type": "default",
                    "extra": "",
                },
            )
        )

    items.sort(key=lambda x: x[0], reverse=True)
    results: List[Dict[str, Any]] = []
    for i, (_, item) in enumerate(items, start=1):
        entry = dict(item)
        entry["id"] = i
        results.append(entry)
    return results


def _normalize_group_rule_entry(raw: Any) -> Optional[Dict[str, Any]]:
    if isinstance(raw, (int, float)):
        return {"base_price": float(raw)}
    if not isinstance(raw, dict):
        return None
    result: Dict[str, Any] = {}
    billing_mode = str(raw.get("billing_mode") or "").strip().lower()
    if billing_mode:
        result["billing_mode"] = billing_mode
    if isinstance(raw.get("ignore_other_ratios"), bool):
        result["ignore_other_ratios"] = bool(raw.get("ignore_other_ratios"))
    for key in ("base_price", "price"):
        try:
            if raw.get(key) is not None:
                result["base_price"] = float(raw.get(key))
                break
        except (TypeError, ValueError):
            pass
    if "reference_video" in raw and (raw["reference_video"] is None or isinstance(raw["reference_video"], dict)):
        result["reference_video"] = copy.deepcopy(raw["reference_video"])
    dims = raw.get("dimensions")
    if isinstance(dims, dict) and dims:
        result["dimensions"] = copy.deepcopy(dims)
    if result.get("billing_mode") == "per_call":
        result["ignore_other_ratios"] = True
    return result or None


def _normalize_model_price_by_group_rules(raw: Any) -> Dict[str, Dict[str, Dict[str, Any]]]:
    if not isinstance(raw, dict):
        return {}
    normalized: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for model_name, group_map in raw.items():
        if not isinstance(model_name, str) or not isinstance(group_map, dict):
            continue
        key = model_name.strip()
        if not key:
            continue
        out: Dict[str, Dict[str, Any]] = {}
        for group_name, value in group_map.items():
            if not isinstance(group_name, str):
                continue
            g = group_name.strip().lower()
            if g not in DEFAULT_GROUPS:
                continue
            rule = _normalize_group_rule_entry(value)
            if rule:
                out[g] = rule
        if out:
            normalized[key] = out
    return normalized


def _normalize_model_price_by_group_map(raw: Any) -> Dict[str, Dict[str, float]]:
    if not isinstance(raw, dict):
        return {}
    normalized: Dict[str, Dict[str, float]] = {}
    for model_name, group_map in raw.items():
        if not isinstance(model_name, str) or not isinstance(group_map, dict):
            continue
        key = model_name.strip()
        if not key:
            continue
        out: Dict[str, float] = {}
        for group_name, price in group_map.items():
            if not isinstance(group_name, str):
                continue
            g = group_name.strip().lower()
            if g not in DEFAULT_GROUPS:
                continue
            rule = _normalize_group_rule_entry(price)
            if not rule:
                continue
            base_price = rule.get("base_price")
            try:
                if base_price is not None:
                    out[g] = float(base_price)
            except (TypeError, ValueError):
                continue
        if out:
            normalized[key] = out
    return normalized


def _apply_group_ratio_to_rule_prices(value: Any, ratio: float, path: str = "") -> Any:
    if ratio <= 0:
        return value
    if isinstance(value, dict):
        result: Dict[str, Any] = {}
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            if key in ("resolution_multiplier", "multiplier", "ratio", "group_ratio", "user_ratio"):
                result[key] = copy.deepcopy(child)
            elif key in ("base_price", "base_unit_price", "price"):
                try:
                    result[key] = round(float(child) / ratio, 10)
                except (TypeError, ValueError):
                    result[key] = copy.deepcopy(child)
            elif key in ("duration_prices", "duration_points", "resolution_prices") and isinstance(child, dict):
                result[key] = {
                    str(sub_key): round(float(sub_value) / ratio, 10)
                    if isinstance(sub_value, (int, float))
                    else copy.deepcopy(sub_value)
                    for sub_key, sub_value in child.items()
                }
            elif key == "prices" and isinstance(child, list):
                result[key] = [
                    round(float(item) / ratio, 10) if isinstance(item, (int, float)) else copy.deepcopy(item)
                    for item in child
                ]
            else:
                result[key] = _apply_group_ratio_to_rule_prices(child, ratio, child_path)
        return result
    if isinstance(value, list):
        return [_apply_group_ratio_to_rule_prices(item, ratio, path) for item in value]
    return copy.deepcopy(value)


def _apply_markup_to_pricing_payload(value: Any, markup: float, path: str = "") -> Any:
    if markup <= 0 or markup == 1:
        return copy.deepcopy(value)
    if isinstance(value, dict):
        result: Dict[str, Any] = {}
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            if key in (
                "resolution_multiplier",
                "multiplier",
                "ratio",
                "group_ratio",
                "user_ratio",
                "default_duration",
                "durations",
                "headers",
                "rows",
                "price_units",
                "unit_prices",
                "mode",
            ):
                result[key] = copy.deepcopy(child)
            elif key in ("base_price", "base_unit_price", "price", "points"):
                try:
                    result[key] = round(float(child) * markup, 10)
                except (TypeError, ValueError):
                    result[key] = copy.deepcopy(child)
            elif key in ("duration_prices", "resolution_prices", "duration_points") and isinstance(child, dict):
                result[key] = {
                    str(sub_key): round(float(sub_value) * markup, 10)
                    if isinstance(sub_value, (int, float))
                    else copy.deepcopy(sub_value)
                    for sub_key, sub_value in child.items()
                }
            elif key == "prices" and isinstance(child, list):
                result[key] = [
                    round(float(item) * markup, 10) if isinstance(item, (int, float)) else copy.deepcopy(item)
                    for item in child
                ]
            else:
                result[key] = _apply_markup_to_pricing_payload(child, markup, child_path)
        return result
    if isinstance(value, list):
        return [_apply_markup_to_pricing_payload(item, markup, path) for item in value]
    return copy.deepcopy(value)


def _resolve_markup_ratio(
    pricing_config: Dict[str, Any],
    model_name: str,
    source_keys: Optional[Sequence[str]] = None,
) -> float:
    raw_default = pricing_config.get("price_markup_ratio", 1.5)
    try:
        default_markup = float(raw_default)
    except (TypeError, ValueError):
        default_markup = 1.5

    if isinstance(source_keys, str):
        source_candidates = [source_keys.strip().lower()] if source_keys.strip() else []
    else:
        source_candidates = [
            str(item).strip().lower()
            for item in (source_keys or [])
            if str(item or "").strip()
        ]
    source_overrides = pricing_config.get("price_markup_ratio_source_overrides") or {}
    if isinstance(source_overrides, dict):
        source_override_found = False
        for source_key in dedupe_keep_order(source_candidates):
            for configured_key, raw in source_overrides.items():
                if str(configured_key or "").strip().lower() != source_key:
                    continue
                try:
                    default_markup = float(raw)
                except (TypeError, ValueError):
                    pass
                source_override_found = True
                break
            if source_override_found:
                break

    overrides = pricing_config.get("price_markup_ratio_overrides") or {}
    candidates = dedupe_keep_order(
        [
            str(model_name or "").strip(),
            re.sub(r"-(stable|official)$", "", str(model_name or "").strip(), flags=re.I),
        ]
    )

    prefix_overrides = pricing_config.get("price_markup_ratio_prefix_overrides") or {}
    if isinstance(prefix_overrides, dict):
        matched_prefix: Optional[str] = None
        matched_raw: Any = None
        for configured_prefix, raw in prefix_overrides.items():
            prefix = str(configured_prefix or "").strip().lower()
            if not prefix:
                continue
            if any(str(candidate or "").strip().lower().startswith(prefix) for candidate in candidates):
                if matched_prefix is None or len(prefix) > len(matched_prefix):
                    matched_prefix = prefix
                    matched_raw = raw
        if matched_prefix is not None:
            try:
                default_markup = float(matched_raw)
            except (TypeError, ValueError):
                pass

    regex_overrides = pricing_config.get("price_markup_ratio_regex_overrides") or {}
    if isinstance(regex_overrides, dict):
        matched_pattern: Optional[str] = None
        matched_raw = None
        for configured_pattern, raw in regex_overrides.items():
            pattern = str(configured_pattern or "").strip()
            if not pattern:
                continue
            try:
                matched = any(re.search(pattern, str(candidate or "").strip(), flags=re.I) for candidate in candidates)
            except re.error:
                continue
            if matched and (matched_pattern is None or len(pattern) > len(matched_pattern)):
                matched_pattern = pattern
                matched_raw = raw
        if matched_pattern is not None:
            try:
                default_markup = float(matched_raw)
            except (TypeError, ValueError):
                pass

    if isinstance(overrides, dict):
        for candidate in candidates:
            if not candidate:
                continue
            raw = overrides.get(candidate)
            try:
                if raw is not None:
                    return float(raw)
            except (TypeError, ValueError):
                continue
    return default_markup


def _has_explicit_dimension_prices(rule: Dict[str, Any]) -> bool:
    dims = rule.get("dimensions")
    if not isinstance(dims, dict):
        return False
    if isinstance(dims.get("duration_prices"), dict) and dims.get("duration_prices"):
        return True
    if isinstance(dims.get("duration_points"), dict) and dims.get("duration_points"):
        return True
    if isinstance(dims.get("resolution_prices"), dict) and dims.get("resolution_prices"):
        return True
    if isinstance(dims.get("prices"), list) and dims.get("prices"):
        return True
    return False


def _build_structured_group_rule(
    info: Dict[str, Any],
    fallback_mode: str,
) -> Dict[str, Any]:
    rule: Dict[str, Any] = {
        "billing_mode": str(info.get("billing_mode") or fallback_mode or "per_call").strip().lower(),
    }
    price_val = info.get("final_price")
    if isinstance(price_val, (int, float)):
        rule["base_price"] = float(price_val)
    dimensions = info.get("pricing_cny")
    if isinstance(dimensions, dict) and dimensions:
        rule["dimensions"] = copy.deepcopy(dimensions)
    if (
        rule["billing_mode"] == "per_call"
        or bool(info.get("ignore_other_ratios"))
    ):
        rule["ignore_other_ratios"] = True
    return rule


def _normalize_group_ratio_map(raw: Any) -> Dict[str, float]:
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, float] = {}
    for group_name, value in raw.items():
        if not isinstance(group_name, str):
            continue
        key = group_name.strip().lower()
        if not key:
            continue
        try:
            out[key] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def _get_public_group_ratio(group_ratio_map: Optional[Dict[str, float]], group_name: str) -> float:
    if not isinstance(group_ratio_map, dict):
        return 1.0
    key = str(group_name or "").strip().lower()
    if not key:
        return 1.0
    try:
        ratio = float(group_ratio_map.get(key, 1.0))
    except (TypeError, ValueError):
        return 1.0
    return ratio


def _normalize_price_for_group_ratio(price: Any, group_ratio: float) -> Any:
    try:
        numeric = float(price)
    except (TypeError, ValueError):
        return price
    if group_ratio <= 0:
        return round(numeric, 10)
    return round(numeric / group_ratio, 10)


def _infer_group_name_from_model_key(model_name: str) -> str:
    name = str(model_name or "").strip().lower()
    if name.endswith("-stable"):
        return "stable"
    if name.endswith("-official"):
        return "official"
    return "default"


def _derive_model_price_by_group_from_model_price(
    model_price_map: Dict[str, Any],
    standard_models: Sequence[str],
) -> Dict[str, Dict[str, float]]:
    standard = set(standard_models)
    result: Dict[str, Dict[str, float]] = {}

    for key, value in model_price_map.items():
        try:
            price = float(value)
        except (TypeError, ValueError):
            continue
        if key in standard:
            result.setdefault(key, {})["default"] = price
            continue
        if key.endswith("-stable"):
            base = key[:-7]
            if base in standard:
                result.setdefault(base, {})["stable"] = price
            continue
        if key.endswith("-official"):
            base = key[:-9]
            if base in standard:
                result.setdefault(base, {})["official"] = price
            continue
    return result


def _enforce_group_price_floor(
    group_map: Dict[str, float],
    group_rules: Optional[Dict[str, Dict[str, Any]]] = None,
    group_ratio_map: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """
    Enforce final display pricing order:
    official >= stable >= default
    """
    out = dict(group_map)
    rules = group_rules or {}
    default = out.get("default")
    stable = out.get("stable")
    official = out.get("official")
    billing_modes = {
        group_name: str((rules.get(group_name) or {}).get("billing_mode") or "").strip().lower()
        for group_name in ("default", "stable", "official")
    }
    populated_modes = {mode for mode in billing_modes.values() if mode}
    if len(populated_modes) > 1:
        return out

    def display_price(group_name: str, base_price: float) -> float:
        return float(base_price) * _get_public_group_ratio(group_ratio_map, group_name)

    def base_price_for_display(group_name: str, display: float) -> float:
        return _normalize_price_for_group_ratio(
            display,
            _get_public_group_ratio(group_ratio_map, group_name),
        )

    if isinstance(stable, (int, float)) and isinstance(default, (int, float)):
        if display_price("stable", stable) < display_price("default", default):
            stable = float(
                base_price_for_display("stable", display_price("default", default))
            )
            out["stable"] = stable
    if isinstance(official, (int, float)):
        floor_display = None
        if isinstance(stable, (int, float)):
            floor_display = display_price("stable", stable)
        elif isinstance(default, (int, float)):
            floor_display = display_price("default", default)
        if floor_display is not None and display_price("official", official) < floor_display:
            out["official"] = float(base_price_for_display("official", floor_display))
    return out


def _is_unsupported_kling_public_model(model_name: str) -> bool:
    name = re.sub(r"-(?:stable|official)$", "", str(model_name or "").strip().lower())
    return name.startswith("kling") and name not in _KLING_4_PRICE_PER_SECOND_CNY and name not in DECEMBER_VIDEO_PRICES


def _is_retired_kling_model(model_name: str) -> bool:
    # This is a verified upstream 4.0 identifier, not a public import alias.
    name = re.sub(r"-(?:stable|official)$", "", str(model_name or "").strip().lower())
    return _is_unsupported_kling_public_model(name) and name != "kling-video-v4_0"


def _apply_kling_4_config_policy(config: Dict[str, Any]) -> Dict[str, Any]:
    # Keep cleanup tombstones, but never turn a retired alias back into pricing.
    retired = {name for name in (config.get("retire_models") or [])
               if not str(name).strip().lower().startswith("kling") or _is_retired_kling_model(name)}
    includes = config.get("include_models") or []
    retired.update(name for name in includes if _is_retired_kling_model(name))
    config["include_models"] = [name for name in includes if not _is_unsupported_kling_public_model(name)]
    for mapping in [config.get("model_description_overrides"), *[
        (config.get("pricing") or {}).get(key) for key in (
            "model_price_overrides", "model_price_by_group_overrides", "model_ratio_overrides", "price_markup_ratio_overrides")]]:
        if isinstance(mapping, dict):
            for name in list(mapping):
                if _is_unsupported_kling_public_model(name):
                    if _is_retired_kling_model(name):
                        retired.add(name)
                    del mapping[name]
    config["retire_models"] = sorted(retired)
    config["model_description_overrides"] = {
        name: normalize_public_description(description)
        for name, description in (config.get("model_description_overrides") or {}).items()
    }
    return config


def parse_litellm_fallbacks(
    config_path: Path,
    exclude_prefixes: Sequence[str],
    exclude_models: Optional[Sequence[str]] = None,
    include_models: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    data = load_yaml(config_path)
    model_list_names: Dict[str, str] = {}
    for row in data.get("model_list", []) or []:
        if not isinstance(row, dict):
            continue
        model_name = str(row.get("model_name") or "").strip()
        if model_name:
            public_name = sd_public_model_name(model_name)
            model_list_names.setdefault(public_name.lower(), public_name)

    router_settings = data.get("router_settings") or {}
    raw_fallbacks = router_settings.get("fallbacks") or []
    if not isinstance(raw_fallbacks, list):
        raise ValueError("router_settings.fallbacks must be a list")

    fallback_map: Dict[str, List[str]] = {}
    for item in raw_fallbacks:
        if not isinstance(item, dict):
            continue
        for key, value in item.items():
            if not isinstance(key, str):
                continue
            if isinstance(value, list):
                public_key = sd_public_model_name(key.strip())
                targets = [sd_public_model_name(str(v).strip()) for v in value if str(v).strip()]
                # LiteLLM retains hidden legacy fallback keys because fallback
                # dispatch can use the original request name. They are aliases
                # of the public identity, not extra catalog models. An explicit
                # canonical route owns its public discovery/price lookup path.
                if public_key == key.strip():
                    fallback_map[public_key] = targets
                else:
                    fallback_map.setdefault(public_key, targets)

    excludes = tuple(item.lower() for item in exclude_prefixes if item)
    exclude_model_set = {
        sd_public_model_name(str(item).strip()).lower()
        for item in (exclude_models or [])
        if str(item).strip()
    }
    include_model_names: List[str] = []
    for raw_name in include_models or []:
        requested = str(raw_name or "").strip()
        if not requested:
            continue
        actual = model_list_names.get(sd_public_model_name(requested).lower())
        if not actual and requested in DECEMBER_PRICES:
            # Direct video/image gateway channels do not require a LiteLLM route.
            actual = requested
        if not actual:
            continue
        if _is_unsupported_kling_public_model(actual) or actual.lower() in exclude_model_set:
            continue
        if any(actual.lower().startswith(prefix) for prefix in excludes):
            continue
        include_model_names.append(actual)
    for model_name in dedupe_keep_order(include_model_names):
        fallback_map.setdefault(model_name, [])

    all_keys = sorted(
        key for key in fallback_map.keys()
        if not _is_unsupported_kling_public_model(key)
        and key.lower() not in exclude_model_set
        and not any(key.lower().startswith(prefix) for prefix in excludes)
    )
    excluded_keys = sorted(
        key for key in fallback_map.keys()
        if _is_unsupported_kling_public_model(key) or key.lower() in exclude_model_set
        or any(key.lower().startswith(prefix) for prefix in excludes)
    )
    standard_models = sorted(
        key
        for key in all_keys
        if not key.endswith("-stable") and not key.endswith("-official")
    )
    all_keys_set = set(all_keys)
    stable_mapping = {
        model: f"{model}-stable"
        for model in standard_models
        if f"{model}-stable" in all_keys_set
    }
    official_mapping = {
        model: f"{model}-official"
        for model in standard_models
        if f"{model}-official" in all_keys_set
    }
    return {
        "fallback_map": fallback_map,
        "retired_kling_models": sorted({name for name in [*model_list_names.values(), *fallback_map] if _is_retired_kling_model(name)}),
        "all_fallback_keys": all_keys,
        "excluded_fallback_keys": excluded_keys,
        "standard_models": standard_models,
        "stable_mapping": stable_mapping,
        "official_mapping": official_mapping,
    }


def resolve_vendor(model_name: str, vendor_rules: Sequence[Dict[str, str]]) -> Optional[str]:
    lower_name = model_name.lower()
    if lower_name in {'kling-4.0', 'kling-4.0-1080p', 'kling-pre-4.5-480p', 'kling-pre-4.5-1080p'}:
        return 'Kling'
    if lower_name.startswith('pixverse-v7'):
        return 'PixVerse'
    if lower_name in TRIPO_MODELS:
        return TRIPO_MODELS[lower_name][0]
    if lower_name == 'mj-v8.2':
        return 'Midjourney'
    for rule in vendor_rules:
        prefix = (rule.get("prefix") or "").strip().lower()
        if prefix and lower_name.startswith(prefix):
            return rule.get("vendor")
    return None


class DatabaseError(RuntimeError):
    pass


class Database:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self.kind = self._detect_kind(dsn)
        self.conn = self._connect(dsn)

    @staticmethod
    def _detect_kind(dsn: str) -> str:
        lowered = dsn.lower()
        if lowered.startswith("sqlite:///") or lowered.startswith("sqlite://"):
            return "sqlite"
        if lowered.startswith("postgres://") or lowered.startswith("postgresql://"):
            return "postgres"
        if lowered.startswith("mysql://"):
            return "mysql"
        raise DatabaseError(
            "Unsupported database_url. Use sqlite://, sqlite:///, mysql://, postgres:// or postgresql://."
        )

    def _connect(self, dsn: str):
        if self.kind == "sqlite":
            sqlite_path = dsn.replace("sqlite:///", "", 1)
            if sqlite_path == dsn:
                sqlite_path = dsn.replace("sqlite://", "", 1)
            conn = sqlite3.connect(unquote(sqlite_path))
            conn.row_factory = sqlite3.Row
            return conn

        if self.kind == "mysql":
            try:
                import pymysql  # type: ignore
            except ImportError as exc:  # pragma: no cover
                raise DatabaseError(
                    "Missing dependency: PyMySQL. Install with `pip install -r requirements.txt`."
                ) from exc
            parsed = urlparse(dsn)
            return pymysql.connect(
                host=parsed.hostname or "127.0.0.1",
                port=parsed.port or 3306,
                user=unquote(parsed.username or ""),
                password=unquote(parsed.password or ""),
                database=(parsed.path or "").lstrip("/"),
                charset="utf8mb4",
                autocommit=False,
                cursorclass=pymysql.cursors.DictCursor,
            )

        try:
            import psycopg  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise DatabaseError(
                "Missing dependency: psycopg. Install with `pip install -r requirements.txt`."
            ) from exc
        conn = psycopg.connect(dsn, autocommit=False)
        conn.row_factory = psycopg.rows.dict_row
        return conn

    @property
    def placeholder(self) -> str:
        return "?" if self.kind == "sqlite" else "%s"

    def query_all(self, sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()
        cur.close()
        if self.kind == "sqlite":
            return [dict(row) for row in rows]
        return [dict(row) for row in rows]

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
        rows = self.query_all(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params: Sequence[Any] = ()) -> None:
        cur = self.conn.cursor()
        cur.execute(sql, tuple(params))
        cur.close()

    def executemany(self, sql: str, rows: Sequence[Sequence[Any]]) -> None:
        if not rows:
            return
        cur = self.conn.cursor()
        cur.executemany(sql, list(rows))
        cur.close()

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()

    def close(self) -> None:
        self.conn.close()


@dataclass
class ManagedChannel:
    id: int
    name: str
    group_name: str
    status: int
    base_url: str
    models: List[str]
    model_mapping: Dict[str, str]
    other_info: Dict[str, Any]
    raw_group: str
    priority: int
    weight: int
    tag: Optional[str]

def find_managed_channels(
    db: Database,
    base_urls: Sequence[str],
    managed_groups: Sequence[str],
) -> Tuple[List[ManagedChannel], List[str]]:
    sql = (
        "SELECT id, name, status, base_url, models, `group` AS group_name, model_mapping, other_info, priority, weight, tag FROM channels"
        if db.kind in ("sqlite", "mysql")
        else 'SELECT id, name, status, base_url, models, "group" AS group_name, model_mapping, other_info, priority, weight, tag FROM channels'
    )
    rows = db.query_all(sql)
    normalized_bases = [normalize_url(item) for item in base_urls if normalize_url(item)]
    issues: List[str] = []
    managed: List[ManagedChannel] = []

    for row in rows:
        channel_base = normalize_url(row.get("base_url"))
        if not channel_base:
            continue
        if normalized_bases and not any(channel_base == item or channel_base.startswith(item) for item in normalized_bases):
            continue

        raw_group = row.get("group_name") or ""
        normalized_groups = dedupe_keep_order(
            [GROUP_ALIAS_MAP.get(item, item) for item in split_csv(raw_group)]
        )
        normalized_raw_group = ",".join(normalized_groups)
        group_candidates = [item for item in normalized_groups if item in managed_groups]
        if not group_candidates:
            continue
        if len(group_candidates) > 1:
            issues.append(f"Channel {row['id']} ({row['name']}) matches multiple managed groups: {group_candidates}")
            continue

        try:
            other_info = parse_json_object(row.get("other_info"))
        except Exception as exc:
            issues.append(f"Channel {row['id']} ({row['name']}) has invalid other_info JSON: {exc}")
            other_info = {}

        try:
            model_mapping = parse_json_string_map(row.get("model_mapping"))
        except Exception as exc:
            issues.append(f"Channel {row['id']} ({row['name']}) has invalid model_mapping JSON: {exc}")
            model_mapping = {}

        managed.append(
            ManagedChannel(
                id=int(row["id"]),
                name=str(row["name"]),
                group_name=group_candidates[0],
                status=int(row.get("status") or 0),
                base_url=str(row.get("base_url") or ""),
                models=split_csv(row.get("models") or ""),
                model_mapping=model_mapping,
                other_info=other_info,
                raw_group=normalized_raw_group,
                priority=int(row.get("priority") or 0),
                weight=int(row.get("weight") or 0),
                tag=row.get("tag"),
            )
        )

    return managed, issues


def build_group_mapping(
    group_name: str,
    standard_models: Sequence[str],
    stable_mapping: Dict[str, str],
    official_mapping: Dict[str, str],
    supported_by_group: Optional[Dict[str, Sequence[str]]] = None,
) -> Dict[str, str]:
    supported = set((supported_by_group or {}).get(group_name, []))
    def _allow(model_name: str) -> bool:
        return not supported or model_name in supported
    if group_name == "stable":
        return {model: stable_mapping[model] for model in standard_models if model in stable_mapping and _allow(model)}
    if group_name == "official":
        return {model: official_mapping[model] for model in standard_models if model in official_mapping and _allow(model)}
    return {}


def strip_managed_metadata(other_info: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str], List[str]]:
    root = copy.deepcopy(other_info)
    importer_meta = root.get(IMPORTER_NAMESPACE)
    managed_models: List[str] = []
    managed_mapping_keys: List[str] = []
    if isinstance(importer_meta, dict):
        managed_models = [str(item) for item in importer_meta.get("managed_models", [])]
        managed_mapping_keys = [str(item) for item in importer_meta.get("managed_mapping_keys", [])]
    return root, managed_models, managed_mapping_keys


def _retired_channel_associations(models: Sequence[str], mapping: Dict[str, Any], other_info: Dict[str, Any], retired_models: Sequence[str]) -> Dict[str, Any]:
    """Remove exact public names, preserving aliases and all unrelated values."""
    retired = set(retired_models)
    other = copy.deepcopy(other_info)
    managed = other.get(IMPORTER_NAMESPACE)
    if isinstance(managed, dict):
        for field in ("managed_models", "managed_mapping_keys"):
            if isinstance(managed.get(field), list):
                managed[field] = [name for name in managed[field] if name not in retired]
    return {"models": [name for name in models if name not in retired],
            "model_mapping": {name: value for name, value in mapping.items() if name not in retired},
            "other_info": other}


def build_channel_changes(
    channel: ManagedChannel,
    standard_models: Sequence[str],
    group_mapping: Dict[str, str],
    source_litellm_config: str,
    force_remove_models: Optional[Sequence[str]] = None,
    channel_model_sync_mode: str = "initialize_empty",
    retire_models: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    sync_mode = str(channel_model_sync_mode or "initialize_empty").strip().lower()
    if sync_mode not in {"initialize_empty", "full"}:
        sync_mode = "initialize_empty"

    has_existing_association = bool(channel.models or channel.model_mapping)
    retirement_only = bool(retire_models) and not standard_models and not group_mapping
    if sync_mode == "initialize_empty" and (has_existing_association or retirement_only):
        before = {"models": channel.models, "model_mapping": channel.model_mapping, "other_info": channel.other_info}
        after = _retired_channel_associations(channel.models, channel.model_mapping, channel.other_info, retire_models or [])
        change = {
            "channel_id": channel.id,
            "channel_name": channel.name,
            "group": channel.group_name,
            "base_url": channel.base_url,
            "changed": before != after,
            "before_name": channel.name,
            "after_name": channel.name,
            "before_raw_group": channel.raw_group,
            "after_raw_group": channel.raw_group,
            "before": before,
            "after": after,
            "metadata": {
                "status": channel.status,
                "priority": channel.priority,
                "weight": channel.weight,
                "tag": channel.tag,
                "raw_group": channel.raw_group,
                "channel_model_sync_mode": sync_mode,
                "association_preserved": True,
            },
        }
        if change["changed"]:
            change["remove_only"] = True
            change["retire_models"] = sorted(set(retire_models or []))
        return change

    other_info, old_managed_models, old_managed_mapping_keys = strip_managed_metadata(channel.other_info)
    remove_set = set(force_remove_models or [])
    unmanaged_models = [item for item in channel.models if item not in old_managed_models and item not in remove_set]
    final_models = dedupe_keep_order([*unmanaged_models, *standard_models])
    unmanaged_mapping = {
        key: value
        for key, value in channel.model_mapping.items()
        if key not in old_managed_mapping_keys and key not in remove_set
    }
    final_mapping = {**unmanaged_mapping, **group_mapping}
    other_info[IMPORTER_NAMESPACE] = {
        "version": 1,
        "managed_models": list(standard_models),
        "managed_mapping_keys": sorted(group_mapping.keys()),
        "group": channel.group_name,
        "source_litellm_config": source_litellm_config,
        "updated_at": now_iso(),
    }
    target_name = CHANNEL_NAME_BY_GROUP.get(channel.group_name, channel.name)
    changed = (
        channel.models != final_models
        or channel.model_mapping != final_mapping
        or channel.other_info != other_info
        or channel.name != target_name
        or (channel.raw_group != channel.group_name)
    )
    return {
        "channel_id": channel.id,
        "channel_name": channel.name,
        "group": channel.group_name,
        "base_url": channel.base_url,
        "changed": changed,
        "before_name": channel.name,
        "after_name": target_name,
        "before_raw_group": channel.raw_group,
        "after_raw_group": channel.group_name,
        "before": {"models": channel.models, "model_mapping": channel.model_mapping, "other_info": channel.other_info},
        "after": {"models": final_models, "model_mapping": final_mapping, "other_info": other_info},
        "metadata": {
            "status": channel.status,
            "priority": channel.priority,
            "weight": channel.weight,
            "tag": channel.tag,
            "raw_group": channel.raw_group,
            "channel_model_sync_mode": sync_mode,
            "association_preserved": False,
        },
    }


def build_abilities(channel_change: Dict[str, Any]) -> List[Dict[str, Any]]:
    models = channel_change["after"]["models"]
    groups = split_csv(channel_change["metadata"]["raw_group"])
    enabled = 1 if int(channel_change["metadata"]["status"]) == 1 else 0
    priority = int(channel_change["metadata"]["priority"])
    weight = int(channel_change["metadata"]["weight"])
    tag = channel_change["metadata"]["tag"]
    rows: List[Dict[str, Any]] = []
    seen = set()
    for group_name in groups:
        for model_name in models:
            key = (group_name, model_name)
            if key in seen:
                continue
            seen.add(key)
            rows.append({"group": group_name, "model": model_name, "channel_id": channel_change["channel_id"], "enabled": enabled, "priority": priority, "weight": weight, "tag": tag})
    return rows


def _retirement_channel_changes(db: Database, retired_models: Sequence[str], planned_changes: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Retire public names on every channel without rebuilding other abilities."""
    if not retired_models:
        return []
    group_ident = quote_ident(db.kind, "group")
    rows = db.query_all(f"SELECT id, name, status, base_url, models, {group_ident} AS group_name, model_mapping, other_info, priority, weight, tag FROM channels")
    planned = {change["channel_id"]: change for change in planned_changes if change["changed"]}
    changes = []
    for row in rows:
        projected = planned.get(int(row["id"]))
        if not projected and not any(model in str(row.get(field) or "") for model in retired_models for field in ("models", "model_mapping", "other_info")):
            continue
        before = projected["after"] if projected else {
            "models": split_csv(row.get("models")), "model_mapping": parse_json_object(row.get("model_mapping")),
            "other_info": parse_json_object(row.get("other_info")),
        }
        channel = ManagedChannel(id=int(row["id"]), name=str(row["name"]), group_name=str(row["group_name"]),
            status=int(row["status"]), base_url=str(row.get("base_url") or ""), models=before["models"],
            model_mapping=before["model_mapping"], other_info=before["other_info"], raw_group=str(row["group_name"]),
            priority=int(row.get("priority") or 0), weight=int(row.get("weight") or 0), tag=row.get("tag"))
        change = build_channel_changes(channel, [], {}, "", retire_models=retired_models)
        if change["changed"]:
            change["abilities_after"] = []
            change["before_raw_associations"] = {
                "models": ",".join(before["models"]) if projected else row.get("models") or "",
                "model_mapping": json_dumps(before["model_mapping"]) if projected and not projected.get("append_only") else row.get("model_mapping") or "",
                "other_info": json_dumps(before["other_info"]) if projected and not projected.get("append_only") else row.get("other_info") or "",
            }
            changes.append(change)
    return changes


def _apply_retirement_channel_change(db: Database, change: Dict[str, Any]) -> None:
    lock = " FOR UPDATE" if db.kind in ("postgres", "mysql") else ""
    row = db.query_one(f"SELECT id, models, model_mapping, other_info FROM channels WHERE id = {db.placeholder}{lock}", [change["channel_id"]])
    if row is None:
        raise ValueError("Retirement channel disappeared; rebuild and review the plan")
    after = _retired_channel_associations(split_csv(row.get("models")), parse_json_object(row.get("model_mapping")),
        parse_json_object(row.get("other_info")), change["retire_models"])
    db.execute(f"UPDATE channels SET models = {db.placeholder}, model_mapping = {db.placeholder}, other_info = {db.placeholder} WHERE id = {db.placeholder}",
        [",".join(after["models"]), json_dumps(after["model_mapping"]) if after["model_mapping"] else "", json_dumps(after["other_info"]), change["channel_id"]])


def _vendor_brand(name: str) -> str:
    normalized = re.sub(r"[\s()（）]+", "", str(name or "").casefold())
    return "kling" if normalized in {"kling", "klingai", "kling可灵", "可灵"} else normalized


def _model_vendor_names(
    standard_models: Sequence[str],
    vendor_rules: Sequence[Dict[str, str]],
    existing_vendors: Sequence[Dict[str, Any]],
    existing_models: Sequence[Dict[str, Any]],
) -> Dict[str, Optional[str]]:
    """Reuse known brand names and retain each existing same-brand binding."""
    vendors = {str(row["name"]): row for row in existing_vendors}
    by_id = {int(row["id"]): row for row in existing_vendors}
    models = {str(row["model_name"]): row for row in existing_models}
    binding_counts: Dict[int, int] = {}
    for name in standard_models:
        row = models.get(name) or {}
        vendor_id = row.get("vendor_id")
        if vendor_id is not None:
            binding_counts[int(vendor_id)] = binding_counts.get(int(vendor_id), 0) + 1
    names: Dict[str, Optional[str]] = {}
    for model_name in standard_models:
        desired = resolve_vendor(model_name, vendor_rules)
        # Explicitly approved consolidation; keep all unrelated brand bindings.
        if model_name.lower() in {'kling-4.0', 'kling-4.0-1080p', 'kling-pre-4.5-480p', 'kling-pre-4.5-1080p'}:
            names[model_name] = 'Kling'
            continue
        if not desired:
            names[model_name] = desired
            continue
        current_id = (models.get(model_name) or {}).get("vendor_id")
        current = by_id.get(int(current_id)) if current_id is not None else None
        if current and _vendor_brand(current["name"]) == _vendor_brand(desired):
            names[model_name] = str(current["name"])
            continue
        if desired in vendors:
            names[model_name] = desired
            continue
        aliases = [row for row in existing_vendors if _vendor_brand(row["name"]) == _vendor_brand(desired)]
        if aliases:
            preferred = min(aliases, key=lambda row: (
                not bool(row.get("status", 1)), -binding_counts.get(int(row["id"]), 0), int(row["id"])))
            names[model_name] = str(preferred["name"])
        else:
            names[model_name] = desired
    return names


def ensure_vendor_plan(db: Database, standard_models: Sequence[str], vendor_rules: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    existing_vendors = db.query_all("SELECT id, name, description, icon, status, created_time, updated_time FROM vendors WHERE deleted_at IS NULL")
    vendor_by_name = {str(item["name"]): item for item in existing_vendors}
    existing_models = db.query_all("SELECT model_name, vendor_id FROM models WHERE deleted_at IS NULL")
    model_vendors = _model_vendor_names(standard_models, vendor_rules, existing_vendors, existing_models)
    required_names = sorted({name for name in model_vendors.values() if name})
    creates: List[Dict[str, Any]] = []
    resolved_ids: Dict[str, Optional[int]] = {}
    for name in required_names:
        existing = vendor_by_name.get(name)
        if existing:
            resolved_ids[name] = int(existing["id"])
            continue
        creates.append({"name": name, "description": DEFAULT_VENDOR_DESCRIPTIONS.get(name, "Managed by LiteLLM fallback importer"), "icon": VENDOR_ICON_MAP.get(name, ""), "status": 1})
        resolved_ids[name] = None
    return {"existing": vendor_by_name, "creates": creates, "resolved_ids": resolved_ids}


def strip_description_prices(value: str) -> str:
    """Keep capabilities and billing policy; monetary prices belong in pricing fields."""
    text = value
    for before, after in {
        "以主流价格提供": "提供",
        "价格触底、效能封顶的全面模型": "兼顾生成质量与效率的视频模型",
        "在视频生成质量、速度、价格之间取得了卓越平衡": "兼顾视频生成质量与速度",
        "同时生成速度提升、价格更具竞争力": "同时提升生成速度",
        "效率与成本双重优化的体验": "更高效的创作体验",
        "质量高价格很低，性价比最高的选择": "生成质量高",
        "质量超高，价格也超高，使用需注意": "侧重高质量生成",
        "独立计价模型": "独立模型",
    }.items():
        text = text.replace(before, after)
    monetary = re.compile(
        r"[￥¥$€£]\s*\d|\d+(?:\.\d+)?\s*(?:钻石|美元|美金|人民币|元|USD\b|CNY\b|RMB\b)"
        r"|\d+(?:\.\d+)?\s*[/／]\s*(?:次|张|首|秒|s\b|百万\s*tokens?\b)"
        r"|售价|价格|定价|单价|性价比|优惠|折扣", re.I
    )
    # Decimal points, version numbers, dimensions and supported durations survive.
    parts = re.split(r"([，,；;。！？!?\n]+|(?<!\d)\.(?!\d))", text)
    kept = []
    for index in range(0, len(parts), 2):
        clause = parts[index]
        separator = parts[index + 1] if index + 1 < len(parts) else ""
        if monetary.search(clause):
            if kept and any(mark in separator for mark in "。.!?！？"):
                kept[-1] = kept[-1].rstrip("，,；;。.!?！？ \n") + separator
            continue
        kept.append(clause + separator)
    return "".join(kept).strip("，,；; \n")


def normalize_public_description(value: Any) -> str:
    """Normalize public display text without changing identifiers or actual tariffs."""
    text = str(value or "")
    text = re.sub(r"(?<![A-Za-z0-9_/-])Seedream(?![A-Za-z])", "Sdream", text, flags=re.I)
    text = re.sub(r"(?<![A-Za-z0-9_/-])Seedance(?![A-Za-z])", "Sd", text, flags=re.I)
    text = re.sub(r"(?<![A-Za-z0-9_/-])Seed[ -]*(Audio|Music|Edit)(?![A-Za-z])",
                  lambda match: "Sd " + match.group(1).title(), text, flags=re.I)
    # Capitalized standalone brand, distinct from a lower-case sampling seed.
    text = re.sub(r"(?<![A-Za-z0-9_/-])(?:Seed|SEED)(?![A-Za-z0-9_/-])", "Sd", text)
    if re.search(r"nano[\s-]*banana", text, flags=re.I):
        text = re.sub(r"文本生图和最多\s*\d+\s*张参考图", "文生图、图生图", text)
        text = re.sub(r"(?:最多|最高|至多|不超过)\s*\d+\s*张参考图", "参考图", text)
    return strip_description_prices(text)


def ensure_model_meta_plan(
    db: Database,
    standard_models: Sequence[str],
    vendor_rules: Sequence[Dict[str, str]],
    managed_tag: str,
    remove_prefixes: Sequence[str],
    source_descriptions: Optional[Dict[str, str]] = None,
    remove_models: Optional[Sequence[str]] = None,
    vendor_plan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    existing_models = db.query_all("SELECT id, model_name, description, icon, tags, vendor_id, endpoints, status, sync_official, created_time, updated_time, name_rule FROM models WHERE deleted_at IS NULL")
    model_by_name = {str(item["model_name"]): item for item in existing_models}
    actions: List[Dict[str, Any]] = []
    remove_prefixes_lower = tuple(prefix.lower() for prefix in remove_prefixes if prefix)
    remove_exact = set(remove_models or [])
    model_vendors = _model_vendor_names(standard_models, vendor_rules, list(vendor_plan["existing"].values()), existing_models) if vendor_plan is not None else {}
    for model_name in standard_models:
        if model_name in remove_exact:
            continue
        vendor_name = model_vendors.get(model_name, resolve_vendor(model_name, vendor_rules))
        inferred_tag = _infer_model_tag(model_name)
        inferred_icon = _infer_model_icon(model_name, vendor_name)
        inferred_endpoints = _endpoints_json_for_model(model_name, inferred_tag)
        existing = model_by_name.get(model_name)
        looked_up_desc = str((source_descriptions or {}).get(model_name) or "").strip()
        if reference_enabled(model_name, vendor_name) and inferred_tag == "视频":
            looked_up_desc = looked_up_desc or str((existing or {}).get("description") or "") or _infer_model_description(model_name, inferred_tag)
            if REFERENCE_DESCRIPTION not in looked_up_desc:
                looked_up_desc = looked_up_desc.rstrip() + "；" + REFERENCE_DESCRIPTION + "。"
        
        if existing:
            current_desc = str(existing.get("description") or "")
            final_desc = enrich_video_description(model_name, normalize_public_description(looked_up_desc or current_desc))
            tags = _sanitize_tags(str(existing.get("tags") or ""), inferred_tag)
            actions.append(
                {
                    "action": "update",
                    "model_name": model_name,
                    "id": int(existing["id"]),
                    "before": {
                        "vendor_id": existing.get("vendor_id"),
                        "icon": existing.get("icon") or "",
                        "tags": existing.get("tags") or "",
                        "description": current_desc,
                        "endpoints": existing.get("endpoints") or "",
                    },
                    "after": {
                        "vendor_name": vendor_name,
                        "icon": inferred_icon,
                        "tags": tags,
                        "description": final_desc,
                        "endpoints": inferred_endpoints,
                    },
                }
            )
            continue
        
        # New model insertion
        final_desc = enrich_video_description(model_name, normalize_public_description(looked_up_desc))
        actions.append(
            {
                "action": "insert",
                "model_name": model_name,
                "after": {
                    "description": final_desc,
                    "icon": inferred_icon,
                    "tags": inferred_tag,
                    "vendor_name": vendor_name,
                    "endpoints": inferred_endpoints,
                    "status": 1,
                    "sync_official": 0,
                    "name_rule": 0,
                },
            }
        )
    for model_name, existing in model_by_name.items():
        if model_name in remove_exact or any(model_name.lower().startswith(prefix) for prefix in remove_prefixes_lower):
            actions.append(
                {
                    "action": "delete",
                    "model_name": model_name,
                    "id": int(existing["id"]),
                    "before": copy.deepcopy(existing),
                }
            )
    return {"actions": actions}


def get_option(db: Database, key: str) -> Optional[str]:
    row = db.query_one(f"SELECT key, value FROM options WHERE key = {db.placeholder}", [key])
    return None if row is None else str(row["value"])


def _discover_retired_kling_models(db: Database) -> List[str]:
    """Inspect model-name slots only, never upstream targets or task/history text."""
    names: set[str] = set()
    for row in db.query_all("SELECT model_name FROM models WHERE deleted_at IS NULL"):
        names.add(str(row.get("model_name") or ""))
    for row in db.query_all("SELECT DISTINCT model FROM abilities"):
        names.add(str(row.get("model") or ""))
    for row in db.query_all("SELECT models, model_mapping, other_info FROM channels"):
        names.update(split_csv(row.get("models")))
        names.update(parse_json_object(row.get("model_mapping")))
        managed = parse_json_object(row.get("other_info")).get(IMPORTER_NAMESPACE)
        if isinstance(managed, dict):
            for field in ("managed_models", "managed_mapping_keys"):
                if isinstance(managed.get(field), list):
                    names.update(name for name in managed[field] if isinstance(name, str))
    for option in ("ModelPrice", "ModelRatio", "ModelPriceByGroup", "CompletionRatio", "CacheRatio", "CreateCacheRatio"):
        values = json.loads(get_option(db, option) or "{}")
        if not isinstance(values, dict):
            raise ValueError(f"options.{option} is not a JSON object")
        names.update(values)
    return sorted(name for name in names if _is_retired_kling_model(name))


def _discover_lookup_inputs(path: Path) -> List[Path]:
    if path.is_file():
        return [path]
    if not path.exists():
        return []
    files = sorted([item for item in path.glob("*.json") if item.is_file()])
    preferred = [item for item in files if "api" in item.stem.lower()]
    return preferred if preferred else files


def _load_lookup_class(lookup_script: Path):
    spec = importlib.util.spec_from_file_location("pricing_lookup_module", str(lookup_script))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load pricing lookup script: {lookup_script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "PricingLookup"):
        raise RuntimeError("pricing_lookup.py must expose PricingLookup class")
    return module.PricingLookup


def _split_provider_model_name(model_name: str) -> Tuple[str, str]:
    if "/" not in model_name:
        return "", model_name
    provider, key = model_name.split("/", 1)
    return provider.strip().lower(), key.strip()


def _pick_price_from_match(match: Dict[str, Any]) -> Optional[float]:
    rules = match.get("rules") or []
    if not rules:
        return None
    rule = rules[0]
    pricing_cny = rule.get("pricing_cny") or {}
    if isinstance(pricing_cny, dict):
        resolution_prices = pricing_cny.get("resolution_prices") or {}
        if isinstance(resolution_prices, dict) and resolution_prices:
            candidates: List[float] = []
            for _, price_raw in resolution_prices.items():
                if isinstance(price_raw, (int, float)):
                    candidates.append(float(price_raw))
            if candidates:
                return min(candidates)
        duration_prices = pricing_cny.get("duration_prices") or {}
        if isinstance(duration_prices, dict) and duration_prices:
            per_second_candidates: List[float] = []
            for seconds_raw, price_raw in duration_prices.items():
                try:
                    seconds_val = float(str(seconds_raw))
                except ValueError:
                    continue
                if seconds_val <= 0:
                    continue
                if isinstance(price_raw, (int, float)):
                    per_second_candidates.append(float(price_raw) / seconds_val)
            if per_second_candidates:
                return min(per_second_candidates)
        price_val = pricing_cny.get("price")
        if isinstance(price_val, (int, float)):
            return float(price_val)
    for field in ("final_cny", "final_units", "base_units"):
        value = rule.get(field)
        if isinstance(value, (int, float)):
            return float(value)
    return None


def _infer_billing_mode_from_match(match: Dict[str, Any]) -> str:
    rules = match.get("rules") or []
    if not rules:
        return "per_call"
    rule = rules[0] if isinstance(rules[0], dict) else {}
    pricing_cny = rule.get("pricing_cny") if isinstance(rule, dict) else {}
    if isinstance(pricing_cny, dict) and isinstance(pricing_cny.get("resolution_prices"), dict) and pricing_cny.get("resolution_prices"):
        return "per_call"
    if isinstance(pricing_cny, dict) and isinstance(pricing_cny.get("duration_prices"), dict) and pricing_cny.get("duration_prices"):
        return "per_second"
    for field in ("mode", "charge_kind"):
        raw = str(rule.get(field) or "").strip().lower()
        if raw in ("ratio", "per_token"):
            return "per_token"
        if raw == "resolution":
            return "per_call"
        if raw in ("duration", "per_second"):
            return "per_second"
        if raw in ("flat", "fixed", "per_call", "per_call"):
            units = str(rule.get("units") or "").strip().lower()
            if units in ("second", "seconds", "s"):
                return "per_second"
            return "per_call"
    return "per_call"


def _infer_model_tag(model_name: str) -> str:
    name = model_name.lower()
    if name in TRIPO_MODELS:
        return '3D'
    if name in DECEMBER_PRICES:
        return '视频' if name in DECEMBER_VIDEO_PRICES else '绘画'
    if name in {"magi-2-1080p", "magi-2.5-1080p"}:
        return "视频"
    if name.startswith("minimax-h3") or name == "hailuo-2.3":
        return "视频"
    if name in {"gemini-omni", "omni-flash-1.2"}:
        return "视频"
    if name.startswith(("sd-2-0", "sd-2-5")):
        return "视频"
    if name == "gemini-3-flash-preview":
        return "对话"
    if name.startswith("doubao-seedream"):
        return "绘画"
    if (
        name.startswith("kling-image")
        or name.startswith("kling-omni-image")
        or name.startswith("kolors-virtual-try-on")
    ):
        return "绘画"
    if name.startswith(("happyhorse", "vidu")) or any(token in name for token in ("sora", "veo", "seedance", "jimeng", "video", "wan", "kling")):
        return "视频"
    if any(token in name for token in ("music", "suno", "udio", "song")):
        return "音乐"
    if any(token in name for token in ("tts", "asr", "whisper", "audio")):
        return "音频"
    if any(token in name for token in ("image", "imagen", "flux", "dall", "nano-banana", "drawing", "seedream")):
        return "绘画"
    return "对话"


def _infer_model_description(model_name: str, tag: str) -> str:
    name = model_name.lower()
    if name in DECEMBER_DESCRIPTIONS:
        return DECEMBER_DESCRIPTIONS[name]
    if tag == "视频":
        return "视频生成模型；参数要点：prompt、image_url/input_reference、seconds(duration)、size(aspect_ratio)、model。"
    if tag == "绘画":
        if name.startswith("doubao-seedream") or name.startswith("nano-banana"):
            return "图像生成模型；按分辨率阶梯固定按次计费，当前仅支持图片生成接口。参数要点：prompt、size、quality、n、model。"
        return "图像生成模型；参数要点：prompt、size、quality、n、model。"
    if tag == "音频":
        return "音频处理模型；参数要点：input/audio、format、voice/language、model。"
    if tag == "音乐":
        return "音乐生成模型；参数要点：prompt、duration、style、seed、model。"
    return "对话推理模型；参数要点：messages、temperature、top_p、max_tokens、model。"


def _should_refresh_existing_description(model_name: str, inferred_tag: str, current_desc: str) -> bool:
    name = model_name.lower()
    desc = str(current_desc or "").strip()
    if not desc:
        return True
    if name.startswith("doubao-seedream"):
        return ("图像" not in desc) or ("对话" in desc)
    if inferred_tag == "绘画":
        return "对话" in desc and "图像" not in desc
    if inferred_tag == "视频":
        return "对话" in desc and "视频" not in desc
    return False


def _infer_model_icon(model_name: str, vendor_name: Optional[str]) -> str:
    name = model_name.lower()
    if name.startswith("happyhorse"):
        return "HappyHorse.Color"
    if name.startswith("happywan"):
        return "Qwen.Color"
    if name.startswith("vidu"):
        return "Vidu"
    if vendor_name and vendor_name in VENDOR_ICON_MAP:
        return VENDOR_ICON_MAP[vendor_name]
    if name.startswith("sora"):
        return "OpenAI.Color"
    if name.startswith("veo") or name.startswith("gemini") or name.startswith("nano-banana"):
        return "Gemini.Color"
    if (
        name.startswith("doubao-seedance")
        or name.startswith("doubao-seedream")
        or name.startswith(("sd-2-0", "sd-2-5"))
    ):
        return "Doubao.Color"
    if name.startswith("grok"):
        return "XAI.Color"
    if name.startswith("kling"):
        return "Kling.Color"
    return "Layers"


def _sanitize_tags(raw_tags: str, inferred_tag: str) -> str:
    existing = [item for item in split_csv(raw_tags) if item in ALLOWED_MODEL_TAGS]
    if inferred_tag in ALLOWED_MODEL_TAGS:
        return inferred_tag
    if existing:
        return existing[0]
    return "对话"


def _endpoints_json_for_model(model_name: str, tag: str) -> str:
    name = model_name.lower()
    if name in TRIPO_MODELS:
        return json.dumps(tripo_endpoints(name), ensure_ascii=False)
    endpoints: Dict[str, Dict[str, str]] = {}

    if tag == "视频":
        endpoints["openai-video"] = {"path": "/v1/videos", "method": "POST"}
        if (
            "seedance" in name
            or name in DECEMBER_VIDEO_PRICES
            or name.startswith(("sd-2-0", "sd-2-5"))
            or name.startswith("wan-3.0")
            or name in {"gemini-omni", "omni-flash-1.2"}
            or name == "muse-video"
            or name in {"magi-2-1080p", "magi-2.5-1080p"}
            or name.startswith("happyhorse-1.1")
            or name in {"happywan", "happywan-480p", "happywan-1080p"}
            or name.startswith("minimax-h3")
            or name == "hailuo-2.3"
            or name in {"kling-4.0", "kling-4.0-1080p"}
            or name in {"vidu-q4", "vidu-q4-540p"}
        ):
            endpoints["seedance-ark"] = {
                "path": "/api/v3/contents/generations/tasks",
                "method": "POST",
            }
        if name in {"kling-4.0", "kling-4.0-1080p"}:
            # Native routes share the base model path; settings.resolution
            # selects 720p or 1080p instead of changing the route suffix.
            for operation in ("omni-video", "image-to-video", "text-to-video"):
                endpoints[f"kling-{operation}"] = {
                    "path": f"/{operation}/kling-4.0",
                    "method": "POST",
                }
        if name in {'kling-pre-4.5-480p', 'kling-pre-4.5-1080p'}:
            for operation in ('image-to-video', 'text-to-video'):
                # Pricing exposes one global type-to-path map. A distinct type
                # prevents preview routes from overwriting Kling 4.0 links.
                endpoints[f'kling-pre-4.5-{operation}'] = {
                    'path': f'/{operation}/kling-pre-4.5', 'method': 'POST',
                }
        if name.startswith("happyhorse") or name.startswith("wan-3.0") or name in {"happywan", "happywan-480p", "happywan-1080p"}:
            endpoints["happyhorse-aliyun"] = {
                "path": "/api/v1/services/aigc/video-generation/video-synthesis",
                "method": "POST",
            }
        if name.startswith("vidu"):
            if name not in {"vidu-q4", "vidu-q4-540p"}:
                endpoints["vidu-text2video"] = {
                    "path": "/ent/v2/text2video",
                    "method": "POST",
                }
            endpoints["vidu-img2video"] = {
                "path": "/ent/v2/img2video",
                "method": "POST",
            }
            if name not in {"vidu-q4", "vidu-q4-540p"}:
                endpoints["vidu-start-end2video"] = {
                    "path": "/ent/v2/start-end2video",
                    "method": "POST",
                }
            if name in {"vidu-q4", "vidu-q4-540p"}:
                endpoints["vidu-reference2video"] = {
                    "path": "/ent/v2/reference2video",
                    "method": "POST",
                }
        return json_dumps(endpoints)

    if tag == "绘画":
        endpoints["image-generation"] = {"path": "/v1/images/generations", "method": "POST"}
        if name.startswith(("doubao-seedream", "seedream-")):
            return json_dumps(endpoints)
        endpoints["image-edit"] = {"path": "/v1/images/edits", "method": "POST"}
        # Image-capable models can also be invoked through Responses style workflows.
        endpoints["openai-response"] = {"path": "/v1/responses", "method": "POST"}
        if ("nano-banana" in name or "gemini" in name) and name not in _BANANA_IMAGE_PUBLIC_PRICES:
            endpoints["gemini"] = {"path": "/v1beta/models/{model}:generateContent", "method": "POST"}
        return json_dumps(endpoints)

    if name == "sd-music-1.0-preview":
        return json_dumps({"suno-music": {"path": "/suno/submit/music", "method": "POST"}})

    if tag in ("音频", "音乐"):
        endpoints["openai"] = {"path": "/v1/audio/speech", "method": "POST"}
        return json_dumps(endpoints)

    if name.startswith("claude"):
        endpoints["anthropic"] = {"path": "/v1/messages", "method": "POST"}
        endpoints["openai"] = {"path": "/v1/chat/completions", "method": "POST"}
        return json_dumps(endpoints)

    endpoints["openai"] = {"path": "/v1/chat/completions", "method": "POST"}
    endpoints["openai-response"] = {"path": "/v1/responses", "method": "POST"}
    if "gemini" in name:
        endpoints["gemini"] = {"path": "/v1beta/models/{model}:generateContent", "method": "POST"}
    return json_dumps(endpoints)


def _price_unit_by_mode(mode: str) -> str:
    return "/秒" if mode == "per_second" else "/次"


def _billing_mode_label(mode: str) -> str:
    return "按秒" if mode == "per_second" else "固定按次"


def _select_match_by_provider(matches: Sequence[Dict[str, Any]], provider: str) -> Optional[Dict[str, Any]]:
    provider_l = provider.lower()
    if not matches:
        return None
    if not provider_l:
        return matches[0]
    for item in matches:
        source_channel = str(item.get("source_channel") or "").lower()
        source_kind = str(item.get("source_kind") or "").lower()
        model_name = str(item.get("model") or "").lower()
        if source_channel == provider_l or source_kind == provider_l or model_name.startswith(provider_l + "/"):
            return item
    return None


def _match_provider_key(item: Dict[str, Any]) -> str:
    source_channel = str(item.get("source_channel") or "").strip().lower()
    if source_channel:
        return source_channel
    source_kind = str(item.get("source_kind") or "").strip().lower()
    if source_kind:
        return source_kind
    model_name = str(item.get("model") or "").strip().lower()
    if "/" in model_name:
        return model_name.split("/", 1)[0]
    return ""


def _resolve_source_rule(pricing_config: Dict[str, Any], model_alias: str, group_name: str = "") -> Dict[str, Any]:
    rules = pricing_config.get("lookup_source_priority_rules") or []
    if not isinstance(rules, list):
        return {"providers": [], "exclusive": False, "skip": False}
    alias_l = sd_public_model_name(model_alias).lower()
    group_l = str(group_name or "").strip().lower()
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        rule_group = str(rule.get("group") or "").strip().lower()
        if rule_group and rule_group != group_l:
            continue
        exact_match = sd_public_model_name(str(rule.get("match") or "").strip()).lower()
        if exact_match:
            if alias_l != exact_match:
                continue
        else:
            prefix = sd_public_model_name(str(rule.get("prefix") or "").strip()).lower()
            if prefix == "doubao-seedance-" and alias_l.startswith("sd-2-0"):
                prefix = "sd-2-0"
            if prefix and not alias_l.startswith(prefix):
                continue
        prefix = str(rule.get("prefix") or "").strip().lower()
        providers = rule.get("providers") or []
        if isinstance(providers, list):
            return {
                "providers": [str(item).strip().lower() for item in providers if str(item).strip()],
                "exclusive": bool(rule.get("exclusive", False)),
                "skip": bool(rule.get("skip", False)),
            }
    return {"providers": [], "exclusive": False, "skip": False}


def _select_match_with_priority(
    matches: Sequence[Dict[str, Any]],
    provider: str,
    provider_priorities: Optional[Sequence[str]] = None,
    exclusive: bool = False,
) -> Optional[Dict[str, Any]]:
    if not matches:
        return None
    priorities = [str(item).strip().lower() for item in (provider_priorities or []) if str(item).strip()]
    filtered_matches = list(matches)
    if priorities and exclusive:
        filtered_matches = [item for item in matches if _match_provider_key(item) in priorities]
        if not filtered_matches:
            return None
    if priorities:
        indexed = []
        for item in filtered_matches:
            key = _match_provider_key(item)
            rank = priorities.index(key) if key in priorities else len(priorities)
            indexed.append((rank, item))
        indexed.sort(key=lambda x: x[0])
        chosen = indexed[0][1]
        if indexed[0][0] < len(priorities):
            return chosen
    return _select_match_by_provider(filtered_matches, provider=provider) or filtered_matches[0]


def _lookup_price_for_alias(
    lookup: Any,
    model_alias: str,
    litellm_model_name: str,
    group_request: str,
    extra_aliases: Optional[Sequence[str]] = None,
    provider_priorities: Optional[Sequence[str]] = None,
    exclusive: bool = False,
) -> Optional[float]:
    provider, model_key = _split_provider_model_name(litellm_model_name)
    candidates = [model_key]
    if model_key.startswith("sora2-"):
        candidates.append(model_key.replace("sora2-", "sora-2-", 1))
    if model_key.startswith("sora-2-"):
        candidates.append(model_key.replace("sora-2-", "sora2-", 1))
    if model_alias not in candidates:
        candidates.append(model_alias)
    for alias_name in (extra_aliases or []):
        if alias_name:
            candidates.append(str(alias_name))

    priorities = [str(item).strip().lower() for item in (provider_priorities or []) if str(item).strip()]
    priced_candidates: List[Tuple[int, float]] = []
    for exact in (True, False):
        for candidate in dedupe_keep_order(candidates):
            result = lookup.find_model(candidate, group=group_request, exact=exact)
            matches = result.get("matches") or []
            if priorities and exclusive:
                matches = [match for match in matches if _match_provider_key(match) in priorities]
            for match in matches:
                price = _pick_price_from_match(match)
                if price is None:
                    continue
                provider_key = _match_provider_key(match)
                if priorities:
                    rank = priorities.index(provider_key) if provider_key in priorities else len(priorities)
                else:
                    rank = 0 if provider_key == provider else 1
                priced_candidates.append((rank, price))
    if not priced_candidates:
        return None
    priced_candidates.sort(key=lambda x: x[0])
    return priced_candidates[0][1]


def _lookup_price_detail_for_alias(
    lookup: Any,
    model_alias: str,
    litellm_model_name: str,
    group_request: str,
    extra_aliases: Optional[Sequence[str]] = None,
    provider_priorities: Optional[Sequence[str]] = None,
    exclusive: bool = False,
) -> Optional[Dict[str, Any]]:
    provider, model_key = _split_provider_model_name(litellm_model_name)
    candidates = [model_key]
    if model_key.startswith("sora2-"):
        candidates.append(model_key.replace("sora2-", "sora-2-", 1))
    if model_key.startswith("sora-2-"):
        candidates.append(model_key.replace("sora-2-", "sora2-", 1))
    if model_alias not in candidates:
        candidates.append(model_alias)
    for alias_name in (extra_aliases or []):
        if alias_name:
            candidates.append(str(alias_name))

    priorities = [str(item).strip().lower() for item in (provider_priorities or []) if str(item).strip()]
    scored: List[Tuple[int, float, Dict[str, Any], str, bool]] = []
    for exact in (True, False):
        for candidate in dedupe_keep_order(candidates):
            result = lookup.find_model(candidate, group=group_request, exact=exact)
            matches = result.get("matches") or []
            if priorities and exclusive:
                matches = [match for match in matches if _match_provider_key(match) in priorities]
            for match in matches:
                price = _pick_price_from_match(match)
                if price is None:
                    continue
                provider_key = _match_provider_key(match)
                if priorities:
                    rank = priorities.index(provider_key) if provider_key in priorities else len(priorities)
                else:
                    rank = 0 if provider_key == provider else 1
                scored.append((rank, price, match, candidate, exact))
    if not scored:
        return None
    scored.sort(key=lambda x: x[0])
    rank, price, match, candidate, exact = scored[0]
    return {
        "price": float(price),
        "rank": rank,
        "query_model": candidate,
        "query_exact": bool(exact),
        "match": match,
        "source_channel": str(match.get("source_channel") or ""),
        "source_kind": str(match.get("source_kind") or ""),
        "upstream_model": str(litellm_model_name),
        "billing_mode": _infer_billing_mode_from_match(match),
    }


def _normalize_upstream_description(raw: Any) -> str:
    if raw is None:
        return ""
    text = html.unescape(str(raw)).replace("\r", "\n")
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(div|p|li|ul|ol|section|article|h[1-6])>", "\n", text)
    text = re.sub(r"(?i)<[^>]+>", " ", text)
    text = re.sub(r"(?i)\[([^\]]+)\]\((https?://[^\s)]+)\)", r"\1", text)
    text = re.sub(r"(?i)https?://[^\s]+", "", text)
    lines = []
    for line in text.split("\n"):
        compact = re.sub(r"\s+", " ", line).strip()
        if compact:
            lines.append(compact)
    return "\n".join(lines).strip()


def _extract_description_from_match(match: Dict[str, Any]) -> str:
    raw_model = match.get("raw_model")
    if not isinstance(raw_model, dict):
        return ""
    for key in ("description", "desc"):
        text = _normalize_upstream_description(raw_model.get(key))
        if text:
            return text
    return ""


def _lookup_description_for_alias(
    lookup: Any,
    model_alias: str,
    litellm_model_name: str,
    extra_aliases: Optional[Sequence[str]] = None,
    provider_priorities: Optional[Sequence[str]] = None,
    exclusive: bool = True,
) -> Optional[Dict[str, Any]]:
    provider, model_key = _split_provider_model_name(litellm_model_name)
    candidates = [model_key]
    if model_key.startswith("sora2-"):
        candidates.append(model_key.replace("sora2-", "sora-2-", 1))
    if model_key.startswith("sora-2-"):
        candidates.append(model_key.replace("sora-2-", "sora2-", 1))
    if model_alias not in candidates:
        candidates.append(model_alias)
    for alias_name in (extra_aliases or []):
        if alias_name:
            candidates.append(str(alias_name))

    priorities = [str(item).strip().lower() for item in (provider_priorities or []) if str(item).strip()]
    for exact in (True, False):
        for candidate in dedupe_keep_order(candidates):
            result = lookup.find_model(candidate, exact=exact)
            matches = result.get("matches") or []
            chosen = _select_match_with_priority(
                matches,
                provider=provider,
                provider_priorities=priorities,
                exclusive=exclusive,
            )
            if not chosen:
                continue
            description = _extract_description_from_match(chosen)
            if not description:
                continue
            return {
                "description": description,
                "query_model": candidate,
                "query_exact": bool(exact),
                "match": chosen,
                "source_channel": str(chosen.get("source_channel") or ""),
                "source_kind": str(chosen.get("source_kind") or ""),
                "upstream_model": str(litellm_model_name),
            }
    return None


def _find_provider_match_for_aliases(
    lookup: Any,
    candidates: Sequence[str],
    provider_key: str,
) -> Optional[Dict[str, Any]]:
    target_provider = str(provider_key or "").strip().lower()
    for exact in (True, False):
        for candidate in dedupe_keep_order(candidates):
            result = lookup.find_model(candidate, group=None, exact=exact)
            matches = result.get("matches") or []
            for match in matches:
                if _match_provider_key(match) == target_provider:
                    return match
    return None


_KLING_4_PRICE_PER_SECOND_CNY = {
    "kling-4.0": 0.4,
    "kling-4.0-1080p": 0.65,
}
_KLING_4_DEFAULT_CHANNEL_NAME = "LLM-default"

_MAGI_2_PRICES_CNY = {"magi-2-1080p": 0.5, "magi-2.5-1080p": 0.4}
_HAPPYWAN_PRICES_CNY = {"happywan-480p": 0.23, "happywan": 0.47, "happywan-1080p": 0.84}
_CANVAS_PUBLIC_MODELS = {'sd-2-5-4k', 'sd-2-5-flash', 'sd-2-5-flash-480p', 'happyhorse-1.1', 'happyhorse-1.1-1080p', 'wan-3.0-prime', 'wan-3.0-prime-1080p', 'seedream-5.0-flash', 'seedream-5.0-pro', 'seedream-5.5', 'sd-music-1.0-preview'}
_CANVAS_PUBLIC_MODELS |= set(_HAPPYWAN_PRICES_CNY) | {"sd-2-0-mini-480p"}
_SCOPED_PUBLIC_MODELS = {"omni-flash-1.2", "nano-banana-2.1", "nano-banana-2-lite", "nano-banana-3", "muse-spark"} | _CANVAS_PUBLIC_MODELS | set(_KLING_4_PRICE_PER_SECOND_CNY) | set(_MAGI_2_PRICES_CNY) | set(TARGET_PRICES)
_SCOPED_PUBLIC_MODELS |= set(DECEMBER_PRICES)
_MAGI_2_DESCRIPTION = "Magi-2 1080P 视频生成模型，支持文生、图生、首尾帧及多模态参考，生成 4～30 秒视频；支持 16:9、9:16、1:1、4:3、3:4、21:9，最多 10 图、5 视频、5 音频，共 20 份参考素材。视频和音频各自累计不超过 30 秒，单段 4～30 秒。支持 OpenAI 视频与 Ark 任务格式。"


def _build_magi_2_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    # Explicit final public CNY tariff. Shared persistence removes GroupRatio once.
    price = _MAGI_2_PRICES_CNY.get(str(model_name).strip().lower())
    if price is None:
        return {}
    return {"default": {"billing_mode": "per_second", "base_price": price,
                        "final_price": price, "ignore_other_ratios": True,
                        "source": f"manual ({model_name})",
                        "pricing_cny": {"mode": "per_second", "price": price}}}


def _build_happywan_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    # Operator-specified final CNY tariff; remove GroupRatio once at persistence.
    price = _HAPPYWAN_PRICES_CNY.get(str(model_name).strip().lower())
    if price is None:
        return {}
    return {"default": {"billing_mode": "per_second", "base_price": price,
                        "final_price": price, "ignore_other_ratios": True,
                        "source": f"manual ({model_name})",
                        "pricing_cny": {"mode": "per_second", "price": price}}}


_VIDU_Q4_PRICE_PER_SECOND_CNY = {
    "vidu-q4-540p": 0.25,
    "vidu-q4": 0.45,
}


def _build_vidu_q4_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    # Explicit final public CNY prices; the shared upstream markup must not
    # multiply them again. GroupRatio is removed later by build_billing_plan.
    price = _VIDU_Q4_PRICE_PER_SECOND_CNY.get(str(model_name).strip().lower())
    if price is None:
        return {}
    return {"default": {
        "billing_mode": "per_second", "base_price": price, "final_price": price,
        "source": f"manual ({model_name})",
        "pricing_cny": {"mode": "per_second", "price": price},
    }}


# Public diamond prices: the deployed custom currency exchange rate is 1.
# Keep these exact model names ahead of legacy Nano Banana supplier lookup.
_BANANA_IMAGE_PUBLIC_PRICES = {
    "nano-banana-2.1": 0.06,
    "nano-banana-2-lite": 0.05,
    "nano-banana-3": 0.08,
}
_GATEWAY_MODEL_DESCRIPTIONS = {
    **DECEMBER_DESCRIPTIONS,
    "nano-banana-2.1": "Nano Banana 2.1 图像生成与编辑，支持文本生图和最多 10 张参考图；支持 1K、2K。兼容 OpenAI 图片生成、编辑及 Responses 接口。",
    "nano-banana-2-lite": "Nano Banana 2 Lite 轻量图像生成与编辑，支持文本生图和最多 10 张参考图；支持 1K、2K。兼容 OpenAI 图片生成、编辑及 Responses 接口。",
    "nano-banana-3": "Nano Banana 3 图像生成与编辑，支持文本生图和最多 14 张参考图、多种宽高比及 low/medium/high Thinking level；支持 1K、2K。兼容 OpenAI 图片生成、编辑及 Responses 接口。",
    "muse-spark": "Muse Spark 是 Meta 的对话模型，支持文本对话、代码辅助、OpenAI Chat Completions 与 Responses 接口及流式输出；按 Token 计费。",
}


def _build_gateway_model_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    name = str(model_name).strip().lower()
    if name in DECEMBER_PRICES:
        return december_group_trace(name)
    if name == "muse-spark":
        return {"default": {
            "billing_mode": "per_token", "base_price": 0.6, "final_price": 0.6,
            "source": "manual (muse-spark)",
            "public_diamonds_per_million": {"input": 1.2, "output": 7.2, "cached_input": 0.12},
            "token_price_ratios": {"completion": 6.0, "cache": 0.1},
        }}
    price = _BANANA_IMAGE_PUBLIC_PRICES.get(name)
    if price is None:
        return {}
    return {"default": {
        "billing_mode": "per_call", "base_price": price, "final_price": price,
        "source": f"manual ({name})",
        "pricing_cny": {"mode": "resolution", "resolution_prices": {"1k": price, "2k": price}},
    }}


_MUSE_PUBLIC_PRICES_CNY = {
    "muse-video": ("per_second", 0.07),
    "muse-image": ("per_call", 0.04),
}
_MUSE_DESCRIPTIONS = {
    "muse-video": "Meta Muse 视频生成模型。画幅：16:9、9:16、1:1。输出时长：单视频 5/8/10 秒；多镜头总时长最高 30 秒。素材参考：文本、首尾帧、多张参考图，以及参考视频、音频和文件；媒体合计最多 10 份，单段参考视频最长 120 秒。",
    "muse-image": "Muse Image 是 Meta 的图像生成模型，支持快速、高质量的图像生成和编辑，支持灵活的图像尺寸和高保真图像输入。",
}


def _build_muse_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    # User-specified final public CNY tariffs, not upstream costs to mark up.
    tariff = _MUSE_PUBLIC_PRICES_CNY.get(str(model_name).strip().lower())
    if tariff is None:
        return {}
    mode, price = tariff
    return {"default": {"billing_mode": mode, "base_price": price, "final_price": price,
                        **({"ignore_other_ratios": True} if mode == "per_second" else {}),
                        "source": f"manual ({model_name})",
                        "pricing_cny": {"mode": mode, "price": price}}}


def _build_kling_4_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    # Explicit public CNY prices, like the configured Sora/Seedance overrides.
    # Kling 4 aliases have independent per-second prices, not legacy unit rows.
    price = _KLING_4_PRICE_PER_SECOND_CNY.get(str(model_name).strip().lower())
    if price is None:
        return {}
    return {
        "default": {
            "billing_mode": "per_second",
            "base_price": price,
            "final_price": price,
            "source": f"manual ({model_name})",
            "pricing_cny": {"mode": "per_second", "price": price},
        }
    }


_SORA_2_DEFAULT_PRICE_PER_SECOND_CNY = 0.15
_SORA_2_STABLE_PRICE_PER_SECOND_CNY = 0.1
_SORA_2_OFFICIAL_PRICE_PER_SECOND_CNY = 0.15
_SORA_2_PRO_PRICE_PER_SECOND_CNY = 0.8
# Explicit public per-call prices; build_billing_plan divides by GroupRatio before persistence.
_GPT_IMAGE_2_FIXED_PRICE_PER_CALL_CNY_BY_MODEL = {
    "gpt-image-2": 0.06,
    "gpt-image-2-2k": 0.12,
    "gpt-image-2-4k": 0.28,
    **{f"gpt-image-2.6{family}{tier}": price
       for family in ("", "-flare", "-sunburst")
       for tier, price in (("", 0.08), ("-2k", 0.16), ("-4k", 0.3))},
    "gpt-image-2.5-flare": 0.08,
    "gpt-image-2.5-flare-2k": 0.16,
    "gpt-image-2.5-flare-4k": 0.3,
    "gpt-image-2.5-sunburst": 0.08,
    "gpt-image-2.5-sunburst-2k": 0.16,
    "gpt-image-2.5-sunburst-4k": 0.3,
}
# OpenAI Standard, short-context USD per million tokens. Reviewed 2026-10-17:
# https://developers.openai.com/api/docs/pricing.md
# Keep GPT-5 and older on their existing upstream lookup path.
_GPT_6_OFFICIAL_STANDARD_USD_PER_MILLION = {
    "gpt-6-astra": {"input": 10.0, "cached_input": 1.0, "cache_writes": 12.5, "output": 50.0},
    "gpt-6-sol": {"input": 2.0, "cached_input": 0.2, "cache_writes": 2.5, "output": 10.0},
    "gpt-6.1-sol": {"input": 2.0, "cached_input": 0.1, "cache_writes": 2.5, "output": 10.0},
    "gpt-6-luna": {"input": 0.1, "cached_input": 0.01, "cache_writes": 0.125, "output": 0.5},
}
_GPT_6_PUBLIC_MARKUP = 3.6
# Gateway ratios for routed tiers, independent of official USD price lookups.
_CODEX_TEXT_RATIOS = {
    "gpt-6.1-terra": (1.5, 5.0), "gpt-6.2-sol": (4.0, 5.0),
    "gpt-6.2-astra": (3.75, 4.8), "gpt-6.3-astra": (3.75, 4.8),
}
_SCOPED_PUBLIC_MODELS.update(_CODEX_TEXT_RATIOS)
_SCOPED_PUBLIC_MODELS.add("gpt-6.1-sol")
_SCOPED_PUBLIC_MODELS.update(n for n in _GPT_IMAGE_2_FIXED_PRICE_PER_CALL_CNY_BY_MODEL if n.startswith("gpt-image-2.6"))

_HAPPYHORSE_AGGREGATE_DEFAULT_PRICE_PER_SECOND_CNY = 0.3
_HAPPYHORSE_DEFAULT_PRICE_PER_SECOND_CNY = 0.35
_HAPPYHORSE_STABLE_PRICE_PER_SECOND_CNY = 0.5
_HAPPYHORSE_OFFICIAL_RESOLUTION_PRICES_CNY = {
    "720p": 0.75,
    "1080p": 1.5,
}
_VIDUQ3_TURBO_RESOLUTION_PRICES_CNY = {
    "default": {
        "540p": 0.15,
        "720p": 0.2,
        "1080p": 0.25,
    },
    "stable": {
        "540p": 0.3,
        "720p": 0.35,
        "1080p": 0.4,
    },
    "official": {
        "540p": 0.4,
        "720p": 0.6,
        "1080p": 0.8,
    },
}


def _build_sora_official_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    if str(model_name or "").strip().lower() != "sora-2":
        return {}
    default_price = _SORA_2_DEFAULT_PRICE_PER_SECOND_CNY
    stable_price = _SORA_2_STABLE_PRICE_PER_SECOND_CNY
    official_price = _SORA_2_OFFICIAL_PRICE_PER_SECOND_CNY
    return {
        "default": {
            "billing_mode": "per_second",
            "base_price": default_price,
            "final_price": default_price,
            "source": "fbapi (sora-2)",
            "pricing_cny": {
                "mode": "per_second",
                "price": default_price,
            },
        },
        "stable": {
            "billing_mode": "per_second",
            "base_price": stable_price,
            "final_price": stable_price,
            "source": "fbapi (sora-2-stable)",
            "pricing_cny": {
                "mode": "per_second",
                "price": stable_price,
            },
        },
        "official": {
            "billing_mode": "per_second",
            "base_price": official_price,
            "final_price": official_price,
            "source": "bdwapi-official (sora-2-bdwapi-official)",
            "pricing_cny": {
                "mode": "per_second",
                "price": official_price,
            },
        }
    }


def _build_sora_2_pro_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    if str(model_name or "").strip().lower() != "sora-2-pro":
        return {}
    price = _SORA_2_PRO_PRICE_PER_SECOND_CNY
    return {
        "default": {
            "billing_mode": "per_second",
            "base_price": price,
            "final_price": price,
            "source": "manual (sora-2-pro)",
            "pricing_cny": {
                "mode": "per_second",
                "price": price,
            },
        },
        "official": {
            "billing_mode": "per_second",
            "base_price": price,
            "final_price": price,
            "source": "manual (sora-2-pro-official)",
            "pricing_cny": {
                "mode": "per_second",
                "price": price,
            },
        }
    }


def _build_happyhorse_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    name = str(model_name or "").strip().lower()
    if not name.startswith("happyhorse-1.0"):
        return {}

    default_price = (
        _HAPPYHORSE_AGGREGATE_DEFAULT_PRICE_PER_SECOND_CNY
        if name == "happyhorse-1.0"
        else _HAPPYHORSE_DEFAULT_PRICE_PER_SECOND_CNY
    )
    stable_price = _HAPPYHORSE_STABLE_PRICE_PER_SECOND_CNY
    official_prices = copy.deepcopy(_HAPPYHORSE_OFFICIAL_RESOLUTION_PRICES_CNY)
    official_base_price = min(float(value) for value in official_prices.values())
    return {
        "default": {
            "billing_mode": "per_second",
            "base_price": default_price,
            "final_price": default_price,
            "source": "manual (happyhorse-fb2api)",
            "pricing_cny": {
                "mode": "per_second",
                "price": default_price,
            },
        },
        "stable": {
            "billing_mode": "per_second",
            "base_price": stable_price,
            "final_price": stable_price,
            "source": "manual (happyhorse-fb2api-stable)",
            "pricing_cny": {
                "mode": "per_second",
                "price": stable_price,
            },
        },
        "official": {
            "billing_mode": "per_second",
            "base_price": official_base_price,
            "final_price": official_base_price,
            "source": "manual (happyhorse-dashscope-official)",
            "pricing_cny": {
                "mode": "resolution",
                "resolution_prices": official_prices,
            },
            "ignore_other_ratios": True,
        },
    }


def _build_viduq3_turbo_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    if str(model_name or "").strip().lower() != "viduq3-turbo":
        return {}

    source_by_group = {
        "default": "manual (viduq3-turbo-fb2api)",
        "stable": "manual (viduq3-turbo-fb2api-stable)",
        "official": "manual (viduq3-turbo-vidu-official)",
    }
    trace: Dict[str, Dict[str, Any]] = {}
    for group_name, resolution_prices in _VIDUQ3_TURBO_RESOLUTION_PRICES_CNY.items():
        prices = copy.deepcopy(resolution_prices)
        base_price = min(float(value) for value in prices.values())
        trace[group_name] = {
            "billing_mode": "per_second",
            "base_price": base_price,
            "final_price": base_price,
            "source": source_by_group[group_name],
            "pricing_cny": {
                "mode": "resolution",
                "resolution_prices": prices,
            },
        }
    return trace


def _build_gpt_6_group_trace(model_name: str, markup: float = _GPT_6_PUBLIC_MARKUP) -> Dict[str, Dict[str, Any]]:
    normalized_model = str(model_name or "").strip().lower()
    if normalized_model in _CODEX_TEXT_RATIOS:
        ratio, completion = _CODEX_TEXT_RATIOS[normalized_model]
        return {"default": {"billing_mode": "per_token", "base_price": ratio, "final_price": ratio,
                            "source": f"manual/codex2api ({normalized_model})",
                            "token_price_ratios": {"completion": completion, "cache": 0.1, "cache_creation": 1.2 if normalized_model == "gpt-6.3-astra" else 1.25}}}
    official = _GPT_6_OFFICIAL_STANDARD_USD_PER_MILLION.get(normalized_model)
    if official is None:
        return {}
    public = {key: round(value * markup, 10) for key, value in official.items()}
    # One new-api ModelRatio unit costs USD 2 per million input tokens.
    # The other ratios are relative to the input price and must be persisted
    # separately; the generic YWAPI lookup only supplies ModelRatio.
    return {
        "default": {
            "billing_mode": "per_token",
            "base_price": round(official["input"] / 2, 10),
            "final_price": round(public["input"] / 2, 10),
            "source": f"openai Standard ({normalized_model})",
            "official_usd_per_million": dict(official),
            "public_usd_per_million": public,
            "token_price_ratios": {
                "completion": round(official["output"] / official["input"], 10),
                "cache": round(official["cached_input"] / official["input"], 10),
                "cache_creation": round(official["cache_writes"] / official["input"], 10),
            },
        }
    }


def _build_gpt_image_2_group_trace(model_name: str) -> Dict[str, Dict[str, Any]]:
    normalized_model = str(model_name or "").strip().lower()
    price = _GPT_IMAGE_2_FIXED_PRICE_PER_CALL_CNY_BY_MODEL.get(normalized_model)
    if price is None:
        return {}
    source = "manual/codex2api" if normalized_model.startswith(("gpt-image-2.5-", "gpt-image-2.6")) else "openai"
    return {
        "default": {
            "billing_mode": "per_call",
            "base_price": price,
            "final_price": price,
            "source": f"{source} ({normalized_model})",
            "pricing_cny": {
                "mode": "per_call",
                "price": price,
            },
        }
    }


_NANO_BANANA_YWAPI_PROFILES: Dict[str, Dict[str, Any]] = {
    "nano-banana-2": {
        "source_model": "gemini-3.1-flash-image-preview",
        "resolution_unit_prices": {
            "512": 0.111,
            "1k": 0.166,
            "2k": 0.166,
            "4k": 0.296,
        },
    },
    "nano-banana-pro": {
        "source_model": "gemini-3-pro-image-preview",
        "resolution_unit_prices": {
            "1k": 0.495,
            "2k": 0.495,
            "4k": 0.886,
        },
    },
}


def _match_nano_banana_profile(model_name: str) -> Optional[str]:
    name = str(model_name or "").strip().lower()
    if name in _BANANA_IMAGE_PUBLIC_PRICES:
        return None
    if name.startswith("nano-banana-pro"):
        return "nano-banana-pro"
    if name.startswith("nano-banana-2"):
        return "nano-banana-2"
    return None


def _preferred_nano_banana_resolution(model_name: str, available: Dict[str, float]) -> str:
    name = str(model_name or "").strip().lower()
    if "-4k" in name and "4k" in available:
        return "4k"
    if "-2k" in name and "2k" in available:
        return "2k"
    if "1k" in available:
        return "1k"
    if "512" in available:
        return "512"
    return next(iter(available.keys()), "")


def _build_nano_banana_resolution_pricing_cny(
    base_unit_prices: Dict[str, float],
    unit_per_cny: float,
    scale: float,
) -> Dict[str, Any]:
    resolution_prices = {
        str(key): round(float(value) / unit_per_cny * scale, 10)
        for key, value in base_unit_prices.items()
        if isinstance(value, (int, float))
    }
    return {
        "mode": "resolution",
        "resolution_prices": resolution_prices,
    }


def _build_nano_banana_group_trace_from_lookup(
    lookup: Any,
    model_name: str,
    search_aliases: Sequence[str],
    model_name_to_upstream: Dict[str, str],
    pricing_config: Dict[str, Any],
    markup: float,
) -> Dict[str, Dict[str, Any]]:
    profile_key = _match_nano_banana_profile(model_name)
    if not profile_key:
        return {}
    profile = _NANO_BANANA_YWAPI_PROFILES.get(profile_key) or {}
    source_model = str(profile.get("source_model") or "").strip()
    base_unit_prices = profile.get("resolution_unit_prices") or {}
    if not source_model or not isinstance(base_unit_prices, dict) or not base_unit_prices:
        return {}

    candidates: List[str] = [source_model, model_name]
    candidates.extend(search_aliases)
    for alias in search_aliases:
        upstream_id = model_name_to_upstream.get(alias)
        if upstream_id:
            candidates.append(upstream_id)
            candidates.extend(_resolve_lookup_aliases(pricing_config, alias, upstream_id))
    candidates = dedupe_keep_order(candidates)

    yw_match = _find_provider_match_for_aliases(lookup, candidates, "ywapi")
    if not yw_match:
        return {}

    try:
        unit_per_cny = float(yw_match.get("unit_per_cny") or 1.0)
    except (TypeError, ValueError):
        unit_per_cny = 1.0
    if unit_per_cny <= 0:
        unit_per_cny = 1.0

    default_detail = _lookup_price_detail_for_alias(
        lookup,
        model_name,
        source_model,
        group_request="default",
        extra_aliases=candidates,
        provider_priorities=["ywapi"],
        exclusive=True,
    )
    default_price = float(default_detail["price"]) if default_detail and isinstance(default_detail.get("price"), (int, float)) else 0.0
    if default_price <= 0:
        return {}

    by_group: Dict[str, Dict[str, Any]] = {}
    for group_name in DEFAULT_GROUPS:
        detail = _lookup_price_detail_for_alias(
            lookup,
            model_name,
            source_model,
            group_request=group_name,
            extra_aliases=candidates,
            provider_priorities=["ywapi"],
            exclusive=True,
        )
        if not detail or not isinstance(detail.get("price"), (int, float)):
            continue
        scale = float(detail["price"]) / default_price if default_price > 0 else 1.0
        pricing_cny = _build_nano_banana_resolution_pricing_cny(base_unit_prices, unit_per_cny, scale * markup)
        resolution_prices = pricing_cny.get("resolution_prices") or {}
        if not isinstance(resolution_prices, dict) or not resolution_prices:
            continue
        preferred_resolution = _preferred_nano_banana_resolution(model_name, resolution_prices)
        selected_price = resolution_prices.get(preferred_resolution)
        if not isinstance(selected_price, (int, float)):
            selected_price = min(float(value) for value in resolution_prices.values() if isinstance(value, (int, float)))
        by_group[group_name] = {
            "billing_mode": "per_call",
            "base_price": float(selected_price),
            "final_price": float(selected_price),
            "source": f"{detail['source_channel'] or detail['source_kind']} ({detail['query_model']})",
            "pricing_cny": pricing_cny,
            "ignore_other_ratios": True,
        }
    return by_group


def _derive_auto_lookup_aliases(model_alias: str) -> List[str]:
    aliases: List[str] = []
    model_alias = sd_legacy_model_name(model_alias)
    lower = model_alias.lower()
    if lower.startswith("doubao-seedance-"):
        # 提取核心名称（带 fast/pro 等后缀，去掉日期）
        base = re.sub(r"-\d{6}$", "", model_alias)
        # 生成版本号规范化的别名 (2-0 -> 2.0)
        versioned = base.replace("-2-0-", "-2.0-").replace("-1-5-", "-1.5-").replace("-1-0-", "-1.0-")
        aliases.append(versioned)
        # 强制生成 Jimeng 系列映射（包含后缀）
        jimeng_base = versioned.replace("doubao-seedance-", "jimeng-video-seedance-")
        aliases.append(jimeng_base)
        # 兜底生成无日期原始名称
        aliases.append(base)
    return dedupe_keep_order(aliases)


def _resolve_lookup_aliases(
    pricing_config: Dict[str, Any],
    model_alias: str,
    litellm_model_name: str,
) -> List[str]:
    alias_cfg = pricing_config.get("lookup_model_aliases") or {}
    if not isinstance(alias_cfg, dict):
        alias_cfg = {}
    provider, model_key = _split_provider_model_name(litellm_model_name)

    def _extract(value: Any) -> List[str]:
        if isinstance(value, str):
            return [value.strip()] if value.strip() else []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    def _strip_group_suffix(name: str) -> str:
        return re.sub(r"-(stable|official)$", "", name.strip(), flags=re.I)

    def _strip_provider_suffix(name: str) -> str:
        return re.sub(
            r"-(hmapi|wtapi|ywapi|bdwapi|aiapi|fb2api|vidu)$",
            "",
            name.strip(),
            flags=re.I,
        )

    resolved: List[str] = []
    keys = [model_alias, sd_legacy_model_name(model_alias), model_key, sd_legacy_model_name(model_key), litellm_model_name]
    expanded_keys: List[str] = []
    for key in keys:
        if not key:
            continue
        k = str(key).strip()
        expanded_keys.append(k)
        k1 = _strip_group_suffix(k)
        expanded_keys.append(k1)
        expanded_keys.append(_strip_provider_suffix(k1))
        expanded_keys.append(_strip_group_suffix(_strip_provider_suffix(k1)))
        k2 = _strip_provider_suffix(k)
        expanded_keys.append(k2)
        expanded_keys.append(_strip_group_suffix(k2))
    keys = dedupe_keep_order(expanded_keys)
    for key in keys:
        value = alias_cfg.get(key)
        if value is None:
            continue
        if isinstance(value, dict):
            resolved.extend(_extract(value.get(provider)))
            resolved.extend(_extract(value.get("default")))
            for sub_key, sub_value in value.items():
                if sub_key in (provider, "default"):
                    continue
                resolved.extend(_extract(sub_value))
        else:
            resolved.extend(_extract(value))

    resolved.extend(_derive_auto_lookup_aliases(model_alias))
    return dedupe_keep_order(resolved)


def build_auto_price_from_lookup(
    config_path: Path,
    pricing_config: Dict[str, Any],
    litellm_config_path: Path,
    litellm_info: Dict[str, Any],
    standard_models: Sequence[str],
) -> Tuple[Dict[str, float], Dict[str, List[str]], Dict[str, Any]]:
    standard_models = [name for name in standard_models if not _is_unsupported_kling_public_model(name)]
    if standard_models and set(standard_models).issubset(_GATEWAY_MODEL_DESCRIPTIONS):
        traces = {name: _build_gateway_model_group_trace(name) for name in standard_models}
        return ({name: value["default"]["final_price"] for name, value in traces.items()},
                {"stable": [], "official": []}, {"by_model_group": traces, "fixed_models": []})
    if not pricing_config.get("auto_lookup_price", True):
        return {}, {"stable": list(standard_models), "official": list(standard_models)}, {"by_model_group": {}, "fixed_models": []}

    script_dir = Path(__file__).resolve().parent
    lookup_script = Path(str(pricing_config.get("lookup_script") or "./pricing_lookup.py"))
    if not lookup_script.is_absolute():
        lookup_script = (script_dir / lookup_script).resolve()
    inputs_dir = Path(str(pricing_config.get("lookup_inputs_dir") or "../../docs/upstream_prices"))
    if not inputs_dir.is_absolute():
        inputs_dir = (script_dir / inputs_dir).resolve()
    
    input_paths = _discover_lookup_inputs(inputs_dir)
    if not input_paths:
        print(f"Warning: No JSON inputs found in {inputs_dir}")
        return {}, {"stable": [], "official": []}, {"by_model_group": {}, "fixed_models": []}

    PricingLookup = _load_lookup_class(lookup_script)
    lookup = PricingLookup([str(path) for path in input_paths])

    litellm_cfg = load_yaml(litellm_config_path)
    model_name_to_upstream: Dict[str, str] = {}
    for row in litellm_cfg.get("model_list", []) or []:
        if not isinstance(row, dict):
            continue
        model_name = str(row.get("model_name") or "")
        llm_params = row.get("litellm_params") or {}
        if model_name and isinstance(llm_params, dict) and llm_params.get("model"):
            upstream_raw = str(llm_params.get("model"))
            # 去除前缀，例如 "openai/gpt-4" -> "gpt-4"
            _, pure_upstream = _split_provider_model_name(upstream_raw)
            model_name_to_upstream[model_name] = pure_upstream
            model_name_to_upstream.setdefault(sd_public_model_name(model_name), pure_upstream)

    fallback_map = litellm_info.get("fallback_map") or {}
    auto_prices: Dict[str, float] = {}
    supported: Dict[str, List[str]] = {"stable": [], "official": []}
    trace_by_model_group: Dict[str, Dict[str, Any]] = {}

    for model_name in standard_models:
        markup = _resolve_markup_ratio(pricing_config, model_name)
        base_search_aliases = dedupe_keep_order([model_name, *(fallback_map.get(model_name) or [])])
        gateway_trace = _build_gateway_model_group_trace(model_name)
        if gateway_trace:
            trace_by_model_group[model_name] = gateway_trace
            auto_prices[model_name] = float(gateway_trace["default"]["final_price"])
            continue
        happywan_trace = _build_happywan_group_trace(model_name)
        if happywan_trace:
            trace_by_model_group[model_name] = happywan_trace
            auto_prices[model_name] = float(happywan_trace["default"]["final_price"])
            continue
        magi_trace = _build_magi_2_group_trace(model_name)
        if magi_trace:
            trace_by_model_group[model_name] = magi_trace
            auto_prices[model_name] = float(magi_trace["default"]["final_price"])
            continue
        muse_trace = _build_muse_group_trace(model_name)
        if muse_trace:
            trace_by_model_group[model_name] = muse_trace
            auto_prices[model_name] = float(muse_trace["default"]["final_price"])
            continue
        vidu_q4_trace = _build_vidu_q4_group_trace(model_name)
        if vidu_q4_trace:
            trace_by_model_group[model_name] = vidu_q4_trace
            auto_prices[model_name] = float(vidu_q4_trace["default"]["final_price"])
            continue
        kling_4_trace = _build_kling_4_group_trace(model_name)
        if kling_4_trace:
            trace_by_model_group[model_name] = kling_4_trace
            auto_prices[model_name] = float(kling_4_trace["default"]["final_price"])
            continue
        gpt_6_trace = _build_gpt_6_group_trace(model_name, markup)
        if gpt_6_trace:
            trace_by_model_group[model_name] = gpt_6_trace
            auto_prices[model_name] = float(gpt_6_trace["default"]["final_price"])
            continue
        nano_banana_trace = _build_nano_banana_group_trace_from_lookup(
            lookup=lookup,
            model_name=model_name,
            search_aliases=base_search_aliases,
            model_name_to_upstream=model_name_to_upstream,
            pricing_config=pricing_config,
            markup=markup,
        )
        if nano_banana_trace:
            trace_by_model_group.setdefault(model_name, {}).update(copy.deepcopy(nano_banana_trace))
            for group_name, suffix in (("default", ""), ("stable", "-stable"), ("official", "-official")):
                info = nano_banana_trace.get(group_name)
                if not info or not isinstance(info.get("final_price"), (int, float)):
                    continue
                auto_prices[f"{model_name}{suffix}"] = float(info["final_price"])
                if group_name != "default":
                    supported[group_name].append(model_name)
            continue
        gpt_image_2_trace = _build_gpt_image_2_group_trace(model_name)
        if gpt_image_2_trace:
            trace_by_model_group.setdefault(model_name, {}).update(copy.deepcopy(gpt_image_2_trace))
            default_info = gpt_image_2_trace.get("default") or {}
            if isinstance(default_info.get("final_price"), (int, float)):
                auto_prices[model_name] = float(default_info["final_price"])
            continue
        happyhorse_trace = _build_happyhorse_group_trace(model_name)
        if happyhorse_trace:
            trace_by_model_group.setdefault(model_name, {}).update(copy.deepcopy(happyhorse_trace))
            for group_name, suffix in (("default", ""), ("stable", "-stable"), ("official", "-official")):
                group_info = happyhorse_trace.get(group_name) or {}
                if isinstance(group_info.get("final_price"), (int, float)):
                    auto_prices[f"{model_name}{suffix}"] = float(group_info["final_price"])
                    if group_name != "default":
                        supported[group_name].append(model_name)
            continue
        viduq3_trace = _build_viduq3_turbo_group_trace(model_name)
        if viduq3_trace:
            trace_by_model_group.setdefault(model_name, {}).update(copy.deepcopy(viduq3_trace))
            for group_name, suffix in (("default", ""), ("stable", "-stable"), ("official", "-official")):
                group_info = viduq3_trace.get(group_name) or {}
                if isinstance(group_info.get("final_price"), (int, float)):
                    auto_prices[f"{model_name}{suffix}"] = float(group_info["final_price"])
                    if group_name != "default":
                        supported[group_name].append(model_name)
            continue
        sora_official_trace = _build_sora_official_group_trace(model_name)
        if sora_official_trace:
            trace_by_model_group.setdefault(model_name, {}).update(copy.deepcopy(sora_official_trace))
            for group_name, suffix in (("default", ""), ("stable", "-stable"), ("official", "-official")):
                group_info = sora_official_trace.get(group_name) or {}
                if isinstance(group_info.get("final_price"), (int, float)):
                    auto_prices[f"{model_name}{suffix}"] = float(group_info["final_price"])
                    if group_name != "default":
                        supported[group_name].append(model_name)
        sora_2_pro_trace = _build_sora_2_pro_group_trace(model_name)
        if sora_2_pro_trace:
            trace_by_model_group.setdefault(model_name, {}).update(copy.deepcopy(sora_2_pro_trace))
            for group_name, suffix in (("default", ""), ("official", "-official")):
                group_info = sora_2_pro_trace.get(group_name) or {}
                if isinstance(group_info.get("final_price"), (int, float)):
                    auto_prices[f"{model_name}{suffix}"] = float(group_info["final_price"])
                    if group_name != "default":
                        supported[group_name].append(model_name)
        for suffix, group_name in [("", "default"), ("-stable", "stable"), ("-official", "official")]:
            if group_name in sora_official_trace or group_name in sora_2_pro_trace:
                continue
            key = f"{model_name}{suffix}"
            # 搜索别名列表：原始名、LiteLLM 别名映射
            search_aliases = dedupe_keep_order([key, *(fallback_map.get(key) or [])])
            
            detail = None
            for alias in search_aliases:
                upstream_id = model_name_to_upstream.get(alias)
                if not upstream_id:
                    continue
                
                # 获取额外的查找别名（例如 doubao -> jimeng 转换）
                extra_aliases = _resolve_lookup_aliases(pricing_config, alias, upstream_id)
                source_rule = _resolve_source_rule(pricing_config, key, group_name)
                if bool(source_rule.get("skip")):
                    detail = None
                    break
                
                detail = _lookup_price_detail_for_alias(
                    lookup,
                    alias,
                    upstream_id,
                    group_request=group_name,
                    extra_aliases=extra_aliases,
                    provider_priorities=source_rule.get("providers") or [],
                    exclusive=bool(source_rule.get("exclusive")),
                )
                if detail:
                    break

            if detail:
                base_price = float(detail["price"])
                detail_markup = _resolve_markup_ratio(
                    pricing_config,
                    key,
                    source_keys=[detail.get("source_channel") or detail.get("source_kind")],
                )
                final_price = round(base_price * detail_markup, 10)
                auto_prices[key] = final_price
                if group_name != "default":
                    supported[group_name].append(model_name)
                
                trace_by_model_group.setdefault(model_name, {})[group_name] = {
                    "billing_mode": detail["billing_mode"],
                    "base_price": base_price,
                    "final_price": final_price,
                    "source": f"{detail['source_channel'] or detail['source_kind']} ({detail['query_model']})",
                    "pricing_cny": _apply_markup_to_pricing_payload(
                        copy.deepcopy(((detail.get("match") or {}).get("rules") or [{}])[0].get("pricing_cny")),
                        detail_markup,
                    ),
                }

    fixed_models = sorted(
        m for m, g in trace_by_model_group.items() 
        if (g.get("default") or {}).get("billing_mode") == "per_call"
    )
    return auto_prices, supported, {"by_model_group": trace_by_model_group, "fixed_models": fixed_models}


def build_auto_description_from_lookup(
    config: Dict[str, Any],
    pricing_config: Dict[str, Any],
    litellm_config_path: Path,
    litellm_info: Dict[str, Any],
    standard_models: Sequence[str],
) -> Tuple[Dict[str, str], Dict[str, Dict[str, Any]]]:
    script_dir = Path(__file__).resolve().parent
    descriptions: Dict[str, str] = {}
    trace: Dict[str, Dict[str, Any]] = {}
    description_overrides = config.get("model_description_overrides") or {}
    if not isinstance(description_overrides, dict):
        description_overrides = {}
    for model_name in standard_models:
        override_description = str(description_overrides.get(model_name) or "").strip()
        if not override_description:
            continue
        descriptions[model_name] = normalize_public_description(override_description)
        trace[model_name] = {
            "source": "config.model_description_overrides",
            "upstream_model": "",
        }

    lookup_script = Path(str(pricing_config.get("lookup_script") or "./pricing_lookup.py"))
    if not lookup_script.is_absolute():
        lookup_script = (script_dir / lookup_script).resolve()
    inputs_dir = Path(str(pricing_config.get("lookup_inputs_dir") or "../../docs/upstream_prices"))
    if not inputs_dir.is_absolute():
        inputs_dir = (script_dir / inputs_dir).resolve()

    input_paths = _discover_lookup_inputs(inputs_dir)
    if not input_paths:
        print(f"Warning: No JSON inputs found in {inputs_dir}")
        return descriptions, trace

    PricingLookup = _load_lookup_class(lookup_script)
    lookup = PricingLookup([str(path) for path in input_paths])

    litellm_cfg = load_yaml(litellm_config_path)
    model_name_to_upstream: Dict[str, str] = {}
    for row in litellm_cfg.get("model_list", []) or []:
        if not isinstance(row, dict):
            continue
        model_name = str(row.get("model_name") or "")
        llm_params = row.get("litellm_params") or {}
        if model_name and isinstance(llm_params, dict) and llm_params.get("model"):
            _, pure_upstream = _split_provider_model_name(str(llm_params.get("model")))
            model_name_to_upstream[model_name] = pure_upstream
            model_name_to_upstream.setdefault(sd_public_model_name(model_name), pure_upstream)

    fallback_map = litellm_info.get("fallback_map") or {}
    provider_priorities = ["ywapi", "wtapi"]

    for model_name in standard_models:
        if model_name in descriptions:
            continue
        search_aliases = dedupe_keep_order(
            [
                model_name,
                *(fallback_map.get(model_name) or []),
                f"{model_name}-stable",
                *(fallback_map.get(f"{model_name}-stable") or []),
                f"{model_name}-official",
                *(fallback_map.get(f"{model_name}-official") or []),
            ]
        )
        for alias in search_aliases:
            upstream_id = model_name_to_upstream.get(alias)
            if not upstream_id:
                continue
            extra_aliases = _resolve_lookup_aliases(pricing_config, alias, upstream_id)
            detail = _lookup_description_for_alias(
                lookup,
                alias,
                upstream_id,
                extra_aliases=extra_aliases,
                provider_priorities=provider_priorities,
                exclusive=True,
            )
            if not detail:
                continue
            descriptions[model_name] = normalize_public_description(detail["description"])
            trace[model_name] = {
                "source": f"{detail['source_channel'] or detail['source_kind']} ({detail['query_model']})",
                "upstream_model": detail["upstream_model"],
            }
            break

    return descriptions, trace


def build_billing_plan(
    db: Database,
    groups_config: Dict[str, Any],
    standard_models: Sequence[str],
    pricing_config: Dict[str, Any],
    auto_price_overrides: Optional[Dict[str, float]] = None,
    upstream_fixed_models: Optional[Sequence[str]] = None,
    pricing_trace: Optional[Dict[str, Any]] = None,
    group_ratio_map: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    blockers: List[str] = []
    standard_models = [name for name in standard_models if not _is_unsupported_kling_public_model(name)]
    model_price_overrides = pricing_config.get("model_price_overrides") or {}
    if not isinstance(model_price_overrides, dict):
        raise ValueError("pricing.model_price_overrides must be an object if provided")
    model_ratio_overrides = pricing_config.get("model_ratio_overrides") or {}
    if not isinstance(model_ratio_overrides, dict):
        raise ValueError("pricing.model_ratio_overrides must be an object if provided")
    model_price_by_group_overrides = pricing_config.get("model_price_by_group_overrides") or {}
    if not isinstance(model_price_by_group_overrides, dict):
        raise ValueError("pricing.model_price_by_group_overrides must be an object if provided")
    model_price_overrides = {name: value for name, value in model_price_overrides.items() if not _is_unsupported_kling_public_model(name)}
    model_ratio_overrides = {name: value for name, value in model_ratio_overrides.items() if not _is_unsupported_kling_public_model(name)}
    model_price_by_group_overrides = {name: value for name, value in model_price_by_group_overrides.items() if not _is_unsupported_kling_public_model(name)}
    auto_price_overrides = {name: value for name, value in (auto_price_overrides or {}).items() if not _is_unsupported_kling_public_model(name)}
    upstream_fixed_models = [name for name in (upstream_fixed_models or []) if not _is_unsupported_kling_public_model(name)]
    if pricing_trace and "by_model_group" in pricing_trace:
        pricing_trace = {**pricing_trace, "by_model_group": {
            name: value for name, value in pricing_trace["by_model_group"].items() if not _is_unsupported_kling_public_model(name)
        }}

    # Inferred fixed models based on actual trace if available, else fallback to upstream list
    fixed_models_set = set(upstream_fixed_models or [])
    per_token_models_set: set[str] = set()
    if pricing_trace and "by_model_group" in pricing_trace:
        fixed_models_set = set()
        by_model = pricing_trace["by_model_group"]
        for model_name, groups in by_model.items():
            # If default group is explicitly per_second, it must NOT be in fixed_models_set
            default_info = groups.get("default") or {}
            mode = default_info.get("billing_mode")
            if mode == "per_call":
                fixed_models_set.add(model_name)
            elif mode == "per_token":
                per_token_models_set.add(model_name)
            elif mode == "per_second":
                # Explicitly skip adding to fixed_models_set
                continue
            elif mode is None and model_name in (upstream_fixed_models or []):
                # Fallback to upstream hint only if trace is silent
                fixed_models_set.add(model_name)

    # Explicit default-group overrides are the final billing-mode authority.
    # This also ensures independently priced per-call task models are emitted in
    # TASK_PRICE_PATCH even when they intentionally have no upstream lookup row.
    for model_name, group_map in model_price_by_group_overrides.items():
        if _is_unsupported_kling_public_model(model_name):
            continue
        if not isinstance(group_map, dict):
            continue
        default_rule = group_map.get("default")
        if not isinstance(default_rule, dict):
            continue
        explicit_mode = str(default_rule.get("billing_mode") or "").strip().lower()
        if explicit_mode == "per_call":
            fixed_models_set.add(str(model_name))
            per_token_models_set.discard(str(model_name))
        elif explicit_mode == "per_second":
            fixed_models_set.discard(str(model_name))
            per_token_models_set.discard(str(model_name))
        elif explicit_mode == "per_token":
            fixed_models_set.discard(str(model_name))
            per_token_models_set.add(str(model_name))

    task_price_patch_models = pricing_config.get("task_price_patch_models")
    if task_price_patch_models is None or task_price_patch_models == []:
        task_price_patch_models = sorted(
            model_name for model_name in fixed_models_set if model_name in set(standard_models)
        )
    else:
        task_price_patch_models = sorted(str(item).strip() for item in task_price_patch_models if str(item).strip() and not _is_unsupported_kling_public_model(item))

    current_model_price = {}
    current_model_price_raw = get_option(db, "ModelPrice")
    if current_model_price_raw:
        current_model_price = json.loads(current_model_price_raw)
        if not isinstance(current_model_price, dict):
            raise ValueError("options.ModelPrice is not a JSON object")

    # Auto overrides write directly to global ModelPrice only for per-call models.
    # Duration/dimension priced models are re-added later from ModelPriceByGroup
    # with the lowest group base price so /v1/models can see a price without
    # changing relay runtime billing priority.
    merged_model_price = dict(current_model_price)
    for model_name, price in (auto_price_overrides or {}).items():
        base_name = model_name.split("-stable")[0].split("-official")[0]
        group_name = _infer_group_name_from_model_key(model_name)
        final_price = _normalize_price_for_group_ratio(
            price,
            _get_public_group_ratio(group_ratio_map, group_name),
        )
        if base_name in fixed_models_set or model_name in fixed_models_set:
            merged_model_price[str(model_name)] = final_price
        else:
            if str(model_name) in merged_model_price:
                merged_model_price.pop(str(model_name))

    for model_name, price in model_price_overrides.items():
        if _is_unsupported_kling_public_model(model_name):
            continue
        group_name = _infer_group_name_from_model_key(model_name)
        merged_model_price[str(model_name)] = _normalize_price_for_group_ratio(
            price,
            _get_public_group_ratio(group_ratio_map, group_name),
        )

    current_model_ratio = {}
    current_model_ratio_raw = get_option(db, "ModelRatio")
    if current_model_ratio_raw:
        current_model_ratio = json.loads(current_model_ratio_raw)
        if not isinstance(current_model_ratio, dict):
            raise ValueError("options.ModelRatio is not a JSON object")
    merged_model_ratio = dict(current_model_ratio)
    if pricing_trace and "by_model_group" in pricing_trace:
        for model_name, groups in pricing_trace["by_model_group"].items():
            default_info = groups.get("default") or {}
            if str(default_info.get("billing_mode") or "").strip().lower() == "per_token":
                final_price = default_info.get("final_price")
                if isinstance(final_price, (int, float)):
                    merged_model_ratio[str(model_name)] = (
                        _normalize_price_for_group_ratio(final_price, _get_public_group_ratio(group_ratio_map, "default"))
                        if str(model_name) == "muse-spark" else float(final_price)
                    )
    for model_name, ratio in model_ratio_overrides.items():
        merged_model_ratio[str(model_name)] = ratio

    token_ratio_options = {
        "CompletionRatio": "completion",
        "CacheRatio": "cache",
        "CreateCacheRatio": "cache_creation",
    }
    token_ratio_before: Dict[str, Dict[str, float]] = {}
    token_ratio_after: Dict[str, Dict[str, float]] = {}
    for option_name, ratio_key in token_ratio_options.items():
        raw_option = get_option(db, option_name)
        before = json.loads(raw_option) if raw_option else {}
        if not isinstance(before, dict):
            raise ValueError(f"options.{option_name} is not a JSON object")
        after = dict(before)
        for model_name in standard_models:
            default_info = ((pricing_trace or {}).get("by_model_group") or {}).get(model_name, {}).get("default") or {}
            if default_info.get("billing_mode") != "per_token":
                continue
            ratio = (default_info.get("token_price_ratios") or {}).get(ratio_key)
            if isinstance(ratio, (int, float)) and ratio > 0:
                after[model_name] = float(ratio)
        token_ratio_before[option_name] = before
        token_ratio_after[option_name] = after

    current_model_price_by_group_rules: Dict[str, Dict[str, Dict[str, Any]]] = {}
    current_model_price_by_group_raw = get_option(db, "ModelPriceByGroup")
    if current_model_price_by_group_raw:
        current_model_price_by_group_rules = _normalize_model_price_by_group_rules(
            json.loads(current_model_price_by_group_raw)
        )
    merged_model_price_by_group = copy.deepcopy(current_model_price_by_group_rules)
    for model_name in per_token_models_set:
        merged_model_price.pop(str(model_name), None)
        merged_model_price_by_group.pop(str(model_name), None)

    derived_group_prices = _derive_model_price_by_group_from_model_price(
        merged_model_price, standard_models
    )
    for model_name, group_map in derived_group_prices.items():
        model_rules = merged_model_price_by_group.setdefault(model_name, {})
        for group_name, price_val in group_map.items():
            existing = model_rules.get(group_name, {})
            if "billing_mode" not in existing:
                existing["billing_mode"] = str(
                    (groups_config.get(group_name) or {}).get("billing_mode") or "per_call"
                ).strip().lower()
            existing["base_price"] = float(price_val)
            model_rules[group_name] = existing

    traced_public_groups_by_model: Dict[str, set[str]] = {}
    if pricing_trace and "by_model_group" in pricing_trace:
        for model_name, groups in pricing_trace["by_model_group"].items():
            traced_public_groups_by_model[str(model_name)] = {
                str(group_name).strip().lower()
                for group_name, info in (groups or {}).items()
                if str(group_name).strip().lower() in DEFAULT_GROUPS
                and str((info or {}).get("billing_mode") or "").strip().lower() != "per_token"
            }
            for group_name, info in groups.items():
                if str(info.get("billing_mode") or "").strip().lower() == "per_token":
                    continue
                fallback_mode = str(
                    (groups_config.get(group_name) or {}).get("billing_mode") or "per_call"
                ).strip().lower()
                effective_info = copy.deepcopy(info)
                group_ratio = _get_public_group_ratio(group_ratio_map, group_name)
                final_price = effective_info.get("final_price")
                if isinstance(final_price, (int, float)):
                    effective_info["final_price"] = _normalize_price_for_group_ratio(final_price, group_ratio)
                effective_info["pricing_cny"] = _apply_group_ratio_to_rule_prices(
                    effective_info.get("pricing_cny"),
                    group_ratio,
                )
                merged_model_price_by_group.setdefault(model_name, {})[group_name] = (
                    _build_structured_group_rule(effective_info, fallback_mode)
                )

    for model_name, traced_groups in traced_public_groups_by_model.items():
        if not traced_groups:
            continue
        model_rules = merged_model_price_by_group.get(model_name)
        if not isinstance(model_rules, dict):
            continue
        for group_name in DEFAULT_GROUPS:
            if group_name not in traced_groups:
                model_rules.pop(group_name, None)

    explicit_group_overrides = _normalize_model_price_by_group_rules(model_price_by_group_overrides)
    explicit_per_call_group_override_models = {
        str(model_name)
        for model_name, group_map in explicit_group_overrides.items()
        if any(
            str((rule or {}).get("billing_mode") or "").strip().lower()
            in ("per_call", "flat")
            or (
                isinstance((rule or {}).get("dimensions"), dict)
                and str(((rule or {}).get("dimensions") or {}).get("mode") or "")
                .strip()
                .lower()
                in ("per_call", "flat")
            )
            for rule in (group_map or {}).values()
            if isinstance(rule, dict)
        )
    }
    for model_name, group_map in explicit_group_overrides.items():
        scaled_group_map = {
            group_name: _apply_group_ratio_to_rule_prices(
                rule,
                _get_public_group_ratio(group_ratio_map, group_name),
            )
            for group_name, rule in group_map.items()
        }
        merged_model_price_by_group.setdefault(model_name, {}).update(scaled_group_map)

    numeric_group_prices = _normalize_model_price_by_group_map(merged_model_price_by_group)
    for model_name, group_map in list(numeric_group_prices.items()):
        if model_name in traced_public_groups_by_model:
            numeric_group_prices[model_name] = dict(group_map)
        else:
            numeric_group_prices[model_name] = _enforce_group_price_floor(
                group_map,
                merged_model_price_by_group.get(model_name),
                group_ratio_map,
            )

    for model_name, group_map in numeric_group_prices.items():
        structured_group_map = merged_model_price_by_group.setdefault(model_name, {})
        for group_name, final_price in list(group_map.items()):
            rule = structured_group_map.setdefault(group_name, {})
            rule["base_price"] = float(final_price)
            structured_group_map[group_name] = rule

    standard_model_set = {str(model_name) for model_name in standard_models}
    for model_name, group_map in numeric_group_prices.items():
        model_key = str(model_name)
        if (
            model_key not in standard_model_set
            and model_key not in explicit_per_call_group_override_models
        ) or model_key in merged_model_ratio:
            continue
        if model_key in merged_model_price:
            continue
        prices = [
            float(price)
            for price in group_map.values()
            if isinstance(price, (int, float))
        ]
        if prices:
            merged_model_price[model_key] = min(prices)

    # The long-name contract is read from the live database, never from alias
    # defaults, price discovery or the new short-name price table.
    preserve_legacy_prices(merged_model_price, current_model_price)
    preserve_legacy_prices(merged_model_ratio, current_model_ratio)
    for option_name in token_ratio_before:
        preserve_legacy_prices(token_ratio_after[option_name], token_ratio_before[option_name])
    legacy_rules = json.loads(current_model_price_by_group_raw or "{}")
    apply_plan_rules(merged_model_price_by_group, legacy_rules, standard_models,
                     lambda name: resolve_vendor(name, DEFAULT_VENDOR_RULES))

    return {
        "blockers": blockers,
        "model_price_overrides": model_price_overrides,
        "auto_model_price_overrides": auto_price_overrides or {},
        "model_ratio_overrides": model_ratio_overrides,
        "model_price_before": current_model_price,
        "model_price_after": merged_model_price,
        "model_ratio_before": current_model_ratio,
        "model_ratio_after": merged_model_ratio,
        "token_ratio_before": token_ratio_before,
        "token_ratio_after": token_ratio_after,
        "model_price_by_group_before": current_model_price_by_group_rules,
        "model_price_by_group_after": merged_model_price_by_group,
        "task_price_patch_models": task_price_patch_models,
    }


def _billing_mode_short_label(mode_raw: str) -> str:
    mode = str(mode_raw or "").strip().lower()
    if mode in ("per_second", "duration"):
        return "按秒"
    if mode in ("per_token", "ratio"):
        return "按量"
    return "按次"


def _ordered_group_names(groups: Sequence[str]) -> List[str]:
    seen = set()
    result: List[str] = []
    for name in ("default", "stable", "official"):
        if name in groups and name not in seen:
            seen.add(name)
            result.append(name)
    for name in groups:
        if name not in seen:
            seen.add(name)
            result.append(name)
    return result


def _build_group_billing_notes(
    standard_models: Sequence[str],
    groups_config: Dict[str, Any],
    models_by_group: Dict[str, Sequence[str]],
    group_order: Sequence[str],
    pricing_trace_by_model_group: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, str]:
    """
    Build public-safe billing notes strictly compatible with new-api Go relay logic:
    `计费：default=按次；stable=按秒；official=按秒；`
    Notes are for public display only; backend billing must not depend on them.
    """
    notes: Dict[str, str] = {}
    group_sets: Dict[str, set[str]] = {
        g: set(str(item) for item in (models_by_group.get(g) or []))
        for g in group_order
    }

    for model_name in standard_models:
        parts: List[str] = []
        mode_labels: List[str] = []
        trace_groups = (pricing_trace_by_model_group or {}).get(model_name) or {}
        for group_name in group_order:
            if model_name not in group_sets.get(group_name, set()):
                continue
            # Prefer real upstream-resolved billing mode from trace.
            raw_mode = str((trace_groups.get(group_name) or {}).get("billing_mode") or "").strip().lower()
            if not raw_mode:
                # Fallback to static group config when trace missing.
                raw_mode = str((groups_config.get(group_name) or {}).get("billing_mode") or "per_call")
            label = _billing_mode_short_label(raw_mode)
            parts.append(f"{group_name}={label}")
            mode_labels.append(label)
        
        if not parts:
            continue

        # Logic for emitting notes:
        # 1. Multiple groups with DIFFERENT billing modes (to clarify which is which)
        # 2. ANY group is NOT '按次' (e.g. '按秒' or '按量'), because Go relay needs this note
        #    to correctly determine if it should apply task other ratios (duration/size).
        has_variation = len(set(mode_labels)) > 1
        has_special_mode = any(label in ("按秒", "按量") for label in mode_labels)

        if has_variation or has_special_mode:
            notes[model_name] = "计费：" + "；".join(parts) + "；"
    return notes


def _scoped_channel_change(change: Dict[str, Any], row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    change = copy.deepcopy(change)
    if row is not None:
        change["before"] = {
            "models": split_csv(row.get("models") or ""),
            "model_mapping": parse_json_object(row.get("model_mapping")),
            "other_info": parse_json_object(row.get("other_info")),
        }
        change["before_name"] = row["name"]
        change["before_raw_group"] = row["group"]
        change["metadata"].update({key: row.get(key) for key in ("status", "priority", "weight", "tag")})
        change["metadata"]["raw_group"] = row["group"]
    before = change["before"]
    change["after"] = copy.deepcopy(before)
    change["after"]["models"] = dedupe_keep_order([*before["models"], *change["scope_add_models"]])
    change["after_name"] = change["before_name"]
    change["after_raw_group"] = change["before_raw_group"]
    change["changed"] = bool(change["scope_add_models"])
    change["abilities_after"] = [row for row in build_abilities(change) if row["model"] in change["scope_add_models"]]
    return change


def _append_kling_4_channel_models(changes: Sequence[Dict[str, Any]], standard_models: Sequence[str], base_urls: Sequence[str], db: Database) -> List[Dict[str, Any]]:
    # Keep the existing append-only channel guard for the exact new public
    # video aliases; initialized channels must also receive Vidu Q4 routes.
    appendable = set(_KLING_4_PRICE_PER_SECOND_CNY) | set(_VIDU_Q4_PRICE_PER_SECOND_CNY) | set(_HAPPYWAN_PRICES_CNY)
    models = sorted(set(standard_models) & appendable)
    if not models:
        return list(changes)
    managed_bases = {normalize_url(base) for base in base_urls}
    candidates = [change for change in changes if change["channel_name"] == _KLING_4_DEFAULT_CHANNEL_NAME and change["group"] == "default" and change["before_raw_group"] == "default" and normalize_url(change["base_url"]) in managed_bases]
    if len(candidates) != 1:
        raise ValueError("Public video additions require exactly one canonical LLM-default channel at a managed base")
    selected = candidates[0]
    missing = [model for model in models if model not in selected["before"]["models"]]
    if not missing:
        return list(changes)
    selected = copy.deepcopy(selected)
    selected["scope_add_models"] = missing
    selected["append_only"] = True
    group_ident = quote_ident(db.kind, "group")
    raw_channel = db.query_one(f"SELECT id, name, {group_ident}, base_url, models, model_mapping, other_info, status, priority, weight, tag FROM channels WHERE id = {db.placeholder}", [selected["channel_id"]])
    if raw_channel is None or raw_channel["name"] != selected["channel_name"] or raw_channel["group"] != selected["before_raw_group"] or normalize_url(raw_channel["base_url"]) != normalize_url(selected["base_url"]):
        raise ValueError("The canonical append-only channel changed; rebuild and review the plan")
    selected = _scoped_channel_change(selected, raw_channel)
    selected["append_abilities_before"] = db.query_all(f"SELECT {group_ident}, model, channel_id, enabled, priority, weight, tag FROM abilities WHERE channel_id = {db.placeholder}", [selected["channel_id"]])
    return [selected if change["channel_id"] == selected["channel_id"] else change for change in changes]


def _refresh_append_only_channel(db: Database, change: Dict[str, Any]) -> Dict[str, Any]:
    group_ident = quote_ident(db.kind, "group")
    lock = " FOR UPDATE" if db.kind in ("postgres", "mysql") else ""
    row = db.query_one(f"SELECT id, name, {group_ident}, base_url, models, model_mapping, other_info, status, priority, weight, tag FROM channels WHERE id = {db.placeholder}{lock}", [change["channel_id"]])
    if row is None or row["name"] != _KLING_4_DEFAULT_CHANNEL_NAME or row["group"] != "default" or row["group"] != change["before_raw_group"] or normalize_url(row["base_url"]) != normalize_url(change["base_url"]):
        raise ValueError("The canonical append-only channel changed; rebuild and review the plan")
    return _scoped_channel_change(change, row)


def _scope_kling_4_plan(plan: Dict[str, Any], only_models: Sequence[str], channel_ids: Sequence[int], db: Database, group_ratio_map: Dict[str, float]) -> Dict[str, Any]:
    selected = set(only_models)
    if not selected or selected - _SCOPED_PUBLIC_MODELS:
        raise ValueError("Scoped import requires a reviewed public model")
    if selected - set(plan["litellm"]["standard_models"]):
        raise ValueError("A selected public model is missing from the LiteLLM model groups")
    if not channel_ids:
        raise ValueError("Scoped imports require explicit --channel-id selection")
    scoped = copy.deepcopy(plan)
    scoped["scope"] = {"models": sorted(selected), "default_group_ratio": _get_public_group_ratio(group_ratio_map, "default")}
    scoped["removed_models"] = []
    scoped["retired_models"] = []
    scoped["retired_abilities_before"] = []
    scoped["models"]["actions"] = [action for action in scoped["models"]["actions"] if action["model_name"] in selected and action["action"] != "delete"]
    required_vendors = {action["after"].get("vendor_name") for action in scoped["models"]["actions"]}
    scoped["vendors"]["creates"] = [vendor for vendor in scoped["vendors"]["creates"] if vendor["name"] in required_vendors]
    scoped["channels"] = []
    for change in plan["channels"]:
        if change.get("remove_only"):
            continue
        if change["group"] != "default" or change["channel_id"] not in channel_ids:
            continue
        change = copy.deepcopy(change)
        change["scope_add_models"] = sorted(selected)
        scoped["channels"].append(_scoped_channel_change(change))
    if not scoped["channels"]:
        raise ValueError("Scoped Kling 4 import requires a managed default channel")
    if set(channel_ids) != {change["channel_id"] for change in scoped["channels"]}:
        raise ValueError("Every selected channel must be a managed default channel")
    billing = scoped["billing"]
    for option, stem in (("ModelPrice", "model_price"), ("ModelRatio", "model_ratio"), ("ModelPriceByGroup", "model_price_by_group")):
        raw = json.loads(get_option(db, option) or "{}")
        if not isinstance(raw, dict):
            raise ValueError(f"options.{option} must be a JSON object")
        billing[f"{stem}_before"] = {key: value for key, value in raw.items() if key in selected}
        billing[f"{stem}_after"] = {key: value for key, value in billing[f"{stem}_after"].items() if key in selected}
    token_models = set()
    for model in selected:
        trace = scoped["pricing_trace"].get("by_model_group", {}).get(model, {}).get("default", {})
        existing_groups = billing["model_price_by_group_before"].get(model, {})
        if not isinstance(existing_groups, dict):
            raise ValueError("Selected ModelPriceByGroup entries must be group maps")
        if trace.get("billing_mode") == "per_token":
            token_models.add(model)
            billing["model_price_after"].pop(model, None)
            # Token billing must not inherit an old per-call default rule.
            billing["model_price_by_group_after"][model] = {
                key: copy.deepcopy(value) for key, value in existing_groups.items() if key != "default"
            }
        else:
            billing["model_ratio_after"].pop(model, None)
            rule = billing["model_price_by_group_after"][model]["default"]
            billing["model_price_by_group_after"][model] = {**copy.deepcopy(existing_groups), "default": rule}
            billing["model_price_after"][model] = float(rule["base_price"])
    for stage in ("before", "after"):
        billing[f"token_ratio_{stage}"] = {
            option: {key: value for key, value in values.items() if key in token_models}
            for option, values in billing.get(f"token_ratio_{stage}", {}).items()
        } if token_models else {}
    # Adding a Codex route to an already priced token model must not reprice other channels.
    for model in token_models & (set(_CODEX_TEXT_RATIOS) | {"gpt-6.1-sol"}):
        if model in billing["model_ratio_before"]:
            billing["model_ratio_after"][model] = billing["model_ratio_before"][model]
            for option, ratios in billing["token_ratio_before"].items():
                if model in ratios:
                    billing["token_ratio_after"][option][model] = ratios[model]
                else:
                    billing["token_ratio_after"][option].pop(model, None)
    scoped["scope"]["token_models"] = sorted(token_models)
    billing["task_price_patch_models"] = []
    scoped["litellm"]["standard_models"] = sorted(selected)
    scoped["pricing_trace"]["by_model_group"] = {key: value for key, value in scoped["pricing_trace"].get("by_model_group", {}).items() if key in selected}
    scoped["summary"] = {"scoped_models": sorted(selected), "managed_channel_count": len(scoped["channels"]), "model_meta_action_count": len(scoped["models"]["actions"]), "billing_blocker_count": len(billing["blockers"])}
    return scoped


def _refresh_scoped_plan(db: Database, plan: Dict[str, Any]) -> Dict[str, Any]:
    plan = copy.deepcopy(plan)
    scope = plan["scope"]
    selected = set(scope["models"])
    if selected - _SCOPED_PUBLIC_MODELS:
        raise ValueError("Invalid scoped model selection")
    if db.kind == "sqlite":
        db.execute("BEGIN IMMEDIATE")
    key_ident = quote_ident(db.kind, "key")
    lock = " FOR UPDATE" if db.kind in ("postgres", "mysql") else ""
    current_options = {}
    for option in ("GroupRatio", "ModelPrice", "ModelPriceByGroup", "ModelRatio", *plan["billing"].get("token_ratio_after", {})):
        row = db.query_one(f"SELECT value FROM options WHERE {key_ident} = {db.placeholder}{lock}", [option])
        current_options[option] = json.loads((row or {}).get("value") or "{}")
        if not isinstance(current_options[option], dict):
            raise ValueError(f"options.{option} must be a JSON object")
    if _get_public_group_ratio(_normalize_group_ratio_map(current_options["GroupRatio"]), "default") != scope["default_group_ratio"]:
        raise ValueError("Default GroupRatio changed; rebuild and review the scoped plan")
    billing = plan["billing"]
    for option, stem in (("ModelPrice", "model_price"), ("ModelRatio", "model_ratio"), ("ModelPriceByGroup", "model_price_by_group")):
        current = current_options[option]
        current_selected = {key: value for key, value in current.items() if key in selected}
        desired = billing[f"{stem}_after"]
        if set(desired) - selected:
            raise ValueError("Scoped plan contains an unrelated billing model")
        if option == "ModelPriceByGroup":
            def default_rules(values: Dict[str, Any]) -> Dict[str, Any]:
                rules = {}
                for model in selected:
                    groups = values.get(model, {})
                    if not isinstance(groups, dict):
                        raise ValueError("Selected ModelPriceByGroup entries must be group maps")
                    if "default" in groups:
                        rules[model] = groups["default"]
                return rules
            if default_rules(current_selected) != default_rules(billing[f"{stem}_before"]) and default_rules(current_selected) != default_rules(desired):
                raise ValueError("Selected ModelPriceByGroup values changed; rebuild and review the scoped plan")
            merged = copy.deepcopy(current)
            for model in selected:
                if "default" in desired.get(model, {}):
                    merged.setdefault(model, {})["default"] = copy.deepcopy(desired[model]["default"])
                elif model in merged:
                    merged[model].pop("default", None)
                    if not merged[model]:
                        del merged[model]
            billing[f"{stem}_before"] = current
            billing[f"{stem}_after"] = merged
            continue
        if current_selected != billing[f"{stem}_before"] and current_selected != desired:
            raise ValueError(f"Selected {option} values changed; rebuild and review the scoped plan")
        merged = {key: value for key, value in current.items() if key not in selected}
        merged.update(desired)
        billing[f"{stem}_before"] = current
        billing[f"{stem}_after"] = merged
    token_models = set(scope.get("token_models") or [])
    for option, desired in billing.get("token_ratio_after", {}).items():
        current = current_options[option]
        current_selected = {key: value for key, value in current.items() if key in token_models}
        if set(desired) - token_models:
            raise ValueError("Scoped plan contains an unrelated token pricing model")
        if current_selected != billing["token_ratio_before"].get(option, {}) and current_selected != desired:
            raise ValueError(f"Selected {option} values changed; rebuild and review the scoped plan")
        merged = {key: value for key, value in current.items() if key not in token_models}
        merged.update(desired)
        billing["token_ratio_before"][option] = current
        billing["token_ratio_after"][option] = merged
    group_ident = quote_ident(db.kind, "group")
    for index, change in enumerate(plan["channels"]):
        row = db.query_one(f"SELECT id, name, {group_ident}, base_url, models, model_mapping, other_info, status, priority, weight, tag FROM channels WHERE id = {db.placeholder}{lock}", [change["channel_id"]])
        if row is None or row["group"] != change["before_raw_group"] or normalize_url(row["base_url"]) != normalize_url(change["base_url"]):
            raise ValueError("A managed channel changed; rebuild and review the scoped plan")
        plan["channels"][index] = _scoped_channel_change(change, row)
    existing_vendors = db.query_all("SELECT id, name, description, icon, status, created_time, updated_time FROM vendors WHERE deleted_at IS NULL")
    plan["vendors"]["existing"] = {row["name"]: row for row in existing_vendors}
    plan["vendors"]["creates"] = [row for row in plan["vendors"]["creates"] if row["name"] not in plan["vendors"]["existing"]]
    for action in plan["models"]["actions"]:
        row = db.query_one(f"SELECT id FROM models WHERE model_name = {db.placeholder} AND deleted_at IS NULL{lock}", [action["model_name"]])
        if row is not None:
            action["action"] = "update"
            action["id"] = row["id"]
        elif action["action"] != "insert":
            raise ValueError("A selected model entry was removed; rebuild and review the scoped plan")
    return plan


def build_plan(config_path: Path, only_models: Optional[Sequence[str]] = None, only_channel_ids: Optional[Sequence[int]] = None) -> Dict[str, Any]:
    if only_channel_ids and not only_models:
        raise ValueError("--channel-id requires --only-model")
    cfg = load_config(config_path)
    litellm_cfg_path = Path(cfg["litellm_config_path"]).expanduser()
    if not litellm_cfg_path.is_absolute():
        litellm_cfg_path = (config_path.parent / litellm_cfg_path).resolve()

    db = Database(resolve_database_url(config_path, cfg["database_url"]))
    try:
        exclude_prefixes = [str(item).strip() for item in (cfg.get("exclude_model_prefixes") or []) if str(item).strip()]
        exclude_models = [str(item).strip() for item in (cfg.get("exclude_models") or []) if str(item).strip()]
        retired_models = sorted({str(item).strip() for item in (cfg.get("retire_models") or []) if str(item).strip()})
        litellm_info = parse_litellm_fallbacks(
            litellm_cfg_path,
            exclude_prefixes=exclude_prefixes,
            exclude_models=dedupe_keep_order([*exclude_models, *retired_models]),
            include_models=dedupe_keep_order([*(cfg.get("include_models") or []), *(only_models or [])]),
        )
        standard_models = litellm_info["standard_models"]
        if only_models:
            if set(only_models) - set(standard_models):
                raise ValueError("A selected public model is missing from the LiteLLM model groups")
            standard_models = sorted(set(only_models))
        retired_models = sorted(set(retired_models) | set(litellm_info["retired_kling_models"]))
        if not only_models:
            retired_models = sorted(set(retired_models) | set(_discover_retired_kling_models(db)))
        auto_model_prices, supported_by_group, pricing_trace = build_auto_price_from_lookup(
            config_path=config_path,
            pricing_config=cfg.get("pricing") or {},
            litellm_config_path=litellm_cfg_path,
            litellm_info=litellm_info,
            standard_models=standard_models,
        )
        group_ratio_map: Dict[str, float] = {}
        current_group_ratio_raw = get_option(db, "GroupRatio")
        if current_group_ratio_raw:
            try:
                group_ratio_map = _normalize_group_ratio_map(json.loads(current_group_ratio_raw))
            except Exception:
                group_ratio_map = {}
        managed_groups = _ordered_group_names(
            [str(x).strip() for x in (cfg.get("groups") or {}).keys() if str(x).strip()]
            or list(DEFAULT_GROUPS)
        )
        channels, channel_issues = find_managed_channels(db, cfg.get("litellm_base_urls") or [], managed_groups)
        channel_model_sync_mode = str(
            cfg.get("channel_model_sync_mode") or "initialize_empty"
        ).strip().lower()
        force_remove_models = sorted(
            set(retired_models) | {
                model_name
                for model_name in litellm_info.get("excluded_fallback_keys", [])
                if any(model_name.lower().startswith(prefix.lower()) for prefix in exclude_prefixes)
            }
        )
        def _group_supported_models(group_name: str) -> List[str]:
            if group_name == "stable":
                base = [m for m in standard_models if m in litellm_info["stable_mapping"]]
                upstream_supported = set(supported_by_group.get("stable", []))
                if upstream_supported:
                    base = [m for m in base if m in upstream_supported]
                return base
            if group_name == "official":
                base = [m for m in standard_models if m in litellm_info["official_mapping"]]
                upstream_supported = set(supported_by_group.get("official", []))
                if upstream_supported:
                    base = [m for m in base if m in upstream_supported]
                return base
            # default group/channel always carries the full standard set.
            return list(standard_models)

        channel_changes = []
        models_by_group: Dict[str, List[str]] = {}
        discovered_groups: List[str] = []
        for channel in channels:
            group_models = _group_supported_models(channel.group_name)
            models_by_group[channel.group_name] = list(group_models)
            if channel.group_name not in discovered_groups:
                discovered_groups.append(channel.group_name)
            group_mapping = build_group_mapping(
                channel.group_name,
                group_models,
                litellm_info["stable_mapping"],
                litellm_info["official_mapping"],
                supported_by_group=supported_by_group,
            )
            change = build_channel_changes(
                channel,
                group_models,
                group_mapping,
                str(litellm_cfg_path),
                force_remove_models=force_remove_models,
                channel_model_sync_mode=channel_model_sync_mode,
            )
            change["abilities_after"] = build_abilities(change)
            channel_changes.append(change)
        if not only_models:
            channel_changes = _append_kling_4_channel_models(channel_changes, standard_models, cfg.get("litellm_base_urls") or [], db)
            channel_changes.extend(_retirement_channel_changes(db, retired_models, channel_changes))

        source_descriptions, description_trace = build_auto_description_from_lookup(
            cfg,
            cfg.get("pricing") or {},
            litellm_cfg_path,
            litellm_info,
            standard_models,
        )

        vendor_plan = ensure_vendor_plan(db, standard_models, cfg["vendor_rules"])
        model_plan = ensure_model_meta_plan(
            db,
            standard_models,
            cfg["vendor_rules"],
            cfg.get("managed_tag") or MANAGED_TAG_DEFAULT,
            remove_prefixes=exclude_prefixes,
            source_descriptions=source_descriptions,
            remove_models=retired_models,
            vendor_plan=vendor_plan,
        )
        billing_plan = build_billing_plan(
            db,
            cfg["groups"],
            standard_models,
            cfg.get("pricing") or {},
            auto_price_overrides=auto_model_prices,
            upstream_fixed_models=pricing_trace.get("fixed_models"),
            pricing_trace=pricing_trace,
            group_ratio_map=group_ratio_map,
        )
        if retired_models:
            # Retirement must keep original rollback data and unrelated manual
            # rules, including fields the ordinary price normalizer omits.
            original_groups = json.loads(get_option(db, "ModelPriceByGroup") or "{}")
            if not isinstance(original_groups, dict):
                raise ValueError("options.ModelPriceByGroup is not a JSON object")
            billing_plan["model_price_by_group_before"] = copy.deepcopy(original_groups)
            for model_name, rules in original_groups.items():
                if model_name not in standard_models and model_name not in force_remove_models:
                    billing_plan["model_price_by_group_after"][model_name] = copy.deepcopy(rules)
        for model_name in force_remove_models:
            billing_plan["model_price_after"].pop(model_name, None)
            billing_plan["model_ratio_after"].pop(model_name, None)
            billing_plan["model_price_by_group_after"].pop(model_name, None)
            for values in (billing_plan.get("token_ratio_after") or {}).values():
                values.pop(model_name, None)
        summary = {
            "standard_model_count": len(standard_models),
            "stable_mapping_count": len(litellm_info["stable_mapping"]),
            "official_mapping_count": len(litellm_info["official_mapping"]),
            "excluded_model_count": len(force_remove_models),
            "auto_price_override_count": len(auto_model_prices),
            "model_price_by_group_count": len(billing_plan["model_price_by_group_after"]),
            "managed_channel_count": len(channel_changes),
            "changed_channel_count": len([item for item in channel_changes if item["changed"]]),
            "vendor_create_count": len(vendor_plan["creates"]),
            "model_meta_action_count": len(model_plan["actions"]),
            "billing_blocker_count": len(billing_plan["blockers"]),
        }
        plan = {
            "tool": IMPORTER_NAMESPACE,
            "generated_at": now_iso(),
            "source": {"config_path": str(config_path.resolve()), "litellm_config_path": str(litellm_cfg_path), "database_url": resolve_database_url(config_path, cfg["database_url"]), "database_kind": db.kind},
            "summary": summary,
            "issues": {"channels": channel_issues, "billing": billing_plan["blockers"]},
            "litellm": litellm_info,
            "removed_models": force_remove_models,
            "retired_models": retired_models,
            "retired_abilities_before": db.query_all(f"SELECT {quote_ident(db.kind, 'group')}, model, channel_id, enabled, priority, weight, tag FROM abilities WHERE model IN ({','.join([db.placeholder] * len(retired_models))})", retired_models) if retired_models else [],
            "supported_by_group": supported_by_group,
            "pricing_trace": pricing_trace,
            "description_trace": description_trace,
            "channels": channel_changes,
            "vendors": vendor_plan,
            "models": model_plan,
            "billing": billing_plan,
        }
        return _scope_kling_4_plan(plan, only_models, only_channel_ids or [], db, group_ratio_map) if only_models else plan
    finally:
        db.close()


def render_sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def _render_append_only_channel_sql(change: Dict[str, Any], db_kind: str, ledger: str) -> Tuple[List[str], List[str]]:
    forward: List[str] = []
    rollback: List[str] = []
    group_ident = quote_ident(db_kind, "group")
    channel_id = int(change["channel_id"])
    guard = f"id = {channel_id} AND name = {render_sql_literal(change['before_name'])} AND {group_ident} = {render_sql_literal(change['before_raw_group'])} AND base_url = {render_sql_literal(change['base_url'])}"
    # Lock the channel before deciding which CSV entries this execution owns.
    # The persistent run-specific ledger also survives a separate rollback session.
    forward.append(f"UPDATE channels SET models = models WHERE {guard};")
    wrapped_models = "CONCAT(',', COALESCE(models, ''), ',')" if db_kind == "mysql" else "(',' || COALESCE(models, '') || ',')"
    for model in change["scope_add_models"]:
        suffix = render_sql_literal("," + model)
        appended = f"CONCAT(models, {suffix})" if db_kind == "mysql" else f"models || {suffix}"
        contains = f"{wrapped_models} LIKE {render_sql_literal('%,' + model + ',%')}"
        owned = f"EXISTS (SELECT 1 FROM {ledger} WHERE kind = 'model' AND group_name = '' AND model = {render_sql_literal(model)})"
        forward.append(f"INSERT INTO {ledger} (kind, group_name, model) SELECT 'model', '', {render_sql_literal(model)} WHERE EXISTS (SELECT 1 FROM channels WHERE {guard} AND NOT ({contains}));")
        forward.append(f"UPDATE channels SET models = CASE WHEN COALESCE(models, '') = '' THEN {render_sql_literal(model)} ELSE {appended} END WHERE {guard} AND {owned};")
        removed = f"REPLACE({wrapped_models}, {render_sql_literal(',' + model + ',')}, ',')"
        trimmed = f"TRIM({removed}, ',')" if db_kind == "sqlite" else f"TRIM(BOTH ',' FROM {removed})"
        rollback.append(f"UPDATE channels SET models = {trimmed} WHERE {guard} AND {owned};")
    ability_rollback = []
    for row in change["abilities_after"]:
        ability_guard = f"channel_id = {channel_id} AND {group_ident} = {render_sql_literal(row['group'])} AND model = {render_sql_literal(row['model'])}"
        enabled = ("TRUE" if row["enabled"] else "FALSE") if db_kind == "postgres" else str(int(bool(row["enabled"])))
        values = f"{render_sql_literal(row['group'])}, {render_sql_literal(row['model'])}, {channel_id}, {enabled}, {int(row['priority'])}, {int(row['weight'])}, {render_sql_literal(row['tag'])}"
        contains = f"{wrapped_models} LIKE {render_sql_literal('%,' + row['model'] + ',%')}"
        owned = f"EXISTS (SELECT 1 FROM {ledger} WHERE kind = 'ability' AND group_name = {render_sql_literal(row['group'])} AND model = {render_sql_literal(row['model'])})"
        forward.append(f"INSERT INTO {ledger} (kind, group_name, model) SELECT 'ability', {render_sql_literal(row['group'])}, {render_sql_literal(row['model'])} WHERE NOT EXISTS (SELECT 1 FROM abilities WHERE {ability_guard}) AND EXISTS (SELECT 1 FROM channels WHERE {guard} AND {contains});")
        # A concurrent conflicting ability must fail the transaction, never turn
        # a no-op insert into ownership of somebody else's row.
        forward.append(f"INSERT INTO abilities ({group_ident}, model, channel_id, enabled, priority, weight, tag) SELECT {values} WHERE {owned};")
        tag_guard = "tag IS NULL" if row["tag"] is None else f"tag = {render_sql_literal(row['tag'])}"
        ability_rollback.append(f"DELETE FROM abilities WHERE {ability_guard} AND enabled = {enabled} AND priority = {int(row['priority'])} AND weight = {int(row['weight'])} AND {tag_guard} AND {owned};")
    return forward, [*ability_rollback, *rollback]


def render_plan_sql(plan: Dict[str, Any]) -> Tuple[str, str]:
    if plan.get("scope"):
        raise ValueError("Scoped plans must use apply so unrelated live values are merged at execution time")
    forward: List[str] = ["BEGIN;"]
    rollback: List[str] = ["BEGIN;"]
    db_kind = str(plan["source"]["database_kind"])
    group_ident = quote_ident(db_kind, "group")
    key_ident = quote_ident(db_kind, "key")
    append_ledgers: Dict[int, str] = {}
    for change in plan["channels"]:
        if change["changed"] and change.get("append_only"):
            token = hashlib.sha256(json_dumps({"generated_at": plan["generated_at"], "change": change}).encode("utf-8")).hexdigest()[:20]
            ledger = quote_ident(db_kind, "newapi_append_" + token)
            append_ledgers[int(change["channel_id"])] = ledger
            # DDL precedes BEGIN because MySQL implicitly commits CREATE TABLE.
            # No IF NOT EXISTS: accidental forward replay must fail safely.
            forward.insert(0, f"CREATE TABLE {ledger} (kind VARCHAR(16) NOT NULL, group_name VARCHAR(128) NOT NULL, model VARCHAR(255) NOT NULL, PRIMARY KEY (kind, group_name, model));")
    for vendor in plan["vendors"]["creates"]:
        ts = now_timestamp()
        forward.append(
            "INSERT INTO vendors (name, description, icon, status, created_time, updated_time) VALUES "
            f"({render_sql_literal(vendor['name'])}, {render_sql_literal(vendor['description'])}, {render_sql_literal(vendor['icon'])}, {render_sql_literal(vendor['status'])}, {ts}, {ts});"
        )
        rollback.append(f"DELETE FROM vendors WHERE name = {render_sql_literal(vendor['name'])} AND deleted_at IS NULL;")

    for change in plan["channels"]:
        if not change["changed"]:
            continue
        if change.get("remove_only"):
            fields = ("models", "model_mapping", "other_info")
            def values(association):
                return {"models": ",".join(association["models"]),
                    "model_mapping": json_dumps(association["model_mapping"]) if association["model_mapping"] else "",
                    "other_info": json_dumps(association["other_info"])}
            before = change.get("before_raw_associations") or values(change["before"])
            after = values(change["after"])
            forward.append("UPDATE channels SET " + ", ".join(f"{field} = {render_sql_literal(after[field])}" for field in fields) + f" WHERE id = {int(change['channel_id'])};")
            # Reverse a retirement before undoing an append to the same channel.
            rollback.insert(1, "UPDATE channels SET " + ", ".join(f"{field} = {render_sql_literal(before[field])}" for field in fields) + f" WHERE id = {int(change['channel_id'])};")
            continue
        if change.get("append_only"):
            append_forward, append_rollback = _render_append_only_channel_sql(change, db_kind, append_ledgers[int(change["channel_id"])])
            forward.extend(append_forward)
            rollback.extend(append_rollback)
            continue
        channel_id = change["channel_id"]
        before_models = ",".join(change["before"]["models"])
        after_models = ",".join(change["after"]["models"])
        before_mapping = change["before"]["model_mapping"]
        after_mapping = change["after"]["model_mapping"]
        before_other = json_dumps(change["before"]["other_info"])
        after_other = json_dumps(change["after"]["other_info"])
        forward.append(
            "UPDATE channels SET "
            f"name = {render_sql_literal(change.get('after_name') or change.get('channel_name'))}, "
            f"{group_ident} = {render_sql_literal(change.get('after_raw_group') or change.get('group') or '')}, "
            f"models = {render_sql_literal(after_models)}, "
            f"model_mapping = {render_sql_literal(json_dumps(after_mapping) if after_mapping else '')}, "
            f"other_info = {render_sql_literal(after_other)} WHERE id = {channel_id};"
        )
        rollback.append(
            "UPDATE channels SET "
            f"name = {render_sql_literal(change.get('before_name') or change.get('channel_name'))}, "
            f"{group_ident} = {render_sql_literal(change.get('before_raw_group') or change.get('group') or '')}, "
            f"models = {render_sql_literal(before_models)}, "
            f"model_mapping = {render_sql_literal(json_dumps(before_mapping) if before_mapping else '')}, "
            f"other_info = {render_sql_literal(before_other)} WHERE id = {channel_id};"
        )
        forward.append(f"DELETE FROM abilities WHERE channel_id = {channel_id};")
        rollback.append(f"DELETE FROM abilities WHERE channel_id = {channel_id};")
        for row in change["abilities_after"]:
            forward.append(
                f"INSERT INTO abilities ({group_ident}, model, channel_id, enabled, priority, weight, tag) VALUES "
                f"({render_sql_literal(row['group'])}, {render_sql_literal(row['model'])}, {row['channel_id']}, {row['enabled']}, {row['priority']}, {row['weight']}, {render_sql_literal(row['tag'])});"
            )
        for group_name in split_csv(change["metadata"]["raw_group"]):
            for model_name in change["before"]["models"]:
                rollback.append(
                    f"INSERT INTO abilities ({group_ident}, model, channel_id, enabled, priority, weight, tag) VALUES "
                    f"({render_sql_literal(group_name)}, {render_sql_literal(model_name)}, {channel_id}, {1 if int(change['metadata']['status']) == 1 else 0}, {int(change['metadata']['priority'])}, {int(change['metadata']['weight'])}, {render_sql_literal(change['metadata']['tag'])});"
                )

    retired_models = plan.get("retired_models") or []
    if retired_models:
        retired_sql = ",".join(render_sql_literal(model) for model in retired_models)
        forward.append(f"DELETE FROM abilities WHERE model IN ({retired_sql});")
        rollback.append(f"DELETE FROM abilities WHERE model IN ({retired_sql});")
        for row in plan.get("retired_abilities_before") or []:
            enabled = ("TRUE" if row["enabled"] else "FALSE") if db_kind == "postgres" and row["enabled"] is not None else render_sql_literal(row["enabled"])
            rollback.append(f"INSERT INTO abilities ({group_ident}, model, channel_id, enabled, priority, weight, tag) VALUES ({render_sql_literal(row['group'])}, {render_sql_literal(row['model'])}, {int(row['channel_id'])}, {enabled}, {render_sql_literal(row['priority'])}, {render_sql_literal(row['weight'])}, {render_sql_literal(row['tag'])});")

    for action in plan["models"]["actions"]:
        if action["action"] == "insert":
            ts = now_timestamp()
            after = action["after"]
            forward.append(
                "INSERT INTO models (model_name, description, icon, tags, vendor_id, endpoints, status, sync_official, created_time, updated_time, name_rule) VALUES "
                f"({render_sql_literal(action['model_name'])}, {render_sql_literal(after['description'])}, {render_sql_literal(after['icon'])}, {render_sql_literal(after['tags'])}, NULL, {render_sql_literal(after['endpoints'])}, {after['status']}, {after['sync_official']}, {ts}, {ts}, {after['name_rule']});"
            )
            rollback.append(f"DELETE FROM models WHERE model_name = {render_sql_literal(action['model_name'])} AND deleted_at IS NULL;")
        elif action["action"] == "delete":
            forward.append(f"DELETE FROM models WHERE id = {action['id']};")
            if action.get("before"):
                before = action["before"]
                columns = list(before)
                rollback.append("INSERT INTO models (" + ",".join(quote_ident(db_kind, column) for column in columns) + ") VALUES (" + ",".join(render_sql_literal(before[column]) for column in columns) + ");")
        else:
            forward.append(
                "UPDATE models SET "
                f"icon = {render_sql_literal(action['after'].get('icon', ''))}, "
                f"tags = {render_sql_literal(action['after']['tags'])}, "
                f"description = {render_sql_literal(action['after']['description'])}, "
                f"endpoints = {render_sql_literal(action['after'].get('endpoints', ''))} WHERE id = {action['id']};"
            )
            rollback.append(
                "UPDATE models SET "
                f"icon = {render_sql_literal(action['before'].get('icon', ''))}, "
                f"tags = {render_sql_literal(action['before']['tags'])}, "
                f"description = {render_sql_literal(action['before']['description'])}, "
                f"endpoints = {render_sql_literal(action['before'].get('endpoints', ''))} WHERE id = {action['id']};"
            )

    model_price_after = plan["billing"].get("model_price_after") or {}
    model_price_before = plan["billing"].get("model_price_before") or {}
    if model_price_after != model_price_before:
        forward.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal('ModelPrice')};")
        forward.append(
            f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal('ModelPrice')}, {render_sql_literal(json_dumps(model_price_after))});"
        )
        rollback.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal('ModelPrice')};")
        if model_price_before:
            rollback.append(
                f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal('ModelPrice')}, {render_sql_literal(json_dumps(model_price_before))});"
            )
    model_ratio_after = plan["billing"].get("model_ratio_after") or {}
    model_ratio_before = plan["billing"].get("model_ratio_before") or {}
    if model_ratio_after != model_ratio_before:
        forward.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal('ModelRatio')};")
        forward.append(
            f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal('ModelRatio')}, {render_sql_literal(json_dumps(model_ratio_after))});"
        )
        rollback.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal('ModelRatio')};")
        if model_ratio_before:
            rollback.append(
                f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal('ModelRatio')}, {render_sql_literal(json_dumps(model_ratio_before))});"
            )
    for option_name, after in (plan["billing"].get("token_ratio_after") or {}).items():
        before = (plan["billing"].get("token_ratio_before") or {}).get(option_name) or {}
        if after == before:
            continue
        forward.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal(option_name)};")
        forward.append(
            f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal(option_name)}, {render_sql_literal(json_dumps(after))});"
        )
        rollback.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal(option_name)};")
        if before:
            rollback.append(
                f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal(option_name)}, {render_sql_literal(json_dumps(before))});"
            )
    model_price_by_group_after = plan["billing"].get("model_price_by_group_after") or {}
    model_price_by_group_before = plan["billing"].get("model_price_by_group_before") or {}
    if model_price_by_group_after != model_price_by_group_before:
        forward.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal('ModelPriceByGroup')};")
        forward.append(
            f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal('ModelPriceByGroup')}, {render_sql_literal(json_dumps(model_price_by_group_after))});"
        )
        rollback.append(f"DELETE FROM options WHERE {key_ident} = {render_sql_literal('ModelPriceByGroup')};")
        if model_price_by_group_before:
            rollback.append(
                f"INSERT INTO options ({key_ident}, value) VALUES ({render_sql_literal('ModelPriceByGroup')}, {render_sql_literal(json_dumps(model_price_by_group_before))});"
            )

    forward.append("COMMIT;")
    rollback.append("COMMIT;")
    rollback.extend(f"DROP TABLE {ledger};" for ledger in append_ledgers.values())
    return "\n".join(forward) + "\n", "\n".join(rollback) + "\n"


def allocate_vendor_ids(plan: Dict[str, Any], db: Database) -> Dict[str, int]:
    vendor_ids = {name: int(row["id"]) for name, row in plan["vendors"]["existing"].items()}
    creates = plan["vendors"]["creates"]
    if creates:
        rows = db.query_all(
            "SELECT id, name FROM vendors WHERE deleted_at IS NULL AND name IN (" + ", ".join(db.placeholder for _ in creates) + ")",
            [item["name"] for item in creates],
        )
        for row in rows:
            vendor_ids[str(row["name"])] = int(row["id"])
    return vendor_ids


def merge_model_price_option(db: Database, plan: Dict[str, Any], output_dir: Path) -> Optional[Dict[str, Any]]:
    billing = plan["billing"]
    before_map = billing.get("model_price_before") or {}
    after_map = billing.get("model_price_after") or {}
    if before_map == after_map:
        return None
    output_dir.mkdir(parents=True, exist_ok=True)
    merged_path = output_dir / "model_price_merged.json"
    merged_path.write_text(json_dumps(after_map) + "\n", encoding="utf-8")
    return {"before": before_map, "after": after_map, "output_path": str(merged_path)}


def merge_model_ratio_option(db: Database, plan: Dict[str, Any], output_dir: Path) -> Optional[Dict[str, Any]]:
    billing = plan["billing"]
    before_map = billing.get("model_ratio_before") or {}
    after_map = billing.get("model_ratio_after") or {}
    if before_map == after_map:
        return None
    output_dir.mkdir(parents=True, exist_ok=True)
    merged_path = output_dir / "model_ratio_merged.json"
    merged_path.write_text(json_dumps(after_map) + "\n", encoding="utf-8")
    return {"before": before_map, "after": after_map, "output_path": str(merged_path)}


def merge_token_ratio_options(plan: Dict[str, Any], output_dir: Path) -> Dict[str, Dict[str, Any]]:
    billing = plan["billing"]
    before_maps = billing.get("token_ratio_before") or {}
    merged: Dict[str, Dict[str, Any]] = {}
    for option_name, after_map in (billing.get("token_ratio_after") or {}).items():
        before_map = before_maps.get(option_name) or {}
        if before_map == after_map:
            continue
        output_dir.mkdir(parents=True, exist_ok=True)
        merged_path = output_dir / f"{option_name.lower()}_merged.json"
        merged_path.write_text(json_dumps(after_map) + "\n", encoding="utf-8")
        merged[option_name] = {"before": before_map, "after": after_map, "output_path": str(merged_path)}
    return merged


def merge_model_price_by_group_option(db: Database, plan: Dict[str, Any], output_dir: Path) -> Optional[Dict[str, Any]]:
    billing = plan["billing"]
    before_map = billing.get("model_price_by_group_before") or {}
    after_map = billing.get("model_price_by_group_after") or {}
    if before_map == after_map:
        return None
    output_dir.mkdir(parents=True, exist_ok=True)
    merged_path = output_dir / "model_price_by_group_merged.json"
    merged_path.write_text(json_dumps(after_map) + "\n", encoding="utf-8")
    return {"before": before_map, "after": after_map, "output_path": str(merged_path)}


def merge_announcements_option(db: Database, config_path: Path, cfg: Dict[str, Any], output_dir: Path) -> Optional[Dict[str, Any]]:
    if not config_bool(cfg.get("announcements_apply"), False):
        return None
    source_raw = str(cfg.get("announcements_source_file") or "").strip()
    if not source_raw:
        return None
    source = Path(source_raw).expanduser()
    if not source.is_absolute():
        source = (config_path.parent / source).resolve()
    announcements = _load_announcements_from_text(source)
    if not announcements:
        return None
    before = get_option(db, "console_setting.announcements") or ""
    after = json_dumps(announcements)
    if before == after:
        return None
    output_dir.mkdir(parents=True, exist_ok=True)
    merged_path = output_dir / "announcements_merged.json"
    merged_path.write_text(after + "\n", encoding="utf-8")
    return {"before": before, "after": after, "output_path": str(merged_path), "count": len(announcements), "source_path": str(source)}


def write_task_price_patch_env(plan: Dict[str, Any], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    env_path = output_dir / "task_price_patch.env"
    billing = plan["billing"]
    lines = ["# Generated by litellm_newapi_importer", f"# generated_at={plan['generated_at']}"]
    if billing["blockers"]:
        lines.append("# Not emitting TASK_PRICE_PATCH because billing blockers were detected.")
        for item in billing["blockers"]:
            lines.append(f"# blocker: {item}")
    else:
        lines.append("TASK_PRICE_PATCH=" + ",".join(dedupe_keep_order(billing["task_price_patch_models"])))
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return env_path


def apply_plan(plan: Dict[str, Any], config_path: Path, dry_run: bool) -> Dict[str, Any]:
    cfg = load_config(config_path)
    db = Database(resolve_database_url(config_path, cfg["database_url"]))
    output_dir = (config_path.parent / (cfg.get("output_dir") or "out")).resolve()
    group_ident = quote_ident(db.kind, "group")
    key_ident = quote_ident(db.kind, "key")
    results = {
        "vendors_created": 0,
        "channels_updated": 0,
        "abilities_rebuilt": 0,
        "models_inserted": 0,
        "models_updated": 0,
        "models_deleted": 0,
        "billing_applied": False,
        "billing_skipped": bool(plan["billing"]["blockers"]),
        "announcements_applied": False,
    }
    def _to_db_bool(v: Any) -> Any:
        # PostgreSQL strict boolean columns do not accept 0/1 smallint directly.
        if db.kind == "postgres":
            if isinstance(v, bool):
                return v
            if isinstance(v, (int, float)):
                return bool(v)
            if isinstance(v, str):
                s = v.strip().lower()
                if s in ("1", "true", "t", "yes", "y", "on"):
                    return True
                if s in ("0", "false", "f", "no", "n", "off"):
                    return False
        return v
    try:
        if plan.get("scope"):
            if plan["billing"]["blockers"]:
                raise ValueError("Resolve scoped billing blockers before applying")
            plan = _refresh_scoped_plan(db, plan)
            cfg["announcements_apply"] = False
        elif any(change.get("append_only") and change["changed"] for change in plan["channels"]):
            plan = copy.deepcopy(plan)
            if db.kind == "sqlite":
                db.execute("BEGIN IMMEDIATE")
            plan["channels"] = [_refresh_append_only_channel(db, change) if change.get("append_only") and change["changed"] else change for change in plan["channels"]]
        if not dry_run:
            for vendor in plan["vendors"]["creates"]:
                ts = now_timestamp()
                db.execute(
                    "INSERT INTO vendors (name, description, icon, status, created_time, updated_time) VALUES ({0}, {0}, {0}, {0}, {0}, {0})".format(db.placeholder),
                    [vendor["name"], vendor["description"], vendor["icon"], vendor["status"], ts, ts],
                )
                results["vendors_created"] += 1
            vendor_ids = allocate_vendor_ids(plan, db)
            for change in plan["channels"]:
                if not change["changed"]:
                    continue
                if change.get("remove_only"):
                    _apply_retirement_channel_change(db, change)
                    results["channels_updated"] += 1
                    continue
                after_mapping = change["after"]["model_mapping"]
                db.execute(
                    f"UPDATE channels SET name = {db.placeholder}, {group_ident} = {db.placeholder}, models = {db.placeholder}, model_mapping = {db.placeholder}, other_info = {db.placeholder} WHERE id = {db.placeholder}",
                    [
                        str(change.get("after_name") or change.get("channel_name") or ""),
                        str(change.get("after_raw_group") or change.get("group") or ""),
                        ",".join(change["after"]["models"]),
                        json_dumps(after_mapping) if after_mapping else "",
                        json_dumps(change["after"]["other_info"]),
                        change["channel_id"],
                    ],
                )
                results["channels_updated"] += 1
                if plan.get("scope") or change.get("append_only"):
                    for row in change["abilities_after"]:
                        existing = db.query_one(f"SELECT channel_id FROM abilities WHERE channel_id = {db.placeholder} AND {group_ident} = {db.placeholder} AND model = {db.placeholder}", [row["channel_id"], row["group"], row["model"]])
                        if existing is None:
                            db.execute(f"INSERT INTO abilities ({group_ident}, model, channel_id, enabled, priority, weight, tag) VALUES ({db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder})", [row["group"], row["model"], row["channel_id"], _to_db_bool(row.get("enabled")), row["priority"], row["weight"], row["tag"]])
                    continue
                db.execute(f"DELETE FROM abilities WHERE channel_id = {db.placeholder}", [change["channel_id"]])
                db.executemany(
                    f"INSERT INTO abilities ({group_ident}, model, channel_id, enabled, priority, weight, tag) VALUES ({db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder}, {db.placeholder})",
                    [
                        [
                            row["group"],
                            row["model"],
                            row["channel_id"],
                            _to_db_bool(row.get("enabled")),
                            row["priority"],
                            row["weight"],
                            row["tag"],
                        ]
                        for row in change["abilities_after"]
                    ],
                )
                results["abilities_rebuilt"] += 1
            retired_models = plan.get("retired_models") or []
            if retired_models:
                db.execute(f"DELETE FROM abilities WHERE model IN ({','.join([db.placeholder] * len(retired_models))})", retired_models)
            for action in plan["models"]["actions"]:
                action_type = action["action"]
                if action_type == "delete":
                    db.execute(f"DELETE FROM models WHERE id = {db.placeholder}", [action["id"]])
                    results["models_deleted"] += 1
                    continue
                vendor_name = action["after"].get("vendor_name")
                vendor_id = vendor_ids.get(vendor_name) if vendor_name else None
                if action_type == "insert":
                    after = action["after"]
                    ts = now_timestamp()
                    db.execute(
                        "INSERT INTO models (model_name, description, icon, tags, vendor_id, endpoints, status, sync_official, created_time, updated_time, name_rule) VALUES ({0}, {0}, {0}, {0}, {0}, {0}, {0}, {0}, {0}, {0}, {0})".format(db.placeholder),
                        [action["model_name"], after["description"], after["icon"], after["tags"], vendor_id, after["endpoints"], after["status"], after["sync_official"], ts, ts, after["name_rule"]],
                    )
                    results["models_inserted"] += 1
                else:
                    db.execute(
                        f"UPDATE models SET vendor_id = {db.placeholder}, icon = {db.placeholder}, tags = {db.placeholder}, description = {db.placeholder}, endpoints = {db.placeholder}, updated_time = {db.placeholder} WHERE id = {db.placeholder}",
                        [vendor_id, action["after"].get("icon", ""), action["after"]["tags"], action["after"]["description"], action["after"].get("endpoints", ""), now_timestamp(), action["id"]],
                    )
                    results["models_updated"] += 1
            merged_model_price = merge_model_price_option(db, plan, output_dir)
            merged_model_ratio = merge_model_ratio_option(db, plan, output_dir)
            merged_token_ratios = merge_token_ratio_options(plan, output_dir)
            merged_model_price_by_group = merge_model_price_by_group_option(db, plan, output_dir)
            merged_announcements = merge_announcements_option(db, config_path, cfg, output_dir)
            if merged_model_price:
                model_price_json = json_dumps(merged_model_price["after"])
                if get_option(db, "ModelPrice") is None:
                    db.execute(f"INSERT INTO options ({key_ident}, value) VALUES ({db.placeholder}, {db.placeholder})", ["ModelPrice", model_price_json])
                else:
                    db.execute(f"UPDATE options SET value = {db.placeholder} WHERE {key_ident} = {db.placeholder}", [model_price_json, "ModelPrice"])
                results["billing_applied"] = True
            if merged_model_ratio:
                model_ratio_json = json_dumps(merged_model_ratio["after"])
                if get_option(db, "ModelRatio") is None:
                    db.execute(f"INSERT INTO options ({key_ident}, value) VALUES ({db.placeholder}, {db.placeholder})", ["ModelRatio", model_ratio_json])
                else:
                    db.execute(f"UPDATE options SET value = {db.placeholder} WHERE {key_ident} = {db.placeholder}", [model_ratio_json, "ModelRatio"])
                results["billing_applied"] = True
            for option_name, merged in merged_token_ratios.items():
                option_json = json_dumps(merged["after"])
                if get_option(db, option_name) is None:
                    db.execute(
                        f"INSERT INTO options ({key_ident}, value) VALUES ({db.placeholder}, {db.placeholder})",
                        [option_name, option_json],
                    )
                else:
                    db.execute(
                        f"UPDATE options SET value = {db.placeholder} WHERE {key_ident} = {db.placeholder}",
                        [option_json, option_name],
                    )
                results["billing_applied"] = True
            if merged_model_price_by_group:
                model_price_by_group_json = json_dumps(merged_model_price_by_group["after"])
                if get_option(db, "ModelPriceByGroup") is None:
                    db.execute(
                        f"INSERT INTO options ({key_ident}, value) VALUES ({db.placeholder}, {db.placeholder})",
                        ["ModelPriceByGroup", model_price_by_group_json],
                    )
                else:
                    db.execute(
                        f"UPDATE options SET value = {db.placeholder} WHERE {key_ident} = {db.placeholder}",
                        [model_price_by_group_json, "ModelPriceByGroup"],
                    )
                results["billing_applied"] = True
            if merged_announcements:
                if get_option(db, "console_setting.announcements") is None:
                    db.execute(
                        f"INSERT INTO options ({key_ident}, value) VALUES ({db.placeholder}, {db.placeholder})",
                        ["console_setting.announcements", merged_announcements["after"]],
                    )
                else:
                    db.execute(
                        f"UPDATE options SET value = {db.placeholder} WHERE {key_ident} = {db.placeholder}",
                        [merged_announcements["after"], "console_setting.announcements"],
                    )
                if get_option(db, "console_setting.announcements_enabled") is None:
                    db.execute(
                        f"INSERT INTO options ({key_ident}, value) VALUES ({db.placeholder}, {db.placeholder})",
                        ["console_setting.announcements_enabled", "true"],
                    )
                else:
                    db.execute(
                        f"UPDATE options SET value = {db.placeholder} WHERE {key_ident} = {db.placeholder}",
                        ["true", "console_setting.announcements_enabled"],
                    )
                results["announcements_applied"] = True
            db.commit()
        else:
            billing_changes = [
                merge_model_price_option(db, plan, output_dir),
                merge_model_ratio_option(db, plan, output_dir),
                merge_token_ratio_options(plan, output_dir),
                merge_model_price_by_group_option(db, plan, output_dir),
                merge_announcements_option(db, config_path, cfg, output_dir),
            ]
            if any(billing_changes):
                results["billing_applied"] = True
        env_path = None if plan.get("scope") else write_task_price_patch_env(plan, output_dir)
        results["task_price_patch_env"] = str(env_path) if env_path else None
        results["output_dir"] = str(output_dir)
        return results
    except Exception:
        if not dry_run:
            db.rollback()
        raise
    finally:
        db.close()


def command_build_plan(args: argparse.Namespace) -> int:
    config_path = Path(args.config).resolve()
    plan = build_plan(config_path, only_models=getattr(args, "only_model", None), only_channel_ids=getattr(args, "channel_id", None))
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Plan written to {output}")
    print(json.dumps(plan["summary"], ensure_ascii=False, indent=2))
    if plan["issues"]["channels"] or plan["issues"]["billing"]:
        print("Issues detected:")
        for issue_type, values in plan["issues"].items():
            for item in values:
                print(f"- [{issue_type}] {item}")
    return 0


def command_render_sql(args: argparse.Namespace) -> int:
    plan = json.loads(Path(args.plan).resolve().read_text(encoding="utf-8"))
    forward_sql, rollback_sql = render_plan_sql(plan)
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    forward_path = output_dir / "apply.sql"
    rollback_path = output_dir / "rollback.sql"
    forward_path.write_text(forward_sql, encoding="utf-8")
    rollback_path.write_text(rollback_sql, encoding="utf-8")
    print(f"SQL written to {forward_path}")
    print(f"Rollback SQL written to {rollback_path}")
    return 0


def command_apply(args: argparse.Namespace) -> int:
    config_path = Path(args.config).resolve()
    plan = json.loads(Path(args.plan).resolve().read_text(encoding="utf-8"))
    result = apply_plan(plan, config_path, dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if plan["issues"]["billing"]:
        print("Billing blockers:")
        for item in plan["issues"]["billing"]:
            print(f"- {item}")
    return 0


def command_generate_config(args: argparse.Namespace) -> int:
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    script_dir = Path(__file__).resolve().parent
    litellm_config_path = Path(args.litellm_config_path).expanduser()
    if not litellm_config_path.is_absolute():
        litellm_config_path = (Path.cwd() / litellm_config_path).resolve()
    database_url = resolve_database_url(Path.cwd() / "generated-config.yaml", args.database_url)
    db = Database(database_url)
    try:
        managed_groups = list(DEFAULT_GROUPS)
        channels, issues = find_managed_channels(db, [], managed_groups)
        base_urls = dedupe_keep_order([channel.base_url for channel in channels if channel.base_url])
        notes = []
        if not channels:
            notes.append("No channels were found in new-api.channels. Fill litellm_base_urls after creating LiteLLM channels.")
        if issues:
            notes.extend(issues)
    finally:
        db.close()

    rendered = {
        "litellm_config_path": str(litellm_config_path),
        "database_url": database_url,
        "litellm_base_urls": base_urls,
        "managed_tag": MANAGED_TAG_DEFAULT,
        "channel_model_sync_mode": "initialize_empty",
        "include_models": sorted(set(_KLING_4_PRICE_PER_SECOND_CNY) | set(_VIDU_Q4_PRICE_PER_SECOND_CNY) | set(_MUSE_PUBLIC_PRICES_CNY) | set(_MAGI_2_PRICES_CNY) | set(_GATEWAY_MODEL_DESCRIPTIONS)),
        "output_dir": args.output_dir,
        "announcements_apply": False,
        "announcements_source_file": str((script_dir.parent / "newapi_admin_seed" / "assets" / "公告内容.txt").resolve()),
        "groups": {
            "default": {"billing_mode": "per_call"},
            "stable": {"billing_mode": "per_second"},
            "official": {"billing_mode": "per_second"},
        },
        "exclude_model_prefixes": ["sora2-", "kolors-"],
        "retire_models": ["kling-image-v3", "kling-video", "kling-image", "kling-omni-image"],
        "vendor_rules": copy.deepcopy(DEFAULT_VENDOR_RULES),
        "model_description_overrides": {
            "magi-2-1080p": _MAGI_2_DESCRIPTION,
            "magi-2.5-1080p": "Magi-2.5 1080P 视频生成模型。支持文生视频、图生视频、首尾帧和多模态参考。分辨率：1080P。画幅：16:9、9:16、1:1、4:3、3:4、21:9。支持 OpenAI 视频与 Ark 任务格式。输出时长：4～30 秒。素材参考：文本、首尾帧、最多 50 图＋10 视频＋10 音频，合计不超过 70 份。视频和音频各自累计不超过 30 秒，单段 4～30 秒。",
            **_MUSE_DESCRIPTIONS,
            **_GATEWAY_MODEL_DESCRIPTIONS,
            "sora-2": "Sora 2，openai最新的视频生成模型比之前的系统更加物理精准、逼真，并且更易于控制。它还支持同步对话和音效。default/stable/official支持4s/8s/12s，720x1280。",
            "gpt-image-2-2k": "GPT Image 2 2K 是我们最先进的图像生成模型，支持快速、高质量的图像生成和编辑。它支持 2K 图像尺寸和高保真图像输入。",
            "gpt-image-2-4k": "GPT Image 2 4K 是我们最先进的图像生成模型，支持快速、高质量的图像生成和编辑。它支持 4K 图像尺寸和高保真图像输入。",
            "gpt-image-2.6": "GPT Image 2.6，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-2k": "GPT Image 2.6 2K，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-4k": "GPT Image 2.6 4K，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-flare": "GPT Image 2.6 Flare，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-flare-2k": "GPT Image 2.6 Flare 2K，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-flare-4k": "GPT Image 2.6 Flare 4K，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-sunburst": "GPT Image 2.6 Sunburst，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-sunburst-2k": "GPT Image 2.6 Sunburst 2K，支持文本生成图片与参考图编辑。",
            "gpt-image-2.6-sunburst-4k": "GPT Image 2.6 Sunburst 4K，支持文本生成图片与参考图编辑。",
            "gpt-6.1-terra": "GPT-6.1 Terra，支持文本对话、代码生成和多轮推理。",
            "gpt-6.2-astra": "GPT-6.2 Astra，支持文本对话、代码生成和多轮推理。",
            "gpt-6.2-sol": "GPT-6.2 Sol，支持文本对话、代码生成和多轮推理。",
            "gpt-image-2.5-flare": "GPT Image 2.5 Flare 是 OpenAI 面向快速、高质量图像生成和编辑的轻量模型，支持灵活的图像尺寸和高保真图像输入，并提升了精确编辑和主体保持能力。",
            "gpt-image-2.5-flare-2k": "GPT Image 2.5 Flare 2K 是 OpenAI 面向快速、高质量图像生成和编辑的轻量模型，支持 2K 图像尺寸和高保真图像输入，并提升了精确编辑和主体保持能力。",
            "gpt-image-2.5-flare-4k": "GPT Image 2.5 Flare 4K 是 OpenAI 面向快速、高质量图像生成和编辑的轻量模型，支持 4K 图像尺寸和高保真图像输入，并提升了精确编辑和主体保持能力。",
            "gpt-image-2.5-sunburst": "GPT Image 2.5 Sunburst 是 OpenAI 注重画质与编辑精度的图像生成和编辑模型，支持灵活的图像尺寸和高保真图像输入，擅长精确编辑与保持参考主体。",
            "gpt-image-2.5-sunburst-2k": "GPT Image 2.5 Sunburst 2K 是 OpenAI 注重画质与编辑精度的图像生成和编辑模型，支持 2K 图像尺寸和高保真图像输入，擅长精确编辑与保持参考主体。",
            "gpt-image-2.5-sunburst-4k": "GPT Image 2.5 Sunburst 4K 是 OpenAI 注重画质与编辑精度的图像生成和编辑模型，支持 4K 图像尺寸和高保真图像输入，擅长精确编辑与保持参考主体。",
            "gpt-6.3-astra": "GPT-6.3 Astra，支持 OpenAI Chat Completions 和 Responses 接口，可用于多轮对话、推理与代码生成。",
            "gpt-6-astra": "GPT-6 Astra 是 OpenAI 面向高难度实际工作的旗舰大语言模型，擅长复杂推理、编程、计算机操作、科研分析和多步骤智能体任务，并能以更少的输出 Token 完成部分复杂工作。",
            "gpt-6-sol": "GPT-6 Sol 是 OpenAI 面向编程与智能体工作流的高性能大语言模型，适合多步骤开发、工具调用和日常专业工作，兼顾任务处理能力、速度与成本。",
            "gpt-6.1-sol": "GPT-6.1 Sol 是 OpenAI 面向复杂实际工作与智能体任务的高性能大语言模型，以更低成本提供接近 GPT-6 Astra 的能力，适合编程、推理和多步骤工具调用。",
            "gpt-6-luna": "GPT-6 Luna 是 OpenAI 面向聚焦任务与高并发工作流的高效率大语言模型，侧重响应速度和使用成本，适合批量内容处理与常规智能体任务。",
            "kling-4.0": "Kling 4.0 视频生成模型，支持文生、图生、首尾帧及全能参考，默认音画同出；最多支持 10 张参考图和 5 段参考视频，全能模式支持公网 URL 参考音频，可使用 audio_url、audio_urls 或 content 中的 audio_url，具体支持范围以请求入口和所选上游路由为准；支持生成 4～30 秒视频，固定 720P。",
            "kling-4.0-1080p": "Kling 4.0 1080P 独立计价模型，支持文生、图生、首尾帧及全能参考，默认音画同出；最多支持 10 张参考图和 5 段参考视频，全能模式支持公网 URL 参考音频，可使用 audio_url、audio_urls 或 content 中的 audio_url，具体支持范围以请求入口和所选上游路由为准；支持生成 4～30 秒视频，固定 1080P。",
            "doubao-seedance-2-0-fast-260128": "Sd 2.0 fast 720p 独立计价模型，支持文生、图生、多帧参考、全能参考，default分组支持4~15秒。",
            "doubao-seedance-2-0-fast-260128-480p": "Sd 2.0 fast 480P 独立计价模型，支持文生、图生、多帧参考、全能参考，支持4~15秒，固定480P。",
            "doubao-seedance-2-0-mini-260615": "Sd 2.0 mini 720p 独立计价模型，支持文生、图生、多帧参考、全能参考，default分组支持4~15秒。",
            "doubao-seedance-2-0-260128": "Sd 2.0 720p 视频生成模型，支持文生、图生、多帧参考、全能参考，支持4~15秒，720p。",
            "doubao-seedance-2-0-260128-480p": "Seedance 2.0 480P 独立计价模型，支持文生、图生、多帧参考、全能参考，支持4~15秒，固定480P。",
            "doubao-seedance-2-0-260128-1080p": "Sd 2.0 1080P 独立计价模型，支持文生、图生、多帧参考、全能参考，支持4~15秒，固定1080P。",
            "doubao-seedance-2-0-260128-4k": "Sd 2.0 4K 独立计价模型，支持文生、图生、多帧参考、全能参考，支持4~15秒，固定4K。",
            "sd-2-5": "Sd 2.5 视频生成模型，支持文生、图生、多模态参考及纯音频输入；最多支持 30 张图片、10 个视频和 10 个音频，且总素材数不超过 50 个；参考视频、参考音频及纯音频时长均为 2～30 秒；支持生成 4～30 秒视频，固定 720P。",
            "sd-2-5-480p": "Sd 2.5 480P 独立计价模型，支持文生、图生、多模态参考及纯音频输入；最多支持 30 张图片、10 个视频和 10 个音频，且总素材数不超过 50 个；参考视频、参考音频及纯音频时长均为 2～30 秒；支持生成 4～30 秒视频，固定 480P。",
            "sd-2-5-1080p": "Sd 2.5 1080P 独立计价模型，支持文生、图生、多模态参考及纯音频输入；最多支持 30 张图片、10 个视频和 10 个音频，且总素材数不超过 50 个；参考视频、参考音频及纯音频时长均为 2～30 秒；支持生成 4～30 秒视频，固定 1080P。",
            "wan-3.0": "Wan 3.0 720p 是阿里巴巴推出的新一代 AI 视频生成模型，支持最长 30 秒的高清视听内容创作，支持10图5音频5视频。",
            "wan-3.0-480p": "Wan 3.0 480p 是阿里巴巴推出的新一代 AI 视频生成模型，支持最长 30 秒的高清视听内容创作，支持10图5音频5视频。",
            "wan-3.0-1080p": "Wan 3.0 1080p 是阿里巴巴推出的新一代 AI 视频生成模型，支持最长 30 秒的高清视听内容创作，支持10图5音频5视频。",
            "grok-imagine-1.0-video": "Grok 超清视频模型，支持 720p。",
            "grok-imagine-video-1.5-preview": "Grok 1.5 视频模型，支持 720p。",
            "happyhorse-1.0": "HappyHorse 1.0 阿里视频生成聚合模型，通过 mode 区分文生视频、首帧图生视频、参考图生视频和视频编辑，官方支持 720P/1080P。default/stable仅支持720p。支持5~15秒。",
            "happyhorse-1.0-t2v": "HappyHorse 1.0 文生视频模型，支持 prompt、duration、ratio、resolution、watermark、seed 等参数。default/stable仅支持720p。支持5~15秒。",
            "happyhorse-1.0-i2v": "HappyHorse 1.0 首帧图生视频模型，支持 first_frame 图像与文本提示词生成视频。default/stable仅支持720p。支持5~15秒。",
            "happyhorse-1.0-r2v": "HappyHorse 1.0 参考生视频模型，支持 1~9 张 reference_image 与文本提示词生成视频。default/stable仅支持720p。支持5~15秒。",
            "happyhorse-1.0-video-edit": "HappyHorse 1.0 视频编辑模型，支持输入视频、参考图与指令式 prompt。default/stable仅支持720p。支持5~15秒。",
            "viduq3-turbo": "Vidu Q3 Turbo 视频生成模型，支持文生视频、图生视频和首尾帧生视频，覆盖 540P/720P/1080P 分辨率。支持5~15秒。",
            "vidu-q4": "Vidu Q4 视频生成模型，支持单图与多图参考，至少需要 1 张图片，最多支持 15 张参考图及 3 段 MP3 参考音频；每段音频 3～12 秒、最大 50MB，暂不支持参考视频、纯文生及指定首尾帧；支持生成 3～16 秒视频，固定 720P。",
            "vidu-q4-540p": "Vidu Q4 540P 独立计价模型，支持单图与多图参考，至少需要 1 张图片，最多支持 15 张参考图及 3 段 MP3 参考音频；每段音频 3～12 秒、最大 50MB，暂不支持参考视频、纯文生及指定首尾帧；支持生成 3～16 秒视频，固定 540P。",
            "minimax-h3": "MiniMax H3 视频生成模型，支持文生视频、图片与音频参考，支持 5~15 秒生成，resolution 支持 1440p(2k)。",
            "minimax-h3-768p": "MiniMax H3 768p 视频生成模型，支持文生视频、图片与音频参考，支持 5~15 秒生成，resolution 固定 768p。",
            "hailuo-2.3": "MiniMax Hailuo 2.3 视频生成模型，需要首帧图片，仅提交 6 秒或 10 秒，非标准时长自动降级。",
        },
        "pricing": {
            "auto_lookup_price": True,
            "lookup_script": str((script_dir / "pricing_lookup.py").resolve()),
            "lookup_inputs_dir": str((script_dir.parent.parent / "docs" / "upstream_prices").resolve()),
            "price_markup_ratio": 1.5,
            "price_markup_ratio_source_overrides": {
                "hmapi": 3.0,
                "aiapi": 1.5,
            },
            "price_markup_ratio_overrides": {},
            "price_markup_ratio_prefix_overrides": {
                "claude": 1.0,
                "gpt-6": 3.6,
            },
            "price_markup_ratio_regex_overrides": {
                r"^gpt-(?!image(?:-|$)|6(?:[.-]|$))": 1.2,
            },
            "lookup_model_aliases": {
                "doubao-seedance-2-0-fast-260128": {
                    "hmapi": ["jimeng-video-seedance-2.0-fast", "HM-Video-SD2.0Fast"],
                },
                "doubao-seedance-2-0-260128": {
                    "hmapi": ["jimeng-video-seedance-2.0", "HM-Video-SD2.0"],
                },
                "doubao-seedance-1-5-pro-251215": {
                    "hmapi": ["jimeng-video-3.5-pro", "HM-Video-SD1.5Pro"],
                },
                "doubao-seedance-1-0-pro-250528": {
                    "hmapi": ["jimeng-video-3.0-pro", "HM-Video-SD1.0"],
                },
                "doubao-seedance-1-0-pro-fast-251015": {
                    "hmapi": ["jimeng-video-3.0-fast", "HM-Video-SD1.0Fast"],
                },
                "doubao-seedance-1-0-lite-i2v-250428": {
                    "hmapi": ["jimeng-video-3.0", "HM-Video-SD1.0Mini"],
                },
                "doubao-seedance-1-0-lite-t2v-250428": {
                    "hmapi": ["jimeng-video-3.0", "HM-Video-SD1.0Mini"],
                },
                "nano-banana": {
                    "ywapi": ["gemini-2.5-flash-image-preview"],
                },
                "nano-banana-2": {
                    "ywapi": ["gemini-3.1-flash-image-preview"],
                },
                "nano-banana-2-2k": {
                    "ywapi": ["gemini-3.1-flash-image-preview"],
                },
                "nano-banana-2-4k": {
                    "ywapi": ["gemini-3.1-flash-image-preview"],
                },
                "nano-banana-pro": {
                    "ywapi": ["gemini-3-pro-image-preview"],
                },
                "nano-banana-pro-2k": {
                    "ywapi": ["gemini-3-pro-image-preview"],
                },
                "nano-banana-pro-4k": {
                    "ywapi": ["gemini-3-pro-image-preview"],
                },
                "doubao-seedream-3-0-t2i-250415": {
                    "hmapi": ["jimeng-3.0", "HM-Image-3.0"],
                },
                "doubao-seedream-4-0-250828": {
                    "hmapi": ["jimeng-4.0", "HM-Image-4.0"],
                },
                "doubao-seedream-4-5-251128": {
                    "hmapi": ["jimeng-4.5", "HM-Image-4.5"],
                },
                "doubao-seedream-5-0-260128": {
                    "hmapi": ["jimeng-5.0", "HM-Image-5.0Lite"],
                },
                "sora-2-stable": {
                    "bdwapi": ["sora-2-teshu", "sora-2-yanyu"],
                },
                "sora-2-official": {
                    "bdwapi": ["sora-2-bdwapi-official"],
                },
            },
            "lookup_source_priority_rules": [
                {"prefix": "claude", "providers": ["ywapi"], "exclusive": True},
                {"prefix": "gpt", "providers": ["ywapi"], "exclusive": True},
                {"match": "sora-2-stable", "group": "stable", "providers": ["bdwapi"], "exclusive": True},
                {"match": "sora-2", "group": "default", "providers": ["wtapi"], "exclusive": True},
                {"match": "sora-2-official", "group": "official", "providers": ["bdwapi"], "exclusive": True},
                {"match": "sora-2-pro", "group": "default", "providers": ["wtapi"], "exclusive": True},
                {"match": "sora-2-pro-stable", "group": "stable", "providers": ["wtapi"], "exclusive": True},
                {"match": "sora-2-pro-official", "group": "official", "providers": ["wtapi"], "exclusive": True},
                {"match": "doubao-seedance-2-0-fast-260128-480p", "skip": True},
                {"match": "doubao-seedance-2-0-260128-480p", "skip": True},
                {"match": "doubao-seedance-2-0-260128-1080p", "skip": True},
                {"match": "doubao-seedance-2-0-260128-4k", "skip": True},
                {"match": "sd-2-5", "skip": True},
                {"match": "sd-2-5-480p", "skip": True},
                {"match": "sd-2-5-1080p", "skip": True},
                {"match": "wan-3.0", "skip": True},
                {"match": "wan-3.0-480p", "skip": True},
                {"match": "wan-3.0-1080p", "skip": True},
                {"prefix": "doubao-seedance-", "group": "default", "providers": ["hmapi"], "exclusive": True},
                {"prefix": "doubao-seedance-", "group": "stable", "providers": ["aiapi"], "exclusive": True},
                {"prefix": "doubao-seedance-", "group": "official", "providers": ["hmapi"], "exclusive": True},
                {"prefix": "doubao-seedream-", "providers": ["hmapi"], "exclusive": True},
                {"prefix": "veo", "providers": ["wtapi"], "exclusive": True},
                {"prefix": "nano-banana", "providers": ["ywapi"], "exclusive": True},
                {"prefix": "nano-banana-2", "providers": ["ywapi"], "exclusive": True},
                {"prefix": "nano-banana-pro", "providers": ["ywapi"], "exclusive": True},
                {"prefix": "grok", "providers": ["wtapi"], "exclusive": True},
                {"prefix": "kling-4.0", "providers": ["wtapi"], "exclusive": True},
            ],
            "model_price_overrides": {},
            "model_price_by_group_overrides": {
                **{model: {"default": {"billing_mode": "per_call", "base_price": price,
                      "dimensions": {"mode": "resolution", "resolution_prices": {"1k": price, "2k": price}}}}
                   for model, price in _BANANA_IMAGE_PUBLIC_PRICES.items()},
                "magi-2-1080p": {"default": {"billing_mode": "per_second", "base_price": 0.5, "ignore_other_ratios": True, "dimensions": {"mode": "per_second", "price": 0.5}}},
                "magi-2.5-1080p": {"default": {"billing_mode": "per_second", "base_price": 0.4, "ignore_other_ratios": True, "dimensions": {"mode": "per_second", "price": 0.4}}},
                **{model: {"default": {"billing_mode": mode, "base_price": price,
                                      **({"ignore_other_ratios": True} if mode == "per_second" else {}),
                                      "dimensions": {"mode": mode, "price": price}}}
                   for model, (mode, price) in _MUSE_PUBLIC_PRICES_CNY.items()},
                "vidu-q4-540p": {
                    "default": {"billing_mode": "per_second", "base_price": 0.25,
                                "dimensions": {"mode": "per_second", "price": 0.25}},
                },
                "vidu-q4": {
                    "default": {"billing_mode": "per_second", "base_price": 0.45,
                                "dimensions": {"mode": "per_second", "price": 0.45}},
                },
                "kling-4.0": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.4,
                        "dimensions": {"mode": "per_second", "price": 0.4},
                    },
                },
                "kling-4.0-1080p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.58,
                        "dimensions": {"mode": "per_second", "price": 0.58},
                    },
                },
                "sora-2": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.15,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.15,
                        },
                    },
                    "stable": {
                        "billing_mode": "per_second",
                        "base_price": 0.1,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.1,
                        },
                    },
                },
                "sora-2-pro": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.8,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.8,
                        },
                    },
                },
                "doubao-seedance-2-0-260128": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.55,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.55,
                        },
                    },
                    "stable": {
                        "billing_mode": "per_second",
                        "base_price": 0.55,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.55,
                        },
                    },
                    "official": {
                        "billing_mode": "per_second",
                        "base_price": 1.2,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 1.2,
                        },
                    },
                },
                "doubao-seedance-2-0-fast-260128": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.4,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.4,
                        },
                    },
                    "stable": {
                        "billing_mode": "per_second",
                        "base_price": 0.4,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.4,
                        },
                    },
                    "official": {
                        "billing_mode": "per_second",
                        "base_price": 1.0,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 1.0,
                        },
                    },
                },
                "doubao-seedance-2-0-mini-260615": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.35,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.35,
                        },
                    },
                },
                "doubao-seedance-2-0-fast-260128-480p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.25,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.25,
                        },
                    },
                },
                "doubao-seedance-2-0-260128-480p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.3,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.3,
                        },
                    },
                },
                "doubao-seedance-2-0-260128-1080p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 1.4,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 1.4,
                        },
                    },
                },
                "doubao-seedance-2-0-260128-4k": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 3.5,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 3.5,
                        },
                    },
                },
                "sd-2-5": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 1.2,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 1.2,
                        },
                    },
                },
                "sd-2-5-480p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.6,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.6,
                        },
                    },
                },
                "sd-2-5-1080p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 2.4,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 2.4,
                        },
                    },
                },
                "wan-3.0": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.42,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.42,
                        },
                    },
                },
                "wan-3.0-480p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.25,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.25,
                        },
                    },
                },
                "wan-3.0-1080p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.85,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.85,
                        },
                    },
                },
                "grok-imagine-1.0-video": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.08,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.08,
                        },
                    },
                },
                "grok-imagine-video-1.5-preview": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.1,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.1,
                        },
                    },
                },
                "minimax-h3": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.25,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.25,
                        },
                    },
                },
                "minimax-h3-768p": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.16,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.16,
                        },
                    },
                },
                "hailuo-2.3": {
                    "default": {
                        "billing_mode": "per_second",
                        "base_price": 0.04,
                        "dimensions": {
                            "mode": "per_second",
                            "price": 0.04,
                        },
                    },
                },
            },
            "model_ratio_overrides": {
                "claude-opus-4-6": 2.5,
                "claude-opus-4-6-stable": 2.5,
                "claude-opus-4-6-official": 3.0,
                "claude-opus-4-7": 2.5,
                "claude-opus-4-7-stable": 2.5,
                "claude-opus-4-7-official": 3.0,
                "claude-opus-4-8": 2.5,
                "claude-opus-4-8-stable": 2.5,
                "claude-opus-4-8-official": 3.0,
                "claude-sonnet-4-6": 1.5,
                "claude-sonnet-4-6-stable": 1.5,
                "claude-sonnet-4-6-official": 1.8,
            },
            "task_price_patch_models": [],
        },
        "notes": notes,
    }
    catalog = load_yaml(Path(__file__).with_name("config.yaml"))
    catalog_models = _CANVAS_PUBLIC_MODELS | {"omni-flash-1.2"}
    rendered["include_models"] = sorted(set(rendered["include_models"]) | catalog_models)
    for model in sorted(catalog_models):
        rendered["model_description_overrides"][model] = catalog["model_description_overrides"][model]
        rendered["pricing"]["model_price_by_group_overrides"][model] = catalog["pricing"]["model_price_by_group_overrides"][model]
    rendered["model_description_overrides"] = {
        name: enrich_video_description(name, normalize_public_description(description))
        for name, description in rendered["model_description_overrides"].items()
    }
    output_path.write_text(yaml.safe_dump(rendered, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"Config written to {output_path}")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Import LiteLLM fallback models into new-api.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser("build-plan", help="Parse LiteLLM config and build an import plan JSON.")
    plan_parser.add_argument("--config", required=True, help="Path to importer config YAML.")
    plan_parser.add_argument("--output", required=True, help="Path to write import_plan.json.")
    plan_parser.add_argument("--only-model", action="append", choices=sorted(_SCOPED_PUBLIC_MODELS), help="Build a scoped public model merge plan; repeat for multiple aliases. Other models and GroupRatio are preserved.")
    plan_parser.add_argument("--channel-id", action="append", type=int, help="Required for scoped plans: explicitly select a managed default channel to append models to.")
    plan_parser.set_defaults(func=command_build_plan)

    sql_parser = subparsers.add_parser("render-sql", help="Render SQL and rollback SQL from an import plan.")
    sql_parser.add_argument("--plan", required=True, help="Path to import_plan.json.")
    sql_parser.add_argument("--output-dir", required=True, help="Directory for apply.sql and rollback.sql.")
    sql_parser.set_defaults(func=command_render_sql)

    apply_parser = subparsers.add_parser("apply", help="Apply an import plan directly to the new-api database.")
    apply_parser.add_argument("--config", required=True, help="Path to importer config YAML.")
    apply_parser.add_argument("--plan", required=True, help="Path to import_plan.json.")
    apply_parser.add_argument("--dry-run", action="store_true", help="Validate and emit artifacts without writing DB changes.")
    apply_parser.set_defaults(func=command_apply)

    config_parser = subparsers.add_parser("generate-config", help="Generate a config YAML using current LiteLLM/new-api paths and discovered channels.")
    config_parser.add_argument("--output", required=True, help="Path to write generated config YAML.")
    config_parser.add_argument("--litellm-config-path", required=True, help="Path to LiteLLM YAML config, relative paths preserved in output.")
    config_parser.add_argument("--database-url", required=True, help="Database URL for new-api.")
    config_parser.add_argument("--output-dir", default="./out", help="Artifact output directory written into the generated config.")
    config_parser.set_defaults(func=command_generate_config)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
