"""Approved final SD tariffs; no additional public markup."""

RESOLUTIONS = {
    'sd-2-6': '720p', 'sd-2-6-1080p': '1080p', 'sd-2-6-4k': '4k',
    'sd-2-6-flash-480p': '480p', 'sd-2-6-flash': '720p', 'sd-2-6-flash-1080p': '1080p',
}
PRICES = {
    'sd-2-6': 0.68, 'sd-2-6-1080p': 1.65, 'sd-2-6-4k': 2.58,
    'sd-2-6-flash-480p': 0.10, 'sd-2-6-flash': 0.15, 'sd-2-6-flash-1080p': 0.5,
}
UPDATED_PRICES = {
    'sd-2-5': 0.65, 'sd-2-5-1080p': 1.6, 'sd-2-5-4k': 2.52,
    'sd-2-5-flash-480p': 0.22, 'sd-2-5-flash': 0.42,
}
DESCRIPTIONS = {
    name: f'Seedance 2.6{" Flash" if "flash" in name else ""} 视频生成，固定 {tier.upper()}，支持 4～30 秒整数时长。'
          f'支持文生、首尾帧及全能参考，最多 {"10 图、5 视频、5 音频，合计 20 份" if "flash" in name else "30 图、10 视频、10 音频，合计 50 份"}素材。'
          '支持纯音频参考，参考视频和音频各为 2～30 秒、同类累计不超过 30 秒。'
          '未传 mode 时使用全能参考，支持 OpenAI/Sora 和 Ark；参考视频输出同价。'
    for name, tier in RESOLUTIONS.items()
}
