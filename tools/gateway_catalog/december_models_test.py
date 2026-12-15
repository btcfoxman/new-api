import json
import pytest
import yaml
from kling_scoped_import_smoke_test import scoped_database, read_state
from december_models import PRICES, VIDEO_PRICES


def test_final_prices_reference_usage_and_scoped_routes(scoped_database,monkeypatch):
    importer,config,path,original=scoped_database
    models=list(PRICES)
    trace={name:importer._build_gateway_model_group_trace(name) for name in models}
    monkeypatch.setattr(importer,'build_auto_price_from_lookup',lambda **kw:(dict(PRICES),{'stable':[],'official':[]},{'by_model_group':trace}))
    (config.parent/'litellm.yaml').write_text(yaml.safe_dump({'model_list':[], 'router_settings':{'fallbacks':[]}}),encoding='utf-8')
    before=read_state(path)
    plan=importer.build_plan(config,only_models=models,only_channel_ids=[1])
    importer.apply_plan(plan,config,dry_run=False)
    after=read_state(path)
    assert after['channels'][1:]==before['channels'][1:]
    assert set(before['abilities']).issubset(set(after['abilities']))
    for model,price in PRICES.items():
        # Fixture default GroupRatio is 2; persisted base removes it once.
        assert after['options']['ModelPrice'][model]==pytest.approx(price/2)
        rule=after['options']['ModelPriceByGroup'][model]['default']
        assert rule['base_price']==pytest.approx(price/2)
        assert rule['billing_mode']==('per_second' if model in VIDEO_PRICES else 'per_call')
        if model.startswith('pixverse-v7'):
            assert rule['reference_video']=={'mode':'same_output','max_seconds':30.0,'default_seconds':30.0}
        else:
            assert 'reference_video' not in rule
        endpoints=json.loads(importer._endpoints_json_for_model(model,importer._infer_model_tag(model)))
        assert {v['path'] for v in endpoints.values()}==({'/v1/videos','/api/v3/contents/generations/tasks'} if model in VIDEO_PRICES else {'/v1/images/generations','/v1/images/edits','/v1/responses'})
    for key,values in original.items():
        if key in {'ModelPrice','ModelPriceByGroup','ModelRatio'}:
            for name,value in values.items():
                assert after['options'][key][name]==value
    assert after['options']['GroupRatio']==original['GroupRatio']
    importer.apply_plan(plan,config,dry_run=False)
    assert read_state(path)['options']==after['options']


def test_preview_allowlist_does_not_restore_retired_kling(scoped_database):
    importer,*_=scoped_database
    assert not importer._is_unsupported_kling_public_model('kling-pre-4.5-480p')
    assert importer._is_unsupported_kling_public_model('kling-v3')
