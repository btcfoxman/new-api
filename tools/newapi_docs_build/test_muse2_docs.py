from copy import deepcopy
import pytest
from jsonschema import Draft7Validator
from muse2_docs import MODELS,PATHS,example,augment_openapi
from muse2_docs_release import TEXT,merge_spec


@pytest.mark.parametrize('language',TEXT)
def test_muse2_spec_accepts_new_variants_and_preserves_other_operations(language):
    baseline={'paths':{p:{'get':{'description':'existing'},'post':{'requestBody':{'content':{'application/json':{'schema':{'type':'object','properties':{'model':{'enum':['existing']}}},'examples':{}}}}}} for p in PATHS}}
    baseline['paths']['/unchanged']={'get':{'description':'keep'}}
    original=deepcopy(baseline);result=merge_spec(baseline,language)
    assert baseline==original and merge_spec(result,language)==result
    assert result['paths']['/unchanged']==original['paths']['/unchanged']
    for path in PATHS:
        assert result['paths'][path]['get']==original['paths'][path]['get']
        validator=Draft7Validator(result['paths'][path]['post']['requestBody']['content']['application/json']['schema'])
        for name in MODELS:validator.validate(example(name,path))
        invalid=example('muse-video-2',path);invalid['resolution']='4k'
        assert not validator.is_valid(invalid)
        invalid=example('muse-video-2',path);invalid['video_urls']=['https://example.test/v.mp4']*6
        assert not validator.is_valid(invalid)
