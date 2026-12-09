"""Refresh public display descriptions without touching prices or routing."""
import json
from pathlib import Path
import time
import importer

def apply_descriptions(database_url, config_path, output, *, dry_run=False):
    config=importer.load_config(Path(config_path))
    overrides=config.get("model_description_overrides") or {}
    db=importer.Database(database_url)
    try:
        if db.kind=="sqlite":
            db.execute("BEGIN IMMEDIATE")
        elif db.kind=="postgres":
            db.execute("SET LOCAL lock_timeout = '5s'")
            db.execute("SET LOCAL statement_timeout = '20s'")
        lock=" FOR UPDATE" if db.kind in ("postgres","mysql") else ""
        rows=db.query_all("SELECT id,model_name,description FROM models WHERE deleted_at IS NULL ORDER BY id"+lock)
        changes=[]
        for row in rows:
            model=row["model_name"]
            original=str(row.get("description") or "")
            # Enrich existing text; an empty description may use a maintained override.
            after=importer.enrich_video_description(model, importer.normalize_public_description(original or overrides.get(model,"")))
            if original != after:
                changes.append({"id":row["id"],"model":model,"before":original,"after":after})
        Path(output).mkdir(parents=True,exist_ok=True)
        (Path(output)/"description-plan.json").write_text(json.dumps(changes,ensure_ascii=False,indent=2),encoding="utf-8")
        if not dry_run:
            for row in changes:
                db.execute(f"UPDATE models SET description={db.placeholder},updated_time={db.placeholder} WHERE id={db.placeholder}",
                    [row["after"],int(time.time()),row["id"]])
            db.commit()
        else:
            db.rollback()
        return {"applied":not dry_run,"changed":len(changes),"models":[r["model"] for r in changes],
                "pricing_updates":0,"channel_updates":0,"endpoint_updates":0}
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()
