"""Verify transactional tariff updates preserve every unselected price and binding."""
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest
import yaml


sys.path.insert(0, str(Path(__file__).resolve().parent))
import reviewed_video_prices as subject
from reference_video_policy import TARGET_PRICES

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


def test_reviewed_rollout_preview_then_apply_preserves_unrelated_data(scoped_database, tmp_path, monkeypatch):
    importer, config, path, _ = scoped_database
    monkeypatch.setattr(subject, "importer", importer)
    routes = config.parent / "litellm.yaml"
    routes.write_text(yaml.safe_dump({"model_list": [{"model_name": name} for name in TARGET_PRICES],
        "router_settings": {"fallbacks": [{name: []} for name in TARGET_PRICES]}}), encoding="utf-8")
    protected = ["minimax-h3", "minimax-h3-768p", "wan-3.0", "doubao-seedance-2-0-260128"]
    with sqlite3.connect(path) as db:
        for key in ("ModelPrice", "ModelPriceByGroup"):
            values = json.loads(db.execute('SELECT value FROM options WHERE key=?', [key]).fetchone()[0])
            for name in protected:
                values[name] = 7.123456 if key == "ModelPrice" else {
                    "default": {"billing_mode": "per_second", "base_price": 7.123456,
                                "reference_video": None, "custom": "keep"}}
            db.execute('UPDATE options SET value=? WHERE key=?', [json.dumps(values), key])
    before = read_state(path)
    args = (config, "sqlite:///" + str(path), routes, [1], tmp_path / "audit")
    preview = subject.run(*args, dry_run=True)
    assert preview["applied"] is False and len(preview["models"]) == 22
    assert read_state(path) == before
    result = subject.run(*args)
    assert result["applied"] is True
    after = read_state(path)
    for key, values in before["options"].items():
        if key in {"ModelPrice", "ModelPriceByGroup", "ModelRatio"}:
            assert {m: v for m, v in after["options"][key].items() if m not in TARGET_PRICES} == {
                m: v for m, v in values.items() if m not in TARGET_PRICES}
        else:
            assert after["options"][key] == values
    expected = {"sd-2-0-480p": .18, "sd-2-0-fast-480p": .12, "sd-2-0-mini-480p": .12,
        "sd-2-0-fast": .24, "sd-2-0-mini": .23, "sd-2-0": .40, "sd-2-0-1080p": .95,
        "sd-2-0-4k": 2.48, "sd-2-5-480p": .36, "sd-2-5": .71, "sd-2-5-1080p": 1.89,
        "sd-2-5-4k": 3.30, "sd-2-5-flash-480p": .24, "sd-2-5-flash": .48,
        "kling-4.0": .29, "kling-4.0-1080p": .55, "vidu-q4-540p": .24, "vidu-q4": .48,
        "happywan-480p": .18, "happywan": .33, "happywan-1080p": .66, "magi-2-1080p": .36}
    for name, price in expected.items():
        rule = after["options"]["ModelPriceByGroup"][name]["default"]
        assert rule["base_price"] * 2 == price  # fixture default GroupRatio = 2
        assert after["options"]["ModelPrice"][name] * 2 == price
        assert (rule.get("reference_video") is not None) == (name not in {"magi-2-1080p", "vidu-q4", "vidu-q4-540p"})
    assert after["options"]["ModelPriceByGroup"]["kling-4.0"]["manual-group"] == before["options"]["ModelPriceByGroup"]["kling-4.0"]["manual-group"]
    assert after["channels"][1:] == before["channels"][1:]
    assert set(before["abilities"]).issubset(set(after["abilities"]))
    assert after["models"][0] == before["models"][0]
    subject.run(*args)
    repeated = read_state(path)
    assert repeated["options"] == after["options"]
    assert repeated["abilities"] == after["abilities"]
