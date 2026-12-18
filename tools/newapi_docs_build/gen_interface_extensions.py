#!/usr/bin/env python3
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any, Dict, List

from kling_video_docs import KLING_AUDIO_DESCRIPTION, KLING_MODE_DESCRIPTION, kling_presets
from kling_native_docs import native_extensions
from vidu_video_docs import VIDU_Q4_DESCRIPTION, VIDU_Q4_MODELS, vidu_q4_presets
from magi_video_docs import magi_example_description, magi_presets
from happywan_video_docs import happywan_example_description, happywan_presets
from december_model_docs import extend_extensions
from muse2_docs import extend_extensions as extend_muse2
from sd26_docs import extend_extensions as extend_sd26

from common import (
    GEMINI_OMNI_MODEL,
    SUPPORTED_GEMINI_OMNI_MODELS,
    SUPPORTED_HAPPYHORSE_MODELS,
    SUPPORTED_SEEDANCE_MODELS,
    SUPPORTED_WAN_MODELS,
    SUPPORTED_V1_IMAGE_EXAMPLE_MODELS,
    SUPPORTED_SORA_MODELS,
    SUPPORTED_V1_VIDEO_EXAMPLE_MODELS,
    SUPPORTED_VEO_MODELS,
    scrub_public_billing_data,
    write_json,
)

PUBLIC_HIDDEN_UPSTREAM_PATTERNS = (
    "litellm",
    "hmapi",
    "wtapi",
    "ywapi",
    "aiapi",
    "ggapi",
    "bdwapi",
    "xbsapi",
    "flow2api",
    "s2api",
    "abra",
)

PUBLIC_HIDDEN_ERROR_GUIDANCE_PATTERNS = (
    "仅保留可执行",
    "简洁错误信息",
    "简洁的错误信息",
    "不暴露 traceback",
    "去除 traceback",
    "内部类名",
    "实现细节",
    "保留 `code`",
    "保留 code",
    "机器可读的 `code`",
    "对外建议消费简洁错误结构",
    "对外统一按简洁结构处理",
    "规则：",
)


def _load_seedance_models_from_config(config_path: Path) -> List[str]:
    if not config_path.exists():
        return []

    alias_to_canonical: Dict[str, str] = {}
    lines = config_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    in_lookup = False
    current_canonical = ""
    in_hmapi = False

    for raw in lines:
        line = raw.rstrip("\n")
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if not in_lookup:
            if stripped == "lookup_model_aliases:":
                in_lookup = True
            continue

        if not line.startswith("  "):
            break

        if line.startswith("    ") and not line.startswith("      ") and stripped.endswith(":"):
            current_canonical = stripped[:-1].strip().strip("'\"")
            in_hmapi = False
            continue

        if line.startswith("      ") and not line.startswith("        ") and stripped == "hmapi:":
            in_hmapi = True
            continue

        if line.startswith("      ") and not line.startswith("        ") and stripped.endswith(":") and stripped != "hmapi:":
            in_hmapi = False
            continue

        if in_hmapi and line.startswith("        - "):
            alias = stripped[2:].strip().strip("'\"")
            if alias.startswith("HM-") and current_canonical:
                alias_to_canonical[alias] = current_canonical

    return sorted({v for v in alias_to_canonical.values() if str(v).startswith("doubao-seedance-")})


def _extract_returned_models(go_path: Path) -> List[str]:
    if not go_path.exists():
        return []
    text = go_path.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r"func\s+\(.*?\)\s+GetModelList\(\)\s+\[\]string\s*\{\s*return\s+\[\]string\s*\{(.*?)\}\s*\}", text, re.S)
    if not match:
        return []
    models = re.findall(r'"([^"]+)"', match.group(1))
    uniq: List[str] = []
    seen: set[str] = set()
    for item in models:
        if item and item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq


def _extract_markdown_section(text: str, title: str) -> str:
    pattern = re.compile(rf"^##\s+{re.escape(title)}\s*$", re.M)
    match = pattern.search(text)
    if not match:
        return ""
    start = match.end()
    next_match = re.search(r"^##\s+", text[start:], re.M)
    end = start + next_match.start() if next_match else len(text)
    return text[start:end].strip()


def _extract_markdown_section_prefix(text: str, prefix: str) -> str:
    pattern = re.compile(rf"^##\s+{re.escape(prefix)}.*$", re.M)
    match = pattern.search(text)
    if not match:
        return ""
    start = match.end()
    next_match = re.search(r"^##\s+", text[start:], re.M)
    end = start + next_match.start() if next_match else len(text)
    return text[start:end].strip()


def _extract_major_section(text: str, major: int) -> str:
    start_match = re.search(rf"^##\s+{major}\.\s+.*$", text, re.M)
    if not start_match:
        return ""
    start = start_match.end()
    end_match = re.search(rf"^##\s+{major + 1}\.\s+.*$", text[start:], re.M)
    end = start + end_match.start() if end_match else len(text)
    return text[start:end].strip()


def _extract_request_field_docs(section_text: str) -> Dict[str, str]:
    docs: Dict[str, str] = {}
    pattern = re.compile(
        r"-\s+`([^`]+)`(?:（[^）]*）)?\s*\n"
        r"-\s+说明：(.+?)"
        r"(?:\n-\s+示例：(.+?))?"
        r"(?=\n\s*\n-\s+`|\n##\s+\d+(?:\.\d+)*|\Z)",
        re.S,
    )
    for match in pattern.finditer(section_text):
        raw_name = match.group(1).strip().split(":", 1)[0].strip()
        desc = match.group(2).strip()
        example = (match.group(3) or "").strip()
        merged = desc + (f" 示例：{example}" if example else "")
        for name in [x.strip() for x in raw_name.replace("`", "").split("或")]:
            if name:
                docs[name] = merged.strip()
    alias_pattern = re.compile(r"-\s+`([^`]+)`\s+或\s+`([^`]+)`[:：]\s*(.+)$", re.M)
    for match in alias_pattern.finditer(section_text):
        left = match.group(1).strip()
        right = match.group(2).strip()
        desc = match.group(3).strip()
        if left and desc:
            docs.setdefault(left, desc)
        if right and desc:
            docs.setdefault(right, desc)
    single_pattern = re.compile(r"-\s+`([^`]+)`[:：]\s*(.+)$", re.M)
    for match in single_pattern.finditer(section_text):
        name = match.group(1).strip()
        desc = match.group(2).strip()
        if name and desc:
            docs.setdefault(name, desc)
    return docs


def _extract_response_field_docs(section_text: str) -> Dict[str, str]:
    docs: Dict[str, str] = {}
    for line in section_text.splitlines():
        s = line.strip()
        m = re.match(r"-\s+`([^`]+)`[:：]\s*(.+)$", s)
        if m:
            docs[m.group(1).strip()] = m.group(2).strip()
    return docs


def _extract_status_enums(section_text: str) -> List[str]:
    marker = "`status` 枚举："
    idx = section_text.find(marker)
    if idx >= 0:
        section_text = section_text[idx + len(marker):]
        next_idx = section_text.find("完成态常见字段：")
        if next_idx >= 0:
            section_text = section_text[:next_idx]
    out: List[str] = []
    for line in section_text.splitlines():
        s = line.strip()
        m = re.match(r"-\s+`([^`]+)`$", s)
        if m:
            out.append(m.group(1).strip())
    return out


def _strip_private_video_presets(section_text: str) -> str:
    if not section_text:
        return section_text
    lines = section_text.splitlines()
    out: List[str] = []
    in_model_section = False
    skip_preset_block = False

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("### 4."):
            in_model_section = True
            skip_preset_block = False
        elif stripped.startswith("### "):
            in_model_section = False
            skip_preset_block = False

        if in_model_section and ("预置模型" in stripped):
            skip_preset_block = True
            continue

        if skip_preset_block:
            if stripped.startswith("- `"):
                continue
            skip_preset_block = False

        if in_model_section and ("预置模型" in stripped or "sora2-" in stripped or "veo_" in stripped):
            continue

        out.append(line)

    cleaned = "\n".join(out)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def _normalize_public_group_model_suffixes(section_text: str) -> str:
    if not section_text:
        return section_text

    out: List[str] = []
    seen_group_models: set[str] = set()
    inserted_note = False
    note = "说明：`stable`、`official` 等表示不同分组，不是对外 `model` 后缀；调用时请保持 `model` 为基础模型名，由账户或令牌分组决定实际走哪个分组。"

    for raw in section_text.splitlines():
        stripped = raw.strip()

        if not inserted_note and stripped.startswith("### 4."):
            out.append(raw)
            out.append("")
            out.append(note)
            inserted_note = True
            continue

        if re.fullmatch(r"-\s+`[^`]+-(stable|official)`", stripped):
            continue

        rewritten = raw.replace(
            "- 需要稳定/官方策略时，直接选 `*-stable` / `*-official`",
            "- 如需使用 `stable` / `official` 等分组，请保持 `model` 为基础模型名，不要在模型名后追加后缀。",
        )
        rewritten = rewritten.replace(
            "- 对尺寸、方向、时长有固定要求时，优先使用预置模型名",
            "- 对尺寸、方向、时长有固定要求时，请按公开基础模型与标准参数传参，不要依赖私有预置模型名。",
        )
        rewritten = rewritten.replace(
            "- `sora2-*` 预置模型适合时长、方向固定场景",
            "- Sora 的时长、方向等能力请按公开基础模型与标准参数调用。",
        )

        bullet_match = re.fullmatch(r"(\s*-\s+`)([^`]+)(`\s*)", rewritten)
        if bullet_match:
            model_name = bullet_match.group(2)
            if model_name in seen_group_models:
                continue
            seen_group_models.add(model_name)

        out.append(rewritten)

    cleaned = "\n".join(out)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def _load_v1_videos_doc(repo_root: Path) -> Dict[str, Any]:
    path = repo_root / "docs" / "litellm-docs" / "v1_videos_litellm_\u5bf9\u5916\u63a5\u53e3\u8bf4\u660e.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8", errors="ignore")

    overview = _extract_major_section(text, 1)
    flow = _extract_major_section(text, 2)
    request_block = _extract_major_section(text, 3)
    model_block = _normalize_public_group_model_suffixes(
        _strip_private_video_presets(_extract_major_section(text, 4))
    )
    mode_block = _extract_major_section(text, 5)
    create_resp = _extract_major_section(text, 6)
    query_resp = _extract_major_section(text, 7)
    error_block = _extract_major_section(text, 8)

    request_docs = _extract_request_field_docs(request_block)
    request_docs.pop("channel", None)
    request_docs["model"] = (
        request_docs.get("model") or "必填，对外模型名。"
    ) + f" `{GEMINI_OMNI_MODEL}` 可通过 `/v1/videos` 调用。"
    request_docs["mode"] = (
        request_docs.get("mode") or "可选，视频生成模式。"
    ) + f" `{GEMINI_OMNI_MODEL}` 支持 `t2v`、`r2v`、`edit`。"
    response_docs = _extract_response_field_docs(create_resp + "\n" + query_resp)
    status_enums = _extract_status_enums(query_resp)

    public_description = _sanitize_public_lines("\n\n".join(
        part for part in [overview, flow, request_block, model_block, mode_block] if part
    )).strip()
    kling_4_doc = (
        "### 4.6 Kling 4.0 视频\n\n"
        "对外模型：`kling-4.0`（720p）、`kling-4.0-1080p`。"
        "原生格式可使用 `POST /text-to-video/kling-4.0`、`POST /image-to-video/kling-4.0`、"
        "`POST /omni-video/kling-4.0`，并通过 `GET /tasks?task_ids=任务ID` 查询。"
        "原生请求无需 `model`，由 `settings.resolution` 选择清晰度，默认1080p；"
        "原生参考图/视频类型为 `refer_image`、`feature_video`，创建返回 `data` 对象，查询返回 `data` 数组。"
        "可通过 `POST /api/v3/contents/generations/tasks` 或 `POST /v1/videos` 提交，"
        "分别通过对应路径的 `GET /{task_id}` 查询。OpenAI/Sora 直接使用 `prompt`、`seconds`、`size` 和 `input_reference`；"
        "Seedance 直接使用 `content` 与顶层 `duration/resolution/ratio/mode`，两者都无需额外 `contents/settings/options`。"
        "旧信封仍兼容：`contents` 中 `type=prompt` 为文本，`type=reference_image`、`reference_video` 为参考素材，"
        "`first_frame`、`last_frame` 为首尾帧。`kling-4.0` 对应 720p，`kling-4.0-1080p` 对应 1080p；"
        "请让 `settings.resolution` 与模型名一致。`settings` 中使用 `duration`（4–30 秒）、"
        "`resolution`（720p/1080p）、`aspect_ratio`（21:9、16:9、9:16、1:1）。"
        "当前接口最多支持 10 张参考图、5 段参考视频。"
        + KLING_AUDIO_DESCRIPTION +
        "\n\n"
        "```json\n"
        '{"model":"kling-4.0","prompt":"A cinematic product shot","seconds":"4",'
        '"size":"1280x720","input_reference":"https://example.com/product.jpg"}'
        "\n```"
    )
    public_description = re.sub(
        r"### 4\.6 Kling.*?(?=### 4\.7 )",
        kling_4_doc + "\n\n",
        public_description,
        flags=re.S,
    )
    gemini_omni_doc = (
        "### Gemini Omni 调用说明\n\n"
        f"- `{GEMINI_OMNI_MODEL}` 是 new-api 对外公开的视频模型名，可直接走 `POST /v1/videos`。\n"
        "- `mode=t2v`：文生视频，最小入参为 `model + prompt`。\n"
        "- `mode=r2v`：参考图/参考素材生成，图片可放在 `image`、`image_url`、`images`、`image_urls`、`reference_images`、`input_reference` 或 `content` 中。\n"
        "- `mode=edit`：视频编辑，视频可放在 `video`、`video_url`、`videos` 或 `content` 中，也可同时传参考图。\n"
        "- 时长字段可用 `seconds` 或 `duration`，会自动匹配到 4 / 6 / 8 / 10 秒档。"
    )
    public_description = "\n\n".join(part for part in [public_description, gemini_omni_doc] if part).strip()

    return {
        "source_markdown": str(path.relative_to(repo_root)).replace("\\", "/"),
        "public_description_md": public_description,
        "request_field_docs": request_docs,
        "response_field_docs": response_docs,
        "status_enums": status_enums,
        "error_description_md": _sanitize_public_error_block(error_block),
    }


def _load_v1_images_doc(repo_root: Path) -> Dict[str, Any]:
    path = repo_root / "docs" / "litellm-docs" / "v1_images_litellm_\u5bf9\u5916\u63a5\u53e3\u8bf4\u660e.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8", errors="ignore")

    overview = _extract_major_section(text, 1)
    request_block = _extract_major_section(text, 2)
    model_block = _extract_major_section(text, 3)
    response_block = _extract_major_section(text, 4)
    error_block = _extract_major_section(text, 5)

    request_docs = _extract_request_field_docs(request_block)
    response_docs = _extract_response_field_docs(response_block)
    public_description = _sanitize_public_lines("\n\n".join(
        part for part in [overview, request_block, model_block] if part
    )).strip()

    return {
        "source_markdown": str(path.relative_to(repo_root)).replace("\\", "/"),
        "public_description_md": public_description,
        "request_field_docs": request_docs,
        "response_field_docs": response_docs,
        "error_description_md": _sanitize_public_error_block(error_block),
    }


def _sanitize_public_lines(text: str) -> str:
    out: List[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            out.append("")
            continue
        lowered = line.lower()
        if any(token in lowered for token in PUBLIC_HIDDEN_UPSTREAM_PATTERNS):
            continue
        if re.search(r"\bhm-[\w.-]*", lowered):
            continue
        if "内部实现细节" in line:
            continue
        if "traceback" in lowered or "内部类名" in line or "实现细节" in line:
            continue
        if "jimeng_" in lowered or "即梦" in line:
            continue
        if any(token in lowered for token in ("veo-3.0-generate-001", "veo-3.0-fast-generate-001", "veo-3.1-generate-preview", "veo-3.1-fast-generate-preview")):
            continue
        if any(token in line for token in PUBLIC_HIDDEN_ERROR_GUIDANCE_PATTERNS):
            continue
        if line.startswith("- `channel") or line.startswith("| channel ") or "`channel`" in line:
            continue
        if "LITELLM_API_KEY" in line:
            line = line.replace("LITELLM_API_KEY", "YOUR_API_KEY")
        line = line.replace("HMAPI LiteLLM 对外接口", "HMAPI 对外接口")
        out.append(line)
    text = "\n".join(out)
    text = text.replace("| Kling（官方模式） | `kling-v1` `kling-v1-6` `kling-v2-*` `kling-v3` |", "| Kling 4.0 | `kling-4.0` `kling-4.0-1080p` |")
    text = text.replace("| Veo | `veo3*` `veo3.1*` `veo_*` |", "| Veo | `veo3*` `veo3.1*` |")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def _sanitize_public_error_block(text: str) -> str:
    raw = _sanitize_public_lines(text)
    if not raw:
        return ""

    code_block_match = re.search(r"```json\s*(.*?)\s*```", raw, re.S)
    if code_block_match:
        code_block = code_block_match.group(1).strip()
        return (
            "Error fields: `error.code`, `error.message`.\n\n"
            "```json\n"
            f"{code_block}\n"
            "```"
        ).strip()

    return "Error fields: `error.code`, `error.message`."


def _extract_backtick_field_map(section_text: str) -> Dict[str, str]:
    docs: Dict[str, str] = {}
    for raw in section_text.splitlines():
        line = raw.strip()
        if not line.startswith("- `"):
            continue
        match = re.match(r"-\s+`([^`]+)`\s*[：:]\s*(.+)$", line)
        if not match:
            continue
        name = match.group(1).strip()
        desc = match.group(2).strip()
        if name and desc:
            docs[name] = desc
    return docs


def _load_hmapi_doc(repo_root: Path) -> Dict[str, Any]:
    path = repo_root / "docs" / "litellm-docs" / "hmapi_litellm_\u5bf9\u5916\u63a5\u53e3\u8bf4\u660e.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8", errors="ignore")

    use_block = _extract_major_section(text, 1)
    post_block = _extract_major_section(text, 2)
    get_block = _extract_major_section(text, 3)
    error_block = _extract_major_section(text, 4)

    response_focus_docs = _extract_backtick_field_map(_extract_markdown_section_prefix(get_block, "GET 响应关注字段"))

    seedance_models = list(SUPPORTED_SEEDANCE_MODELS)
    gemini_omni_models = list(SUPPORTED_GEMINI_OMNI_MODELS)
    minimax_models = list(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("minimax", []))
    hailuo_models = list(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("hailuo", []))
    default_seedance = seedance_models[0] if seedance_models else "doubao-seedance-2-0-260128"
    default_minimax = minimax_models[0] if minimax_models else "minimax-h3"
    default_hailuo = hailuo_models[0] if hailuo_models else "hailuo-2.3"
    seedance_sd25_mixed_content_example = {
        "model": "sd-2-5",
        "ratio": "9:16",
        "fps": 24,
        "duration": 10,
        "content": [
            {"type": "text", "text": "使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频"},
            {"type": "image_url", "image_url": {"url": "https://demo1.png"}, "role": "reference_image", "name": "图片1"},
            {"type": "image_url", "image_url": {"url": "https://demo2.png"}, "role": "reference_image", "name": "图片2"},
            {"type": "image_url", "image_url": {"url": "https://demo3.png"}, "role": "reference_image", "name": "图片3"},
            {"type": "video_url", "video_url": {"url": "https://video.mp4"}, "role": "reference_video", "name": "视频1"},
            {"type": "audio_url", "audio_url": {"url": "https://audio.mp3"}, "role": "reference_audio", "name": "音频1"},
        ],
    }

    request_docs = {
        "model": f"必填。模型名称。可传 Seedance、Kling 4.0、Vidu Q4、`{GEMINI_OMNI_MODEL}`、`{default_minimax}` 或 `{default_hailuo}` 对外模型。",
        "prompt": "可选；标准 Seedance 请求可直接在 content 的非空 text 项中提供文本，或使用顶层 prompt。Kling 4.0 同样适用，无需 contents/settings/options。",
        "content": "可选。火山方舟 content 数组，按顺序混排文本与素材项。文本项使用 `{ \"type\": \"text\", \"text\": \"...\" }`；图片、视频、音频项分别使用 `image_url`、`video_url`、`audio_url` 对象并在其中放 `url`，可配合 `role`（如 `reference_image`、`reference_video`、`reference_audio`）和 `name` 供文本引用。",
        "contents": "Kling 4.0 旧信封兼容数组，标准 Seedance 请求无需提供；直接使用 content。",
        "settings": "旧信封兼容设置；标准 Seedance 直接使用顶层 duration/resolution/ratio，无需提供。",
        "options": "旧信封兼容字段；标准 Seedance 请求无需提供。",
        "function_mode": "可选。高级功能模式，如 `omni_reference` 用于全能参考。",
        "mode": f"可选。兼容模式字段，如 `t2v`、`i2v`、`i2v_first_last`、`reference_images`、`reference_material`；`{GEMINI_OMNI_MODEL}` 支持 `t2v`、`r2v`、`edit`。" + KLING_MODE_DESCRIPTION,
        "image_url": "可选。单张参考图 URL。",
        "image_urls": "可选。多张参考图 URL 列表。",
        "input_reference": "可选。兼容参考输入字段。",
        "end_image_url": "可选。末帧参考图 URL。",
        "last_image_url": "可选。末帧参考图 URL 别名。",
        "video_urls": "可选。参考视频 URL 列表。",
        "audio_urls": "可选。参考音频 URL 列表。",
        "seconds": "可选。视频时长，秒；与 `duration` 兼容。",
        "duration": "可选。视频时长，秒；与 `seconds` 兼容。",
        "aspect_ratio": "可选。画幅比例，如 `16:9`。",
        "ratio": "可选。画幅比例别名，如 `16:9`。",
        "size": "可选。分辨率或尺寸兼容字段。",
        "quality": "可选。生成质量配置。",
        "resolution": "可选。输出分辨率。",
        "fps": "可选。帧率。",
        "generate_audio": "可选。是否生成音频。",
        "watermark": "可选。是否添加水印。",
    }

    response_docs = {
        "id": "任务 ID。",
        "status": "任务状态。",
        "created_at": "创建时间（Unix 秒）。",
        "items[].id": "任务 ID。",
        "items[].status": response_focus_docs.get("items[].status", "任务状态，常见为 `queued`、`running`、`succeeded`、`failed`。"),
        "items[].content.video_url": "视频结果地址。",
        "items[].video_url": "视频结果地址。",
        "items[].error": "失败时的错误信息。",
        "items[].progress": "任务进度。",
    }

    public_description = "\n\n".join(
        part
        for part in [
            "用于创建视频生成任务，并通过任务 ID 查询状态与结果。",
            "创建任务核心字段：\n- `model`：必填，模型名称。\n- `prompt`：可选；不传时须在 `content` 中提供非空文本项。\n- `content`：可选，火山方舟 content 数组，混排文本、图片、视频、音频素材。\n- `function_mode`：可选，常用于全能参考等高级模式。",
            "兼容入参：\n\n以下字段主要用于历史客户端和旧协议适配。新接入请尽量采用本页“请求示例”中的标准格式：文本与参考素材使用 `content` 数组，生成配置使用顶层 `duration`、`ratio`、`resolution`、`fps` 等字段。\n\n- `mode`：`t2v / i2v / i2v_first_last / reference_images / reference_material`\n- `image_url / image_urls / input_reference`\n- `end_image_url / last_image_url`\n- `video_urls / audio_urls`\n- `seconds / duration`\n- `aspect_ratio / ratio / size`\n- `quality / resolution`\n- `fps`\n- `generate_audio / watermark`",
            "调用细节：\n- 当 `mode=reference_material` 或 `function_mode=omni_reference` 时，建议通过 `content` 传递文本与参考素材。\n- `content` 文本项写法为 `{ \"type\": \"text\", \"text\": \"测试文字\" }`。\n- `content` 图片、视频、音频素材项分别使用 `image_url`、`video_url`、`audio_url` 对象写法，例如 `{ \"type\": \"image_url\", \"image_url\": { \"url\": \"https://example.com/ref.png\" }, \"role\": \"reference_image\", \"name\": \"1\" }`。\n- `role` 可标识素材用途，`name` 可供提示词中按名称引用。\n- `ratio`、`duration`、`resolution`、`fps` 会影响最终生成配置。",
            "Seedance 2.5 图、视频、音频混合参考示例（素材 URL 为占位符，调用时请替换为实际可访问的链接）：\n\n```json\n" + json.dumps(seedance_sd25_mixed_content_example, ensure_ascii=False, indent=2) + "\n```",
            f"Gemini Omni 调用：\n- `{GEMINI_OMNI_MODEL}` 也可通过本 Seedance 任务接口调用。\n- `mode=t2v` 用于文生视频，`mode=r2v` 用于参考图/参考素材生成，`mode=edit` 用于视频编辑。\n- 文本可放在 `prompt` 或 `content` 的 `text` 项；图片可放在 `image_url / image_urls / reference_images / input_reference / content`；视频可放在 `video_urls / content`。\n- 时长字段可用 `duration` 或 `seconds`，会自动匹配到 4 / 6 / 8 / 10 秒档。",
            f"MiniMax / Hailuo 调用：\n- `{default_minimax}` 可通过本任务接口调用，支持文生视频、图片参考和音频参考；文本可放在 `prompt` 或 `content` 文本项，素材可放在 `content`、`image_urls`、`audio_urls` 等字段。\n- `{default_hailuo}` 可通过本任务接口调用，需要首帧图片，建议在 `content` 中传 `role=first_frame` 的 `image_url` 项。\n- `{default_minimax}` 常用 `duration=5~15`、`resolution=1440p`；`{default_hailuo}` 常用 `duration=6` 或 `10`、`resolution=768p`。",
            "Kling 4.0 调用：`kling-4.0`（720p）与 `kling-4.0-1080p` 同时支持 Seedance `content/duration/resolution/ratio/mode` 格式、`contents/settings/options` 与 OpenAI 视频格式；两种统一视频入口可复用请求体。分辨率须与模型名一致。" + KLING_MODE_DESCRIPTION,
            VIDU_Q4_DESCRIPTION,
            magi_example_description("seedance"),
            happywan_example_description("seedance"),
            "查询结果关注字段：\n- `items[].status`\n- `items[].content.video_url` 或 `items[].video_url`\n- `items[].error`\n- `items[].progress`",
            _sanitize_public_error_block(error_block),
        ]
        if part
    ).strip()

    return {
        "source_markdown": str(path.relative_to(repo_root)).replace("\\", "/"),
        "public_description_md": public_description,
        "request_field_docs": request_docs,
        "response_field_docs": response_docs,
        "status_enums": ["queued", "running", "succeeded", "failed"],
        "error_description_md": _sanitize_public_error_block(error_block),
        "presets": [
            *kling_presets(ark=True),
            *vidu_q4_presets(protocol="seedance"),
            *magi_presets(protocol="seedance"),
            *happywan_presets(protocol="seedance"),
            {
                "key": "seedance_sd25_mixed_content",
                "label": "Seedance 2.5 图/视频/音频混合参考",
                "description": "使用三个命名参考图、一个参考视频和一个参考音频创建 10 秒视频；调用前替换示例素材 URL。",
                "models": ["sd-2-5"],
                "content_type": "application/json",
                "cases": [{"__body": seedance_sd25_mixed_content_example}],
            },
            {
                "key": "seedance_tasks_reference_material",
                "label": "Seedance content 任务",
                "description": "Seedance 任务接口 content[] 参考素材模式。",
                "models": seedance_models,
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": default_seedance,
                            "mode": "reference_material",
                            "prompt": "测试文字",
                            "content": [
                                {"type": "text", "text": "测试文字"},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/9979f1a754b3571d5e8bdcc397eedf53.png"},
                                    "role": "reference_image",
                                    "name": "1",
                                },
                                {
                                    "type": "video_url",
                                    "video_url": {"url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/1979f1a754b3571d5e8bdcc397eedf53.mp4"},
                                    "role": "reference_video",
                                    "name": "2",
                                },
                                {
                                    "type": "audio_url",
                                    "audio_url": {"url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/3979f1a754b3571d5e8bdcc397eedf53.mp3"},
                                    "role": "reference_audio",
                                    "name": "3",
                                },
                            ],
                            "duration": 5,
                            "size": "1280x720",
                        }
                    }
                ],
            },
            {
                "key": "minimax_h3_tasks_content",
                "label": "MiniMax H3 content 任务",
                "description": "通过任务接口调用 minimax-h3，content[] 可混排文本、图片和音频参考素材。",
                "models": minimax_models,
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": default_minimax,
                            "prompt": "A cinematic product video with smooth camera motion",
                            "content": [
                                {"type": "text", "text": "Use the product image as reference and match the rhythm of the audio."},
                                {"type": "image_url", "image_url": {"url": "https://example.com/product.jpg"}, "role": "reference_image", "name": "product"},
                                {"type": "audio_url", "audio_url": {"url": "https://example.com/music.mp3"}, "role": "reference_audio", "name": "music"},
                            ],
                            "duration": 8,
                            "resolution": "1440p",
                            "ratio": "16:9",
                            "generate_audio": True,
                        }
                    }
                ],
            },
            {
                "key": "hailuo_2_3_tasks_first_frame",
                "label": "Hailuo 2.3 首帧图生视频",
                "description": "通过任务接口调用 hailuo-2.3，使用 content[] 传首帧图片。",
                "models": hailuo_models,
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": default_hailuo,
                            "prompt": "The camera slowly pushes in, natural motion and cinematic lighting.",
                            "content": [
                                {"type": "text", "text": "The camera slowly pushes in, natural motion and cinematic lighting."},
                                {"type": "image_url", "image_url": {"url": "https://example.com/first-frame.jpg"}, "role": "first_frame", "name": "first"},
                            ],
                            "duration": 10,
                            "resolution": "768p",
                            "ratio": "16:9",
                        }
                    }
                ],
            },
            {
                "key": "canvas_ark_tier",
                "label": "固定分辨率视频任务",
                "description": "固定分辨率视频任务",
                "models": [
                    "wan-3.0-prime",
                    "wan-3.0-prime-1080p",
                    "happyhorse-1.1",
                    "happyhorse-1.1-1080p",
                    "sd-2-5-4k",
                    "sd-2-5-flash",
                    "sd-2-5-flash-480p"
                ],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "wan-3.0-prime",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Gentle waves rolling onto a beach."
                                }
                            ],
                            "duration": 5,
                            "ratio": "16:9"
                        }
                    }
                ]
            },
            {
                "key": "gemini_omni_seedance_t2v",
                "label": "Gemini Omni t2v",
                "description": "通过 Seedance 任务接口调用 Gemini Omni 文生视频。",
                "models": gemini_omni_models,
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": GEMINI_OMNI_MODEL,
                            "mode": "t2v",
                            "prompt": "A cinematic product video with smooth camera motion",
                            "duration": 8,
                            "size": "1280x720",
                        }
                    }
                ],
            },
            {
                "key": "gemini_omni_seedance_r2v",
                "label": "Gemini Omni r2v",
                "description": "通过 Seedance 任务接口调用 Gemini Omni 参考图生成。",
                "models": gemini_omni_models,
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": GEMINI_OMNI_MODEL,
                            "mode": "r2v",
                            "content": [
                                {"type": "text", "text": "Keep the product consistent and create a short ad video"},
                                {"type": "image_url", "image_url": {"url": "https://example.com/product.jpg"}},
                            ],
                            "duration": 8,
                            "size": "1280x720",
                        }
                    }
                ],
            },
            {
                "key": "gemini_omni_seedance_edit",
                "label": "Gemini Omni edit",
                "description": "通过 Seedance 任务接口调用 Gemini Omni 视频编辑。",
                "models": gemini_omni_models,
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": GEMINI_OMNI_MODEL,
                            "mode": "edit",
                            "content": [
                                {"type": "text", "text": "Change the outfit color while keeping the motion natural"},
                                {"type": "video_url", "video_url": {"url": "https://example.com/input.mp4"}},
                                {"type": "image_url", "image_url": {"url": "https://example.com/style.jpg"}},
                            ],
                            "duration": 8,
                            "size": "1280x720",
                        }
                    }
                ],
            },
        ],
        "replace_description": True,
    }


def _scrub_public_extension_data(obj: Any) -> Any:
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        for k, v in obj.items():
            if k == "source_markdown":
                continue
            if k == "channel":
                continue
            cleaned = _scrub_public_extension_data(v)
            if k == "request_field_docs" and isinstance(cleaned, dict):
                cleaned.pop("channel", None)
            out[k] = cleaned
        return scrub_public_billing_data(out)
    if isinstance(obj, list):
        return scrub_public_billing_data([_scrub_public_extension_data(v) for v in obj])
    if isinstance(obj, str):
        text = obj.replace("LITELLM_API_KEY", "YOUR_API_KEY")
        text = re.sub(r"(?i)\b(?:litellm|hmapi|wtapi|ywapi|aiapi|ggapi|bdwapi|xbsapi|flow2api|s2api|abra[_\w.-]*|hm-[\w.-]*)\b", "", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return scrub_public_billing_data(text.strip())
    return obj


def _videos_extension(repo_root: Path) -> Dict[str, Any]:
    happyhorse_models = list(SUPPORTED_HAPPYHORSE_MODELS)
    gemini_omni_models = list(SUPPORTED_GEMINI_OMNI_MODELS)
    seedance_models = list(SUPPORTED_SEEDANCE_MODELS)
    veo_models = list(SUPPORTED_VEO_MODELS)
    vidu_models = [model for model in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["vidu"] if model not in VIDU_Q4_MODELS]
    minimax_models = list(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("minimax", []))
    hailuo_models = list(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["hailuo"])
    grok_models = list(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["grok"])

    default_seedance = seedance_models[0]
    default_veo = "veo3.1-fast" if "veo3.1-fast" in veo_models else veo_models[0]
    default_vidu = vidu_models[0]
    default_minimax = minimax_models[0] if minimax_models else "minimax-h3"
    default_hailuo = hailuo_models[0]
    default_grok = grok_models[0]
    doc_meta = _load_v1_videos_doc(repo_root)

    result = {
        "generated_from": [
            "new-api/relay/common/relay_info.go:TaskSubmitReq",
            "new-api/relay/common/relay_utils.go",
            "new-api/relay/channel/task/sora/adaptor.go",
            "new-api/relay/channel/task/doubao/adaptor.go",
            "new-api/relay/channel/task/gemini/adaptor.go",
            "new-api/relay/channel/task/vertex/adaptor.go",
            "new-api/relay/channel/task/kling/adaptor.go",
            "new-api/relay/channel/task/vidu/adaptor.go",
            "new-api/relay/channel/task/hailuo/adaptor.go",
        ],
        "description": "relay.json 仍是主参考；该扩展说明补充 /v1/videos 的统一请求骨架、动态模型模式和推荐验证模板，供 new-api-docs 与 test_docs.html 共同读取。",
        "request_content_types": ["application/json"],
        "base_request_fields": [
            {"name": "model", "type": "string", "required": True, "description": "模型名。不同模型会触发不同上游适配逻辑。"},
            {"name": "prompt", "type": "string", "required": False, "description": "视频描述。Kling 4.0 的标准 OpenAI/Sora 请求直接使用 prompt；使用标准 Seedance 格式时可在 content 的 text 项中提供文本，无需 contents/settings/options。其他模型按各自格式要求提供文本。"},
            {"name": "mode", "type": "string", "required": False, "description": f"渠道/模式提示字段，如 i2v_first、reference_images 等；`{GEMINI_OMNI_MODEL}` 使用 `t2v`、`r2v`、`edit`。"},
            {"name": "image", "type": "string", "required": False, "description": "单图入口，部分兼容模式会映射到 images。"},
            {"name": "images", "type": "array[string]", "required": False, "description": "统一多图入口。Vidu、Seedance、Veo 等会使用。"},
            {"name": "size", "type": "string", "required": False, "description": "统一尺寸入口，会映射为 resolution/aspect_ratio 等。"},
            {"name": "duration", "type": "integer", "required": False, "description": "统一时长入口，部分模型也接受 seconds。"},
            {"name": "seconds", "type": "string", "required": False, "description": "Sora 兼容入口，运行时会回退到 duration。"},
            {"name": "input_reference", "type": "string|object|binary", "required": False, "description": "Sora/Veo 兼容参考图入口，可为 multipart 文件或兼容对象。"},
            {"name": "metadata", "type": "object", "required": False, "description": "动态扩展字段容器。大量模型特有字段从这里反序列化。"},
            {"name": "contents", "type": "array[object]", "required": False, "description": "Kling 4.0 旧信封兼容字段；标准 OpenAI/Sora、Seedance 请求无需提供。"},
            {"name": "settings", "type": "object", "required": False, "description": "旧信封兼容设置；标准格式直接使用 seconds/size 或 duration/resolution/ratio。"},
            {"name": "options", "type": "object", "required": False, "description": "旧信封兼容字段；标准格式无需提供。"},
        ],
        "dynamic_notes": [
            "运行时未知字段可能被收进 metadata，而不是顶层静态 schema。",
            "不同模型对图片输入、首尾帧、参考图数量、content 数组的支持差异较大，不能只靠静态 swagger 自动穷举。",
            "multipart/form-data 常用于 input_reference 文件上传；application/json 常用于 content/metadata 扩展模式。",
            f"`{GEMINI_OMNI_MODEL}` 在 `/v1/videos` 中使用 `mode=t2v/r2v/edit` 区分生成方式，`seconds` 或 `duration` 会自动匹配到 4 / 6 / 8 / 10 秒档。",
            f"`{default_minimax}` 支持文生视频、图片参考和音频参考；`{default_hailuo}` 需要首帧图片，建议通过 `content` 或 `image_urls` 传入。",
        ],
        "presets": [
            {"key": "openai_i2v_json", "label": "OpenAI Sora i2v (application/json)", "description": "Sora 图生视频 application/json 基础模式。", "models": list(SUPPORTED_SORA_MODELS), "content_type": "application/json", "cases": [{"__body": {"size": "1280x720", "images": ["https://example.png"], "model": "sora-2", "prompt": "this is an example", "duration": 12, "fps": "24", "seed": "20231024", "mode": "i2v"}}]},
            {"key": "openai_i2v_input_reference", "label": "OpenAI i2v (input_reference)", "description": "Sora 参考图兼容模式。", "models": list(SUPPORTED_SORA_MODELS), "content_type": "application/json", "cases": [{"__body": {"model": "sora-2", "prompt": "A cinematic drone shot over snowy mountains at sunrise", "input_reference": {"image_url": "https://example.com/input.jpg"}, "seconds": "8", "size": "1280x720", "response_format": "url"}}]},
            {"key": "openai_alias_compat", "label": "Alias兼容 (image_url/duration/aspect_ratio)", "description": "兼容别名字段写法。", "models": list(SUPPORTED_SORA_MODELS), "content_type": "application/json", "cases": [{"__body": {"model": "sora-2", "prompt": "A cinematic drone shot over snowy mountains at sunrise", "image_url": "https://example.com/input.jpg", "duration": "8", "aspect_ratio": "16:9", "response_format": "url"}}]},
            {"key": "gemini_omni_sora_t2v", "label": "Gemini Omni Sora t2v", "description": "Gemini Omni 文生视频，使用 Sora 兼容入口。", "models": gemini_omni_models, "content_type": "application/json", "cases": [{"__body": {"model": GEMINI_OMNI_MODEL, "mode": "t2v", "prompt": "A cinematic product video with smooth camera motion", "duration": 8, "size": "1280x720"}}]},
            {"key": "gemini_omni_sora_r2v", "label": "Gemini Omni Sora r2v", "description": "Gemini Omni 参考图生成，图片可通过 content 或 image_url 等字段传入。", "models": gemini_omni_models, "content_type": "application/json", "cases": [{"__body": {"model": GEMINI_OMNI_MODEL, "mode": "r2v", "content": [{"type": "text", "text": "Keep the product consistent and create a short ad video"}, {"type": "image_url", "image_url": {"url": "https://example.com/product.jpg"}}], "duration": 8, "size": "1280x720"}}]},
            {"key": "gemini_omni_sora_edit", "label": "Gemini Omni Sora edit", "description": "Gemini Omni 视频编辑，视频可通过 content 或 video_url 等字段传入。", "models": gemini_omni_models, "content_type": "application/json", "cases": [{"__body": {"model": GEMINI_OMNI_MODEL, "mode": "edit", "content": [{"type": "text", "text": "Change the outfit color while keeping the motion natural"}, {"type": "video_url", "video_url": {"url": "https://example.com/input.mp4"}}, {"type": "image_url", "image_url": {"url": "https://example.com/style.jpg"}}], "duration": 8, "size": "1280x720"}}]},
            {
                "key": "canvas_video_tier",
                "label": "固定分辨率视频",
                "description": "固定分辨率视频",
                "models": [
                    "happyhorse-1.1",
                    "happyhorse-1.1-1080p",
                    "wan-3.0-prime",
                    "wan-3.0-prime-1080p",
                    "sd-2-5-4k",
                    "sd-2-5-flash",
                    "sd-2-5-flash-480p"
                ],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "happyhorse-1.1-1080p",
                            "prompt": "A white horse walking through a meadow.",
                            "seconds": "5",
                            "size": "1920x1080"
                        }
                    }
                ]
            },
            {"key": "happyhorse_sora_t2v", "label": "HappyHorse Sora t2v", "description": "HappyHorse 聚合模型文生视频，使用 mode 区分最终模型。", "models": happyhorse_models, "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0", "mode": "t2v", "content": [{"type": "text", "text": "A cinematic white horse running through a neon city street"}], "duration": 5, "resolution": "720P", "ratio": "16:9"}}]},
            {"key": "happyhorse_sora_i2v", "label": "HappyHorse Sora i2v", "description": "HappyHorse 首帧图生视频兼容模式。", "models": happyhorse_models, "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0", "mode": "i2v", "content": [{"type": "text", "text": "The camera slowly pushes in, natural motion"}, {"type": "image_url", "image_url": "https://example.com/first-frame.jpg"}], "duration": 5, "resolution": "720P"}}]},
            {"key": "happyhorse_sora_r2v", "label": "HappyHorse Sora r2v", "description": "HappyHorse \u591a\u53c2\u8003\u56fe\u751f\u89c6\u9891\u517c\u5bb9\u6a21\u5f0f\uff0c\u4f7f\u7528 content[] \u4f20\u9012\u6587\u672c\u4e0e\u53c2\u8003\u56fe\u3002", "models": happyhorse_models, "content_type": "application/json", "cases": [{"__body": {"size": "720x1280", "model": "happyhorse-1.0", "mode": "r2v", "prompt": "this is an example", "duration": 15, "content": [{"type": "text", "text": "this is an example"}, {"type": "image_url", "image_url": {"url": "https://example.png"}, "role": "reference_image", "name": "image1"}], "parameters": {"resolution": "720P", "ratio": "9:16", "duration": 15, "seed": 1}}}]},
            {"key": "happyhorse_sora_video_edit", "label": "HappyHorse Sora video_edit", "description": "HappyHorse 1.0 视频编辑兼容模式。", "models": [name for name in happyhorse_models if not name.startswith("happyhorse-1.1")], "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0", "mode": "video_edit", "content": [{"type": "text", "text": "Change the jacket to a striped sweater and keep the motion natural"}, {"type": "video_url", "video_url": "https://example.com/input.mp4"}, {"type": "image_url", "image_url": "https://example.com/reference.jpg"}], "resolution": "720P"}}]},
            {"key": "seedance_i2v_first", "label": "Seedance i2v_first", "description": "单张首帧图生视频。", "models": seedance_models, "content_type": "application/json", "cases": [{"__body": {"model": default_seedance, "mode": "i2v_first", "prompt": "A panda skateboarding in a city street, cinematic", "image_urls": ["https://example.com/first.jpg"], "seconds": "5", "size": "1280x720"}}]},
            {"key": "seedance_i2v_first_last", "label": "Seedance i2v_first_last", "description": "首尾帧双图模式。", "models": seedance_models, "content_type": "application/json", "cases": [{"__body": {"model": default_seedance, "mode": "i2v_first_last", "prompt": "A camera moves from first frame to last frame naturally", "image_urls": ["https://example.com/first.jpg"], "end_image_url": "https://example.com/last.jpg", "seconds": "5", "size": "1280x720"}}]},
            {"key": "seedance_reference_images", "label": "Seedance reference_images", "description": "多张参考图模式。", "models": seedance_models, "content_type": "application/json", "cases": [{"__body": {"model": default_seedance, "mode": "reference_images", "prompt": "Stylized short video keeping character consistency", "reference_images": ["https://example.com/ref-1.jpg", "https://example.com/ref-2.jpg"], "seconds": "5", "size": "1280x720"}}]},
            {"key": "seedance_reference_material", "label": "Seedance 全能参考模式(reference_material)", "description": "图、视频、音频混合参考模式。", "models": seedance_models, "content_type": "application/json", "cases": [{"__body": {"model": default_seedance, "mode": "reference_material", "prompt": "Blend image and short reference video into a coherent cinematic clip", "reference_images": ["https://example.com/ref-1.jpg", "https://example.com/ref-2.jpg"], "video_urls": ["https://example.com/ref-video.mp4"], "audio_urls": ["https://example.com/ref-audio.mp3"], "seconds": "5", "size": "1280x720"}}]},
            {"key": "seedance_volc_content", "label": "Seedance 火山方舟 content 模式", "description": "Ark content[] 图像与音频参考素材模式。", "models": seedance_models, "content_type": "application/json", "cases": [{"__body": {"size": "1280x720", "model": "doubao-seedance-2-0-fast-260128", "prompt": "this is an example", "duration": 15, "fps": "24", "seed": "20231024", "mode": "reference_material", "content": [{"type": "text", "text": "this is an example"}, {"type": "image_url", "image_url": {"url": "https://example.png"}, "role": "reference_image", "name": "image1"}, {"type": "audio_url", "audio_url": {"url": "https://example.mp3"}, "role": "reference_audio", "name": "audio1"}]}}]},
            {"key": "veo_first_last_frame", "label": "Veo 首尾帧模式", "description": "Veo 首尾帧输入模式。", "models": veo_models, "content_type": "application/json", "cases": [{"__body": {"model": default_veo, "prompt": "A smooth transition from first frame to last frame, cinematic motion", "image_urls": ["https://example.com/first-frame.jpg"], "end_image_url": "https://example.com/last-frame.jpg", "seconds": "8", "size": "1280x720"}}]},
            {"key": "veo_reference_images_1to3", "label": "Veo 1~3张参考图模式", "description": "Veo 参考图数量 1~3。", "models": veo_models, "content_type": "application/json", "cases": [{"__body": {"model": default_veo, "prompt": "Use reference style and character consistency for a short ad clip", "reference_images": ["https://example.com/ref-1.jpg"], "seconds": "8", "size": "1280x720"}}, {"__body": {"model": default_veo, "prompt": "Use reference style and character consistency for a short ad clip", "reference_images": ["https://example.com/ref-1.jpg", "https://example.com/ref-2.jpg"], "seconds": "8", "size": "1280x720"}}, {"__body": {"model": default_veo, "prompt": "Use reference style and character consistency for a short ad clip", "reference_images": ["https://example.com/ref-1.jpg", "https://example.com/ref-2.jpg", "https://example.com/ref-3.jpg"], "seconds": "8", "size": "1280x720"}}]},
            *kling_presets(),
            {"key": "grok_reference_video", "label": "Grok 视频模式", "description": "Grok 视频生成统一模式。", "models": grok_models, "content_type": "application/json", "cases": [{"__body": {"model": default_grok, "prompt": "A dramatic cinematic shot with fast motion and rich lighting", "reference_images": ["https://example.com/ref-1.jpg"], "seconds": 10, "aspect_ratio": "16:9", "resolution": "720P"}}]},
            {"key": "minimax_h3_sora_reference", "label": "MiniMax H3 多素材视频", "description": "minimax-h3 文生、图像参考和音频参考，使用 Sora 兼容入口。", "models": minimax_models, "content_type": "application/json", "cases": [{"__body": {"model": default_minimax, "prompt": "A cinematic product video with smooth camera motion", "content": [{"type": "text", "text": "Use the product image as reference and match the rhythm of the audio."}, {"type": "image_url", "image_url": {"url": "https://example.com/product.jpg"}, "role": "reference_image", "name": "product"}, {"type": "audio_url", "audio_url": {"url": "https://example.com/music.mp3"}, "role": "reference_audio", "name": "music"}], "duration": 8, "resolution": "1440p", "aspect_ratio": "16:9", "generate_audio": True}}]},
            {"key": "hailuo_2_3_sora_first_frame", "label": "Hailuo 2.3 首帧图生视频", "description": "hailuo-2.3 首帧图生视频，使用 Sora 兼容入口。", "models": hailuo_models, "content_type": "application/json", "cases": [{"__body": {"model": default_hailuo, "prompt": "The camera slowly pushes in, natural motion and cinematic lighting.", "content": [{"type": "text", "text": "The camera slowly pushes in, natural motion and cinematic lighting."}, {"type": "image_url", "image_url": {"url": "https://example.com/first-frame.jpg"}, "role": "first_frame", "name": "first"}], "duration": 10, "resolution": "768p", "aspect_ratio": "16:9"}}]},
            {"key": "vidu_sora_t2v", "label": "Vidu Sora t2v", "description": "Vidu 文生视频兼容模式。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "mode": "t2v", "content": [{"type": "text", "text": "A stylish product ad clip with cinematic lighting"}], "duration": 5, "resolution": "720p", "aspect_ratio": "16:9"}}]},
            {"key": "vidu_sora_i2v", "label": "Vidu Sora i2v", "description": "Vidu 单图图生视频兼容模式。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "mode": "i2v", "content": [{"type": "text", "text": "A stylish ad clip from a product still image"}, {"type": "image_url", "image_url": "https://example.com/product.jpg"}], "duration": 5, "resolution": "720p"}}]},
            {"key": "vidu_sora_first_last", "label": "Vidu Sora i2v_first_last", "description": "Vidu 双图首尾帧兼容模式。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "mode": "i2v_first_last", "content": [{"type": "text", "text": "A smooth shot from start frame to end frame"}, {"type": "image_url", "image_url": "https://example.com/start.jpg"}, {"type": "image_url", "image_url": "https://example.com/end.jpg"}], "duration": 5, "resolution": "720p"}}]},
            {"key": "vidu_sora_reference", "label": "Vidu Sora reference_images", "description": "Vidu 多参考图兼容模式。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "mode": "reference_images", "content": [{"type": "text", "text": "Maintain product style and character consistency"}, {"type": "image_url", "image_url": "https://example.com/ref-1.jpg"}, {"type": "image_url", "image_url": "https://example.com/ref-2.jpg"}, {"type": "image_url", "image_url": "https://example.com/ref-3.jpg"}], "duration": 5, "resolution": "720p", "aspect_ratio": "16:9"}}]},
            {"key": "hailuo_text2video", "label": "Hailuo 2.3 首帧图生视频", "description": "海螺 2.3 首帧图生模式，可通过 image_urls 传首帧图片。", "models": hailuo_models, "content_type": "application/json", "cases": [{"__body": {"model": default_hailuo, "prompt": "A cinematic travel shot over the coastline", "image_urls": ["https://example.com/first-frame.jpg"], "duration": 6, "resolution": "768p", "aspect_ratio": "16:9"}}]},
        ],
    }
    result.update(doc_meta)
    result["public_description_md"] = str(result.get("public_description_md") or result.get("description") or "").strip() + "\n\n" + KLING_MODE_DESCRIPTION + "\n\n" + VIDU_Q4_DESCRIPTION
    result["presets"].extend(vidu_q4_presets(protocol="openai"))
    result["public_description_md"] += "\n\n" + magi_example_description("openai")
    result["presets"].extend(magi_presets(protocol="openai"))
    result["public_description_md"] += "\n\n" + happywan_example_description("openai")
    result["presets"].extend(happywan_presets(protocol="openai"))
    request_docs = result.setdefault("request_field_docs", {})
    request_docs["mode"] = str(request_docs.get("mode") or "").strip() + "\n\n" + KLING_MODE_DESCRIPTION
    return result


def _images_extension(repo_root: Path, endpoint_path: str = "/v1/images/generations") -> Dict[str, Any]:
    try_on_models = list(SUPPORTED_V1_IMAGE_EXAMPLE_MODELS["virtual_try_on"])
    nano_banana_models = list(SUPPORTED_V1_IMAGE_EXAMPLE_MODELS["nano_banana"])
    seedream_models = list(SUPPORTED_V1_IMAGE_EXAMPLE_MODELS["seedream"])
    doc_meta = _load_v1_images_doc(repo_root)

    result = {
        "generated_from": [
            "docs/litellm-docs/v1_images_litellm_对外接口说明.md",
            "tools/litellm_newapi_importer/importer.py",
        ],
        "description": "补充 /v1/images/generations 与 /v1/images/edits 的公开请求骨架和推荐验证模板，供 new-api-docs 与 test_docs.html 共同读取。",
        "request_content_types": ["application/json", "multipart/form-data"],
        "base_request_fields": [
            {"name": "model", "type": "string", "required": True, "description": "对外图片模型名称。"},
            {"name": "prompt", "type": "string", "required": False, "description": "图片生成描述。"},
            {"name": "n", "type": "integer", "required": False, "description": "生成张数。"},
            {"name": "size", "type": "string", "required": False, "description": "尺寸或分辨率表达。"},
            {"name": "quality", "type": "string", "required": False, "description": "质量等级。"},
            {"name": "response_format", "type": "string", "required": False, "description": "返回格式。"},
            {"name": "image", "type": "string|binary", "required": False, "description": "单图输入，常用于图生图与扩图。"},
            {"name": "image_urls", "type": "array[string]", "required": False, "description": "多图输入 URL 列表。"},
            {"name": "human_image", "type": "string|binary", "required": False, "description": "Kolors 虚拟试衣人体图。"},
            {"name": "cloth_image", "type": "string|binary", "required": False, "description": "Kolors 虚拟试衣服装图。"},
        ],
        "dynamic_notes": [
            "图生图、多图生图和扩图按模型能力选择请求字段。",
            "当客户端需要上传本地图片时，优先使用 multipart/form-data；纯 URL 场景可直接使用 application/json。",
        ],
        "presets": [
            {"key": "nano_banana_text2img", "label": "Nano Banana 文生图", "description": "基础 OpenAI 图片生成示例。", "models": nano_banana_models, "content_type": "application/json", "cases": [{"__body": {"model": nano_banana_models[0], "prompt": "a cute cat running in cloud", "n": 1, "size": "1024x1792"}}]},
            {"key": "seedream_text2img", "label": "Seedream 文生图", "description": "豆包 Seedream 文生图示例。", "models": seedream_models, "content_type": "application/json", "cases": [{"__body": {"model": seedream_models[0], "prompt": "一张电影感海边日落人像", "size": "1536x1024", "n": 1}}]},
            {
                "key": "seedream_canvas_generation",
                "label": "Seedream 文生图",
                "description": "Seedream 文生图",
                "models": [
                    "seedream-5.0-flash",
                    "seedream-5.0-pro",
                    "seedream-5.5"
                ],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "seedream-5.5",
                            "prompt": "A mountain lake in morning light.",
                            "size": "2k"
                        }
                    }
                ]
            },
            {"key": "kolors_virtual_try_on", "label": "Kolors 虚拟试衣", "description": "独立虚拟试衣服务。", "models": try_on_models, "content_type": "application/json", "cases": [{"__body": {"model": try_on_models[0], "human_image": "https://example.com/human.jpg", "cloth_image": "https://example.com/cloth.jpg"}}]},
        ],
    }
    result.update(doc_meta)
    existing_description = str(result.get("public_description_md") or result.get("description") or "").strip()
    if endpoint_path == "/v1/images/edits":
        existing_description = existing_description.replace(
            "`POST /v1/images/generations`：创建图片生成任务",
            "`POST /v1/images/edits`：编辑图片",
        )
    result["public_description_md"] = existing_description
    return result


def _gemini_generate_content_extension(repo_root: Path) -> Dict[str, Any]:
    return {
        "generated_from": [
            "new-api/docs/openapi/relay.json",
            "docs/upstream_docs/ywapi/ywapi_api.md",
        ],
        "description": "补充 /v1beta/models/{model}:generateContent 的 Gemini 图片生成字段说明，避免公开 OpenAPI 在嵌套字段上丢失 description。",
        "public_description_md": "Gemini 图片生成兼容接口。`contents[].parts` 中放文本或图片输入，`generationConfig.responseModalities` 通常传 `IMAGE`，图片尺寸通过 `generationConfig.imageConfig.imageSize` 控制。",
        "request_field_docs": {
            "contents": "必填。Gemini 输入内容数组，通常至少包含一条 user 消息。",
            "contents.[].role": "消息角色，常见值为 `user` 或 `model`。",
            "contents.[].parts": "消息片段数组；文本、图片等输入都放在这里。",
            "contents.[].parts.[].text": "文本输入内容。",
            "contents.[].parts.[].inlineData": "内联二进制内容对象，适用于 base64 图片等输入。",
            "contents.[].parts.[].inlineData.mimeType": "内联内容 MIME 类型，例如 `image/png`。",
            "contents.[].parts.[].inlineData.data": "Base64 编码后的二进制数据内容。",
            "generationConfig": "生成配置对象。",
            "generationConfig.responseModalities": "响应模式列表；图片生成通常传 `IMAGE`。",
            "generationConfig.imageConfig": "图片生成配置对象。",
            "generationConfig.imageConfig.aspectRatio": "宽高比，例如 `16:9`、`1:1`、`9:16`。",
            "generationConfig.imageConfig.imageSize": "输出分辨率等级，例如 `1K`、`2K`、`4K`。",
        },
    }


def _happyhorse_extension(repo_root: Path) -> Dict[str, Any]:
    del repo_root
    return {
        "generated_from": [
            "docs/platform_docs/aliyun/HappyHorse-文生视频.md",
            "docs/platform_docs/aliyun/HappyHorse-图生视频-基于首帧.md",
            "docs/platform_docs/aliyun/HappyHorse-参考生视频.md",
            "docs/platform_docs/aliyun/HappyHorse-视频编辑.md",
        ],
        "description": "补充 HappyHorse 与 Wan 视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 DashScope 官方端点格式。",
        "request_content_types": ["application/json"],
        "base_request_fields": [
            {"name": "model", "type": "string", "required": True, "description": "HappyHorse、Wan 或 HappyWan 对外模型名。HappyWan 支持 `happywan-480p`、`happywan`、`happywan-1080p`。Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`；HappyHorse 聚合模型 `happyhorse-1.0` 需配合 `mode` 使用。"},
            {"name": "mode", "type": "string", "required": False, "description": "聚合模型模式，常见值为 `t2v`、`i2v`、`r2v`、`video_edit`。固定子模型可不传。"},
            {"name": "input.prompt", "type": "string", "required": True, "description": "视频生成或编辑提示词。"},
            {"name": "input.media", "type": "array[object]", "required": False, "description": "多媒体输入。支持 `first_frame`、`last_frame`、`reference_image`、`reference_video`、`reference_audio`；Wan 最多支持 10 图、5 视频、5 音频；HappyWan 最多支持 50 图、10 视频、10 音频。"},
            {"name": "parameters.duration", "type": "integer", "required": False, "description": "生成时长，单位秒。HappyWan 支持 4～45 秒整数。"},
            {"name": "parameters.resolution", "type": "string", "required": False, "description": "输出分辨率。HappyWan 三档分别固定 `480P`、`720P`、`1080P`。Wan 三个模型分别固定 `720P`、`480P`、`1080P`；HappyHorse 常见值为 `720P`、`1080P`。"},
            {"name": "parameters.ratio", "type": "string", "required": False, "description": "输出宽高比，文生视频和参考生视频常用。"},
            {"name": "parameters.watermark", "type": "boolean", "required": False, "description": "是否添加水印。"},
            {"name": "parameters.seed", "type": "integer", "required": False, "description": "随机种子。"},
        ],
        "response_field_docs": {
            "output.task_id": "创建任务返回的任务 ID，用于查询任务。",
            "output.task_status": "任务状态，常见值 `PENDING`、`RUNNING`、`SUCCEEDED`、`FAILED`。",
            "output.video_url": "任务成功后的生成视频 URL。",
            "usage.duration": "生成时长，单位秒。HappyWan 支持 4～45 秒整数。",
            "usage.SR": "输出分辨率档位。",
        },
        "dynamic_notes": [
            "公开接口使用官方 DashScope 路径：`/api/v1/services/aigc/video-generation/video-synthesis`。",
            "Wan 支持 2～30 秒生成；`wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p` 分别固定 720P、480P、1080P。",
            "渠道内部需要的上游专用前缀只在请求特定上游时拼接，不出现在公开文档路径中。",
            "客户端不需要显式传 `X-DashScope-Async`，网关侧或官方渠道适配层负责补齐异步头。",
        ],
        "public_description_md": happywan_example_description("dashscope"),
        "presets": [
            *happywan_presets(protocol="dashscope"),
            {"key": "happyhorse_native_aggregate_t2v", "label": "HappyHorse 聚合模型", "description": "聚合模型通过 mode 区分最终模型。", "models": ["happyhorse-1.0"], "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0", "mode": "t2v", "input": {"prompt": "A white horse running through a neon city street, cinematic"}, "parameters": {"resolution": "720P", "ratio": "16:9", "duration": 5}}}]},
            {"key": "happyhorse_native_t2v", "label": "HappyHorse 文生视频", "description": "官方格式文生视频。", "models": ["happyhorse-1.0-t2v"], "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0-t2v", "input": {"prompt": "A white horse running through a neon city street, cinematic"}, "parameters": {"resolution": "720P", "ratio": "16:9", "duration": 5}}}]},
            {"key": "happyhorse_native_i2v", "label": "HappyHorse 首帧图生视频", "description": "官方格式首帧图生视频。", "models": ["happyhorse-1.0-i2v"], "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0-i2v", "input": {"prompt": "The subject walks forward naturally", "media": [{"type": "first_frame", "url": "https://example.com/first-frame.jpg"}]}, "parameters": {"resolution": "720P", "duration": 5}}}]},
            {"key": "happyhorse_native_r2v", "label": "HappyHorse 参考生视频", "description": "官方格式多参考图生视频。", "models": ["happyhorse-1.0-r2v"], "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0-r2v", "input": {"prompt": "Keep the character and product consistent in a cinematic shot", "media": [{"type": "reference_image", "url": "https://example.com/ref-1.jpg"}, {"type": "reference_image", "url": "https://example.com/ref-2.jpg"}]}, "parameters": {"resolution": "720P", "ratio": "16:9", "duration": 5}}}]},
            {"key": "happyhorse_native_video_edit", "label": "HappyHorse 视频编辑", "description": "官方格式视频编辑。", "models": ["happyhorse-1.0-video-edit"], "content_type": "application/json", "cases": [{"__body": {"model": "happyhorse-1.0-video-edit", "input": {"prompt": "Change the jacket to a striped sweater", "media": [{"type": "video", "url": "https://example.com/input.mp4"}, {"type": "reference_image", "url": "https://example.com/reference.jpg"}]}, "parameters": {"resolution": "720P"}}}]},
            {"key": "wan_3_0_native", "label": "Wan 3.0 720P", "description": "Wan 3.0 官方格式多模态参考视频生成。", "models": [SUPPORTED_WAN_MODELS[0]], "content_type": "application/json", "cases": [{"__body": {"model": SUPPORTED_WAN_MODELS[0], "input": {"prompt": "Keep the character consistent across all references", "media": [{"type": "reference_image", "url": "https://example.com/reference.jpg"}, {"type": "reference_audio", "url": "https://example.com/reference.mp3"}]}, "parameters": {"resolution": "720P", "ratio": "16:9", "duration": 10}}}]},
            {"key": "wan_3_0_480p_native", "label": "Wan 3.0 480P", "description": "固定 480P 的 Wan 3.0 官方格式调用。", "models": [SUPPORTED_WAN_MODELS[1]], "content_type": "application/json", "cases": [{"__body": {"model": SUPPORTED_WAN_MODELS[1], "input": {"prompt": "Create a smooth transition", "media": [{"type": "first_frame", "url": "https://example.com/first.jpg"}, {"type": "last_frame", "url": "https://example.com/last.jpg"}]}, "parameters": {"resolution": "480P", "ratio": "16:9", "duration": 10}}}]},
            {"key": "wan_3_0_1080p_native", "label": "Wan 3.0 1080P", "description": "固定 1080P 的 Wan 3.0 官方格式调用。", "models": [SUPPORTED_WAN_MODELS[2]], "content_type": "application/json", "cases": [{"__body": {"model": SUPPORTED_WAN_MODELS[2], "input": {"prompt": "Generate a cinematic reference video", "media": [{"type": "reference_video", "url": "https://example.com/reference.mp4"}]}, "parameters": {"resolution": "1080P", "ratio": "16:9", "duration": 10}}}]},
        ],
    }


def _vidu_extension(repo_root: Path, endpoint_path: str = "") -> Dict[str, Any]:
    del repo_root
    vidu_models = [model for model in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["vidu"] if model not in VIDU_Q4_MODELS]
    default_vidu = vidu_models[0]
    result = {
        "generated_from": [
            "docs/platform_docs/vidu/Vidu_文生视频.md",
            "docs/platform_docs/vidu/Vidu_图生视频.md",
            "docs/platform_docs/vidu/Vidu_首尾帧生视频.md",
            "docs/platform_docs/vidu/Vidu_参考生视频.md",
            "docs/platform_docs/vidu/Vidu__查询生成物.md",
        ],
        "description": "补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。",
        "request_content_types": ["application/json"],
        "base_request_fields": [
            {"name": "model", "type": "string", "required": True, "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"},
            {"name": "prompt", "type": "string", "required": False, "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"},
            {"name": "images", "type": "array[string]", "required": False, "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"},
            {"name": "videos", "type": "array[string]", "required": False, "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"},
            {"name": "subjects", "type": "array[object]", "required": False, "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"},
            {"name": "duration", "type": "integer", "required": False, "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"},
            {"name": "resolution", "type": "string", "required": False, "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"},
            {"name": "aspect_ratio", "type": "string", "required": False, "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"},
            {"name": "seed", "type": "integer", "required": False, "description": "随机种子。"},
            {"name": "movement_amplitude", "type": "string", "required": False, "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"},
            {"name": "audio", "type": "boolean", "required": False, "description": "是否开启音视频直出。"},
            {"name": "audio_urls", "type": "array[string]", "required": False, "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"},
            {"name": "off_peak", "type": "boolean", "required": False, "description": "是否使用错峰生成。"},
            {"name": "watermark", "type": "boolean", "required": False, "description": "是否添加水印。"},
        ],
        "response_field_docs": {
            "task_id": "创建任务返回的任务 ID，用于查询任务。",
            "state": "任务状态，常见值 `created`、`queueing`、`processing`、`success`、`failed`。",
            "creations[].url": "任务成功后的生成视频 URL。",
            "creations[].cover_url": "任务成功后的封面 URL。",
            "creations[].watermarked_url": "带水印视频 URL。",
        },
        "dynamic_notes": [
            "公开接口使用 Vidu 官方路径：`/ent/v2/text2video`、`/ent/v2/img2video`、`/ent/v2/start-end2video`、`/ent/v2/reference2video`。",
            "查询任务使用 `/ent/v2/tasks/{task_id}/creations`，`task_id` 使用创建接口返回的公开任务 ID。",
            "旧模型也可通过 `/v1/videos` Sora 兼容格式接入，按模型能力选择 `t2v`、`i2v`、`i2v_first_last` 或 `reference_images`。",
            VIDU_Q4_DESCRIPTION,
        ],
        "presets": [
            {"key": "vidu_native_t2v", "label": "Vidu 文生视频", "description": "官方格式文生视频。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "prompt": "A cinematic product ad with smooth camera motion", "duration": 5, "resolution": "720p", "aspect_ratio": "16:9"}}]},
            {"key": "vidu_native_i2v", "label": "Vidu 图生视频", "description": "官方格式单图图生视频。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "images": ["https://example.com/product.jpg"], "prompt": "The product rotates slowly under studio light", "duration": 5, "resolution": "720p"}}]},
            {"key": "vidu_native_start_end", "label": "Vidu 首尾帧生视频", "description": "官方格式首尾帧双图生视频。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "images": ["https://example.com/start.jpg", "https://example.com/end.jpg"], "prompt": "A smooth camera move from the first frame to the final frame", "duration": 5, "resolution": "720p"}}]},
            {"key": "vidu_native_reference", "label": "Vidu 参考生视频", "description": "官方格式多参考图生视频。", "models": vidu_models, "content_type": "application/json", "cases": [{"__body": {"model": default_vidu, "images": ["https://example.com/ref-1.jpg", "https://example.com/ref-2.jpg", "https://example.com/ref-3.jpg"], "prompt": "Keep the same character and product style in a cinematic shot", "duration": 5, "resolution": "720p", "aspect_ratio": "16:9"}}]},
        ],
    }
    if endpoint_path in {"/ent/v2/img2video", "/ent/v2/reference2video"}:
        result["presets"].extend(vidu_q4_presets(protocol="vidu", single=endpoint_path.endswith("/img2video")))
    return result


def _responses_extension(repo_root: Path) -> Dict[str, Any]:
    del repo_root
    image_edit_example = {
        "model": "gpt-image-2-2k",
        "input": [
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "生成新图片 4K, 16:9"},
                    {
                        "type": "input_image",
                        "image_url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/70a98de9c9d48160812454b4ee21edbf.jpg",
                        "detail": "auto",
                    },
                ],
            }
        ],
        "stream": False,
        "tools": [{"type": "image_generation", "ratio": "16:9"}],
        "background": True,
    }
    return {
        "generated_from": [
            "new-api/dto/openai_request.go:OpenAIResponsesRequest",
            "new-api/router/relay-router.go:/v1/responses",
        ],
        "description": "补充 OpenAI Responses API 的图片生成异步用例。`background=true` 用于提交后台任务，随后使用返回的完整 `id` 调用 `GET /v1/responses/{response_id}` 查询。",
        "public_description_md": """补充 OpenAI Responses API 的图片生成异步用例。`background=true` 用于提交后台任务，创建接口会立即返回 `status=queued` 和完整 `id`，随后使用该 `id` 调用 `GET /v1/responses/{response_id}` 查询结果。

## 异步图片生成流程

1. 调用 `POST /v1/responses`，请求体中传 `tools=[{ "type": "image_generation" }]` 且 `background=true`。
2. 保存创建接口返回的完整 `id`，例如 `resp_xxx`。不要截断、重写或只保存 `metadata.task_id`。
3. 调用 `GET /v1/responses/{response_id}` 查询，直到 `status=completed` 或 `status=failed`。
4. 成功后读取 `output[].url` 获取图片链接。

### 创建异步图片任务示例

```http
POST /v1/responses
Content-Type: application/json
```

```json
{
  "model": "gpt-image-2-2k",
  "input": "生成一张 2K 横屏产品海报，白色运动鞋，干净棚拍光线，高级商业摄影风格。",
  "stream": false,
  "tools": [
    {
      "type": "image_generation"
    }
  ],
  "background": true
}
```

### 使用参考图编辑并指定画幅比例

`input` 可传消息数组；在同一条用户消息的 `content` 中混排 `input_text` 和 `input_image`。`tools[].ratio` 指定生成画幅比例。

```json
__RESPONSES_IMAGE_EDIT_EXAMPLE__
```

此例的 `model` 为 `gpt-image-2-2k`；若需要 4K 档，请改用 `gpt-image-2-4k`，不要只在提示词中写“4K”。

创建接口返回示例：

```json
{
  "id": "resp_xxx",
  "created_at": 1780649146,
  "error": null,
  "incomplete_details": null,
  "instructions": null,
  "metadata": {
    "task_id": "010c31178d26436ca6194cde07931b33"
  },
  "model": "gpt-image-2-2k",
  "object": "response",
  "output": [],
  "parallel_tool_calls": true,
  "temperature": null,
  "tool_choice": null,
  "tools": null,
  "top_p": null,
  "max_output_tokens": null,
  "previous_response_id": null,
  "reasoning": null,
  "status": "queued",
  "text": null,
  "truncation": null,
  "usage": null,
  "user": null,
  "store": null
}
```

支持模型：`gpt-image-2-2k`、`gpt-image-2-4k`、`nano-banana-pro`。""".replace(
            "__RESPONSES_IMAGE_EDIT_EXAMPLE__",
            json.dumps(image_edit_example, ensure_ascii=False, indent=2),
        ),
        "request_content_types": ["application/json"],
        "base_request_fields": [
            {"name": "model", "type": "string", "required": True, "description": "对外模型名，例如 `gpt-image-2-2k`。"},
            {"name": "input", "type": "string|array", "required": True, "description": "输入内容。可传文本，也可传包含 `input_text` 与 `input_image` 的消息数组。"},
            {"name": "tools", "type": "array[object]", "required": False, "description": "图片生成传 `{ \"type\": \"image_generation\" }`；可在工具对象中加 `ratio`，例如 `16:9`。"},
            {"name": "background", "type": "boolean", "required": False, "description": "设为 `true` 时后台异步执行，创建接口立即返回 response id。"},
            {"name": "stream", "type": "boolean", "required": False, "description": "是否流式。图片生成异步验证建议传 `false`。"},
        ],
        "response_field_docs": {
            "id": "Response ID。异步查询必须使用创建接口返回的完整 `id`。",
            "status": "任务状态，常见为 `queued`、`in_progress`、`completed`、`failed`。",
            "output[].url": "图片任务完成后的图片 URL。",
            "metadata.task_id": "上游任务 ID 元数据。",
            "error": "失败时的错误对象。",
        },
        "presets": [
            {
                "key": "responses_image_async",
                "label": "图片生成异步",
                "description": "通过 Responses API 提交图片生成后台任务。",
                "models": ["gpt-image-2-2k", "gpt-image-2-4k", "nano-banana-pro"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "gpt-image-2-2k",
                            "input": "生成一张 2K 横屏产品海报，白色运动鞋，干净棚拍光线，高级商业摄影风格。",
                            "stream": False,
                            "tools": [{"type": "image_generation"}],
                            "background": True,
                        }
                    }
                ],
            },
            {
                "key": "responses_image_edit_async",
                "label": "参考图编辑异步",
                "description": "使用图片链接作为参考，指定生成比例并在后台执行。",
                "models": ["gpt-image-2-2k", "gpt-image-2-4k"],
                "content_type": "application/json",
                "cases": [{"__body": image_edit_example}],
            },
        ],
        "response_examples": [
            {
                "key": "responses_image_async_queued",
                "summary": "图片生成异步创建返回",
                "value": {
                    "id": "resp_xxx",
                    "created_at": 1780649146,
                    "error": None,
                    "incomplete_details": None,
                    "instructions": None,
                    "metadata": {
                        "task_id": "010c31178d26436ca6194cde07931b33",
                    },
                    "model": "gpt-image-2-2k",
                    "object": "response",
                    "output": [],
                    "parallel_tool_calls": True,
                    "temperature": None,
                    "tool_choice": None,
                    "tools": None,
                    "top_p": None,
                    "max_output_tokens": None,
                    "previous_response_id": None,
                    "reasoning": None,
                    "status": "queued",
                    "text": None,
                    "truncation": None,
                    "usage": None,
                    "user": None,
                    "store": None,
                },
            }
        ],
    }


def _responses_get_extension(repo_root: Path) -> Dict[str, Any]:
    del repo_root
    return {
        "generated_from": [
            "new-api/router/relay-router.go:/v1/responses/{response_id}",
        ],
        "description": "查询 OpenAI Responses API 异步任务。`response_id` 必须使用创建接口返回的完整 `id`，用于保持 fallback 后的真实上游路由信息。",
        "public_description_md": """查询 OpenAI Responses API 异步图片任务。`response_id` 必须使用 `POST /v1/responses` 返回的完整 `id`，例如 `resp_xxx`。

## 异步查询示例

```http
GET /v1/responses/resp_xxx
```

路径参数等价说明：

```json
{
  "response_id": "resp_xxx"
}
```

完成态返回示例：

```json
{
  "id": "resp_xxx",
  "created_at": 1780649146,
  "error": null,
  "incomplete_details": null,
  "instructions": null,
  "metadata": {},
  "model": "gpt-image-2-2k",
  "object": "response",
  "output": [
    {
      "id": "ig_010c31178d26436ca6194cde07931b33_0",
      "result": null,
      "status": "completed",
      "type": "image_generation_call",
      "url": "https://example.png"
    }
  ],
  "parallel_tool_calls": true,
  "temperature": null,
  "tool_choice": null,
  "tools": null,
  "top_p": null,
  "max_output_tokens": null,
  "previous_response_id": null,
  "reasoning": null,
  "status": "completed",
  "text": null,
  "truncation": null,
  "usage": null,
  "user": null,
  "store": null
}
```""",
        "response_field_docs": {
            "id": "Response ID。",
            "status": "任务状态，常见为 `queued`、`in_progress`、`completed`、`failed`。",
            "output[].url": "图片任务完成后的图片 URL。",
            "metadata.task_id": "上游任务 ID 元数据。",
            "error": "失败时的错误对象。",
        },
        "response_examples": [
            {
                "key": "responses_image_async_completed",
                "summary": "图片生成异步查询完成返回",
                "value": {
                    "id": "resp_xxx",
                    "created_at": 1780649146,
                    "error": None,
                    "incomplete_details": None,
                    "instructions": None,
                    "metadata": {},
                    "model": "gpt-image-2-2k",
                    "object": "response",
                    "output": [
                        {
                            "id": "ig_010c31178d26436ca6194cde07931b33_0",
                            "result": None,
                            "status": "completed",
                            "type": "image_generation_call",
                            "url": "https://example.png",
                        }
                    ],
                    "parallel_tool_calls": True,
                    "temperature": None,
                    "tool_choice": None,
                    "tools": None,
                    "top_p": None,
                    "max_output_tokens": None,
                    "previous_response_id": None,
                    "reasoning": None,
                    "status": "completed",
                    "text": None,
                    "truncation": None,
                    "usage": None,
                    "user": None,
                    "store": None,
                },
            }
        ],
    }


def _suno_music_submit_extension(repo_root: Path) -> Dict[str, Any]:
    del repo_root
    return {
        "generated_from": [
            "new-api/dto/suno.go:SunoSubmitReq",
            "new-api/router/relay-router.go:/suno/submit/:action",
        ],
        "description": "音乐与声音生成任务提交接口。通过 `upstream_model` 选择子模型。",
        "public_description_md": """音乐与声音生成任务提交接口。通过 `upstream_model` 传子模型名称。创建接口返回 `task_id`，随后用 `/suno/fetch/{task_id}` 查询输出。

未传 `upstream_model`（或只传 `{"model":"suno_music"}`）时，默认使用 Suno v5.5。需要继续使用旧版 Suno 时，请显式传 `"upstream_model":"suno-v5"`。

SeedMusic 使用同一提交和查询路径。传 `model: "suno_music"`、`upstream_model: "sd-music-1.0-preview"`、`prompt` 和可选整数 `duration`（30～360 秒，默认 30 秒）。提示词为 1～4000 个字符，成功后从片段的 `audio_url` 读取音频。

```json
{"model": "suno_music", "upstream_model": "sd-music-1.0-preview", "prompt": "安静的钢琴曲，伴有轻柔的雨声", "duration": 60}
```

## 可用子模型

| 类型 | `upstream_model` |
| --- | --- |
| 音乐 | `suno-v6` |
| 文本生成音乐 | `sd-music-1.0-preview` |
| 音乐 | `suno-v5.5` |
| 音乐 | `suno-v5` |
| 音乐 | `lyria-3-pro` |
| 声音 | `seed-audio-1.0` |
| 声音 | `minimax-speech-2.8-hd` |

## 提示词描述模式

适合只描述风格、情绪、语言、歌手类型和场景，由模型自动生成歌曲内容。

```json
{
  "model": "suno_music",
  "upstream_model": "suno-v6",
  "prompt": "Create an energetic retro-pop DJ song about the artificial intelligence revolution.",
  "make_instrumental": false
}
```

## 声音生成

MiniMax Speech 可通过 `extraParams` 设置语音参数。

```json
{
  "model": "suno_music",
  "upstream_model": "minimax-speech-2.8-hd",
  "prompt": "欢迎使用新版语音生成服务。",
  "extraParams": {
    "voice": "moss_audio_ce44fc67-7ce3-11f0-8de5-96e35d26fb85",
    "outputFormat": "mp3",
    "sampleRate": 32000,
    "speed": 1,
    "volume": 1,
    "pitch": 0
  }
}
```

MiniMax Speech 未传语音参数时，服务端默认发送上例中的 `voice`、`outputFormat=mp3`、`sampleRate=32000`、`speed=1`、`volume=1` 和 `pitch=0`。

Lyria 3 Pro 使用 `upstream_model=lyria-3-pro`：

```json
{
  "model": "suno_music",
  "upstream_model": "lyria-3-pro",
  "prompt": "Cinematic orchestral music with a hopeful finale."
}
```

## 轻音乐或纯伴奏

可使用 `light_music=true` 或 `make_instrumental=true`。`light_music` 表示偏轻音乐/背景音乐，`make_instrumental` 表示不生成演唱人声。

```json
{
  "model": "suno_music",
  "upstream_model": "minimax-music-v2.6",
  "prompt": "Warm cafe background music with soft piano and strings, relaxing and cinematic.",
  "light_music": true,
  "make_instrumental": true
}
```

## 歌词高级模式

适合业务侧已经准备好歌词，需要指定标题和风格标签。传 `custom_mode=true`，并使用 `lyrics` 提交歌词。

```json
{
  "model": "suno_music",
  "upstream_model": "mureka-v9",
  "custom_mode": true,
  "title": "Summer Sea Breeze",
  "tags": "electro pop, female vocal, bright summer",
  "lyrics": "[Verse]\\nSea breeze moves across the white sand\\n[Chorus]\\nTurn the summer into a beam of light"
}
```

## 查询

创建成功后保存返回的 `data` 任务 ID，例如 `task_xxx`，调用 `GET /suno/fetch/{task_id}` 查询状态、音频地址、封面、标题、歌词和上游返回的原始片段信息。""",
        "request_content_types": ["application/json"],
        "base_request_fields": [
            {"name": "model", "type": "string", "required": True, "description": "固定传 `suno_music`。"},
            {"name": "upstream_model", "type": "string", "required": False, "description": "可传 `sd-music-1.0-preview`、`suno-v6` 或 `suno-v5.5`，默认 `suno-v5.5`。"},
            {"name": "prompt", "type": "string", "required": True, "description": "音乐或声音的描述提示词。SeedMusic 支持 1～4000 个字符。"},
            {"name": "duration", "type": "integer", "required": False, "description": "SeedMusic 单首时长为 30～360 秒，默认 30 秒。"},
            {"name": "extraParams", "type": "object", "required": False, "description": "MiniMax Speech 2.8 HD 的 `voice`、`outputFormat`、`sampleRate`、`speed`、`volume`、`pitch` 参数。"},
            {"name": "make_instrumental", "type": "boolean", "required": False, "description": "是否生成纯伴奏。"},
            {"name": "light_music", "type": "boolean", "required": False, "description": "是否按轻音乐/背景音乐方向生成。"},
            {"name": "pure_music", "type": "boolean", "required": False, "description": "是否按纯音乐方向生成。"},
            {"name": "custom_mode", "type": "boolean", "required": False, "description": "是否使用自定义模式。"},
            {"name": "title", "type": "string", "required": False, "description": "歌曲标题。"},
            {"name": "tags", "type": "string", "required": False, "description": "风格标签，例如 `electro pop, female vocal`。"},
            {"name": "lyrics", "type": "string", "required": False, "description": "歌词内容。"},
        ],
        "response_field_docs": {
            "code": "成功时为 `success`。",
            "data": "任务 ID，用于后续查询。",
            "message": "错误或提示信息。",
        },
        "response_examples": [
            {
                "key": "music_submit_success",
                "summary": "音乐生成提交成功",
                "value": {
                    "code": "success",
                    "message": "",
                    "data": "task_xxx",
                },
            }
        ],
        "presets": [
            {
                "key": "seedmusic_single_track",
                "label": "SeedMusic 单首音乐",
                "description": "SeedMusic 单首音乐",
                "models": [
                    "suno_music"
                ],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "sd-music-1.0-preview",
                            "duration": 60,
                            "prompt": "A quiet piano piece with gentle rain."
                        }
                    }
                ]
            },
            {
                "key": "music_submit_suno_v6",
                "label": "Suno v6 音乐生成",
                "description": "指定 Suno v6 根据提示词生成歌曲。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "suno-v6",
                            "prompt": "Create an energetic retro-pop DJ song about the artificial intelligence revolution.",
                            "make_instrumental": False,
                        }
                    }
                ],
            },
            {
                "key": "music_submit_prompt",
                "label": "Suno v5.5 音乐生成",
                "description": "使用默认新版 Suno v5.5 根据提示词生成歌曲。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "suno-v5.5",
                            "prompt": "Imitating \"Billie Jean,\" create a DJ song with the theme of \"the artificial intelligence revolution.\"",
                            "make_instrumental": False,
                        }
                    }
                ],
            },
            {
                "key": "music_submit_lyria",
                "label": "Lyria 3 Pro 音乐生成",
                "description": "使用 Lyria 3 Pro 根据提示词生成音乐。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "lyria-3-pro",
                            "prompt": "Cinematic orchestral music with a hopeful finale.",
                        }
                    }
                ],
            },
            {
                "key": "audio_submit_seed",
                "label": "Seed Audio 1.0 声音生成",
                "description": "使用 Seed Audio 1.0 根据提示词生成声音。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "seed-audio-1.0",
                            "prompt": "清晨海边的浪声与远处海鸥声。",
                        }
                    }
                ],
            },
            {
                "key": "audio_submit_minimax_speech",
                "label": "MiniMax Speech 2.8 HD",
                "description": "生成高清语音，并通过 extraParams 覆盖音色与输出参数。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "minimax-speech-2.8-hd",
                            "prompt": "欢迎使用新版语音生成服务。",
                            "extraParams": {
                                "voice": "moss_audio_ce44fc67-7ce3-11f0-8de5-96e35d26fb85",
                                "outputFormat": "mp3",
                                "sampleRate": 32000,
                                "speed": 1,
                                "volume": 1,
                                "pitch": 0,
                            },
                        }
                    }
                ],
            },
            {
                "key": "music_submit_light",
                "label": "轻音乐生成",
                "description": "生成轻音乐或纯伴奏背景音乐。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "minimax-music-v2.6",
                            "prompt": "Warm cafe background music with soft piano and strings, relaxing and cinematic.",
                            "light_music": True,
                            "make_instrumental": True,
                        }
                    }
                ],
            },
            {
                "key": "music_submit_lyrics",
                "label": "歌词高级模式",
                "description": "传入标题、风格标签和完整歌词生成歌曲。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [
                    {
                        "__body": {
                            "model": "suno_music",
                            "upstream_model": "mureka-v9",
                            "custom_mode": True,
                            "title": "Summer Sea Breeze",
                            "tags": "electro pop, female vocal, bright summer",
                            "lyrics": "[Verse]\nSea breeze moves across the white sand\n[Chorus]\nTurn the summer into a beam of light",
                        }
                    }
                ],
            },
        ],
    }


def _suno_music_fetch_extension(repo_root: Path) -> Dict[str, Any]:
    del repo_root
    return {
        "generated_from": [
            "new-api/router/relay-router.go:/suno/fetch",
            "new-api/relay/channel/task/suno/adaptor.go",
        ],
        "description": "音乐生成任务查询接口。通过 path 传入 `task_id`。",
        "public_description_md": """音乐生成任务查询接口。创建接口返回的 `data` 即任务 ID，通过 `GET /suno/fetch/{task_id}` 查询单个任务。

## 查询方式

```http
GET /suno/fetch/task_xxx
```

## 查询输出

外层保持 new-api 任务结构：

- `code`：成功时为 `success`。
- `message`：错误或提示信息。
- `data.task_id`：任务 ID。
- `data.status`：任务状态，常见值 `NOT_START`、`SUBMITTED`、`QUEUED`、`IN_PROGRESS`、`SUCCESS`、`FAILURE`。
- `data.progress`：任务进度。
- `data.result_url`：成功后可用的结果地址，若上游返回多首歌曲，以 `data.data` 内片段为准。
- `data.data`：上游音乐结果原始数据，通常包含歌曲片段数组或对象。

成功态示例：

```json
{
  "code": "success",
  "message": "",
  "data": {
    "task_id": "task_xxx",
    "platform": "suno",
    "action": "MUSIC",
    "status": "SUCCESS",
    "progress": "100%",
    "result_url": "https://example.com/audio.mp3",
    "properties": {
      "upstream_model_name": "suno_music",
      "origin_model_name": "suno-v5.5"
    },
    "data": [
      {
        "id": "clip_xxx",
        "title": "夏日海风",
        "audio_url": "https://example.com/audio.mp3",
        "image_url": "https://example.com/cover.jpg",
        "model_name": "suno-v5.5",
        "metadata": {
          "duration": 180,
          "prompt": "轻快电子流行，夏日海边，女声 旋律"
        }
      }
    ]
  }
}
```""",
        "request_content_types": ["application/json"],
        "base_request_fields": [
            {"name": "task_id", "type": "string", "required": True, "description": "提交接口返回的任务 ID。"},
            {"name": "id", "type": "string", "required": False, "description": "`task_id` 兼容别名。"},
        ],
        "response_field_docs": {
            "code": "成功时为 `success`。",
            "data.task_id": "任务 ID。",
            "data.status": "任务状态，常见值 `NOT_START`、`SUBMITTED`、`QUEUED`、`IN_PROGRESS`、`SUCCESS`、`FAILURE`。",
            "data.progress": "任务进度。",
            "data.result_url": "成功后可用的结果地址。",
            "data.data[].audio_url": "歌曲音频 URL。",
            "data.data[].image_url": "歌曲封面 URL。",
            "data.data[].title": "歌曲标题。",
            "data.data[].metadata.duration": "音频时长。",
            "message": "错误或提示信息。",
        },
        "response_examples": [
            {
                "key": "music_fetch_success",
                "summary": "音乐任务查询成功",
                "value": {
                    "code": "success",
                    "message": "",
                    "data": {
                        "task_id": "task_xxx",
                        "platform": "suno",
                        "action": "MUSIC",
                        "status": "SUCCESS",
                        "progress": "100%",
                        "result_url": "https://example.com/audio.mp3",
                        "properties": {
                            "upstream_model_name": "suno_music",
                            "origin_model_name": "suno-v5.5",
                        },
                        "data": [
                            {
                                "id": "clip_xxx",
                                "title": "夏日海风",
                                "audio_url": "https://example.com/audio.mp3",
                                "image_url": "https://example.com/cover.jpg",
                                "model_name": "suno-v5.5",
                                "metadata": {
                                    "duration": 180,
                                    "prompt": "轻快电子流行，夏日海边，女声 旋律",
                                },
                            }
                        ],
                    },
                },
            }
        ],
        "presets": [
            {
                "key": "suno_music_fetch_by_id",
                "label": "按 ID 查询音乐任务",
                "description": "通过 path task_id 查询音乐任务。",
                "models": ["suno_music"],
                "content_type": "application/json",
                "cases": [{"__path": {"task_id": "task_xxx"}}],
            }
        ],
    }


def generate_interface_extensions(repo_root: Path) -> Dict[str, Any]:
    from reference_video_usage_docs import augment_extensions
    hmapi = _load_hmapi_doc(repo_root)
    happyhorse = _happyhorse_extension(repo_root)
    vidu = _vidu_extension(repo_root)
    responses = _responses_extension(repo_root)
    responses_get = _responses_get_extension(repo_root)
    suno_submit = _suno_music_submit_extension(repo_root)
    suno_fetch = _suno_music_fetch_extension(repo_root)
    data = {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "version": "1",
        "endpoints": {
            "/v1/responses": {
                "post": responses,
            },
            "/v1/responses/{response_id}": {
                "get": responses_get,
            },
            "/v1/images/generations": {
                "post": _images_extension(repo_root),
            },
            "/v1/images/edits": {
                "post": _images_extension(repo_root, endpoint_path="/v1/images/edits"),
            },
            "/v1beta/models/{model}:generateContent": {
                "post": _gemini_generate_content_extension(repo_root),
            },
            "/v1/videos": {
                "post": _videos_extension(repo_root),
            },
            "/api/v1/services/aigc/video-generation/video-synthesis": {
                "post": happyhorse,
            },
            "/api/v1/tasks/{task_id}": {
                "get": happyhorse,
            },
            "/ent/v2/text2video": {
                "post": vidu,
            },
            "/ent/v2/img2video": {
                "post": _vidu_extension(repo_root, endpoint_path="/ent/v2/img2video"),
            },
            "/ent/v2/start-end2video": {
                "post": vidu,
            },
            "/ent/v2/reference2video": {
                "post": _vidu_extension(repo_root, endpoint_path="/ent/v2/reference2video"),
            },
            "/ent/v2/tasks/{task_id}/creations": {
                "get": vidu,
            },
            "/api/v3/contents/generations/tasks": {
                "post": hmapi,
            },
            "/api/v3/contents/generations/tasks/{task_id}": {
                "get": hmapi,
            },
            "/suno/submit/music": {
                "post": suno_submit,
            },
            "/suno/fetch/{task_id}": {
                "get": suno_fetch,
            }
        },
    }
    data["endpoints"].update(native_extensions())
    return _scrub_public_extension_data(augment_extensions(extend_muse2(extend_sd26(extend_extensions(data)))))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate interface extensions for new-api-docs and test_docs.")
    parser.add_argument("--output", required=True, help="Output JSON path")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    output = Path(args.output).resolve()
    write_json(output, generate_interface_extensions(repo_root))
    print(output)


if __name__ == "__main__":
    main()
