import importlib.util
import json
import shutil
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from kling_scoped_import_smoke_test import MODELS, read_state, scoped_database


@pytest.fixture
def standard_database(scoped_database):
    importer, old_config, path, _options = scoped_database
    litellm = old_config.parent / "litellm.yaml"
    full_source = yaml.safe_load(litellm.read_text(encoding="utf-8"))
    litellm.write_text(yaml.safe_dump({"model_list": [{"model_name": "sora-2"}], "router_settings": {"fallbacks": [{"sora-2": []}]}}), encoding="utf-8")
    config = old_config.parent / "generated.yaml"
    importer.command_generate_config(SimpleNamespace(output=str(config), litellm_config_path=str(litellm), database_url="sqlite:///" + path.as_posix(), output_dir="artifacts"))
    initial = importer.build_plan(config)
    importer.apply_plan(initial, config, dry_run=False)
    connection = sqlite3.connect(path)
    for option in ("ModelPrice", "ModelRatio", "ModelPriceByGroup"):
        values = json.loads(connection.execute("SELECT value FROM options WHERE key=?", [option]).fetchone()[0])
        for model in MODELS:
            values.pop(model, None)
        connection.execute("UPDATE options SET value=? WHERE key=?", [json.dumps(values), option])
    connection.execute("UPDATE channels SET name='LLM-default',models='unrelated' WHERE id=1")
    connection.commit()
    connection.close()
    # Kling aliases are standalone LiteLLM models with no fake fallback entries.
    full_source["router_settings"]["fallbacks"] = [{"sora-2": []}]
    litellm.write_text(yaml.safe_dump(full_source), encoding="utf-8")
    return importer, config, path


def test_standard_full_plan_adds_only_kling_prices_and_canonical_channel(standard_database):
    importer, config, path = standard_database
    before = read_state(path)
    plan = importer.build_plan(config)
    assert not plan.get("scope")
    assert set(MODELS).issubset(plan["litellm"]["standard_models"])
    changed = [channel for channel in plan["channels"] if channel["changed"]]
    assert len(changed) == 1 and changed[0]["channel_id"] == 1
    assert changed[0]["append_only"] is True
    assert changed[0]["before"]["model_mapping"] == changed[0]["after"]["model_mapping"]
    assert changed[0]["before"]["other_info"] == changed[0]["after"]["other_info"]
    # An unrelated model appended after planning survives fresh-read apply.
    connection = sqlite3.connect(path)
    connection.execute("UPDATE channels SET models=models||',late-model' WHERE id=1")
    connection.commit()
    connection.close()
    importer.apply_plan(plan, config, dry_run=False)
    after = read_state(path)
    for key in ("ModelPrice", "ModelRatio", "ModelPriceByGroup"):
        assert {m: v for m, v in after["options"][key].items() if m not in MODELS} == before["options"][key]
    assert after["options"]["ModelPrice"]["kling-4.0"] == 0.2
    assert after["options"]["ModelPrice"]["kling-4.0-1080p"] == 0.29
    assert after["channels"][0][1] == "LLM-default"
    assert set(after["channels"][0][4].split(',')) == {"unrelated", "late-model", *MODELS}
    assert after["channels"][1:] == before["channels"][1:]
    assert set(before["abilities"]).issubset(set(after["abilities"]))
    assert len(after["abilities"]) == len(before["abilities"]) + 1


def test_standard_rendered_sql_forward_and_rollback_preserve_disabled_abilities(standard_database):
    importer, config, path = standard_database
    plan = importer.build_plan(config)
    forward, rollback = importer.render_plan_sql(plan)
    assert "DELETE FROM abilities WHERE channel_id = 1;" not in forward
    connection = sqlite3.connect(path)
    connection.execute("UPDATE channels SET models=models||',late-model' WHERE id=1")
    connection.commit()
    before = read_state(path)
    connection.executescript(forward)
    after = read_state(path)
    assert set(before["abilities"]).issubset(set(after["abilities"]))
    assert len(after["abilities"]) == len(before["abilities"]) + 1
    assert set(after["channels"][0][4].split(',')) == {"unrelated", "late-model", *MODELS}
    connection.executescript(rollback)
    connection.close()
    restored = read_state(path)
    assert restored["abilities"] == before["abilities"]
    assert restored["channels"] == before["channels"]
    assert restored["options"] == before["options"]


def test_standard_apply_rejects_a_changed_canonical_channel(standard_database):
    importer, config, path = standard_database
    plan = importer.build_plan(config)
    connection = sqlite3.connect(path)
    connection.execute("UPDATE channels SET base_url='https://different-provider.test' WHERE id=1")
    connection.commit()
    connection.close()
    before = read_state(path)
    with pytest.raises(ValueError, match="channel changed"):
        importer.apply_plan(plan, config, dry_run=False)
    assert read_state(path) == before


def test_rendered_rollback_preserves_targets_added_after_planning(standard_database):
    importer, config, path = standard_database
    plan = importer.build_plan(config)
    forward, rollback = importer.render_plan_sql(plan)
    change = next(row for row in plan["channels"] if row.get("append_only"))
    connection = sqlite3.connect(path)
    connection.execute("UPDATE channels SET models=models||? WHERE id=1", ["," + ",".join(MODELS)])
    for row in change["abilities_after"]:
        connection.execute('INSERT OR IGNORE INTO abilities ("group",model,channel_id,enabled,priority,weight,tag) VALUES (?,?,?,?,?,?,?)', [row[key] for key in ("group", "model", "channel_id", "enabled", "priority", "weight", "tag")])
    connection.commit()
    before = read_state(path)
    connection.executescript(forward)
    connection.close()
    # Rollback may run in another database session; ownership must persist.
    connection = sqlite3.connect(path)
    connection.executescript(rollback)
    assert not connection.execute("SELECT name FROM sqlite_master WHERE name LIKE 'newapi_append_%'").fetchall()
    connection.close()
    after = read_state(path)
    assert after["channels"] == before["channels"]
    assert after["abilities"] == before["abilities"]
    assert after["options"] == before["options"]


def test_exact_standard_wrapper_runs_full_flow_against_real_sqlite(standard_database, monkeypatch, capsys):
    importer, config, path = standard_database
    root = config.parent / "wrapper-workspace"
    tool_dir = root / "tools/litellm_newapi_importer"
    tool_dir.mkdir(parents=True)
    (root / "tools/newapi_admin_seed").mkdir()
    (root / "tools/newapi_admin_seed/seed_newapi_admin.py").touch()
    shutil.copy2(Path(importer.__file__), tool_dir / "importer.py")
    source_config = importer.load_config(config)
    (tool_dir / "config.yaml").write_text(yaml.safe_dump({"pricing": {"lookup_inputs_dir": str(root / "missing-prices")}}), encoding="utf-8")
    litellm = root / "litellm.yaml"
    shutil.copy2(Path(source_config["litellm_config_path"]), litellm)
    spec = importlib.util.spec_from_file_location("real_standard_wrapper", Path(__file__).resolve().parents[1] / "reimport.py")
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    monkeypatch.setattr(wrapper, "find_root_dir", lambda: root)
    monkeypatch.setattr(wrapper, "parse_args", lambda: SimpleNamespace(env="prod", with_admin_seed=False))
    monkeypatch.setattr(wrapper, "resolve_runtime_config", lambda _env: {"database_url": "sqlite:///" + path.as_posix(), "litellm_config": "litellm.yaml", "admin_password": "unused-private-password", "base_url": "https://example.test", "server_address": "https://example.test", "website_url": "https://example.test"})
    before = read_state(path)
    wrapper.main()
    after = read_state(path)
    generated_plan = json.loads((tool_dir / "out/reimport_plan.json").read_text(encoding="utf-8"))
    assert not generated_plan.get("scope")
    assert set(MODELS).issubset(generated_plan["litellm"]["standard_models"])
    assert generated_plan["channels"][0]["append_only"]
    assert set(before["abilities"]).issubset(set(after["abilities"]))
    assert after["channels"][1:] == before["channels"][1:]
    assert after["options"]["ModelPrice"]["kling-4.0"] == 0.2
    assert after["options"]["ModelPrice"]["kling-4.0-1080p"] == 0.29
    assert "unused-private-password" not in capsys.readouterr().out


def test_standard_plan_rejects_ambiguous_canonical_channels(standard_database):
    importer, config, path = standard_database
    connection = sqlite3.connect(path)
    connection.execute('INSERT INTO channels SELECT 4,name,status,base_url,models,"group",model_mapping,other_info,priority,weight,tag FROM channels WHERE id=1')
    connection.commit()
    connection.close()
    before = read_state(path)
    with pytest.raises(ValueError, match="exactly one"):
        importer.build_plan(config)
    assert read_state(path) == before


def test_wrapper_rejects_linked_output_before_cleanup(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    (root / "tools/newapi_admin_seed").mkdir(parents=True)
    (root / "tools/newapi_admin_seed/seed_newapi_admin.py").touch()
    (root / "litellm.yaml").touch()
    out = root / "tools/litellm_newapi_importer/out"
    out.mkdir(parents=True)
    marker = out / "keep.txt"
    marker.write_text("keep", encoding="utf-8")
    spec = importlib.util.spec_from_file_location("guarded_standard_wrapper", Path(__file__).resolve().parents[1] / "reimport.py")
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    monkeypatch.setattr(wrapper, "find_root_dir", lambda: root)
    monkeypatch.setattr(wrapper, "parse_args", lambda: SimpleNamespace(env="prod", with_admin_seed=False))
    monkeypatch.setattr(wrapper, "resolve_runtime_config", lambda _env: {"database_url": "sqlite:///:memory:", "litellm_config": "litellm.yaml", "base_url": "https://example.test", "website_url": "https://example.test"})
    real_is_symlink = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == out or real_is_symlink(path))
    with pytest.raises(RuntimeError, match="symlink or junction"):
        wrapper.main()
    assert marker.read_text(encoding="utf-8") == "keep"
