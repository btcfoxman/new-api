"""Update selected model descriptions and endpoints without changing billing or routing."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time

import importer


def apply_metadata(database_url: str, config_path: Path, models: list[str],
                   output_root: Path, *, dry_run: bool = False) -> dict:
    selected = sorted(set(models))
    if not selected:
        raise ValueError("Select at least one existing model")
    config = importer.load_config(config_path)
    descriptions = config.get("model_description_overrides") or {}
    if any(not str(descriptions.get(model) or "").strip() for model in selected):
        raise ValueError("Every selected model needs an explicit maintained description")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = Path(output_root) / ("metadata-only-" + stamp)
    output.mkdir(parents=True, exist_ok=False)
    db = importer.Database(database_url)
    try:
        if db.kind == "postgres":
            db.execute("SET LOCAL lock_timeout = '5s'")
            db.execute("SET LOCAL statement_timeout = '20s'")
        elif db.kind == "sqlite":
            db.execute("BEGIN IMMEDIATE")
        marks = ",".join([db.placeholder] * len(selected))
        sql = f"SELECT * FROM models WHERE deleted_at IS NULL AND model_name IN ({marks}) ORDER BY model_name"
        rows = db.query_all(sql + (" FOR UPDATE" if db.kind != "sqlite" else ""), selected)
        if len(rows) != len(selected) or {row["model_name"] for row in rows} != set(selected):
            raise ValueError("Selected model metadata must exist exactly once; no records were changed")
        changes = []
        for row in rows:
            model = row["model_name"]
            endpoints = json.loads(row.get("endpoints") or "{}")
            if not isinstance(endpoints, dict):
                raise ValueError("Existing endpoints must be a JSON object")
            endpoints.update(json.loads(importer._endpoints_json_for_model(model, importer._infer_model_tag(model))))
            description = importer.enrich_video_description(model, importer.normalize_public_description(descriptions[model]))
            changes.append({"model": model, "description": description, "endpoints": endpoints,
                            "changed": row.get("description") != description or json.loads(row.get("endpoints") or "{}") != endpoints})
        (output / "before-models.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        if not dry_run:
            for row, change in zip(rows, changes):
                if change["changed"]:
                    db.execute(f"UPDATE models SET description={db.placeholder},endpoints={db.placeholder},updated_time={db.placeholder} WHERE id={db.placeholder}",
                               [change["description"], json.dumps(change["endpoints"], ensure_ascii=False, separators=(",", ":")), int(time.time()), row["id"]])
            for before, observed, change in zip(rows, db.query_all(sql, selected), changes):
                if observed["description"] != change["description"] or json.loads(observed["endpoints"]) != change["endpoints"]:
                    raise RuntimeError("Model metadata transaction verification failed")
                protected = set(before) - {"description", "endpoints", "updated_time"}
                if any(before[key] != observed[key] for key in protected):
                    raise RuntimeError("Protected model fields changed during metadata update")
            db.commit()
        else:
            db.rollback()
        result = {"applied": not dry_run, "models": changes,
                  "updated_model_count": sum(change["changed"] for change in changes) if not dry_run else 0,
                  "pricing_updates": 0, "channel_updates": 0, "output": str(output)}
        (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    import argparse
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.yaml"))
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("out"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not os.environ.get("DATABASE_URL"):
        raise SystemExit("Set DATABASE_URL in the process environment")
    try:
        result = apply_metadata(os.environ["DATABASE_URL"], args.config, args.model, args.output, dry_run=args.dry_run)
    except Exception as error:
        print(json.dumps({"applied": False, "error_type": type(error).__name__}))
        raise SystemExit(1) from None
    print(json.dumps(result, ensure_ascii=False))
