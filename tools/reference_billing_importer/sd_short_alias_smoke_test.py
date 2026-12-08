"""SD public aliases preserve billing, native lookup and endpoint semantics."""
import copy
import importlib.util
import json
from pathlib import Path
import sys

import pytest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def module():
    spec = importlib.util.spec_from_file_location('sd_short_importer', HERE / 'importer.py')
    value = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = value
    spec.loader.exec_module(value)
    return value


class Database:
    kind = 'postgres'
    placeholder = '%s'

    def query_one(self, sql, params):
        values = {'ModelPrice': {'unrelated': 123}, 'ModelRatio': {}, 'ModelPriceByGroup': {}}
        return {'key': params[0], 'value': json.dumps(values[params[0]])} if params[0] in values else None


def test_exact_contract_and_no_fuzzy_route_invention():
    m = module()
    assert len(m.SD_PUBLIC_MODEL_ALIASES) == 8
    contract = ROOT / 'output/repairs/sd-short-models-20261107/alias-contract.safe.json'
    if contract.exists():
        historical = json.loads(contract.read_text(encoding='utf-8'))['base_aliases']
        assert all(m.SD_PUBLIC_MODEL_ALIASES.get(k) == v for k, v in historical.items())
    for old, new in m.SD_PUBLIC_MODEL_ALIASES.items():
        for suffix in ('', '-stable', '-official'):
            assert m.sd_public_model_name(old + suffix) == new + suffix
            assert m.sd_legacy_model_name(new + suffix) == old + suffix
    for name in ('sd-2-5', 'sd-2-0-mini-lite', 'doubao-seedream-5-0-pro-260628',
                 'doubao-seedance-2-0-unknown', 'doubao-seedance-2-0-260128-aiapi'):
        assert m.sd_public_model_name(name) == name


def test_config_preserves_native_lookup_and_price_rules():
    m = module()
    cfg = m.load_config(HERE / 'config.yaml')
    for old, new in m.SD_PUBLIC_MODEL_ALIASES.items():
        for key in ('lookup_model_aliases',):
            values = cfg['pricing'][key]
            if old in values:
                assert values[new] == values[old]
        descriptions = cfg['model_description_overrides']
        if old in descriptions:
            assert '参考视频输出同价' in descriptions[new]
            assert '参考视频输出同价' not in descriptions[old]
        assert m.resolve_vendor(new, cfg['vendor_rules']) == 'ByteDance'
        assert m._infer_model_tag(new) == '\u89c6\u9891'
        assert m._infer_model_icon(new, None) == m._infer_model_icon(old, None)
        assert json.loads(m._endpoints_json_for_model(new, '\u89c6\u9891')) == json.loads(m._endpoints_json_for_model(old, '\u89c6\u9891'))
    assert set(m._resolve_lookup_aliases(cfg['pricing'], 'doubao-seedance-2-0-fast-260128', 'hmapi/doubao-seedance-2-0-fast-260128')).issubset(m._resolve_lookup_aliases(cfg['pricing'], 'sd-2-0-fast', 'hmapi/sd-2-0-fast'))
    assert 'jimeng-video-seedance-2.0-fast' in cfg['pricing']['lookup_model_aliases']['sd-2-0-fast']['hmapi']


@pytest.mark.parametrize('ratio', [1, 2, 5])
def test_short_prices_and_reference_policy_are_independent_of_live_long_names(ratio):
    m = module()
    cfg = m.load_config(HERE / 'config.yaml')
    old = 'doubao-seedance-2-0-260128'
    public = 'sd-2-0'
    live = {'ModelPrice': {old: 0.61327, 'unrelated': 123},
            'ModelRatio': {}, 'ModelPriceByGroup': {
                old: {'default': {'billing_mode': 'per_second', 'base_price': 0.61327,
                                  'dimensions': {'mode': 'per_second', 'price': 0.61327}},
                      'stable': {'base_price': 0.93, 'extension': 'preserve'}}}}
    class LiveDatabase(Database):
        def query_one(self, sql, params):
            return {'key': params[0], 'value': json.dumps(live[params[0]])} if params[0] in live else None
    plan = m.build_billing_plan(LiveDatabase(), cfg['groups'], [old, public], cfg['pricing'],
                               group_ratio_map={'default': ratio, 'stable': ratio, 'official': ratio})
    assert plan['model_price_after'][old] == live['ModelPrice'][old]
    assert plan['model_price_by_group_after'][old] == live['ModelPriceByGroup'][old]
    rule = plan['model_price_by_group_after'][public]['default']
    assert rule['base_price'] == pytest.approx(0.40 / ratio)
    assert rule['reference_video']['mode'] == 'same_output'
    assert plan['model_price_after']['unrelated'] == 123


def test_policy_is_idempotent_and_explicit_short_overrides_are_not_overwritten():
    m = module()
    cfg = {'pricing': {'model_price_overrides': {'doubao-seedance-2-0-260128': 1, 'sd-2-0': 2},
                       'lookup_source_priority_rules': [{'prefix': 'doubao-seedance-', 'group': 'default', 'providers': ['hmapi']}]}}
    once = m._apply_sd_short_name_config_policy(copy.deepcopy(cfg))
    assert m._apply_sd_short_name_config_policy(copy.deepcopy(once)) == once
    assert once['pricing']['model_price_overrides']['sd-2-0'] == 2
    assert once['pricing']['model_price_overrides']['doubao-seedance-2-0-260128'] == 1
    assert once['pricing']['lookup_source_priority_rules'][1]['prefix'] == 'sd-2-0'


def test_scope_includes_native_mini480_price_and_catalog():
    m = module()
    cfg = m.load_config(HERE / 'config.yaml')
    assert 'sd-2-0-mini-480p' in cfg['include_models']
    assert 'sd-2-0-mini-480p' in cfg['pricing']['model_price_by_group_overrides']


def test_hidden_legacy_fallbacks_are_not_public_catalog_entries(tmp_path):
    m = module()
    path = tmp_path / 'routes.yaml'
    path.write_text('''model_list:
  - model_name: sd-2-0
    litellm_params: {model: lyapi/doubao-seedance-2-0-260128}
router_settings:
  model_group_alias:
    doubao-seedance-2-0-260128: {model: sd-2-0, hidden: true}
  fallbacks:
    - doubao-seedance-2-0-260128: [old-compatibility-target]
    - sd-2-0: [sd-2-0-lyapi]
    - doubao-seedance-2-0-260128-stable: [sd-2-0-aiapi]
    - sd-2-0-stable: [sd-2-0-aiapi]
''', encoding='utf-8')
    info = m.parse_litellm_fallbacks(path, [], include_models=['doubao-seedance-2-0-260128'])
    assert info['standard_models'] == ['sd-2-0']
    assert info['stable_mapping'] == {'sd-2-0': 'sd-2-0-stable'}
    assert info['fallback_map']['sd-2-0'] == ['sd-2-0-lyapi']
    assert not any(name.startswith('doubao-seedance-2-0') for name in info['all_fallback_keys'])


def test_actual_pro_config_discovers_only_short_seedance_names():
    m = module()
    candidate = ROOT / 'output/repairs/sd-short-models-20261107/litellm-config.candidate.private.yaml'
    path = HERE / 'public-route-fixture.yaml'
    if not path.exists():
        path = ROOT / 'data/prod/litellm/litellm-config.prod.yaml'
    info = m.parse_litellm_fallbacks(path, [])
    expected = {'sd-2-0', 'sd-2-0-480p', 'sd-2-0-1080p', 'sd-2-0-4k',
                'sd-2-0-fast', 'sd-2-0-fast-480p', 'sd-2-0-mini', 'sd-2-0-mini-480p',
                'sd-2-5', 'sd-2-5-480p', 'sd-2-5-1080p'}
    assert expected.issubset(info['standard_models'])
    assert not any(name.startswith('doubao-seedance-2-0') for name in info['all_fallback_keys'])
    cfg = m.load_config(HERE / 'config.yaml')
    for old, new in m.SD_PUBLIC_MODEL_ALIASES.items():
        for group in ('default', 'stable', 'official'):
            a = m._resolve_source_rule(cfg['pricing'], old, group)
            b = m._resolve_source_rule(cfg['pricing'], new, group)
            assert {k: v for k, v in a.items() if k not in ('match', 'prefix')} == {k: v for k, v in b.items() if k not in ('match', 'prefix')}
