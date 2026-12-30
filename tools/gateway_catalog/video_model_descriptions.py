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
    if name.startswith(("sd-2-6", "doubao-seedance-2-6", "seedance-2.6")):
        limits = "10 图、5 视频、5 音频，合计不超过 20 份" if "flash" in name else "30 图、10 视频、10 音频，合计不超过 50 份"
        return "4～30 秒（整数秒）", "文本、首帧、首尾帧及全能参考；最多 " + limits + "；参考视频和音频每段 2～30 秒，同类累计不超过 30 秒；支持纯音频输入"
    if name.startswith(("sd-2-5", "doubao-seedance-2-5", "seedance-2.5")):
        return "4～30 秒", "文本、首尾帧及多模态参考；最多 30 图、10 视频、10 音频，合计不超过 50 份；参考视频和音频时长为 2～30 秒，支持纯音频输入"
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
    if name == "magi-2.5-1080p":
        return "4～30 秒", "文本、首尾帧、最多 50 图＋10 视频＋10 音频，合计不超过 70 份。视频和音频各自累计不超过 30 秒，单段 4～30 秒"
    if name.startswith("magi-2"):
        return "4～30 秒", "文本、首尾帧、最多 10 图＋5 视频＋5 音频，合计不超过 20 份；视频和音频各自累计不超过 30 秒，单段 4～30 秒"
    if name.startswith("kling-4.0"):
        return "4～30 秒", "文本、首尾帧、最多 10 张参考图和 5 段参考视频；全能模式可传参考音频，具体以所选路由能力为准"
    if name.startswith("vidu-q4"):
        return "3～16 秒", "必需 1～15 张参考图，可选最多 3 段 MP3 音频（每段 3～12 秒、最大 50MB）；不支持参考视频、纯文生或指定首尾帧"
    if name.startswith("viduq3"):
        return "5～15 秒", "文本、首帧图片、首尾帧图片及多张参考图"
    if name.startswith("minimax-h3"):
        return "5～15 秒", "文本、参考图、参考视频和参考音频，具体以所选路由能力为准"
    if name.startswith("hailuo-2.3"):
        return "6 秒或 10 秒", "必需 1 张首帧图片，可搭配文本提示词"
    if name=="muse-video-2":
        return "5～30 秒整数", "文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份；参考视频每段至少 4 秒，合计最多 30 秒；不支持首尾帧、编辑或续写模式"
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
        elif name == "sora-2-pro":
            duration="default 分组 15/25 秒；openai优质/origin 分组 4/8/12 秒"
        else:
            match=re.search(r"-(10|15|25)s(?:-|$)",name)
            duration=match.group(1)+" 秒（由模型名固定）" if match else "4/8/12 秒" if name=="sora-2" else "按所选分组提供 10/15/25 秒等固定档位"
        return duration, "文本或参考图片生成；不支持参考音频或参考视频输入"
    return None


def _video_summary(model, text):
    """Keep one capability section, plus nonduplicated resolution/API/policy details."""
    # An existing reviewed tail is a source of capabilities, not a second paragraph.
    body = text.split("输出时长：", 1)[0].strip()
    intro = re.split(r"[，,。；;\n]", body, maxsplit=1)[0].strip()
    if not intro:
        intro = str(model) + " 视频生成模型"
    pieces = [intro.rstrip("。")]
    resolution = re.findall(r"(?<![A-Za-z0-9])(?:\d{3,4}[pP]|[1248][kK]|\d{3,4}[xX×]\d{3,4})(?![A-Za-z0-9])", body)
    fixed = re.search(r"-(480p|540p|768p|1080p|2k|4k)(?:-official|-stable)?$", str(model), re.I)
    if fixed:
        resolution = [fixed.group(1)]
    elif not resolution and re.search(r"\bHD\b", body):
        resolution = ["HD"]
    resolution = list(dict.fromkeys(value.upper() for value in resolution))
    if resolution:
        item = "分辨率：" + "/".join(resolution)
        if "default/stable" in body and "仅支持720p" in body:
            item += "（default/stable 仅支持720p）"
        pieces.append(item)
    ratios = list(dict.fromkeys(re.findall(r"(?<!\d)\d{1,2}:\d{1,2}(?!\d)", body)))
    if ratios:
        pieces.append("画幅：" + "、".join(ratios))
    interfaces = re.findall(r"支持\s*(?:OpenAI|Ark|HappyWan)[^。；;]*?(?:接口|任务格式)", body)
    pieces.extend(dict.fromkeys(interfaces))
    if any(word in body for word in ("音画同出", "同步对话和音效", "配套音频", "同步音频生成")):
        pieces.append("支持同步音频生成")
    if "角色客串" in body:
        pieces.append("支持角色客串")
    if str(model).lower() == "sora-2-pro" and "按次计费" in body:
        pieces.append("default 按次计费；openai优质/origin 按输出秒数计费")
    if "参考视频输出同价" in text:
        pieces.append("参考视频输出同价")
    return "。".join(dict.fromkeys(pieces))


def enrich_video_description(model, description):
    capability=video_capability(model)
    text=str(description or "").strip()
    if capability is None:
        return text
    text = _video_summary(model, text)
    return text+"。输出时长："+capability[0]+"。素材参考："+capability[1]+"。"
