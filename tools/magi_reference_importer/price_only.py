"""Apply explicit default-group prices without changing model or channel metadata."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

import importer
from reference_video_policy import legacy_doubao, apply_plan_rules


OPTION_KEYS = ("GroupRatio", "ModelPrice", "ModelPriceByGroup")


def build_changes(raw_options: dict, config: dict, models: list[str]) -> tuple[dict, list[dict]]:
    selected = list(dict.fromkeys(models))
    if not selected:
        raise ValueError("At least one price model is required")
    parsed = {key: json.loads(raw_options[key]) for key in OPTION_KEYS}
    if not all(isinstance(value, dict) for value in parsed.values()):
        raise ValueError("Pricing options must be JSON objects")
    ratio = parsed["GroupRatio"].get("default", 1)
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not math.isfinite(ratio) or ratio <= 0:
        raise ValueError("Default GroupRatio must be finite and positive")
    overrides = config["pricing"].get("model_price_by_group_overrides") or {}
    after = copy.deepcopy(parsed)
    report = []
    for model in selected:
        if legacy_doubao(model):
            report.append({"model": model, "preserved": True, "reason": "legacy live pricing is protected"})
            continue
        public_rule = (overrides.get(model) or {}).get("default")
        if not isinstance(public_rule, dict):
            raise ValueError("Selected model needs an explicit default-group price")
        price = public_rule.get("base_price")
        dimensions = public_rule.get("dimensions") or {}
        if (public_rule.get("billing_mode") != "per_second" or dimensions.get("mode") != "per_second"
                or isinstance(price, bool) or not isinstance(price, (int, float))
                or not math.isfinite(price) or price <= 0 or dimensions.get("price") != price):
            raise ValueError("Price-only import requires an explicit positive per-second price")
        current_groups = after["ModelPriceByGroup"].get(model)
        if not isinstance(current_groups, dict) or "default" not in current_groups or model not in after["ModelPrice"]:
            raise ValueError("Price-only import requires an existing default-group model")
        # These overrides are final public CNY prices, as in the regular
        # importer. Reuse its GroupRatio conversion and do not apply markup twice.
        stored_rule = importer._apply_group_ratio_to_rule_prices(copy.deepcopy(public_rule), float(ratio))
        selected_rules = {model: {"default": stored_rule}}
        apply_plan_rules(selected_rules, {model: copy.deepcopy(current_groups)}, [model],
                         lambda name: importer.resolve_vendor(name, importer.DEFAULT_VENDOR_RULES))
        after["ModelPrice"][model] = stored_rule["base_price"]
        current_groups["default"] = stored_rule
        report.append({"model": model, "billing_mode": "per_second", "currency": "CNY",
                       "public_price_per_second": price, "group_ratio": ratio,
                       "stored_price": stored_rule["base_price"]})
    for key in ("ModelPrice", "ModelPriceByGroup"):
        assert {k: v for k, v in after[key].items() if k not in selected} == {
            k: v for k, v in parsed[key].items() if k not in selected}
    for model in selected:
        if legacy_doubao(model):
            continue
        assert {k: v for k, v in after["ModelPriceByGroup"][model].items() if k != "default"} == {
            k: v for k, v in parsed["ModelPriceByGroup"][model].items() if k != "default"}
    assert after["GroupRatio"] == parsed["GroupRatio"]
    return after, report


def apply_prices(database_url: str, config_path: Path, models: list[str], output_root: Path) -> dict:
    config = importer.load_config(config_path)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = output_root / ("price-only-" + stamp)
    output.mkdir(parents=True, exist_ok=False)
    database = importer.Database(database_url)
    try:
        key = importer.quote_ident(database.kind, "key")
        if database.kind == "postgres":
            database.execute("SET LOCAL lock_timeout = '5s'")
            database.execute("SET LOCAL statement_timeout = '20s'")
        elif database.kind == "sqlite":
            database.execute("BEGIN IMMEDIATE")
        placeholders = ",".join([database.placeholder] * len(OPTION_KEYS))
        sql = f"SELECT {key},value FROM options WHERE {key} IN ({placeholders}) ORDER BY {key}"
        rows = database.query_all(sql + (" FOR UPDATE" if database.kind != "sqlite" else ""), OPTION_KEYS)
        before = {row["key"]: row["value"] for row in rows}
        if set(before) != set(OPTION_KEYS):
            raise ValueError("Existing pricing options are required")
        after, prices = build_changes(before, config, models)
        (output / "before-options.json").write_text(json.dumps(before, ensure_ascii=False, indent=2), encoding="utf8")
        changed = []
        for option in ("ModelPrice", "ModelPriceByGroup"):
            if json.loads(before[option]) == after[option]:
                continue
            database.execute(f"UPDATE options SET value={database.placeholder} WHERE {key}={database.placeholder}",
                             [json.dumps(after[option], ensure_ascii=False, separators=(",", ":")), option])
            changed.append(option)
        observed = {row["key"]: json.loads(row["value"]) for row in database.query_all(sql, OPTION_KEYS)}
        if observed != after:
            raise RuntimeError("Pricing transaction verification failed")
        result = {"applied": True, "models": prices, "updated_options": changed,
                  "other_models_and_groups_preserved": True, "group_ratio_unchanged": True,
                  "channel_updates": 0, "model_metadata_updates": 0,
                  "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
                  "output": str(output), "applied_at": datetime.now(timezone.utc).isoformat()}
        (output / "after-options.json").write_text(json.dumps(after, ensure_ascii=False, indent=2), encoding="utf8")
        database.commit()
        (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
        return result
    except BaseException:
        database.rollback()
        raise
    finally:
        database.close()
