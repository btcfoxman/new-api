"""Real SQLite checks for existing brand bindings during full reimport."""
import sqlite3
from pathlib import Path

import pytest
import yaml

from kling_standard_reimport_smoke_test import standard_database
from kling_scoped_import_smoke_test import scoped_database


def seed_brand_aliases(importer, config, path, *, exact_alias=False):
    connection = sqlite3.connect(path)
    vendors = [(12, "KlingAI"), (9, "Vidu")]
    if not connection.execute("SELECT id FROM vendors WHERE name='Kling'").fetchone():
        vendors.insert(0,(6,"Kling"))
    if exact_alias:
        vendors.append((16, "Kling(可灵)"))
    connection.executemany(
        "INSERT INTO vendors VALUES (?,?,?,?,?,?,?,?)",
        [(number, name, "preserve vendor", "Kling.Color" if name != "Vidu" else "Vidu", 1, 1, 2, None)
         for number, name in vendors],
    )
    for model, vendor_id in (("kling-4.0", 12), ("kling-4.0-1080p", 12)):
        connection.execute(
            "INSERT INTO models (model_name,description,icon,tags,vendor_id,endpoints,status,sync_official,created_time,updated_time,name_rule) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [model, "Existing public description", "Kling.Color", "视频", vendor_id,
             importer._endpoints_json_for_model(model, "视频"), 0, 0, 10, 11, 0],
        )
    connection.commit()
    connection.close()
    cfg = importer.load_config(config)
    litellm = Path(cfg["litellm_config_path"])
    source = yaml.safe_load(litellm.read_text(encoding="utf-8"))
    source["model_list"].extend({"model_name": name} for name in (
        "kling-pre-4.5-480p", "kling-pre-4.5-1080p", "vidu-q4", "vidu-q4-540p"))
    source["router_settings"]["fallbacks"].extend({name: []} for name in (
        "kling-pre-4.5-480p", "kling-pre-4.5-1080p", "vidu-q4", "vidu-q4-540p"))
    litellm.write_text(yaml.safe_dump(source), encoding="utf-8")


def brand_state(path):
    with sqlite3.connect(path) as connection:
        vendors = connection.execute("SELECT * FROM vendors ORDER BY id").fetchall()
        # Importer updates updated_time, so compare every other actual model column.
        models = dict((row[0], row[1:]) for row in connection.execute(
            "SELECT model_name,id,description,icon,tags,vendor_id,endpoints,status,sync_official,created_time,name_rule,deleted_at FROM models ORDER BY id"))
    return {"vendors": vendors, "models": models}


@pytest.mark.parametrize("exact_alias", [False, True])
def test_full_reimport_consolidates_approved_kling_models_and_preserves_others(standard_database, exact_alias):
    importer, config, path = standard_database
    seed_brand_aliases(importer, config, path, exact_alias=exact_alias)
    before = brand_state(path)
    plan = importer.build_plan(config)
    assert brand_state(path) == before  # Planning must remain read-only.
    assert not plan["vendors"]["creates"]
    actions = {row["model_name"]: row for row in plan["models"]["actions"]}
    canonical_id=plan['vendors']['resolved_ids']['Kling']
    for model, vendor_id in (("kling-4.0", canonical_id), ("kling-4.0-1080p", canonical_id)):
        vendor_name = actions[model]["after"]["vendor_name"]
        assert plan["vendors"]["resolved_ids"][vendor_name] == vendor_id
    expected_new_kling_vendor = canonical_id
    for model in ("kling-pre-4.5-480p", "kling-pre-4.5-1080p"):
        name = actions[model]["after"]["vendor_name"]
        assert plan["vendors"]["resolved_ids"][name] == expected_new_kling_vendor
    for model in ("vidu-q4", "vidu-q4-540p"):
        assert actions[model]["after"]["vendor_name"] == "Vidu"
        assert plan["vendors"]["resolved_ids"]["Vidu"] == 9
    result = importer.apply_plan(plan, config, dry_run=False)
    assert result["vendors_created"] == 0
    after = brand_state(path)
    assert after["vendors"] == before["vendors"]
    for model, fields in before["models"].items():
        expected=list(fields)
        if model in {'kling-4.0','kling-4.0-1080p'}:
            expected[4]=canonical_id
            expected[1]=actions[model]['after']['description']
        assert after["models"][model] == tuple(expected)
    for model in ("kling-pre-4.5-480p", "kling-pre-4.5-1080p"):
        assert after["models"][model][4] == expected_new_kling_vendor
    for model in ("vidu-q4", "vidu-q4-540p"):
        assert after["models"][model][4] == 9
    # A second full apply must not invent another brand vendor either.
    importer.apply_plan(importer.build_plan(config), config, dry_run=False)
    assert brand_state(path) == after


def test_unknown_vendor_name_is_not_guessed_as_kling(standard_database):
    importer, config, path = standard_database
    seed_brand_aliases(importer, config, path)
    db = importer.Database("sqlite:///" + path.as_posix())
    try:
        plan = importer.ensure_vendor_plan(db, ["kling-image"], [{"prefix": "kling", "vendor": "KlingCloud"}])
    finally:
        db.close()
    assert [row["name"] for row in plan["creates"]] == ["KlingCloud"]
    assert plan["resolved_ids"] == {"KlingCloud": None}


def test_inactive_klingai_binding_moves_only_approved_models_to_kling(standard_database):
    importer, config, path = standard_database
    seed_brand_aliases(importer, config, path)
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE vendors SET status=0 WHERE id=12")
    before = brand_state(path)
    plan = importer.build_plan(config)
    assert brand_state(path) == before
    actions = {row["model_name"]: row for row in plan["models"]["actions"]}
    assert actions["kling-4.0"]["after"]["vendor_name"] == "Kling"
    assert actions["kling-pre-4.5-480p"]["after"]["vendor_name"] == "Kling"
    importer.apply_plan(plan, config, dry_run=False)
    assert brand_state(path)["vendors"] == before["vendors"]
