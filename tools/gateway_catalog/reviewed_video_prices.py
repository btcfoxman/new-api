"""Scoped, repeatable rollout of the explicitly reviewed public video tariffs."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

import yaml

import importer
from reference_video_policy import TARGET_PRICES, FINAL_PUBLIC_PRICES, reference_enabled, reference_rule, public_price


def prepare_config(source, database_url, litellm_config, channel_ids, output):
    source = Path(source).resolve()
    config = importer.load_config(source)
    channel_ids = list(dict.fromkeys(channel_ids))
    if not channel_ids:
        raise ValueError("Select the default channel explicitly")
    db = importer.Database(database_url)
    try:
        marks = ",".join(db.placeholder for _ in channel_ids)
        group = importer.quote_ident(db.kind, "group")
        channels = db.query_all(f"SELECT id,base_url,{group} FROM channels WHERE id IN ({marks})", channel_ids)
        if {row["id"] for row in channels} != set(channel_ids) or any(row["group"] != "default" for row in channels):
            raise ValueError("Every selected channel must be an existing default-group channel")
    finally:
        db.close()
    config.update(database_url=database_url,
                  litellm_config_path=str(Path(litellm_config).resolve()),
                  litellm_base_urls=sorted({row["base_url"] for row in channels}),
                  announcements_apply=False, output_dir=str(output.resolve()))
    for key in ("lookup_script", "lookup_inputs_dir"):
        value = config.get("pricing", {}).get(key)
        if value and not Path(value).is_absolute():
            config["pricing"][key] = str((source.parent / value).resolve())
    target = output / "config.private.yaml"
    target.write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8")
    target.chmod(0o600)
    return target


def enforce_reviewed_scope(plan):
    selected = set(TARGET_PRICES)
    if set(plan.get("scope", {}).get("models", [])) != selected:
        raise ValueError("The rollout must contain exactly the reviewed tariff models")
    if plan["billing"]["blockers"] or plan.get("removed_models") or plan.get("retired_models"):
        raise ValueError("The scoped rollout contains blockers or model removals")
    for stem in ("model_price", "model_price_by_group", "model_ratio"):
        if set(plan["billing"][stem + "_after"]) - selected:
            raise ValueError("Unrelated model billing entered the scoped plan")
    ratio = plan["scope"]["default_group_ratio"]
    rows = []
    for model, target in TARGET_PRICES.items():
        groups = plan["billing"]["model_price_by_group_after"][model]
        rule = groups["default"]
        price = public_price(model)
        expected = importer._normalize_price_for_group_ratio(price, ratio)
        if rule.get("billing_mode") != "per_second" or rule.get("base_price") != expected or rule.get("dimensions") != {"mode": "per_second", "price": expected}:
            raise ValueError("A reviewed price was overridden by another price source")
        enabled = reference_enabled(model, importer.resolve_vendor(model, importer.DEFAULT_VENDOR_RULES))
        # This named rollout explicitly changes the default group's policy.
        # Ordinary reimports continue preserving independent live group choices.
        if enabled:
            rule["reference_video"] = reference_rule(model)
        else:
            rule.pop("reference_video", None)
        rows.append({"model": model, "discount_target": None if model in FINAL_PUBLIC_PRICES else target,
                     "price_per_second": format(price, ".2f"),
                     "reference_video": enabled,
                     "max_reference_seconds": rule.get("reference_video", {}).get("max_seconds")})
    return rows


def run(source, database_url, litellm_config, channel_ids, output_root, *, dry_run=False):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = Path(output_root).resolve() / ("reviewed-video-" + stamp)
    output.mkdir(parents=True, exist_ok=False)
    generated = prepare_config(source, database_url, litellm_config, channel_ids, output)
    plan = importer.build_plan(generated, only_models=list(TARGET_PRICES), only_channel_ids=channel_ids)
    rows = enforce_reviewed_scope(plan)
    (output / "plan.private.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {"applied": False, "models": rows, "group": "default",
               "models_to_insert": [a["model_name"] for a in plan["models"]["actions"] if a["action"] == "insert"],
               "channels": [c["channel_id"] for c in plan["channels"]],
               "other_models_and_groups_preserved": True, "output": str(output)}
    (output / "review.safe.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if not dry_run:
        summary["apply_result"] = importer.apply_plan(plan, generated, dry_run=False)
        summary["applied"] = True
        (output / "result.safe.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
