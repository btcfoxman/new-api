"""Price-only imports must preserve unrelated billing data and update atomically."""
import copy
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

import pytest
import yaml


BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
SPEC = importlib.util.spec_from_file_location("pricing_only_smoke_subject", BASE / "price_only.py")
subject = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(subject)

PRICES = {
    "wan-3.0-480p": 0.25,
    "wan-3.0": 0.42,
    "wan-3.0-1080p": 0.85,
    "kling-4.0": 0.4,
    "kling-4.0-1080p": 0.58,
}


def config():
    return {"pricing": {"price_markup_ratio": 7,
                        "model_price_by_group_overrides": {
        model: {"default": {"billing_mode": "per_second", "base_price": price,
                            "dimensions": {"mode": "per_second", "price": price}}}
        for model, price in PRICES.items()}}}


def raw_options(ratio=2):
    options = {
        "GroupRatio": {"default": ratio, "stable": 2, "official": 5},
        "ModelPrice": {model: 99 for model in PRICES},
        "ModelPriceByGroup": {
            model: {"default": {"billing_mode": "per_second", "base_price": 99,
                                 "dimensions": {"mode": "per_second", "price": 99}},
                    "stable": {"billing_mode": "per_call", "base_price": 888,
                               "dimensions": {"mode": "matrix", "rows": [{"cost": 123}]}}}
            for model in PRICES},
    }
    options["ModelPrice"]["unrelated"] = 123.456
    options["ModelPriceByGroup"]["unrelated"] = {"default": {"base_price": 50, "custom": [1, 2, 3]}}
    return {key: json.dumps(value) for key, value in options.items()}


def test_price_only_updates_five_final_prices_once_and_preserves_every_other_group():
    raw = raw_options()
    frozen = copy.deepcopy(raw)
    after, report = subject.build_changes(raw, config(), list(PRICES))
    before = {key: json.loads(value) for key, value in raw.items()}
    assert raw == frozen
    assert after["GroupRatio"] == before["GroupRatio"]
    assert after["ModelPrice"]["unrelated"] == before["ModelPrice"]["unrelated"]
    assert after["ModelPriceByGroup"]["unrelated"] == before["ModelPriceByGroup"]["unrelated"]
    assert len(report) == 5
    for model, price in PRICES.items():
        rule = after["ModelPriceByGroup"][model]["default"]
        assert rule["base_price"] == pytest.approx(price / 2)
        assert rule["dimensions"]["price"] == pytest.approx(price / 2)
        assert after["ModelPrice"][model] == pytest.approx(price / 2)
        assert rule["base_price"] * 2 == pytest.approx(price)
        assert after["ModelPriceByGroup"][model]["stable"] == before["ModelPriceByGroup"][model]["stable"]
    assert after["ModelPriceByGroup"]["kling-4.0-1080p"]["default"]["base_price"] == pytest.approx(0.29)


def test_price_only_deduplicates_selection_without_touching_unselected_known_models():
    raw = raw_options(1)
    after, report = subject.build_changes(raw, config(), ["wan-3.0", "wan-3.0"])
    assert len(report) == 1
    assert after["ModelPrice"]["wan-3.0"] == 0.42
    assert after["ModelPrice"]["kling-4.0"] == 99
    assert after["ModelPriceByGroup"]["kling-4.0"] == json.loads(raw["ModelPriceByGroup"])["kling-4.0"]


@pytest.mark.parametrize("ratio", [0, -1, True, float("nan"), float("inf"), "2"])
def test_price_only_refuses_invalid_group_ratio(ratio):
    with pytest.raises(ValueError):
        subject.build_changes(raw_options(ratio), config(), ["wan-3.0"])


@pytest.mark.parametrize("mutation", ["absent_override", "absent_existing", "absent_global", "wrong_mode", "bad_dimension", "negative", "boolean", "nan"])
def test_price_only_refuses_invalid_or_new_models_without_mutating_input(mutation):
    cfg, raw = config(), raw_options()
    rule = cfg["pricing"]["model_price_by_group_overrides"]["wan-3.0"]["default"]
    if mutation == "absent_override":
        del cfg["pricing"]["model_price_by_group_overrides"]["wan-3.0"]
    elif mutation == "absent_existing":
        groups = json.loads(raw["ModelPriceByGroup"])
        del groups["wan-3.0"]
        raw["ModelPriceByGroup"] = json.dumps(groups)
    elif mutation == "absent_global":
        prices = json.loads(raw["ModelPrice"])
        del prices["wan-3.0"]
        raw["ModelPrice"] = json.dumps(prices)
    elif mutation == "wrong_mode":
        rule["billing_mode"] = "per_call"
    elif mutation == "bad_dimension":
        rule["dimensions"]["price"] = 100
    else:
        rule["base_price"] = {"negative": -1, "boolean": True, "nan": float("nan")}[mutation]
    before = copy.deepcopy(raw)
    with pytest.raises(ValueError):
        subject.build_changes(raw, cfg, ["kling-4.0", "wan-3.0"])
    assert raw == before


def fixture_database(tmp_path, cfg=None):
    path = tmp_path / "newapi.sqlite3"
    raw = raw_options(2)
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE options ("key" TEXT PRIMARY KEY, value TEXT NOT NULL)')
        db.executemany('INSERT INTO options ("key",value) VALUES (?,?)', raw.items())
        db.execute('INSERT INTO options ("key",value) VALUES (?,?)', ("unrelated_config", "must-stay-exact"))
    source = tmp_path / "pricing.yaml"
    source.write_text(yaml.safe_dump(cfg or config()), encoding="utf8")
    return path, source, raw


def read_database(path):
    with sqlite3.connect(path) as db:
        return dict(db.execute('SELECT "key",value FROM options ORDER BY "key"'))


def test_sqlite_price_only_apply_changes_only_two_options_and_is_idempotent(tmp_path):
    path, source, raw = fixture_database(tmp_path)
    result = subject.apply_prices("sqlite:///" + str(path), source, list(PRICES), tmp_path / "audit")
    assert result["applied"] is True
    assert set(result["updated_options"]) == {"ModelPrice", "ModelPriceByGroup"}
    rows = read_database(path)
    assert rows["GroupRatio"] == raw["GroupRatio"]
    assert rows["unrelated_config"] == "must-stay-exact"
    after = {key: json.loads(rows[key]) for key in subject.OPTION_KEYS}
    expected, _ = subject.build_changes(raw, subject.importer.load_config(source), list(PRICES))
    assert after == expected
    audit = Path(result["output"])
    assert json.loads((audit / "before-options.json").read_text(encoding="utf8")) == raw
    repeated = subject.apply_prices("sqlite:///" + str(path), source, list(PRICES), tmp_path / "audit")
    assert repeated["updated_options"] == []
    assert read_database(path) == rows


def test_sqlite_price_only_bad_later_model_rolls_back_all_options(tmp_path):
    cfg = config()
    cfg["pricing"]["model_price_by_group_overrides"]["wan-3.0"]["default"]["base_price"] = -1
    path, source, _ = fixture_database(tmp_path, cfg)
    before = read_database(path)
    with pytest.raises(ValueError):
        subject.apply_prices("sqlite:///" + str(path), source, ["kling-4.0", "wan-3.0"], tmp_path / "audit")
    assert read_database(path) == before


def test_sqlite_second_option_failure_rolls_back_the_first_update(tmp_path):
    path, source, _ = fixture_database(tmp_path)
    with sqlite3.connect(path) as db:
        db.execute('''CREATE TRIGGER reject_group_update BEFORE UPDATE ON options
                      WHEN OLD."key"='ModelPriceByGroup'
                      BEGIN SELECT RAISE(ABORT,'simulated second-option failure'); END''')
    before = read_database(path)
    with pytest.raises(sqlite3.IntegrityError):
        subject.apply_prices("sqlite:///" + str(path), source, list(PRICES), tmp_path / "audit")
    assert read_database(path) == before
