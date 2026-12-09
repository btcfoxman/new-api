"""Public video capabilities reviewed against deployed adapters, 2026-12-09.

Evidence: leo2api/app/model_catalog.py; flow2api/src/core/omni12.py;
litellm/llms/{flow2api,ywapi,bdwapi,mkapi}/videos/; maintained model descriptions.
Grok duration: https://docs.grok.com/developers/model-capabilities/video/generation
Sd 1.x: https://api.volcengine.com/api-explorer/ (CreateContentsGenerationsTasks)
Agnes: https://github.com/onemadefree/AgnesStudio/blob/main/docs/agnes-video-v2.0.md
These are public routing capabilities, not a claim that every provider is identical.
"""
import re


def video_capability(model):
    name = str(model).lower()
    name = re.sub(r"-(stable|official)$", "", name)
    if name.startswith("doubao-seedance-1-0"):
        if "lite-t2v" in name:
            refs="文本提示词；此子模型不接收参考素材"
        elif "lite-i2v" in name:
            refs="首帧、首尾帧或 1～4 张参考图；不支持参考视频和参考音频"
        elif "pro-fast" in name:
            refs="文本或 1 张首帧图片；不支持首尾帧、参考视频和参考音频"
        else:
            refs="文本、首帧或首尾帧图片；不支持参考视频和参考音频"
        return "2～12 秒（整数秒）",refs
    if name.startswith("doubao-seedance-1-5"):
        return "4～12 秒（整数秒，或 -1 自动选择）","文本、首帧或首尾帧图片；不支持参考视频和参考音频"
    if name=="grok-video-3":
        return "当前接入固定 6 秒","文本或参考图片；当前链路不提供参考视频和参考音频"
    if name=="agnes-video-v2.0":
        return "按帧数和帧率控制；24 fps 时最高约 18 秒（帧数≤441，须满足 8n+1）","文本、单张或多张参考图片；当前链路不提供参考视频和参考音频"
    if name.startswith(("sd-2-5", "doubao-seedance-2-5", "seedance-2.5")):
        return "4～30 秒", "文本、图片、视频和音频；支持首帧、首尾帧及多模态参考"
    if name.startswith(("sd-2-", "doubao-seedance-2-0", "seedance-2.0")):
        return "4～15 秒", "文本、首帧/首尾帧图片、多张参考图、参考视频和参考音频"
    if name.startswith("happywan"):
        return "4～45 秒", "文本、首尾帧、最多 50 张图＋10 段视频＋10 段音频，共 70 份素材"
    if name.startswith("happyhorse-1.1"):
        return "4～15 秒", "文本与图片参考；不支持参考视频和参考音频"
    if name.startswith("happyhorse-1.0"):
        if "-video-edit" in name:
            return "5～15 秒（编辑输出受源视频约束）", "必需输入视频，可搭配参考图和编辑提示词"
        if "-t2v" in name:
            return "5～15 秒", "文本提示词；此子模型为纯文生视频"
        if "-i2v" in name:
            return "5～15 秒", "1 张首帧图片与文本提示词"
        if "-r2v" in name:
            return "5～15 秒", "1～9 张参考图与文本提示词"
        return "5～15 秒", "文本、首帧图片、多张参考图；视频编辑模式可输入视频与参考图"
    if name.startswith("wan-3.0-prime"):
        return "4～15 秒", "文本、图片、视频及音频参考"
    if name.startswith("wan-3.0"):
        return "2～30 秒", "文本、最多 10 张参考图、5 段参考视频及 5 段参考音频"
    if name.startswith("magi-2"):
        return "4～30 秒", "文本、首尾帧、最多 10 图＋5 视频＋5 音频，总数不超过 20"
    if name.startswith("kling-4.0"):
        return "4～30 秒", "文本、首尾帧、最多 10 张参考图和 5 段参考视频；全能模式可传参考音频，具体以所选路由能力为准"
    if name.startswith("vidu-q4"):
        return "3～16 秒", "必需 1～15 张参考图，可选最多 3 段 MP3 音频；不支持参考视频、纯文生或指定首尾帧"
    if name.startswith("viduq3"):
        return "5～15 秒", "文本、首帧图片、首尾帧图片及多张参考图"
    if name.startswith("minimax-h3"):
        return "5～15 秒", "文本、参考图、参考视频和参考音频，具体以所选路由能力为准"
    if name.startswith("hailuo-2.3"):
        return "6 秒或 10 秒", "必需 1 张首帧图片，可搭配文本提示词"
    if name=="muse-video":
        return "单视频 5/8/10 秒；多镜头总时长最高 30 秒", "文本、首尾帧、多张参考图，以及参考视频、音频和文件；媒体合计最多 10 份，单段参考视频最长 120 秒"
    if name=="omni-flash-1.2":
        return "4～15 秒；首尾帧双图模式为 4～10 秒", "文本、首帧/首尾帧；纯图片参考最多 10 张，或 1 段参考视频＋最多 5 张图；不支持参考音频"
    if name=="gemini-omni":
        return "生成 4/6/8/10 秒；视频编辑受源片段时长约束", "文本、参考图；视频编辑可输入视频与参考图"
    if name.startswith("grok-imagine"):
        return "1～15 秒", "文本、1 张首帧图片或最多 7 张参考图；首帧与多图参考不可混用"
    if name.startswith("veo3"):
        # Current proxy adapters use the provider's fixed eight-second variants.
        if "components" in name:
            refs="文本与多张素材参考图（最多 3 张）"
        elif "frames" in name or name.startswith("veo3.1"):
            refs="文本、首帧或首尾帧图片"
        else:
            refs="文本和首帧图片；首尾帧请使用 frames 子模型"
        return "当前接入固定 8 秒", refs
    if name.startswith(("sora2-", "sora-2")):
        if str(model).endswith("-official"):
            duration="4/8/12 秒（官方分组会将非标准时长映射到这三档）"
        else:
            match=re.search(r"-(10|15|25)s(?:-|$)",name)
            duration=match.group(1)+" 秒（由模型名固定）" if match else "4/8/12 秒" if name=="sora-2" else "按所选分组提供 10/15/25 秒等固定档位"
        return duration, "文本或参考图片生成；不支持参考音频或参考视频输入"
    return None


def enrich_video_description(model, description):
    capability=video_capability(model)
    text=str(description or "").strip()
    if capability is None:
        return text
    # Replace only our maintained tail, keeping user descriptions and billing notes.
    text=re.sub(r"(?:\s*输出时长：[^。]*。\s*素材参考：[^。]*。)\s*$","",text).rstrip("；。 ")
    if not text:
        text=str(model)+" 视频生成模型"
    return text+"。输出时长："+capability[0]+"。素材参考："+capability[1]+"。"
