import json
from pathlib import Path

from muse_pricing_smoke_test import load_importer


def test_magi25_tariff_and_endpoints():
    importer = load_importer()
    model = "magi-2.5-1080p"
    config = importer.load_config(Path(__file__).with_name("config.yaml"))
    assert model in config["include_models"] and model in importer._SCOPED_PUBLIC_MODELS
    assert importer.resolve_vendor(model, config["vendor_rules"]) == "SandAI"
    rule = config["pricing"]["model_price_by_group_overrides"][model]["default"]
    assert rule["billing_mode"] == "per_second"
    assert rule["base_price"] == rule["dimensions"]["price"] == 0.4
    assert rule["reference_video"] == {"mode": "same_output", "default_seconds": 30, "max_seconds": 30}
    for name in ("magi-2-1080p", model):
        assert "单段 4～30 秒" in config["model_description_overrides"][name]
    assert "50 图＋10 视频＋10 音频" in config["model_description_overrides"][model]
    assert set(json.loads(importer._endpoints_json_for_model(model, "视频"))) == {"openai-video", "seedance-ark"}


def test_codex_public_models():
    importer = load_importer()
    for family in ("", "-flare", "-sunburst"):
        for tier, price in (("", 0.08), ("-2k", 0.16), ("-4k", 0.3)):
            name = "gpt-image-2.6" + family + tier
            assert name in importer._SCOPED_PUBLIC_MODELS
            assert importer._build_gpt_image_2_group_trace(name)["default"]["final_price"] == price
    for name in ("gpt-6.1-sol", "gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.2-astra", "gpt-6.3-astra"):
        assert importer._build_gpt_6_group_trace(name)["default"]["billing_mode"] == "per_token"
