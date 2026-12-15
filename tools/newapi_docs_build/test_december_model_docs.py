from copy import deepcopy
from december_model_docs import VIDEOS, VIDEO_PATHS, IMAGE_PATHS, augment_openapi, extend_extensions
from kling_video_docs import retire_legacy_kling_models
from jsonschema import Draft7Validator


def test_new_models_are_only_on_the_supported_endpoints():
    spec={'paths':{path:{'post':{'requestBody':{'content':{'application/json':{'schema':{'type':'object','properties':{'n':{'type':'integer','default':1}}}}}}}} for path in VIDEO_PATHS+IMAGE_PATHS}}
    result=retire_legacy_kling_models(augment_openapi(deepcopy(spec)))
    for path in VIDEO_PATHS+IMAGE_PATHS:
        content=result['paths'][path]['post']['requestBody']['content']['application/json']
        examples=content['examples']
        assert {x['value']['model'] for x in examples.values()}==(set(VIDEOS) if path in VIDEO_PATHS else {'mj-v8.2'})
        if path in IMAGE_PATHS:
            assert content['schema']['anyOf'][0]['properties']['n']['default']==1
            assert content['schema']['anyOf'][1]['properties']['n']=={'type':'integer','enum':[4],'default':4}


def test_debug_examples_include_both_video_formats_and_image_modes():
    data=extend_extensions({'endpoints':{path:{'post':{}} for path in VIDEO_PATHS+IMAGE_PATHS}})
    for path,value in data['endpoints'].items():
        assert value['post']['presets']
        for preset in value['post']['presets']:
            body=preset['cases'][0]['__body']
            if body['model'].startswith('kling-pre'):
                assert 'video_urls' not in body and 'audio_urls' not in body
            if body['model']=='mj-v8.2':
                assert body['n']==4


def test_mj_branch_cannot_escape_count_validation_through_a_legacy_ref():
    spec = {'components':{'schemas':{'ResponsesRequest':{'type':'object'}}},
            'paths':{'/v1/responses':{'post':{'requestBody':{'content':{'application/json':{
                'schema':{'$ref':'#/components/schemas/ResponsesRequest'}}}}}}}}
    result = augment_openapi(spec)
    schema = result['paths']['/v1/responses']['post']['requestBody']['content']['application/json']['schema']
    validator = Draft7Validator({**schema,'components':spec['components']})
    assert validator.is_valid({'model':'mj-v8.2','n':4})
    assert not validator.is_valid({'model':'mj-v8.2','n':1})
    assert validator.is_valid({'model':'other-model','n':1})


def test_kling_preview_native_schemas_and_presets_preserve_kling4():
    from kling_native_docs import native_paths, native_extensions
    from kling_preview_docs import PATHS, MODELS, extend_native_paths, preview_body
    paths=native_paths()
    assert paths==extend_native_paths(paths)
    for path in PATHS:
        media=paths[path]['post']['requestBody']['content']['application/json']
        validator=Draft7Validator(media['schema'])
        assert set(media['examples'])=={'480p','1080p'}
        for resolution in ['480p','1080p']:
            body=preview_body(path,resolution);validator.validate(body)
            body['settings']['duration']=45;validator.validate(body)
            body['settings']['duration']=46;assert not validator.is_valid(body)
            body['settings'].update(duration=4,resolution='720p');assert not validator.is_valid(body)
        assert native_extensions()[path]['post']['supported_models']==MODELS
    assert '/omni-video/kling-pre-4.5' not in paths
    old=paths['/text-to-video/kling-4.0']['post']['requestBody']['content']['application/json']['schema']
    assert old['properties']['settings']['properties']['duration']['maximum']==30
    assert old['properties']['settings']['properties']['resolution']['enum']==['720p','1080p']
    schema=paths[PATHS[1]]['post']['requestBody']['content']['application/json']['schema']
    bad=preview_body(PATHS[1]);bad['contents'].append({'type':'first_frame','url':'https://example.com/extra.png'})
    assert not Draft7Validator(schema).is_valid(bad)
    for kind in ['refer_image','feature_video','refer_audio']:
        bad=preview_body(PATHS[1]);bad['contents'][1]['type']=kind
        assert not Draft7Validator(schema).is_valid(bad)
