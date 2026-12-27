"""Approved final public tariffs. These are never upstream costs to mark up."""
from sd26_models import PRICES as SD26_PRICES, DESCRIPTIONS as SD26_DESCRIPTIONS

VIDEO_PRICES = {
    "muse-video-2": 0.15,
    **SD26_PRICES,
    'pixverse-v7-480p': 0.18, 'pixverse-v7': 0.33,
    'pixverse-v7-1080p': 0.66, 'pixverse-v7-2k': 1.13,
    'kling-pre-4.5-480p': 0.24, 'kling-pre-4.5-1080p': 0.8,
}
from tripo_models import MODELS as TRIPO_MODELS
PRICES = {**{k: v[1] for k, v in TRIPO_MODELS.items()}, **VIDEO_PRICES, 'mj-v8.2': 0.36}
DESCRIPTIONS = {
    **{k: v[2] for k, v in TRIPO_MODELS.items()},
    "muse-video-2": 'Muse Video 2 视频生成，固定 720p，支持 5～30 秒整数输出。支持文本与全能素材参考，最多 20 图、5 视频、5 音频，合计 30 份素材；参考视频每段至少 4 秒，合计不超过 30 秒。支持 16:9、9:16、4:3、3:4、1:1、21:9。未传 mode 时素材保持全能参考；不支持首尾帧、视频编辑或续写模式。兼容 OpenAI/Sora 与 Ark；参考视频输出同价。',
    **SD26_DESCRIPTIONS,
    **{name: f'PixVerse V7 视频生成，固定 {tier}，支持 4～60 秒；最多 30 图、5 视频、5 音频，共 40 份参考素材；每段参考音视频 3～30 秒，同类合计不超过 30 秒，音频参考需同时提供图片或视频。未传 mode 时使用全能参考；显式首帧模式仅支持一图。兼容 OpenAI/Sora 和 Ark；参考视频输出同价。'
       for name,tier in [('pixverse-v7-480p','480p'),('pixverse-v7','720p'),('pixverse-v7-1080p','1080p'),('pixverse-v7-2k','2K')]},
    **{name: f'Kling 4.5 Preview {tier} 视频生成，支持 4～45 秒。未传 mode 时零图文生、一图首帧、两图首尾帧；最多两图，不支持全能参考、视频或音频参考。兼容 OpenAI/Sora、Ark 和 Kling 原生文生/图生端点。'
       for name,tier in [('kling-pre-4.5-480p','480p 样片'),('kling-pre-4.5-1080p','1080p')]},
    'mj-v8.2': 'MJ V8.2 图像生成与参考图编辑，固定输出四张。支持最多 20 张参考图及 1K/2K。支持同步 Images 生成、编辑和异步 Responses。',
}


def group_trace(model):
    if model not in PRICES:
        return {}
    price = PRICES[model]
    mode = 'per_second' if model in VIDEO_PRICES else 'per_call'
    return {'default': {'billing_mode': mode, 'base_price': price, 'final_price': price,
                        'source': 'approved 3D tariff' if model in TRIPO_MODELS else 'approved final public tariff (2026-12-15)',
                        'pricing_cny': {'mode': mode, 'price': price}}}
