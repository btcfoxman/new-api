from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importer
import price_only
import reference_video_policy as policy

OLD = "doubao-seedance-2-0-260128"
SHORT = "sd-2-0"
def vendor(name):
    return importer.resolve_vendor(name, importer.DEFAULT_VENDOR_RULES)

class DB:
    kind = "postgres"
    placeholder = "%s"
    def __init__(self, options): self.options = options
    def query_one(self, sql, params):
        return {"key": params[0], "value": json.dumps(self.options[params[0]])} if params[0] in self.options else None

def options():
    return {"ModelPrice": {OLD: 7.1234567, "other": 9},
        "ModelRatio": {OLD: 0.7},
        "ModelPriceByGroup": {OLD: {"default": {"billing_mode": "per_second", "base_price": 0.45678,
            "dimensions": {"mode": "per_second", "price": 0.45678}, "custom": {"preserve": 42}},
            "stable": 0.87654}},
        "CompletionRatio": {OLD: 3.765}}

def test_reverse_prices_are_ceiled_at_two_decimals():
    expected = [0.18, 0.12, 0.12, 0.24, 0.23, 0.40, 0.95, 2.48, 0.36, 0.71, 1.89, 3.30, 0.24, 0.48, 0.29, 0.55, 0.24, 0.48, 0.18, 0.33, 0.66, 0.36]
    assert [policy.reverse_price(v) for v in policy.TARGET_PRICES.values()] == expected

def test_kling_720_final_tariff_survives_policy_and_group_conversion():
    check_kling_price("kling-4.0", .40)

def test_kling_1080_final_tariff_survives_policy_and_group_conversion():
    check_kling_price("kling-4.0-1080p", .65)

def check_kling_price(name, price):

    cfg = policy.apply_config({"pricing": {}}, vendor)
    assert policy.apply_config(deepcopy(cfg), vendor) == cfg
    raw = {"GroupRatio": json.dumps({"default": 2}),
           "ModelPrice": json.dumps({name: .275, "other": 7}),
           "ModelPriceByGroup": json.dumps({name: {"default": {
               "billing_mode": "per_second", "base_price": .275,
               "reference_video": policy.reference_rule(name)}}})}
    changed, report = price_only.build_changes(raw, cfg, [name])
    rule = changed["ModelPriceByGroup"][name]["default"]
    assert report[0]["public_price_per_second"] == price
    assert changed["ModelPrice"][name] == rule["base_price"] == rule["dimensions"]["price"] == price / 2
    assert rule["reference_video"] == policy.reference_rule(name)
    assert changed["ModelPrice"]["other"] == 7

def test_config_changes_only_new_tariffs_and_reference_families():
    legacy = {"default": {"billing_mode": "per_second", "base_price": 999, "dimensions": {"mode": "per_second", "price": 999}}}
    cfg = {"pricing": {"model_price_by_group_overrides": {OLD: deepcopy(legacy),
        "wan-3.0": {"default": {"billing_mode": "per_second", "base_price": 0.42}}}},
        "model_description_overrides": {OLD: "历史文案", SHORT: "短名称", "wan-3.0": "万相", "magi-2-1080p": "Magi"}}
    policy.apply_config(cfg, vendor)
    assert cfg["pricing"]["model_price_by_group_overrides"][OLD] == legacy
    assert cfg["model_description_overrides"][OLD] == "历史文案"
    assert policy.DESCRIPTION in cfg["model_description_overrides"][SHORT]
    assert cfg["model_description_overrides"]["wan-3.0"] == "万相"
    assert policy.DESCRIPTION in cfg["model_description_overrides"]["magi-2-1080p"]
    for name in [SHORT, "kling-4.0", "happywan", "magi-2-1080p"]:
        assert cfg["pricing"]["model_price_by_group_overrides"][name]["default"]["reference_video"]["mode"] == "same_output"
    assert cfg["pricing"]["model_price_by_group_overrides"]["magi-2-1080p"]["default"]["reference_video"]["max_seconds"] == 30

def test_plan_preserves_live_long_prices_even_when_alias_defaults_disagree():
    original = options()
    cfg = policy.apply_config({"pricing": {"model_price_overrides": {OLD: 999},
        "model_price_by_group_overrides": {OLD: {"default": {"billing_mode": "per_second", "base_price": 999}}}}}, vendor)
    plan = importer.build_billing_plan(DB(original), {"default": {"billing_mode": "per_second"}},
        [OLD, SHORT, "happywan"], cfg["pricing"], group_ratio_map={"default": 2})
    for field, option in [("model_price_after", "ModelPrice"), ("model_ratio_after", "ModelRatio"), ("model_price_by_group_after", "ModelPriceByGroup")]:
        assert plan[field][OLD] == original[option][OLD]
    assert plan["token_ratio_after"]["CompletionRatio"][OLD] == 3.765
    assert plan["model_price_by_group_after"][SHORT]["default"]["base_price"] == 0.2
    assert plan["model_price_by_group_after"][SHORT]["default"]["reference_video"]["default_seconds"] == 15
    assert original == options()

def test_numeric_and_unknown_legacy_rules_survive_without_reference_policy():
    before = {OLD: {"default": {"base_price": 0.1234, "unknown": [1, 2], "reference_video": policy.reference_rule()}, "stable": 9.123456}}
    after = {OLD: {"default": {"base_price": 999}}, "doubao-seedance-never-published": {"default": {"base_price": 1}}}
    policy.apply_plan_rules(after, before, [], vendor)
    assert after[OLD] == {"default": {"base_price": 0.1234, "unknown": [1, 2]}, "stable": 9.123456}
    assert "doubao-seedance-never-published" not in after

def test_price_only_selected_long_names_are_preserved_and_short_updated():
    cfg = policy.apply_config({"pricing": {}}, vendor)
    raw = {"GroupRatio": json.dumps({"default": 2}),
        "ModelPrice": json.dumps({OLD: 0.777, SHORT: 9}),
        "ModelPriceByGroup": json.dumps({OLD: {"default": {"base_price": 0.777}}, SHORT: {"default": {"base_price": 9}}})}
    after, report = price_only.build_changes(raw, cfg, [OLD, SHORT])
    assert after["ModelPrice"][OLD] == 0.777
    assert after["ModelPriceByGroup"][OLD] == json.loads(raw["ModelPriceByGroup"])[OLD]
    assert after["ModelPrice"][SHORT] == 0.2
    assert report[0]["preserved"]

def test_long_prefix_wins_over_supplier_name_and_nonvideo_modes_do_not_enable():
    assert not policy.reference_enabled(OLD, "Alibaba")
    assert policy.reference_enabled("magi-2-1080p", "SandAI")
    after = {"wan-image": {"default": {"billing_mode": "per_call", "base_price": 1}}}
    policy.apply_plan_rules(after, {}, list(after), lambda _: "Alibaba")
    assert "reference_video" not in after["wan-image"]["default"]


def test_price_only_never_invents_an_unpublished_legacy_name():
    cfg = policy.apply_config({"pricing": {}}, vendor)
    raw = {"GroupRatio": "{}", "ModelPrice": "{}", "ModelPriceByGroup": "{}"}
    after, report = price_only.build_changes(raw, cfg, [OLD])
    assert after["ModelPrice"] == after["ModelPriceByGroup"] == {}
    assert report[0]["preserved"]


def test_alias_description_never_claims_reference_billing_for_legacy_names():
    cfg = {"pricing": {}, "model_description_overrides": {SHORT: "视频模型；" + policy.DESCRIPTION + "。"}}
    cfg = importer._apply_sd_short_name_config_policy(cfg)
    cfg = policy.apply_config(cfg, vendor)
    assert policy.DESCRIPTION in cfg["model_description_overrides"][SHORT]
    assert policy.DESCRIPTION not in cfg["model_description_overrides"][OLD]


def test_maintained_public_config_and_imported_descriptions():
    source = Path(__file__).with_name("maintained-public-config.json")
    if source.exists():
        cfg = json.loads(source.read_text(encoding="utf8"))
    else:
        import yaml
        full = yaml.safe_load(Path(__file__).with_name("config.yaml").read_text(encoding="utf8"))
        cfg = {k: full[k] for k in ("pricing", "model_description_overrides", "include_models")}
    for name, target in policy.TARGET_PRICES.items():
        rule = cfg["pricing"]["model_price_by_group_overrides"][name]["default"]
        assert rule["base_price"] == rule["dimensions"]["price"] == policy.public_price(name)
    assert "sd-2-0-mini-480p" in cfg["include_models"]
    effective = policy.apply_config(importer._apply_sd_short_name_config_policy(deepcopy(cfg)), vendor)
    for name, description in effective["model_description_overrides"].items():
        if policy.legacy_doubao(name):
            assert policy.DESCRIPTION not in description
        elif policy.reference_enabled(name, vendor(name)):
            assert policy.DESCRIPTION in description


def test_default_precharge_uses_total_reference_limit_not_output_duration():
    for model, expected in [("sd-2-0-mini-480p", 15), ("sd-2-5-flash", 30),
                            ("happywan-1080p", 45), ("kling-4.0-1080p", 30), ("magi-2-1080p", 30)]:
        rule = policy.reference_rule(model)
        assert rule["default_seconds"] == rule["max_seconds"] == expected
    assert policy.reference_rule("sd-2-5", {"max_seconds": 60})["default_seconds"] == 60
    import pytest
    with pytest.raises(ValueError):
        policy.reference_rule("new-unreviewed-alibaba-model")


def test_reference_config_has_independent_group_switches():
    on = {"billing_mode": "per_second", "base_price": 1,
          "reference_video": {"mode": "same_output", "max_seconds": 12}}
    off = {"billing_mode": "per_second", "base_price": 1, "reference_video": None}
    cfg = {"pricing": {"model_price_by_group_overrides": {
        SHORT: {"default": deepcopy(on), "stable": deepcopy(off), "official": deepcopy(on)},
        "wan-3.0": {"default": {"billing_mode": "per_second"}, "stable": {"billing_mode": "per_second"}},
    }}}
    policy.apply_config(cfg, vendor)
    rules = cfg["pricing"]["model_price_by_group_overrides"]
    assert rules[SHORT]["stable"]["reference_video"] is None
    assert rules[SHORT]["official"]["reference_video"]["max_seconds"] == 12
    assert "reference_video" not in rules["wan-3.0"]["stable"]
    assert importer._normalize_group_rule_entry(off)["reference_video"] is None
    original = deepcopy(cfg)
    assert policy.apply_config(cfg, vendor) == original


def test_reimport_preserves_live_group_choices_and_caps():
    on = {"billing_mode": "per_second", "base_price": 1,
          "reference_video": {"mode": "same_output", "default_seconds": 10, "max_seconds": 10}}
    before = {SHORT: {"default": deepcopy(on),
                     "stable": {"billing_mode": "per_second", "reference_video": None},
                     "official": deepcopy(on),
                     "missing_flag": {"billing_mode": "per_second"}}}
    after = {SHORT: {group: {"billing_mode": "per_second", "base_price": 2,
                             "reference_video": policy.reference_rule(SHORT)}
                     for group in before[SHORT]}}
    policy.apply_plan_rules(after, before, [SHORT], vendor)
    assert after[SHORT]["stable"]["reference_video"] is None
    assert "reference_video" not in after[SHORT]["missing_flag"]
    assert after[SHORT]["official"]["reference_video"]["max_seconds"] == 10
    assert after[SHORT]["default"]["reference_video"]["max_seconds"] == 10
    assert all(rule["base_price"] == 2 for rule in after[SHORT].values())


def test_price_refresh_does_not_reenable_explicit_default_opt_out():
    cfg = policy.apply_config({"pricing": {}}, vendor)
    raw = {"GroupRatio": json.dumps({"default": 2}),
           "ModelPrice": json.dumps({SHORT: 9}),
           "ModelPriceByGroup": json.dumps({SHORT: {
               "default": {"billing_mode": "per_second", "base_price": 9, "reference_video": None},
               "official": {"billing_mode": "per_second", "base_price": 3,
                            "reference_video": policy.reference_rule(SHORT)}}})}
    after, _ = price_only.build_changes(raw, cfg, [SHORT])
    assert after["ModelPriceByGroup"][SHORT]["default"]["reference_video"] is None
    assert after["ModelPriceByGroup"][SHORT]["official"] == json.loads(raw["ModelPriceByGroup"])[SHORT]["official"]


def test_withdrawn_minimax_and_unlisted_families_are_not_repriced_or_reconfigured():
    original = {"default": {"billing_mode": "per_second", "base_price": 0.12345,
                           "reference_video": None}, "stable": {"custom": [1, 2]}}
    cfg = {"pricing": {"model_price_by_group_overrides": {
        "minimax-h3": deepcopy(original), "wan-3.0": deepcopy(original)}}}
    policy.apply_config(cfg, vendor)
    for name in ["minimax-h3", "wan-3.0"]:
        assert cfg["pricing"]["model_price_by_group_overrides"][name] == original
        assert name not in policy.TARGET_PRICES
    for name in ["vidu-q4", "vidu-q4-540p"]:
        assert not policy.reference_enabled(name, vendor(name))
        assert "reference_video" not in cfg["pricing"]["model_price_by_group_overrides"][name]["default"]
    assert policy.reverse_price("0.204") == 0.24
    assert policy.reverse_price("0.28") == 0.33


def test_magi_enable_only_reference_rule_and_preserve_live_choices_on_reimport():
    model = "magi-2-1080p"
    original = {model: {"default": {"billing_mode": "per_second", "base_price": 0.36,
        "dimensions": {"mode": "per_second", "price": 0.36}, "ignore_other_ratios": True},
        "stable": {"billing_mode": "per_second", "base_price": 0.123, "reference_video": None}},
        "another-model": {"default": {"base_price": 9, "extension": [1, 2]}}}
    frozen = deepcopy(original)
    changed = policy.enable_reference_option(original, model)
    assert original == frozen
    assert changed[model]["default"]["reference_video"] == {
        "mode": "same_output", "default_seconds": 30.0, "max_seconds": 30.0}
    stripped = deepcopy(changed)
    stripped[model]["default"].pop("reference_video")
    assert stripped == original
    assert policy.enable_reference_option(changed, model) == changed
    generated = deepcopy(changed)
    generated[model]["stable"]["reference_video"] = policy.reference_rule(model)
    policy.apply_plan_rules(generated, changed, [model], vendor)
    assert generated == changed
    off = deepcopy(changed)
    off[model]["default"]["reference_video"] = None
    generated = deepcopy(changed)
    policy.apply_plan_rules(generated, off, [model], vendor)
    assert generated[model]["default"]["reference_video"] is None


def test_reference_switch_refuses_missing_or_non_second_pricing():
    import pytest
    for rules in [{}, {"magi-2-1080p": {"default": 1}},
                  {"magi-2-1080p": {"default": {"billing_mode": "per_call"}}}]:
        with pytest.raises(ValueError):
            policy.enable_reference_option(rules, "magi-2-1080p")
