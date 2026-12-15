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
