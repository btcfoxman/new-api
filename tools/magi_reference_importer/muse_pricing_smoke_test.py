"""Muse public tariffs, Meta ownership and endpoint metadata; no live DB/network."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


def load_importer():
    path = Path(__file__).with_name("importer.py")
    spec = importlib.util.spec_from_file_location("muse_pricing_importer", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_explicit_public_tariffs_do_not_get_marked_up_again(monkeypatch, tmp_path):
    importer = load_importer()

    class NoLookup:
        def __init__(self, paths):
            pass

        def find_model(self, *args, **kwargs):
            raise AssertionError("Explicit Muse public prices must not depend on supplier lookup")

    monkeypatch.setattr(importer, "_discover_lookup_inputs", lambda path: [tmp_path / "unused.json"])
    monkeypatch.setattr(importer, "_load_lookup_class", lambda path: NoLookup)
    litellm = tmp_path / "litellm.yaml"
    litellm.write_text("model_list: []\n", encoding="utf-8")
    prices, groups, trace = importer.build_auto_price_from_lookup(
        tmp_path / "config.yaml", {"price_markup_ratio": 9}, litellm,
        {"fallback_map": {}}, ["muse-video", "muse-image"])
    assert prices == {"muse-video": 0.07, "muse-image": 0.04}
    assert groups == {"stable": [], "official": []}
    assert trace["by_model_group"]["muse-video"]["default"]["billing_mode"] == "per_second"
    assert trace["by_model_group"]["muse-video"]["default"]["ignore_other_ratios"] is True
    assert trace["by_model_group"]["muse-image"]["default"]["billing_mode"] == "per_call"
    assert importer._build_muse_group_trace("other-muse") == {}


@pytest.mark.parametrize("group_ratio", [1, 2, 5])
def test_public_prices_are_degrouped_exactly_once(group_ratio):
    importer = load_importer()
    models = ["muse-video", "muse-image"]

    class Database:
        kind = "postgres"
        placeholder = "%s"

        def query_one(self, sql, params):
            values = {"ModelPrice": {"unrelated": 123}, "ModelRatio": {}, "ModelPriceByGroup": {}}
            return {"key": params[0], "value": json.dumps(values[params[0]])} if params[0] in values else None

    cfg = importer.load_config(Path(__file__).with_name("config.yaml"))
    plan = importer.build_billing_plan(
        Database(), {"default": {"billing_mode": "per_call"}}, models,
        {"model_price_by_group_overrides": {model: cfg["pricing"]["model_price_by_group_overrides"][model]
                                           for model in models}},
        auto_price_overrides={"muse-video": 0.07, "muse-image": 0.04},
        pricing_trace={"by_model_group": {model: importer._build_muse_group_trace(model) for model in models}},
        group_ratio_map={"default": group_ratio})
    for model, mode, price in (("muse-video", "per_second", 0.07), ("muse-image", "per_call", 0.04)):
        rule = plan["model_price_by_group_after"][model]["default"]
        assert rule["billing_mode"] == mode
        assert rule["base_price"] * group_ratio == pytest.approx(price)
        assert rule["dimensions"]["mode"] == mode
        assert rule["dimensions"]["price"] == pytest.approx(price / group_ratio)
        assert plan["model_price_after"][model] * group_ratio == pytest.approx(price)
    assert plan["model_price_after"]["unrelated"] == 123
    assert plan["model_price_by_group_after"]["muse-video"]["default"]["ignore_other_ratios"] is True
    assert plan["task_price_patch_models"] == ["muse-image"]
    assert not plan["blockers"]


def test_both_models_have_meta_vendor_and_correct_distinct_endpoints():
    importer = load_importer()
    cfg = importer.load_config(Path(__file__).with_name("config.yaml"))
    for model, tag in (("muse-video", "视频"), ("muse-image", "绘画")):
        assert model in cfg["include_models"]
        assert importer.resolve_vendor(model, cfg["vendor_rules"]) == "Meta"
        assert importer.resolve_vendor(model, importer.DEFAULT_VENDOR_RULES) == "Meta"
        assert importer._infer_model_tag(model) == tag
        assert importer._infer_model_icon(model, "Meta") == "Meta.Color"
        assert cfg["model_description_overrides"][model] == importer._MUSE_DESCRIPTIONS[model]
    assert json.loads(importer._endpoints_json_for_model("muse-video", "视频")) == {
        "openai-video": {"path": "/v1/videos", "method": "POST"},
        "seedance-ark": {"path": "/api/v3/contents/generations/tasks", "method": "POST"}}
    image_endpoints = json.loads(importer._endpoints_json_for_model("muse-image", "绘画"))
    assert image_endpoints == json.loads(importer._endpoints_json_for_model("gpt-image-2", "绘画"))
    video_description = cfg["model_description_overrides"]["muse-video"]
    assert "多镜头" in video_description and "30 秒" in video_description
    assert "5/8/10 秒" in video_description and video_description.count("输出时长：") == 1


def test_new_vendor_is_created_once_for_both_models_and_bound_to_metadata():
    importer = load_importer()
    cfg = importer.load_config(Path(__file__).with_name("config.yaml"))

    class Database:
        def query_all(self, sql):
            return []

    models = ["muse-image", "muse-video"]
    vendors = importer.ensure_vendor_plan(Database(), models, cfg["vendor_rules"])
    assert len(vendors["creates"]) == 1
    assert vendors["creates"][0]["name"] == "Meta"
    assert vendors["creates"][0]["icon"] == "Meta.Color"
    metadata = importer.ensure_model_meta_plan(
        Database(), models, cfg["vendor_rules"], "litellm,fallback", [],
        source_descriptions=cfg["model_description_overrides"], vendor_plan=vendors)
    assert {row["model_name"] for row in metadata["actions"]} == set(models)
    assert all(row["after"]["vendor_name"] == "Meta" for row in metadata["actions"])


def test_generated_reimport_config_keeps_prices_descriptions_and_new_vendor(monkeypatch, tmp_path):
    importer = load_importer()

    class Database:
        def __init__(self, dsn):
            pass

        def close(self):
            pass

    monkeypatch.setattr(importer, "Database", Database)
    monkeypatch.setattr(importer, "find_managed_channels", lambda *args: ([], []))
    output = tmp_path / "generated.yaml"
    assert importer.command_generate_config(SimpleNamespace(
        output=str(output), litellm_config_path=str(tmp_path / "litellm.yaml"),
        database_url="sqlite:///:memory:", output_dir="out")) == 0
    generated = importer.load_config(output)
    maintained = importer.load_config(Path(__file__).with_name("config.yaml"))
    for model in ("muse-video", "muse-image"):
        assert model in generated["include_models"]
        assert generated["pricing"]["model_price_by_group_overrides"][model] == maintained["pricing"]["model_price_by_group_overrides"][model]
        assert generated["model_description_overrides"][model] == importer.enrich_video_description(model, maintained["model_description_overrides"][model])
        assert importer.resolve_vendor(model, generated["vendor_rules"]) == "Meta"
