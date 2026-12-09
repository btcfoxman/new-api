import json
import sqlite3
from pathlib import Path
import pytest
import yaml
from kling_scoped_import_smoke_test import scoped_database, read_state

MODELS=["nano-banana-2.1","nano-banana-2-lite","nano-banana-3","muse-spark"]

def prepare(fixture,monkeypatch):
    importer,config,path,original=fixture
    route=config.parent/"litellm.yaml"
    route.write_text(yaml.safe_dump({"model_list":[{"model_name":m} for m in MODELS],
        "router_settings":{"fallbacks":[{m:[]} for m in MODELS]}}))
    def prices(**kwargs):
        traces={m:importer._build_gateway_model_group_trace(m) for m in MODELS}
        return {m:t["default"]["final_price"] for m,t in traces.items()}, {"stable":[],"official":[]}, {"by_model_group":traces}
    monkeypatch.setattr(importer,"build_auto_price_from_lookup",prices)
    return importer,config,path,original

def test_scoped_catalog_prices_and_token_ratios_preserve_unrelated_rows(scoped_database,monkeypatch):
    importer,config,path,original=prepare(scoped_database,monkeypatch)
    plan=importer.build_plan(config,only_models=MODELS,only_channel_ids=[1])
    before=read_state(path)
    conn=sqlite3.connect(path)
    conn.execute("UPDATE options SET value=? WHERE key='CompletionRatio'", [json.dumps({"gpt-6-sol":777,"concurrent":9})])
    conn.commit();conn.close()
    importer.apply_plan(plan,config,dry_run=False)
    after=read_state(path)
    for m,price in importer._BANANA_IMAGE_PUBLIC_PRICES.items():
        assert after["options"]["ModelPrice"][m] == pytest.approx(price/2)
        rule=after["options"]["ModelPriceByGroup"][m]["default"]
        assert rule["billing_mode"]=="per_call"
        assert rule["dimensions"]["resolution_prices"]=={"1k":price/2,"2k":price/2}
    assert after["options"]["ModelRatio"]["muse-spark"]==pytest.approx(0.3)
    assert "muse-spark" not in after["options"]["ModelPrice"]
    assert "muse-spark" not in after["options"]["ModelPriceByGroup"]
    assert after["options"]["CompletionRatio"]=={"gpt-6-sol":777,"concurrent":9,"muse-spark":6.0}
    assert after["options"]["CacheRatio"]["muse-spark"]==0.1
    assert after["options"]["GroupRatio"]==original["GroupRatio"]
    assert set(before["abilities"]).issubset(set(after["abilities"]))
    for key,values in original.items():
        if key in {"ModelPrice","ModelRatio","ModelPriceByGroup"}:
            for m,value in values.items():
                assert after["options"][key][m]==value
    importer.apply_plan(plan,config,dry_run=False)
    assert read_state(path)["options"]==after["options"]

def test_token_target_concurrent_change_aborts_transaction(scoped_database,monkeypatch):
    importer,config,path,_=prepare(scoped_database,monkeypatch)
    plan=importer.build_plan(config,only_models=MODELS,only_channel_ids=[1])
    conn=sqlite3.connect(path)
    conn.execute("UPDATE options SET value=? WHERE key='CompletionRatio'", [json.dumps({"muse-spark":10})])
    conn.commit();conn.close()
    before=read_state(path)
    with pytest.raises(ValueError,match="CompletionRatio changed"):
        importer.apply_plan(plan,config,dry_run=False)
    assert read_state(path)==before

def test_catalog_endpoint_and_legacy_price_separation(scoped_database,monkeypatch):
    importer,config,path,_=prepare(scoped_database,monkeypatch)
    for m in MODELS[:3]:
        assert importer._match_nano_banana_profile(m) is None
        assert json.loads(importer._endpoints_json_for_model(m,"绘画"))==json.loads(importer._endpoints_json_for_model("gpt-image-2","绘画"))
    assert importer._match_nano_banana_profile("nano-banana-2") is not None
    assert set(json.loads(importer._endpoints_json_for_model("muse-spark","对话")))=={"openai","openai-response"}
    assert importer.resolve_vendor("muse-spark",importer.DEFAULT_VENDOR_RULES)=="Meta"
