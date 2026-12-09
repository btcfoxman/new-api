import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest
import yaml


MODELS = ["kling-4.0", "kling-4.0-1080p"]


@pytest.fixture
def scoped_database(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("kling_scoped_importer", Path(__file__).with_name("importer.py"))
    importer = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = importer
    spec.loader.exec_module(importer)
    path = tmp_path / "newapi.db"
    connection = sqlite3.connect(path)
    connection.executescript('''
        CREATE TABLE options (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE vendors (id INTEGER PRIMARY KEY, name TEXT, description TEXT, icon TEXT, status INTEGER, created_time INTEGER, updated_time INTEGER, deleted_at TEXT);
        CREATE TABLE models (id INTEGER PRIMARY KEY, model_name TEXT, description TEXT, icon TEXT, tags TEXT, vendor_id INTEGER, endpoints TEXT, status INTEGER, sync_official INTEGER, created_time INTEGER, updated_time INTEGER, name_rule INTEGER, deleted_at TEXT);
        CREATE TABLE channels (id INTEGER PRIMARY KEY, name TEXT, status INTEGER, base_url TEXT, models TEXT, "group" TEXT, model_mapping TEXT, other_info TEXT, priority INTEGER, weight INTEGER, tag TEXT);
        CREATE TABLE abilities ("group" TEXT, model TEXT, channel_id INTEGER, enabled INTEGER, priority INTEGER, weight INTEGER, tag TEXT, PRIMARY KEY ("group", model, channel_id));
    ''')
    options = {
        "GroupRatio": {"default": 2, "stable": 3},
        "ModelPrice": {"unrelated": 8, "sora-2": 7, "kling-4.0": 99},
        "ModelRatio": {"gpt-6-sol": 123, "kling-4.0": 7},
        "CompletionRatio": {"gpt-6-sol": 777},
        "ModelPriceByGroup": {
            "unrelated": {"default": {"billing_mode": "per_call", "base_price": 8, "custom_rule": "preserve"}},
            "sora-2": {"default": {"billing_mode": "per_second", "base_price": 7}},
            "kling-4.0": {"default": {"billing_mode": "per_call", "base_price": 99}, "manual-group": {"base_price": 0.123, "custom": "preserve"}},
        },
        "console_setting.announcements": [{"title": "keep"}],
    }
    connection.executemany("INSERT INTO options VALUES (?, ?)", [(key, json.dumps(value)) for key, value in options.items()])
    connection.execute("INSERT INTO models (id,model_name,description,icon,tags,vendor_id,endpoints,status,sync_official,created_time,updated_time,name_rule) VALUES (1,'sora2-legacy','manual','manual','video',77,'manual',1,0,1,1,0)")
    connection.execute('INSERT INTO channels VALUES (1,?,?,?,?,?,?,?,?,?,?)', ["Manual default", 1, "https://litellm.test", "unrelated,kling-4.0", "default", json.dumps({"unrelated": " custom alias "}), json.dumps({"manual": True}), 7, 3, "manual"])
    connection.execute('INSERT INTO channels VALUES (2,?,?,?,?,?,?,?,?,?,?)', ["Manual stable", 1, "https://litellm.test", "unrelated", "stable", "{}", "{}", 9, 4, "stable"])
    connection.execute('INSERT INTO channels VALUES (3,?,?,?,?,?,?,?,?,?,?)', ["Special free channel", 1, "https://litellm.test", "unrelated", "default", "{}", "{}", 0, 1, "free"])
    connection.executemany('INSERT INTO abilities VALUES (?,?,?,?,?,?,?)', [("default", "unrelated", 1, 0, 99, 22, "custom"), ("default", "kling-4.0", 1, 0, 77, 55, "keep-disabled"), ("stable", "unrelated", 2, 0, 42, 10, "stable")])
    connection.commit()
    connection.close()
    litellm = tmp_path / "litellm.yaml"
    litellm.write_text(yaml.safe_dump({"model_list": [{"model_name": model} for model in [*MODELS, "sora-2"]], "router_settings": {"fallbacks": [{model: []} for model in [*MODELS, "sora-2"]]}}), encoding="utf-8")
    config = tmp_path / "config.yaml"
    config.write_text(yaml.safe_dump({
        "database_url": "sqlite:///" + path.as_posix(), "litellm_config_path": str(litellm),
        "litellm_base_urls": ["https://litellm.test"], "output_dir": "artifacts",
        "announcements_apply": True, "announcements_source_file": "missing-announcements.txt",
        "pricing": {"model_price_by_group_overrides": {"sora-2": {"default": {"billing_mode": "per_call", "base_price": 999}}}},
    }), encoding="utf-8")

    def fake_prices(**_kwargs):
        traces = {model: importer._build_kling_4_group_trace(model) for model in MODELS}
        traces["sora-2"] = {"default": {"billing_mode": "per_call", "final_price": 999}}
        return {"kling-4.0": 0.4, "kling-4.0-1080p": 0.58, "sora-2": 999}, {"stable": [], "official": []}, {"by_model_group": traces, "fixed_models": ["sora-2"]}

    monkeypatch.setattr(importer, "build_auto_price_from_lookup", fake_prices)
    monkeypatch.setattr(importer, "build_auto_description_from_lookup", lambda *_args, **_kwargs: ({}, {}))
    return importer, config, path, options


def read_state(path):
    connection = sqlite3.connect(path)
    state = {
        "options": {key: json.loads(value) for key, value in connection.execute("SELECT key,value FROM options")},
        "channels": list(connection.execute("SELECT * FROM channels ORDER BY id")),
        "abilities": list(connection.execute('SELECT * FROM abilities ORDER BY "group",model,channel_id')),
        "models": list(connection.execute("SELECT * FROM models ORDER BY id")),
        "vendors": list(connection.execute("SELECT * FROM vendors ORDER BY id")),
    }
    connection.close()
    return state


def test_scoped_apply_preserves_unrelated_prices_rules_channels_and_ability_settings(scoped_database):
    importer, config, path, original_options = scoped_database
    before = read_state(path)
    plan = importer.build_plan(config, only_models=MODELS, only_channel_ids=[1])
    assert plan["scope"]["models"] == MODELS
    assert set(plan["billing"]["model_price_after"]) == set(MODELS)
    assert {action["model_name"] for action in plan["models"]["actions"]} == set(MODELS)
    assert [channel["channel_id"] for channel in plan["channels"]] == [1]

    # A later edit to another model must survive applying an already reviewed plan.
    connection = sqlite3.connect(path)
    current_prices = dict(original_options["ModelPrice"], concurrent_model=1234)
    connection.execute("UPDATE options SET value=? WHERE key='ModelPrice'", [json.dumps(current_prices)])
    connection.execute("UPDATE channels SET models=models||',concurrent-model' WHERE id=1")
    connection.commit()
    connection.close()
    result = importer.apply_plan(plan, config, dry_run=False)
    after = read_state(path)
    assert result["task_price_patch_env"] is None
    assert not (config.parent / "artifacts/task_price_patch.env").exists()
    assert after["options"]["ModelPrice"] == {**current_prices, "kling-4.0": 0.2, "kling-4.0-1080p": 0.29}
    assert after["options"]["ModelRatio"] == {"gpt-6-sol": 123}
    for key in ("GroupRatio", "CompletionRatio", "console_setting.announcements"):
        assert after["options"][key] == original_options[key]
    groups = after["options"]["ModelPriceByGroup"]
    for model in ("unrelated", "sora-2"):
        assert groups[model] == original_options["ModelPriceByGroup"][model]
    for model, price in (("kling-4.0", 0.2), ("kling-4.0-1080p", 0.29)):
        assert groups[model]["default"]["billing_mode"] == "per_second"
        assert groups[model]["default"]["dimensions"] == {"mode": "per_second", "price": price}
    assert groups["kling-4.0"]["manual-group"] == original_options["ModelPriceByGroup"]["kling-4.0"]["manual-group"]
    default = after["channels"][0]
    assert default[1] == "Manual default"
    assert set(default[4].split(',')) == {"unrelated", "kling-4.0", "kling-4.0-1080p", "concurrent-model"}
    assert json.loads(default[6]) == {"unrelated": " custom alias "}
    assert default[5] == "default"
    assert json.loads(default[7]) == {"manual": True}
    assert after["channels"][1:] == before["channels"][1:]
    assert set(before["abilities"]).issubset(set(after["abilities"]))
    assert len(after["abilities"]) == len(before["abilities"]) + 1
    assert after["models"][0] == before["models"][0]


@pytest.mark.parametrize("option,value", [("GroupRatio", {"default": 3}), ("ModelPrice", {"kling-4.0": 77}), ("ModelPriceByGroup", {"kling-4.0": {"default": {"base_price": 77}}})])
def test_scoped_apply_rejects_changed_target_prices_or_group_ratio_without_writes(scoped_database, option, value):
    importer, config, path, _options = scoped_database
    plan = importer.build_plan(config, only_models=MODELS, only_channel_ids=[1])
    connection = sqlite3.connect(path)
    connection.execute("UPDATE options SET value=? WHERE key=?", [json.dumps(value), option])
    connection.commit()
    connection.close()
    before = read_state(path)
    with pytest.raises(ValueError, match="changed"):
        importer.apply_plan(plan, config, dry_run=False)
    assert read_state(path) == before


def test_scoped_dry_run_and_sql_export_do_not_mutate_database(scoped_database):
    importer, config, path, _options = scoped_database
    plan = importer.build_plan(config, only_models=MODELS, only_channel_ids=[1])
    before = read_state(path)
    importer.apply_plan(plan, config, dry_run=True)
    assert read_state(path) == before
    with pytest.raises(ValueError, match="merged"):
        importer.render_plan_sql(plan)


def test_scoped_apply_is_idempotent_and_rejects_other_models(scoped_database):
    importer, config, path, _options = scoped_database
    with pytest.raises(ValueError, match="only supports"):
        importer.build_plan(config, only_models=["sora-2"], only_channel_ids=[1])
    plan = importer.build_plan(config, only_models=MODELS, only_channel_ids=[1])
    importer.apply_plan(plan, config, dry_run=False)
    before = read_state(path)
    # Reusing an already-applied reviewed plan must also avoid duplicate rows.
    importer.apply_plan(plan, config, dry_run=False)
    after = read_state(path)
    assert after["options"] == before["options"]
    assert after["channels"] == before["channels"]
    assert after["abilities"] == before["abilities"]
    assert len(after["models"]) == len(before["models"])
    assert len(after["vendors"]) == len(before["vendors"])


def test_scoped_selection_includes_standalone_litellm_aliases(scoped_database):
    importer, config, path, _options = scoped_database
    litellm = config.parent / "litellm.yaml"
    data = yaml.safe_load(litellm.read_text(encoding="utf-8"))
    data["router_settings"]["fallbacks"] = [{"sora-2": []}]
    litellm.write_text(yaml.safe_dump(data), encoding="utf-8")
    before = read_state(path)
    plan = importer.build_plan(config, only_models=MODELS, only_channel_ids=[1])
    assert plan["scope"]["models"] == MODELS
    assert read_state(path) == before


def test_scoped_selection_requires_explicit_valid_default_channel(scoped_database):
    importer, config, path, _options = scoped_database
    before = read_state(path)
    with pytest.raises(ValueError, match="explicit"):
        importer.build_plan(config, only_models=MODELS)
    with pytest.raises(ValueError, match="managed default"):
        importer.build_plan(config, only_models=MODELS, only_channel_ids=[2])
    with pytest.raises(ValueError, match="Every selected"):
        importer.build_plan(config, only_models=MODELS, only_channel_ids=[1, 999])
    assert read_state(path) == before


def test_scoped_apply_rejects_a_changed_channel_upstream(scoped_database):
    importer, config, path, _options = scoped_database
    plan = importer.build_plan(config, only_models=MODELS, only_channel_ids=[1])
    connection = sqlite3.connect(path)
    connection.execute("UPDATE channels SET base_url='https://different-provider.test' WHERE id=1")
    connection.commit()
    connection.close()
    before = read_state(path)
    with pytest.raises(ValueError, match="channel changed"):
        importer.apply_plan(plan, config, dry_run=False)
    assert read_state(path) == before


def test_scoped_apply_preserves_later_manual_prices_in_other_target_groups(scoped_database):
    importer, config, path, options = scoped_database
    plan = importer.build_plan(config, only_models=MODELS, only_channel_ids=[1])
    groups = options["ModelPriceByGroup"]
    groups["kling-4.0"]["manual-group"]["base_price"] = 0.987
    groups["kling-4.0"]["new-manual-group"] = {"base_price": 0.456, "custom": "later"}
    connection = sqlite3.connect(path)
    connection.execute("UPDATE options SET value=? WHERE key='ModelPriceByGroup'", [json.dumps(groups)])
    connection.commit()
    connection.close()
    importer.apply_plan(plan, config, dry_run=False)
    after = read_state(path)["options"]["ModelPriceByGroup"]["kling-4.0"]
    assert after["default"]["dimensions"]["price"] == 0.2
    assert after["manual-group"] == groups["kling-4.0"]["manual-group"]
    assert after["new-manual-group"] == groups["kling-4.0"]["new-manual-group"]
