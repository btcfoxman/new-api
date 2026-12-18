import pytest
from video_model_descriptions import enrich_video_description, video_capability
from sd26_models import DESCRIPTIONS
from importer import normalize_public_description


@pytest.mark.parametrize("model", sorted(DESCRIPTIONS))
def test_sd26_reimport_preserves_duration_and_distinct_reference_limits(model):
    result = enrich_video_description(model, normalize_public_description(DESCRIPTIONS[model]))
    assert "4～30 秒" in result and "4～15" not in result
    limits = "10 图、5 视频、5 音频" if "flash" in model else "30 图、10 视频、10 音频"
    assert limits in result
    assert ("20 份" if "flash" in model else "50 份") in result
    assert "每段 2～30 秒" in result and "同类累计不超过 30 秒" in result
    assert "支持纯音频输入" in result
    assert result.count("输出时长：") == 1 and result.count("素材参考：") == 1
    assert enrich_video_description(model, result) == result
    assert "钻石" not in result and "/s" not in result
    assert "Seedance" not in result


def test_sd26_fix_preserves_older_family_capabilities():
    assert video_capability("sd-2-0")[0] == "4～15 秒"
    assert video_capability("sd-2-5")[0] == "4～30 秒"
    assert "30 图、10 视频、10 音频" in video_capability("sd-2-5")[1]
