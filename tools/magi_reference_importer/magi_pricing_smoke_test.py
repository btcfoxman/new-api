"""Magi-2 final tariff, degrouping and dual-endpoint metadata contract."""
import json
from pathlib import Path
import pytest
from muse_pricing_smoke_test import load_importer


@pytest.mark.parametrize("group_ratio", [1, 2, 5])
def test_magi_public_price_and_metadata(group_ratio):
    importer = load_importer()
    model = "magi-2-1080p"
    cfg = importer.load_config(Path(__file__).with_name("config.yaml"))
    assert model in cfg["include_models"]
    assert importer.resolve_vendor(model, cfg["vendor_rules"]) == "SandAI"
    assert importer.resolve_vendor(model, importer.DEFAULT_VENDOR_RULES) == "SandAI"
    assert importer._infer_model_icon(model, "SandAI") == "SandAI"
    assert importer._infer_model_icon(model, "Sand AI") == "SandAI"
    assert importer._infer_model_tag(model) == "视频"
    assert "参考视频输出同价" in cfg["model_description_overrides"][model]
    assert cfg["pricing"]["model_price_by_group_overrides"][model]["default"]["reference_video"]["max_seconds"] == 30
    assert json.loads(importer._endpoints_json_for_model(model, "视频")) == {
        "openai-video": {"path": "/v1/videos", "method": "POST"},
        "seedance-ark": {"path": "/api/v3/contents/generations/tasks", "method": "POST"}}

    class Database:
        kind = "postgres"
        placeholder = "%s"
        def query_one(self, sql, params):
            values = {"ModelPrice": {"unrelated": 123}, "ModelRatio": {}, "ModelPriceByGroup": {}}
            return {"key": params[0], "value": json.dumps(values[params[0]])} if params[0] in values else None

    trace = importer._build_magi_2_group_trace(model)
    plan = importer.build_billing_plan(
        Database(), {"default": {"billing_mode": "per_call"}}, [model],
        {"model_price_by_group_overrides": {model: cfg["pricing"]["model_price_by_group_overrides"][model]}},
        auto_price_overrides={model: 0.5}, pricing_trace={"by_model_group": {model: trace}},
        group_ratio_map={"default": group_ratio})
    rule = plan["model_price_by_group_after"][model]["default"]
    assert rule["billing_mode"] == "per_second"
    assert rule["ignore_other_ratios"] is True
    assert rule["base_price"] * group_ratio == pytest.approx(0.36)
    assert rule["dimensions"]["price"] * group_ratio == pytest.approx(0.36)
    assert rule["reference_video"] == {
        "mode": "same_output", "default_seconds": 30, "max_seconds": 30}
    assert plan["model_price_after"]["unrelated"] == 123
    assert not plan["blockers"]


def test_magi_is_a_scoped_import_and_primary_leo_route():
    import yaml
    importer = load_importer()
    assert "magi-2-1080p" in importer._SCOPED_PUBLIC_MODELS
    root = Path(__file__).resolve().parents[2]
    cfg = yaml.safe_load((root / "data/prod/litellm/litellm-config.prod.yaml").read_text(encoding="utf-8"))
    routes = [row for row in cfg["model_list"] if row["model_name"] == "magi-2-1080p"]
    assert len(routes) == 1
    assert routes[0]["litellm_params"]["model"] == "sdlapi/magi-2-1080p"
    assert routes[0]["model_info"]["mode"] == "video_generation"
