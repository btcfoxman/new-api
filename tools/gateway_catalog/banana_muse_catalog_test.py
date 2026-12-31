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
    with pytest.raises(ValueError,match="CompletionRatio.*changed"):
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


@pytest.mark.parametrize("before,after", [
    ("Seedance 2.0是视频模型", "Sd 2.0是视频模型"),
    ("Seed Audio 1.0是音频模型", "Sd Audio 1.0是音频模型"),
    ("Seedream 5.5 Pro是图像模型", "Sdream 5.5 Pro是图像模型"),
    ("SeedMusic 1.0 / SEEDANCE 2.5 / seedream 5.0", "Sd Music 1.0 / Sd 2.5 / Sdream 5.0"),
    ("Seed 2.0 与 Seed Edit", "Sd 2.0 与 Sd Edit"),
    ("模型 doubao-seedance-2-0-260128，随机 seed 参数保持不变", "模型 doubao-seedance-2-0-260128，随机 seed 参数保持不变"),
])
def test_public_description_names_only(scoped_database,before,after):
    importer,_,_,_=scoped_database
    assert importer.normalize_public_description(before)==after
    assert importer.normalize_public_description(after)==after


@pytest.mark.parametrize("before,after", [
    ("图像生成，支持 1K、2K，两档同价 0.08 钻石/次。兼容 Responses。", "图像生成，支持 1K、2K。兼容 Responses。"),
    ("视频生成，售价 0.24/s；支持 4～30 秒，最多 10 张参考图。", "视频生成，支持 4～30 秒，最多 10 张参考图。"),
    ("文字对话。输入 1.2 钻石/百万 Token，输出 7.2 钻石/百万 Token，缓存 0.12 钻石/百万 Token。", "文字对话。"),
    ("模型说明，￥0.150/次，$0.02/张；支持 1K。", "模型说明，支持 1K。"),
    ("参考视频输出同价。输出时长：4～30 秒。素材参考：10 图、5 视频。", "参考视频输出同价。输出时长：4～30 秒。素材参考：10 图、5 视频。"),
    ("Sd 2.5，480p/1080p，1K/2K，seed=123，输入 2～30 秒。", "Sd 2.5，480p/1080p，1K/2K，seed=123，输入 2～30 秒。"),
    ("Nano Banana 2.1 支持文本生图和最多 10 张参考图。", "Nano Banana 2.1 支持文生图、图生图。"),
    ("Nano Banana 3 支持文本生图和最多 14 张参考图、多种宽高比。", "Nano Banana 3 支持文生图、图生图、多种宽高比。"),
    ("Vidu Q4 支持最多 15 张参考图。", "Vidu Q4 支持最多 15 张参考图。"),
])
def test_public_descriptions_remove_prices_not_capabilities(scoped_database,before,after):
    importer,_,_,_=scoped_database
    assert importer.normalize_public_description(before)==after
    assert importer.normalize_public_description(after)==after

@pytest.mark.parametrize("model", [
    "agnes-video-v2.0","grok-video-3","doubao-seedance-1-0-lite-i2v-250428","doubao-seedance-1-0-lite-t2v-250428","doubao-seedance-1-5-pro-251215",
    "sd-2-0","sd-2-5-flash-480p","doubao-seedance-2-0-260128","happywan-1080p",
    "happyhorse-1.0-r2v","happyhorse-1.1","wan-3.0","wan-3.0-prime","magi-2-1080p",
    "kling-4.0","vidu-q4-540p","viduq3-turbo","minimax-h3","hailuo-2.3","muse-video",
    "omni-flash-1.2","gemini-omni","grok-imagine-video-1.5-preview","veo3.1-components",
    "veo3-fast-frames","sora-2","sora2-pro-landscape-25s","sora2-pro-portrait-25s-official",
])
def test_video_metadata_has_idempotent_duration_and_reference_details(model):
    from video_model_descriptions import enrich_video_description
    result=enrich_video_description(model,"现有说明；参考视频输出同价")
    assert "输出时长：" in result and "素材参考：" in result
    assert "现有说明" in result and "参考视频输出同价" in result
    assert enrich_video_description(model,result)==result
    assert enrich_video_description("nano-banana-3","图片说明")=="图片说明"


@pytest.mark.parametrize("model", [
    "wan-3.0", "wan-3.0-480p", "wan-3.0-1080p", "wan-3.0-prime", "wan-3.0-prime-1080p",
])
def test_wan_output_duration_survives_description_refresh(model):
    from video_model_descriptions import enrich_video_description
    config = yaml.safe_load(Path(__file__).with_name("config.yaml").read_text(encoding="utf-8-sig"))
    description = config["model_description_overrides"][model]
    assert "输出时长：4～30 秒。" in description
    old_range = "4～15 秒" if "prime" in model else "2～30 秒"
    assert enrich_video_description(model, description.replace("4～30 秒", old_range)) == description


def test_video_description_has_one_duration_and_reference_section():
    from video_model_descriptions import enrich_video_description
    before = "HappyWan 视频生成，固定 720p，时长 4～45 秒。支持文生、首尾帧及多模态参考；最多 50 张图、10 段视频、10 段音频，共 70 份素材。支持 OpenAI、Ark 与 HappyWan 官方（DashScope）兼容接口；参考视频输出同价。输出时长：4～45 秒。素材参考：文本、首尾帧、最多 50 张图＋10 段视频＋10 段音频，共 70 份素材。"
    after = enrich_video_description("happywan", before)
    assert after.count("4～45") == 1 and after.count("50 张图") == 1
    assert after.count("输出时长：") == 1 and after.count("素材参考：") == 1
    assert "720P" in after and "OpenAI、Ark" in after and "参考视频输出同价" in after
    assert enrich_video_description("happywan", after) == after


def test_simplification_preserves_media_constraints_and_group_modes():
    from video_model_descriptions import enrich_video_description
    vidu = enrich_video_description("vidu-q4", "Vidu Q4 视频生成模型，支持 1～15 张参考图。固定720p，支持3～16秒。")
    assert vidu.count("1～15") == 1 and "50MB" in vidu and "3～12 秒" in vidu
    sora = enrich_video_description("sora-2-pro", "Sora 2 pro，支持 HD。default 按次计费，支持角色客串。")
    assert "15/25 秒" in sora and "4/8/12 秒" in sora and "角色客串" in sora
    assert enrich_video_description("sora-2-pro", sora) == sora

def test_manual_gateway_tariffs_need_no_supplier_cache(scoped_database,monkeypatch,tmp_path):
    importer,_,_,_=scoped_database
    # Restore the real function replaced by the legacy fixture.
    import importlib.util,sys
    spec=importlib.util.spec_from_file_location("standalone_gateway_importer",Path(__file__).with_name("importer.py"))
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    prices,_,trace=module.build_auto_price_from_lookup(tmp_path/"none",{},tmp_path/"none",{},MODELS)
    assert prices=={"nano-banana-2.1":0.06,"nano-banana-2-lite":0.05,"nano-banana-3":0.08,"muse-spark":0.6}

def test_description_only_does_not_change_catalog_prices_or_routes(scoped_database,tmp_path):
    _,config,path,_=scoped_database
    import description_only
    conn=sqlite3.connect(path)
    conn.execute("UPDATE models SET model_name='sd-2-0',description='Seedance 2.0是视频模型，售价0.4钻石/秒；参考视频输出同价' WHERE id=1")
    conn.commit();conn.close()
    before=read_state(path)
    result=description_only.apply_descriptions("sqlite:///"+path.as_posix(),config,tmp_path/"descriptions")
    after=read_state(path)
    assert result["changed"]==1
    assert after["options"]==before["options"] and after["channels"]==before["channels"]
    assert after["abilities"]==before["abilities"]
    assert "Sd 2.0" in after["models"][0][2] and "输出时长：" in after["models"][0][2]
    assert "0.4" not in after["models"][0][2] and "参考视频输出同价" in after["models"][0][2]
    assert description_only.apply_descriptions("sqlite:///"+path.as_posix(),config,tmp_path/"descriptions")["changed"]==0


def test_gateway_wrapper_uses_preset_path_and_selected_live_channel(scoped_database,monkeypatch,tmp_path):
    import importlib.util,sys,shutil
    importer,config,path,_=prepare(scoped_database,monkeypatch)
    root=tmp_path/'workspace'
    target=root/'tools/litellm_newapi_importer'
    target.mkdir(parents=True)
    source=yaml.safe_load(config.read_text())
    source['litellm_base_urls']=['http://127.0.0.1:4000']
    (target/'config.yaml').write_text(yaml.safe_dump(source))
    routes=root/'data/prod/litellm/litellm-config.prod.yaml'
    routes.parent.mkdir(parents=True)
    shutil.copyfile(config.parent/'litellm.yaml',routes)
    conn=sqlite3.connect(path)
    conn.execute("UPDATE channels SET base_url='http://litellm:4000' WHERE id=1")
    conn.commit();conn.close()
    before=read_state(path)
    spec=importlib.util.spec_from_file_location('gateway_reimport_wrapper',Path(__file__).with_name('reimport.py'))
    wrapper=importlib.util.module_from_spec(spec);spec.loader.exec_module(wrapper)
    monkeypatch.setattr(wrapper,'find_root_dir',lambda:root)
    monkeypatch.setattr(wrapper,'resolve_runtime_config',lambda _:dict(database_url='sqlite:///'+path.as_posix(),litellm_config='data/prod/litellm/litellm-config.prod.yaml'))
    monkeypatch.setitem(sys.modules,'importer',importer)
    monkeypatch.setattr(sys,'argv',['reimport.py','--env','prod','--gateway-models','--channel-id','1'])
    wrapper.main()
    after=read_state(path)
    assert set(MODELS).issubset(after['channels'][0][4].split(','))
    assert after['channels'][1:]==before['channels'][1:]
    assert after['options']['ModelRatio']['muse-spark']==pytest.approx(0.3)
    assert not list(target.glob('.gateway-*'))
