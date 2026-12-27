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
        if model == 'muse-video-2' or model.startswith(('pixverse-v7', 'sd-2-6')):
            assert rule['reference_video']=={'mode':'same_output','max_seconds':30.0,'default_seconds':30.0}
        else:
            assert 'reference_video' not in rule
        endpoints=json.loads(importer._endpoints_json_for_model(model,importer._infer_model_tag(model)))
        expected=({'/v1/videos','/api/v3/contents/generations/tasks'} if model in VIDEO_PRICES else {'/v1/images/generations','/v1/images/edits','/v1/responses'})
        if importer._infer_model_tag(model) == '3D':
            assert importer._sanitize_tags('3D', importer._infer_model_tag(model)) == '3D'
            expected = {'/v3/generation/image-to-model', '/v3/tasks/{task_id}'}
            if model != 'sd3d-3.0':
                expected.add('/v3/generation/text-to-model')
            else:
                expected.add('/v3/generation/multiview-to-model')
            assert importer.resolve_vendor(model, []) in {'ByteDance', 'Tripo', 'Hyper3D'}
        if model.startswith('kling-pre-4.5'):
            expected.update({'/text-to-video/kling-pre-4.5','/image-to-video/kling-pre-4.5'})
        assert {v['path'] for v in endpoints.values()}==expected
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


def test_standard_import_discovers_all_december_litellm_aliases(scoped_database):
    from pathlib import Path
    importer,config,*_=scoped_database
    routes=[{'model_name':name,'litellm_params':{'model':('sdlapi/' if name in VIDEO_PRICES else 'imgapi/')+name}}
            for name in PRICES]
    path=config.parent/'december-routes.yaml'
    path.write_text(yaml.safe_dump({'model_list':routes,'router_settings':{'fallbacks':[]}}),encoding='utf-8')
    source=yaml.safe_load((Path(__file__).parent/'config.yaml').read_text(encoding='utf-8-sig'))
    assert set(PRICES)<=set(source['include_models'])
    info=importer.parse_litellm_fallbacks(path,exclude_prefixes=[],exclude_models=[],include_models=list(PRICES))
    assert set(PRICES)<=set(info['standard_models'])


def test_native_endpoint_catalog_keys_cannot_overwrite_another_family(scoped_database):
    importer,*_=scoped_database
    mapping={}
    for model in ['kling-4.0','kling-4.0-1080p','kling-pre-4.5-480p','kling-pre-4.5-1080p']:
        endpoints=json.loads(importer._endpoints_json_for_model(model,'视频'))
        for key,value in endpoints.items():
            assert key not in mapping or mapping[key]==value
            mapping[key]=value
    for operation in ['text-to-video','image-to-video']:
        assert mapping['kling-'+operation]['path']=='/'+operation+'/kling-4.0'
        assert mapping['kling-pre-4.5-'+operation]['path']=='/'+operation+'/kling-pre-4.5'


def test_brand_icons_and_explicit_kling_consolidation(scoped_database):
    importer,*_=scoped_database
    assert importer._infer_model_icon('pixverse-v7','PixVerse')=='PixVerse.Color'
    assert importer._infer_model_icon('mj-v8.2','Midjourney')=='Midjourney'
    vendors=[{'id':6,'name':'Kling','status':1},{'id':12,'name':'KlingAI','status':1}]
    names=['kling-4.0','kling-4.0-1080p','kling-pre-4.5-480p','kling-pre-4.5-1080p','kling-3.0']
    existing=[{'model_name':name,'vendor_id':12} for name in names]
    bindings=importer._model_vendor_names(names,importer.DEFAULT_VENDOR_RULES,vendors,existing)
    assert all(bindings[name]=='Kling' for name in names[:4])
    assert bindings['kling-3.0']=='KlingAI'
