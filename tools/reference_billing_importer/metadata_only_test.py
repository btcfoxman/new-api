"""Exercise selected catalog updates against a real transactional fixture."""
import json
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metadata_only as subject

MODELS = ["happywan", "happywan-480p", "happywan-1080p"]
CONFIG = Path(__file__).with_name("config.yaml")


@pytest.fixture
def catalog(tmp_path):
    path = tmp_path / "catalog.db"
    with sqlite3.connect(path) as db:
        db.executescript('''
          CREATE TABLE models (id INTEGER PRIMARY KEY, model_name TEXT, description TEXT, endpoints TEXT,
                               status INTEGER, vendor_id INTEGER, updated_time INTEGER, deleted_at TEXT);
          CREATE TABLE options (key TEXT PRIMARY KEY, value TEXT);
          CREATE TABLE channels (id INTEGER PRIMARY KEY, models TEXT);
        ''')
        for index, model in enumerate([*MODELS, "unrelated"], 1):
            db.execute("INSERT INTO models VALUES (?,?,?,?,?,?,?,NULL)",
                       [index, model, "maintain me", json.dumps({"custom": {"path": "/custom", "method": "GET"}}),
                        0 if index == 1 else 1, 77, 123])
        db.execute("INSERT INTO options VALUES (?,?)", ["ModelPriceByGroup", json.dumps({"happywan": {"stable": {"reference_video": None, "base_price": 7.123}}})])
        db.execute("INSERT INTO channels VALUES (1,?)", ["happywan,unrelated"])
    return path


def snapshot(path):
    with sqlite3.connect(path) as db:
        return {table: db.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
                for table in ("models", "options", "channels")}


def test_preview_apply_and_repeat_preserve_billing_bindings_and_custom_endpoints(catalog, tmp_path):
    before = snapshot(catalog)
    args = ("sqlite:///" + str(catalog), CONFIG, MODELS, tmp_path / "receipts")
    assert subject.apply_metadata(*args, dry_run=True)["applied"] is False
    assert snapshot(catalog) == before
    result = subject.apply_metadata(*args)
    assert result["updated_model_count"] == 3
    assert result["pricing_updates"] == result["channel_updates"] == 0
    after = snapshot(catalog)
    assert after["options"] == before["options"]
    assert after["channels"] == before["channels"]
    assert after["models"][3] == before["models"][3]
    for original, row in zip(before["models"][:3], after["models"][:3]):
        assert row[4:6] == original[4:6]  # Keep disabled state and supplier.
        assert "HappyWan 官方（DashScope）" in row[2]
        assert "参考视频输出同价" in row[2]
        endpoints = json.loads(row[3])
        assert set(endpoints) == {"custom", "openai-video", "seedance-ark", "happyhorse-aliyun"}
        assert endpoints["happyhorse-aliyun"] == {"path": "/api/v1/services/aigc/video-generation/video-synthesis", "method": "POST"}
    assert subject.apply_metadata(*args)["updated_model_count"] == 0
    assert snapshot(catalog) == after


def test_missing_model_aborts_without_partial_changes(catalog, tmp_path):
    with sqlite3.connect(catalog) as db:
        db.execute("DELETE FROM models WHERE model_name='happywan-480p'")
    before = snapshot(catalog)
    with pytest.raises(ValueError, match="must exist exactly once"):
        subject.apply_metadata("sqlite:///" + str(catalog), CONFIG, MODELS, tmp_path / "receipts")
    assert snapshot(catalog) == before


def test_update_failure_rolls_back_all_selected_models(catalog, tmp_path, monkeypatch):
    before = snapshot(catalog)
    execute = subject.importer.Database.execute
    writes = 0

    def fail_second_update(self, sql, params=()):
        nonlocal writes
        if sql.startswith("UPDATE models"):
            writes += 1
            if writes == 2:
                raise RuntimeError("fixture update failure")
        return execute(self, sql, params)

    monkeypatch.setattr(subject.importer.Database, "execute", fail_second_update)
    with pytest.raises(RuntimeError, match="fixture update failure"):
        subject.apply_metadata("sqlite:///" + str(catalog), CONFIG, MODELS, tmp_path / "receipts")
    assert snapshot(catalog) == before
