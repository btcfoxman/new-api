#!/usr/bin/env python3
import argparse
import copy
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote

from kling_video_docs import kling_contents_body, kling_request_properties, kling_seedance_body, kling_sora_body, retire_legacy_kling_models
from reference_video_usage_docs import augment_openapi as augment_reference_video_usage
from happywan_video_docs import HAPPYWAN_MODELS, HAPPYWAN_DESCRIPTION
from december_model_docs import augment_openapi as augment_december_models
from muse2_docs import augment_openapi as augment_muse2_models
from sd26_docs import augment_openapi as augment_sd26_models
from kling_native_docs import KLING_LEGACY_DOC_OPERATIONS, KLING_NATIVE_OPERATIONS, native_paths
from vidu_video_docs import VIDU_Q4_DESCRIPTION, VIDU_Q4_MODELS, enhance_vidu_q4_shared_parameters

from common import (
    GEMINI_OMNI_MODEL,
    SUPPORTED_GEMINI_OMNI_MODELS,
    SUPPORTED_HAPPYHORSE_MODELS,
    SUPPORTED_SEEDANCE_MODELS,
    SUPPORTED_WAN_MODELS,
    SUPPORTED_V1_VIDEO_EXAMPLE_MODELS,
    SUPPORTED_VEO_MODELS,
    scrub_public_billing_data,
)

PUBLIC_PREFIXES: Tuple[str, ...] = ("/v1", "/v1beta", "/ent")
PUBLIC_EXACT_PATHS: Tuple[str, ...] = (
    *KLING_NATIVE_OPERATIONS,
    "/api/v1/services/aigc/video-generation/video-synthesis",
    "/api/v1/tasks/{task_id}",
    "/ent/v2/text2video",
    "/ent/v2/img2video",
    "/ent/v2/start-end2video",
    "/ent/v2/reference2video",
    "/ent/v2/tasks/{task_id}/creations",
    "/suno/submit/music",
    "/suno/fetch/{task_id}",
)
EXCLUDED_PREFIXES: Tuple[str, ...] = ("/v1/files", "/v1/fine-tunes", "/kling")
EXCLUDED_EXACT_PATHS: Tuple[str, ...] = (
    *KLING_LEGACY_DOC_OPERATIONS,
    "/v1/realtime",
    "/v1/moderations",
    "/v1/rerank",
    "/v1/audio/transcriptions",
    "/v1/audio/translations",
    "/v1/audio/speech",
    "/v1/completions",
    "/v1/embeddings",
    "/v1/engines/{model}/embeddings",
    "/v1/messages",
    "/v1/responses/compact",
    "/v1/video/generations",
    "/v1/video/generations/{task_id}",
)
QWEN_PATTERN = re.compile(r"\bqwen[-\w.]*\b", re.IGNORECASE)
SORA_VIDEO_TAG = "\u89c6\u9891\u751f\u6210Sora\u517c\u5bb9\u683c\u5f0f"
HAPPYHORSE_VIDEO_TAG = "\u89c6\u9891\u751f\u6210HappyHorse\u4e0eWan"
VIDU_VIDEO_TAG = "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f"
SEEDANCE_VIDEO_TAG = "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f"
VEO3_VIDEO_TAG = "\u89c6\u9891\u751f\u6210Omni\u4e0eVeo\u683c\u5f0f"
KLING_VIDEO_TAG = "\u89c6\u9891\u751f\u6210Kling\u683c\u5f0f"
GEMINI_IMAGE_TAG = "\u56fe\u7247\u751f\u6210Gemini\u683c\u5f0f"
OPENAI_DALLE_IMAGE_TAG = "\u56fe\u7247\u751f\u6210OpenAI DALL-E\u683c\u5f0f"
SUNO_MUSIC_TAG = "\u97f3\u4e50\u751f\u6210\u4efb\u52a1\u683c\u5f0f"
OPENAI_CHAT_TAG = "OpenAI\u683c\u5f0f(Chat)"
OPENAI_RESPONSES_TAG = "OpenAI\u683c\u5f0f(Responses)"
GEMINI_GENERATE_CONTENT_PATH = "/v1beta/models/{model}:generateContent"
GEMINI_PREDICT_LONG_RUNNING_PATH = "/v1beta/models/{model}:predictLongRunning"
GEMINI_OPERATION_QUERY_PATH = "/v1beta/{operation_name}"
OPENAI_IMAGE_GENERATIONS_PATH = "/v1/images/generations"
PUBLIC_UPSTREAM_NAME_PATTERN = re.compile(
    r"(?i)\b(?:litellm|hmapi|wtapi|ywapi|aiapi|ggapi|bdwapi|xbsapi|flow2api|s2api|abra[_\w.-]*|hm-[\w.-]*)\b"
)
CANONICAL_TAG_NAMES = {
    "openai\u683c\u5f0f(chat)": OPENAI_CHAT_TAG,
    "openai\u683c\u5f0f(responses)": OPENAI_RESPONSES_TAG,
    "\u56fe\u7247\u751f\u6210gemini\u683c\u5f0f": GEMINI_IMAGE_TAG,
    "\u56fe\u7247\u751f\u6210/gemini\u683c\u5f0f": GEMINI_IMAGE_TAG,
    "\u56fe\u7247\u751f\u6210openai-dall-e\u683c\u5f0f": OPENAI_DALLE_IMAGE_TAG,
    "\u56fe\u7247\u751f\u6210/openai-dall-e\u683c\u5f0f": OPENAI_DALLE_IMAGE_TAG,
    "\u89c6\u9891\u751f\u6210kling\u683c\u5f0f": KLING_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210/kling\u683c\u5f0f": KLING_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210sora\u517c\u5bb9\u683c\u5f0f": SORA_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210/sora\u517c\u5bb9\u683c\u5f0f": SORA_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210happyhorse\u963f\u91cc": HAPPYHORSE_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210/happyhorse\u963f\u91cc": HAPPYHORSE_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210happyhorse\u4e0ewan": HAPPYHORSE_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210/happyhorse\u4e0ewan": HAPPYHORSE_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210vidu\u5b98\u65b9": VIDU_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210/vidu\u5b98\u65b9": VIDU_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210vidu\u683c\u5f0f": VIDU_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210/vidu\u683c\u5f0f": VIDU_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210seedance\u706b\u5c71\u65b9\u821f": SEEDANCE_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210seedance\u683c\u5f0f": SEEDANCE_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210veo3\u683c\u5f0f": VEO3_VIDEO_TAG,
    "\u89c6\u9891\u751f\u6210omni\u4e0eveo\u683c\u5f0f": VEO3_VIDEO_TAG,
}


_JSON_CODE_FENCE_RE = re.compile(r"```json\s*(.*?)\s*```", re.S)

def _format_json_code_fences(text: Any) -> str:
    raw = str(text or "")

    def repl(match: re.Match[str]) -> str:
        body = match.group(1).strip()
        try:
            parsed = json.loads(body)
        except Exception:
            return match.group(0)
        return "```json\n" + json.dumps(parsed, ensure_ascii=False, indent=2) + "\n```"

    return _JSON_CODE_FENCE_RE.sub(repl, raw)


def _format_json_code_fences_in_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return _format_json_code_fences(obj)
    if isinstance(obj, list):
        return [_format_json_code_fences_in_obj(item) for item in obj]
    if isinstance(obj, dict):
        return {key: _format_json_code_fences_in_obj(value) for key, value in obj.items()}
    return obj


def _tag_anchor(tag_name: str) -> str:
    return f"#tag/{quote(tag_name, safe='')}"


def _canonicalize_tag_name(tag_name: str) -> str:
    normalized = str(tag_name or "").strip()
    return CANONICAL_TAG_NAMES.get(normalized.lower(), normalized)


def _canonicalize_tag_list(tag_names: List[str]) -> List[str]:
    out: List[str] = []
    seen: set[str] = set()
    for tag_name in tag_names:
        canonical = _canonicalize_tag_name(tag_name)
        if canonical and canonical not in seen:
            seen.add(canonical)
            out.append(canonical)
    return out


def _canonicalize_all_path_tags(paths: Dict[str, Any]) -> set[str]:
    used_tags: set[str] = set()
    for path_item in paths.values():
        if not isinstance(path_item, dict):
            continue
        for method in ("get", "post", "put", "patch", "delete", "options", "head"):
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            op_tags = op.get("tags")
            if isinstance(op_tags, list):
                normalized_tags = _canonicalize_tag_list(
                    [str(t) for t in op_tags if str(t).strip()]
                )
                if normalized_tags:
                    op["tags"] = normalized_tags
                    used_tags.update(normalized_tags)
                elif "tags" in op:
                    del op["tags"]
    return used_tags


def _prepend_sora_reference_note(op: Dict[str, Any], sora_doc_href: str) -> None:
    if not isinstance(op, dict):
        return
    tags = op.get("tags")
    if not isinstance(tags, list) or not tags:
        return
    tag = str(tags[0] or "")
    if not tag.startswith("视频生成") or _canonicalize_tag_name(tag) == SORA_VIDEO_TAG:
        return
    note = f"该系列支持OpenAI视频生成格式（详见链接 [{SORA_VIDEO_TAG}]({sora_doc_href})）。"
    desc = str(op.get("description") or "").strip()
    if note in desc:
        return
    op["description"] = (note + ("\n\n" + desc if desc else "")).strip()


def _load_api_contract(path: Optional[Path]) -> Dict[str, Any]:
    if not path:
        return {}
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _load_drift_report(path: Optional[Path]) -> Dict[str, Any]:
    if not path:
        return {}
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _load_interface_extensions(path: Optional[Path]) -> Dict[str, Any]:
    if not path:
        return {}
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _op_drift_info(drift_report: Dict[str, Any], method: str, path: str) -> Dict[str, Any]:
    by_op = (drift_report.get("by_operation") or {}) if isinstance(drift_report, dict) else {}
    by_path = (drift_report.get("by_path") or {}) if isinstance(drift_report, dict) else {}
    if not isinstance(by_op, dict):
        by_op = {}
    if not isinstance(by_path, dict):
        by_path = {}
    op_key = f"{method.upper()} {path}"
    op_info = by_op.get(op_key) if isinstance(by_op.get(op_key), dict) else {}
    path_info = by_path.get(path) if isinstance(by_path.get(path), dict) else {}

    op_types = [str(x) for x in (op_info.get("types") or []) if str(x)]
    path_types = [str(x) for x in (path_info.get("types") or []) if str(x)]
    op_messages = [str(x) for x in (op_info.get("messages") or []) if str(x)]
    path_messages = [str(x) for x in (path_info.get("messages") or []) if str(x)]
    merged_types = sorted(set(op_types + path_types))
    merged_messages = op_messages + [m for m in path_messages if m not in op_messages]
    issue_count = int(op_info.get("issue_count") or 0) + int(path_info.get("issue_count") or 0)
    if issue_count <= 0:
        issue_count = len(merged_types)
    return {
        "status": "warning" if issue_count > 0 else "ok",
        "count": issue_count,
        "types": merged_types,
        "messages": merged_messages[:3],
    }


def _enhance_sora_video_paths(paths: Dict[str, Any], api_contract: Optional[Dict[str, Any]] = None) -> None:
    sora = paths.get("/v1/videos")
    if not isinstance(sora, dict):
        return
    post = sora.get("post")
    if not isinstance(post, dict):
        return

    contract_post = (
        (((api_contract or {}).get("paths") or {}).get("/v1/videos") or {}).get("post")
        if isinstance(api_contract, dict)
        else {}
    ) or {}
    contract_request = (contract_post.get("request") or {}) if isinstance(contract_post, dict) else {}
    contract_response = (contract_post.get("response_200") or {}) if isinstance(contract_post, dict) else {}

    post["summary"] = str(contract_post.get("summary") or "\u521b\u5efa\u89c6\u9891")
    post["description"] = _format_json_code_fences(str(
        contract_post.get("description")
        or "OpenAI Sora \u517c\u5bb9\u683c\u5f0f\u7684\u89c6\u9891\u751f\u6210\u63a5\u53e3\u3002\n\n\u652f\u6301\u6587\u751f\u89c6\u9891\u4e0e\u56fe/\u89c6\u9891\u53c2\u8003\u751f\u6210\u6a21\u5f0f\u3002"
    ))
    post["tags"] = [str(contract_post.get("tag") or SORA_VIDEO_TAG)]

    request_content_type = str(contract_request.get("content_type") or "multipart/form-data")
    req_schema = copy.deepcopy(contract_request.get("schema") or {})
    req_example = copy.deepcopy(contract_request.get("example") or {})
    if not isinstance(req_schema, dict):
        req_schema = {}
    if not req_schema:
        req_schema = {"type": "object", "properties": {}}
    if req_schema.get("type") != "object":
        req_schema["type"] = "object"
    req_schema.setdefault("properties", {})
    request_content: Dict[str, Any] = {
        request_content_type: {
            "schema": copy.deepcopy(req_schema),
        }
    }
    if request_content_type == "application/json":
        request_content["application/json"]["example"] = copy.deepcopy(req_example)
    else:
        request_content["application/json"] = {
            "schema": copy.deepcopy(req_schema),
            "example": copy.deepcopy(req_example),
        }
    post["requestBody"] = {
        "required": True,
        "content": request_content,
    }

    # Update 200 response to stay aligned with upstream OpenAIVideo schema extracted from code.
    if isinstance(contract_response, dict):
        resp_200 = ((post.get("responses") or {}).get("200") or {})
        if isinstance(resp_200, dict):
            resp_200["description"] = str(contract_response.get("description") or resp_200.get("description") or "")
            content = resp_200.get("content")
            if not isinstance(content, dict):
                content = {}
            app_json = content.get("application/json")
            if not isinstance(app_json, dict):
                app_json = {}
            resp_schema = copy.deepcopy(contract_response.get("schema") or {})
            if isinstance(resp_schema, dict) and resp_schema:
                app_json["schema"] = resp_schema
            resp_example = copy.deepcopy(contract_response.get("example") or {})
            if isinstance(resp_example, dict) and resp_example:
                app_json["example"] = resp_example
            content["application/json"] = app_json
            resp_200["content"] = content
            post.setdefault("responses", {})
            post["responses"]["200"] = resp_200


def _enhance_sora_video_query_paths(paths: Dict[str, Any]) -> None:
    query_path = paths.get("/v1/videos/{task_id}")
    if not isinstance(query_path, dict):
        return
    get_op = query_path.get("get")
    if not isinstance(get_op, dict):
        return

    get_op["summary"] = "获取视频任务状态"
    get_op["description"] = "OpenAI 兼容的视频任务状态查询接口。\n\n返回视频任务的详细状态信息。"
    get_op["tags"] = [SORA_VIDEO_TAG]

    responses = get_op.setdefault("responses", {})
    resp_200 = responses.get("200")
    if not isinstance(resp_200, dict):
        resp_200 = {"description": "查询成功"}
        responses["200"] = resp_200
    content = resp_200.get("content")
    if not isinstance(content, dict):
        content = {}
        resp_200["content"] = content
    app_json = content.get("application/json")
    if not isinstance(app_json, dict):
        app_json = {}
        content["application/json"] = app_json
    schema = app_json.get("schema")
    if not isinstance(schema, dict):
        schema = {"type": "object", "properties": {}}
        app_json["schema"] = schema
    schema["type"] = "object"
    props = schema.get("properties")
    if not isinstance(props, dict):
        props = {}
        schema["properties"] = props

    props.setdefault("id", {"type": "string", "description": "视频任务 ID。"})
    props.setdefault("object", {"type": "string", "description": "对象类型。"})
    props.setdefault("model", {"type": "string", "description": "模型名称。"})
    props.setdefault("status", {"type": "string", "description": "任务状态。"})
    props.setdefault("progress", {"type": "integer", "description": "任务进度（0~100）。"})
    props.setdefault("created_at", {"type": "integer", "description": "创建时间（Unix 秒）。"})
    props.setdefault("seconds", {"type": "string", "description": "视频时长（秒）。"})
    props["video_url"] = {
        "type": "string",
        "format": "uri",
        "description": "视频结果地址。不同模型可能返回 `video_url` 或 `url`，二者取其一。"
    }
    props["url"] = {
        "type": "string",
        "format": "uri",
        "description": "视频结果地址。不同模型可能返回 `url` 或 `video_url`，二者取其一。"
    }
    props.setdefault("completed_at", {"type": "integer", "description": "完成时间（Unix 秒）。"})
    props.setdefault("expires_at", {"type": "integer", "description": "结果过期时间（Unix 秒）。"})
    props.setdefault("error", {"type": "object", "description": "失败时的错误信息。"})
    props.setdefault("metadata", {"type": "object", "description": "附加元数据。"})


def _remove_chat_reasoning_effort(paths: Dict[str, Any]) -> None:
    chat_path = paths.get("/v1/chat/completions")
    if not isinstance(chat_path, dict):
        return
    post = chat_path.get("post")
    if not isinstance(post, dict):
        return
    request_body = post.get("requestBody")
    if not isinstance(request_body, dict):
        return
    content = request_body.get("content")
    if not isinstance(content, dict):
        return

    for media in content.values():
        if not isinstance(media, dict):
            continue
        schema = media.get("schema")
        if isinstance(schema, dict):
            props = schema.get("properties")
            if isinstance(props, dict):
                props.pop("reasoning_effort", None)
            required = schema.get("required")
            if isinstance(required, list):
                schema["required"] = [x for x in required if str(x) != "reasoning_effort"]
        example = media.get("example")
        if isinstance(example, dict):
            example.pop("reasoning_effort", None)
        examples = media.get("examples")
        if isinstance(examples, dict):
            for item in examples.values():
                if not isinstance(item, dict):
                    continue
                value = item.get("value")
                if isinstance(value, dict):
                    value.pop("reasoning_effort", None)


def _collect_models_from_extension(extension: Dict[str, Any]) -> List[str]:
    presets = extension.get("presets")
    if not isinstance(presets, list):
        return []
    out: List[str] = []
    seen: set[str] = set()
    for preset in presets:
        if not isinstance(preset, dict):
            continue
        models = preset.get("models")
        if not isinstance(models, list):
            continue
        for item in models:
            model = str(item).strip()
            if model and model not in seen:
                seen.add(model)
                out.append(model)
    return out


def _extension_public_description(extension: Dict[str, Any]) -> str:
    if str(extension.get("public_description_md") or "").strip():
        return _format_json_code_fences(str(extension.get("public_description_md") or "").strip())
    lines: List[str] = []
    desc = str(extension.get("description") or "").strip()
    if desc:
        lines.append(desc)

    models = _collect_models_from_extension(extension)
    if models:
        lines.append("")
        lines.append("支持模型：")
        lines.append(", ".join(models))

    fields = extension.get("base_request_fields")
    if isinstance(fields, list) and fields:
        lines.append("")
        lines.append("统一请求字段：")
        for item in fields:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            typ = str(item.get("type") or "").strip()
            req = "必填" if bool(item.get("required")) else "可选"
            field_desc = str(item.get("description") or "").strip()
            label = f"- `{name}`"
            if typ:
                label += f" ({typ}, {req})"
            else:
                label += f" ({req})"
            if field_desc:
                label += f": {field_desc}"
            lines.append(label)

    presets = extension.get("presets")
    if isinstance(presets, list) and presets:
        lines.append("")
        lines.append("常见模型/模式差异：")
        for preset in presets:
            if not isinstance(preset, dict):
                continue
            label = str(preset.get("label") or preset.get("key") or "").strip()
            if not label:
                continue
            preset_desc = str(preset.get("description") or "").strip()
            preset_models = preset.get("models")
            model_text = ""
            if isinstance(preset_models, list) and preset_models:
                model_text = ", ".join(str(x).strip() for x in preset_models if str(x).strip())
            line = f"- `{label}`"
            if model_text:
                line += f": 支持模型 {model_text}"
            if preset_desc:
                line += f"；{preset_desc}"
            lines.append(line)

    return "\n".join(lines).strip()


def _apply_extension_to_request_body(post: Dict[str, Any], extension: Dict[str, Any]) -> None:
    request_body = post.get("requestBody")
    if not isinstance(request_body, dict):
        return
    content = request_body.get("content")
    if not isinstance(content, dict) or not content:
        return

    request_content_types = extension.get("request_content_types")
    if isinstance(request_content_types, list) and "application/json" in request_content_types and "application/json" not in content:
        source_media = None
        if "multipart/form-data" in content and isinstance(content.get("multipart/form-data"), dict):
            source_media = copy.deepcopy(content.get("multipart/form-data"))
        elif isinstance(next(iter(content.values())), dict):
            source_media = copy.deepcopy(next(iter(content.values())))
        if isinstance(source_media, dict):
            content["application/json"] = source_media
    if isinstance(request_content_types, list) and request_content_types:
        allowed_content_types = {str(item) for item in request_content_types if isinstance(item, str)}
        if allowed_content_types:
            for content_type in list(content.keys()):
                if content_type not in allowed_content_types:
                    content.pop(content_type, None)

    fields = extension.get("base_request_fields")
    fields_map: Dict[str, Dict[str, Any]] = {}
    if isinstance(fields, list):
        for item in fields:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if name:
                fields_map[name] = item
    request_field_docs = extension.get("request_field_docs")
    if isinstance(request_field_docs, dict):
        for name, desc in request_field_docs.items():
            key = str(name).strip()
            if not key:
                continue
            if key not in fields_map:
                fields_map[key] = {"name": key, "description": str(desc).strip()}
            elif str(desc).strip():
                fields_map[key]["description"] = str(desc).strip()

    models = _collect_models_from_extension(extension)
    presets = extension.get("presets")
    preset_list = presets if isinstance(presets, list) else []

    def apply_description_path(target_schema: Dict[str, Any], path_parts: List[str], desc: str) -> None:
        if not path_parts:
            return
        current = target_schema
        for idx, part in enumerate(path_parts):
            if not isinstance(current, dict):
                return
            is_last = idx == len(path_parts) - 1
            if part == "[]":
                items = current.get("items")
                if not isinstance(items, dict):
                    items = {"type": "object", "properties": {}}
                    current["items"] = items
                current = items
                continue
            props = current.get("properties")
            if not isinstance(props, dict):
                props = {}
                current["type"] = "object"
                current["properties"] = props
            node = props.get(part)
            if not isinstance(node, dict):
                node = {"type": "string"}
                props[part] = node
            if is_last:
                if desc:
                    node["description"] = desc
                return
            current = node

    for content_type, media in content.items():
        if not isinstance(media, dict):
            continue
        schema = media.get("schema")
        if not isinstance(schema, dict):
            continue
        props = schema.get("properties")
        if not isinstance(props, dict):
            props = {}
            schema["properties"] = props

        for name, field in fields_map.items():
            desc = str(field.get("description") or "").strip()
            if "." in name:
                normalized_parts = [part for part in name.replace("[]", ".[]").split(".") if part]
                apply_description_path(schema, normalized_parts, desc)
                continue
            target = props.get(name)
            if not isinstance(target, dict):
                continue
            if desc:
                target["description"] = desc
            field_type = str(field.get("type") or "").strip()
            if field_type == "integer":
                target["type"] = "integer"
            elif field_type == "string":
                target["type"] = "string"
            elif field_type == "object":
                target["type"] = "object"

        model_prop = props.get("model")
        if isinstance(model_prop, dict) and models:
            model_prop["enum"] = models
            if not model_prop.get("example"):
                model_prop["example"] = models[0]

        if content_type == "application/json":
            examples: Dict[str, Any] = {}
            for preset in preset_list:
                if not isinstance(preset, dict):
                    continue
                key = str(preset.get("key") or "").strip()
                label = str(preset.get("label") or key).strip()
                cases = preset.get("cases")
                if not key or not isinstance(cases, list) or not cases:
                    continue
                first_case = cases[0]
                if not isinstance(first_case, dict):
                    continue
                body = first_case.get("__body")
                if not isinstance(body, dict):
                    continue
                examples[key] = {
                    "summary": label,
                    "value": body,
                }
            if examples:
                media.pop("example", None)
                media["examples"] = examples
        else:
            media.pop("examples", None)


def _apply_extension_to_response_body(op: Dict[str, Any], extension: Dict[str, Any]) -> None:
    responses = op.get("responses")
    if not isinstance(responses, dict):
        return
    response_200 = responses.get("200")
    if not isinstance(response_200, dict):
        return
    content = response_200.get("content")
    if not isinstance(content, dict):
        return
    app_json = content.get("application/json")
    if not isinstance(app_json, dict):
        return

    response_examples = extension.get("response_examples")
    if isinstance(response_examples, list) and response_examples:
        examples: Dict[str, Any] = {}
        for item in response_examples:
            if not isinstance(item, dict):
                continue
            key = str(item.get("key") or "").strip()
            value = item.get("value")
            if not key or value is None:
                continue
            example: Dict[str, Any] = {
                "summary": str(item.get("summary") or key).strip(),
                "value": value,
            }
            description = str(item.get("description") or "").strip()
            if description:
                example["description"] = description
            examples[key] = example
        if examples:
            app_json.pop("example", None)
            app_json["examples"] = examples

    schema = app_json.get("schema")
    if not isinstance(schema, dict):
        return
    props = schema.get("properties")
    if not isinstance(props, dict):
        return

    def apply_description_path(target_schema: Dict[str, Any], path_parts: List[str], desc: str) -> None:
        if not path_parts:
            return
        current = target_schema
        for idx, part in enumerate(path_parts):
            if not isinstance(current, dict):
                return
            is_last = idx == len(path_parts) - 1
            if part == "[]":
                items = current.get("items")
                if not isinstance(items, dict):
                    items = {"type": "object", "properties": {}}
                    current["items"] = items
                current = items
                continue
            nested = current.get("properties")
            if not isinstance(nested, dict):
                nested = {}
                current["type"] = "object"
                current["properties"] = nested
            node = nested.get(part)
            if not isinstance(node, dict):
                node = {"type": "string"}
                nested[part] = node
            if is_last:
                if desc:
                    node["description"] = desc
                return
            current = node

    field_docs = extension.get("response_field_docs")
    if isinstance(field_docs, dict):
        for name, desc in field_docs.items():
            key = str(name).strip()
            if not key or not str(desc).strip():
                continue
            if "." in key:
                normalized_parts = [part for part in key.replace("[]", ".[]").split(".") if part]
                apply_description_path(schema, normalized_parts, str(desc).strip())
                continue
            props.setdefault(key, {"type": "string"})
            if isinstance(props.get(key), dict):
                props[key]["description"] = str(desc).strip()

    status_prop = props.get("status")
    status_enums = extension.get("status_enums")
    if isinstance(status_prop, dict) and isinstance(status_enums, list) and status_enums:
        status_prop["enum"] = [str(x).strip() for x in status_enums if str(x).strip()]


def _enhance_public_operation_from_extension(path_item: Dict[str, Any], method: str) -> None:
    op = path_item.get(method)
    if not isinstance(op, dict):
        return
    extension = op.get("_interface_extension_private")
    if not isinstance(extension, dict) or not extension:
        return

    public_desc = _extension_public_description(extension)
    if public_desc:
        if extension.get("replace_description"):
            op["description"] = _format_json_code_fences(public_desc)
        else:
            base_desc = str(op.get("description") or "").strip()
            if public_desc not in base_desc:
                op["description"] = _format_json_code_fences((base_desc + "\n\n" + public_desc).strip())
    _apply_extension_to_request_body(op, extension)
    _apply_extension_to_response_body(op, extension)


def _enhance_dalle_image_paths(paths: Dict[str, Any]) -> None:
    generations = paths.get("/v1/images/generations")
    if isinstance(generations, dict) and isinstance(generations.get("post"), dict):
        post = generations["post"]
        post["summary"] = "\u751f\u6210\u56fe\u50cf\uff08OpenAI Dall-E\u517c\u5bb9\uff09"
        post["description"] = "OpenAI Dall-E\u683c\u5f0f\u56fe\u7247\u751f\u6210\u63a5\u53e3\u3002"
        post["operationId"] = "createImageGeneration"
        post["tags"] = [OPENAI_DALLE_IMAGE_TAG]
        post["requestBody"] = {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "model": {"type": "string", "description": "\u6a21\u578b\u540d\u79f0", "example": "dall-e-3"},
                            "prompt": {"type": "string", "description": "\u751f\u56fe\u63d0\u793a\u8bcd"},
                            "n": {"type": "integer", "description": "\u751f\u6210\u6570\u91cf", "default": 1},
                            "size": {
                                "type": "string",
                                "description": "\u56fe\u50cf\u5c3a\u5bf8",
                                "enum": ["1024x1024", "1024x1792", "1792x1024"],
                            },
                            "quality": {"type": "string", "description": "\u751f\u56fe\u8d28\u91cf", "enum": ["standard", "hd"]},
                            "style": {"type": "string", "description": "\u98ce\u683c", "enum": ["vivid", "natural"]},
                            "response_format": {"type": "string", "description": "\u8fd4\u56de\u683c\u5f0f", "enum": ["url", "b64_json"]},
                            "user": {"type": "string", "description": "\u7528\u6237\u6807\u8bc6"},
                        },
                        "required": ["model", "prompt"],
                    },
                    "example": {
                        "model": "dall-e-3",
                        "prompt": "A cute baby sea otter",
                        "n": 1,
                        "size": "1024x1024",
                    },
                }
            },
        }

    edits = paths.get("/v1/images/edits")
    if isinstance(edits, dict) and isinstance(edits.get("post"), dict):
        post = edits["post"]
        post["summary"] = "\u7f16\u8f91\u56fe\u50cf\uff08OpenAI Dall-E\u517c\u5bb9\uff09"
        post["description"] = "OpenAI Dall-E\u683c\u5f0f\u56fe\u7247\u7f16\u8f91\u63a5\u53e3\u3002"
        post["operationId"] = "createImageEdit"
        post["tags"] = [OPENAI_DALLE_IMAGE_TAG]
        post["requestBody"] = {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "model": {"type": "string", "example": "dall-e-2"},
                            "image": {"type": "string", "format": "binary", "description": "\u9700\u7f16\u8f91\u7684\u56fe\u7247"},
                            "mask": {"type": "string", "format": "binary", "description": "\u53ef\u9009\u906e\u7f69\u56fe"},
                            "prompt": {"type": "string", "description": "\u7f16\u8f91\u63d0\u793a\u8bcd"},
                            "n": {"type": "integer", "default": 1},
                            "size": {"type": "string", "enum": ["256x256", "512x512", "1024x1024"]},
                            "response_format": {"type": "string", "enum": ["url", "b64_json"]},
                            "user": {"type": "string"},
                        },
                        "required": ["model", "image", "prompt"],
                    }
                }
            },
        }


def _is_public_path(path: str) -> bool:
    if path in PUBLIC_EXACT_PATHS:
        return True
    if not any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES):
        return False
    if any(path.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
        return False
    if path in EXCLUDED_EXACT_PATHS:
        return False
    return True


def _contains_qwen_api(path: str, path_item: Dict[str, Any]) -> bool:
    # Keep OpenAI Dall-E compatible image endpoints even if upstream text contains qwen model names.
    if path.startswith("/v1/images"):
        return False
    try:
        text = json.dumps(path_item, ensure_ascii=False)
    except Exception:
        return False
    return bool(QWEN_PATTERN.search(text))


def _normalize_tags(tags: List[Dict[str, Any]], used: set[str]) -> List[Dict[str, Any]]:
    # Only keep tags that are actually used in paths, and sort them globally.
    # Since '图' (\u56fe) < '视' (\u89c6), image categories naturally come before video categories.
    out_tags: List[Dict[str, Any]] = []
    for name in sorted(used):
        out_tags.append({"name": name})
    return out_tags


def _is_valid_security_scheme(scheme: Dict[str, Any]) -> bool:
    t = str(scheme.get("type") or "").strip()
    if t == "http":
        return bool(scheme.get("scheme"))
    if t == "apiKey":
        return bool(scheme.get("name")) and bool(scheme.get("in"))
    if t == "oauth2":
        return isinstance(scheme.get("flows"), dict) and bool(scheme.get("flows"))
    if t == "openIdConnect":
        return bool(scheme.get("openIdConnectUrl"))
    if t == "mutualTLS":
        return True
    return False


def _sanitize_security_schemes(components: Dict[str, Any]) -> set[str]:
    schemes = components.get("securitySchemes")
    if not isinstance(schemes, dict):
        components["securitySchemes"] = {}
        return set()

    sanitized: Dict[str, Any] = {}
    for name, value in schemes.items():
        if isinstance(value, dict) and _is_valid_security_scheme(value):
            sanitized[name] = value
    components["securitySchemes"] = sanitized
    return set(sanitized.keys())


def _sanitize_security_reqs(reqs: Any, valid_schemes: set[str]) -> List[Dict[str, Any]]:
    if not isinstance(reqs, list):
        return []
    out: List[Dict[str, Any]] = []
    for req in reqs:
        if not isinstance(req, dict):
            continue
        filtered: Dict[str, Any] = {}
        for key, val in req.items():
            if key in valid_schemes:
                filtered[key] = val if isinstance(val, list) else []
        if filtered:
            out.append(filtered)
    return out


def _load_demo(demo_path: Optional[Path], fallback_globs: Sequence[str]) -> Dict[str, str]:
    path = demo_path
    if not path or not path.exists():
        base_dir = path.parent if path and path.parent.exists() else Path("tmp")
        matched: List[Path] = []
        for pattern in fallback_globs:
            matched.extend(sorted(base_dir.glob(pattern)))
        path = matched[0] if matched else None
    if not path or not path.exists():
        return {}

    text = path.read_text(encoding="utf-8", errors="ignore")

    model_match = re.search(r'"model"\s*:\s*"([^"]+)"', text)
    prompt_match = re.search(r'"text"\s*:\s*"([^"]+)"', text)

    result: Dict[str, str] = {}
    if model_match:
        result["model"] = model_match.group(1).strip()
    if prompt_match:
        result["prompt"] = prompt_match.group(1).strip()
    return result


def _ensure_tag_after(tags: List[Dict[str, Any]], new_tag: str, after_tag: str) -> None:
    names = [t.get("name") for t in tags if isinstance(t, dict)]
    if new_tag in names:
        if after_tag in names:
            idx_new = names.index(new_tag)
            idx_after = names.index(after_tag)
            if idx_new < idx_after:
                item = tags.pop(idx_new)
                # re-index after pop
                names = [t.get("name") for t in tags if isinstance(t, dict)]
                idx_after = names.index(after_tag)
                tags.insert(idx_after + 1, item)
        return
    
    insert_at = None
    for i, item in enumerate(tags):
        if isinstance(item, dict) and item.get("name") == after_tag:
            insert_at = i + 1
            break
    if insert_at is None:
        tags.append({"name": new_tag})
    else:
        tags.insert(insert_at, {"name": new_tag})


def _ensure_tag_before(tags: List[Dict[str, Any]], new_tag: str, before_tag: str) -> None:
    names = [t.get("name") for t in tags if isinstance(t, dict)]
    if new_tag in names:
        if before_tag in names:
            idx_new = names.index(new_tag)
            idx_before = names.index(before_tag)
            if idx_new > idx_before:
                item = tags.pop(idx_new)
                # re-index after pop
                names = [t.get("name") for t in tags if isinstance(t, dict)]
                idx_before = names.index(before_tag)
                tags.insert(idx_before, item)
        return
    
    insert_at = None
    for i, item in enumerate(tags):
        if isinstance(item, dict) and item.get("name") == before_tag:
            insert_at = i
            break
    if insert_at is None:
        tags.append({"name": new_tag})
    else:
        tags.insert(insert_at, {"name": new_tag})


def _inject_independent_video_mode(
    out: Dict[str, Any],
    tag_name: str,
    task_path: str,
    create_summary: str,
    query_summary: str,
    common_desc: str,
    model_example: str,
    prompt_example: str,
    full_example: Optional[Dict[str, Any]] = None,
    request_schema_override: Optional[Dict[str, Any]] = None,
    query_schema_override: Optional[Dict[str, Any]] = None,
    query_params_override: Optional[List[Dict[str, Any]]] = None,
    query_url_override: Optional[str] = None,
    model_enum: Optional[List[str]] = None,
) -> None:
    paths = out.get("paths") or {}
    if not isinstance(paths, dict):
        return

    tags = out.get("tags")
    if not isinstance(tags, list):
        tags = []
    out["tags"] = tags

    req_example = full_example or {
        "model": model_example,
        "content": [{"type": "text", "text": prompt_example}],
    }

    model_schema: Dict[str, Any] = {"type": "string", "example": model_example}
    if isinstance(model_enum, list) and model_enum:
        normalized = [str(x).strip() for x in model_enum if str(x).strip()]
        if normalized:
            model_schema["enum"] = normalized

    base_request_schema = {
        "type": "object",
        "required": ["model", "prompt"],
        "properties": {
            "model": model_schema,
            "prompt": {"type": "string", "example": prompt_example},
            "content": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["type"],
                    "properties": {
                        "type": {"type": "string", "enum": ["text", "image_url", "video_url", "audio_url"], "example": "text"},
                        "text": {"type": "string", "example": prompt_example},
                        "image_url": {"type": "string", "example": "https://example.com/image.jpg"},
                        "video_url": {"type": "string", "example": "https://example.com/video.mp4"},
                        "audio_url": {"type": "string", "example": "https://example.com/audio.mp3"},
                        "role": {"type": "string", "example": "material"},
                        "name": {"type": "string", "example": "素材1"},
                    },
                },
            },
            "function_mode": {"type": "string"},
        },
    }

    paths[task_path] = {
        "post": {
            "summary": create_summary,
            "description": common_desc,
            "operationId": f"create_{re.sub(r'[^a-z0-9]+', '_', tag_name.lower())}_task",
            "tags": [tag_name],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": request_schema_override or base_request_schema,
                        "example": req_example,
                    }
                },
            },
            "responses": {
                "200": {
                    "description": "\u4efb\u52a1\u521b\u5efa\u6210\u529f",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["id"],
                                "properties": {"id": {"type": "string", "example": "task_xxx"}},
                            }
                        }
                    },
                }
            },
            "security": [{"BearerAuth": []}],
        }
    }

    query_path = query_url_override or task_path
    if query_params_override is not None:
        query_params = query_params_override
    elif "{task_id}" in query_path:
        query_params = [
            {
                "name": "task_id",
                "in": "path",
                "required": True,
                "schema": {"type": "string"},
                "description": "\u4efb\u52a1 ID\uff0c\u6765\u81ea\u521b\u5efa\u4efb\u52a1\u8fd4\u56de\u7684 `id`\u3002",
            }
        ]
    else:
        query_params = [
            {
                "name": "filter.task_ids",
                "in": "query",
                "required": True,
                "schema": {"type": "string"},
                "description": "\u4efb\u52a1 ID\uff0c\u6765\u81ea\u521b\u5efa\u4efb\u52a1\u8fd4\u56de\u7684 `id`\u3002",
            }
        ]
    query_schema = query_schema_override or {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "status": {
                            "type": "string",
                            "enum": ["queued", "running", "succeeded", "failed"],
                        },
                        "content": {
                            "type": "object",
                            "properties": {
                                "video_url": {"type": "string", "format": "uri"},
                            },
                        },
                    },
                },
            }
        },
    }

    paths[query_path] = paths.get(query_path) or {}
    paths[query_path]["get"] = {
        "summary": query_summary,
        "description": common_desc,
        "operationId": f"query_{re.sub(r'[^a-z0-9]+', '_', tag_name.lower())}_task",
        "tags": [tag_name],
        "parameters": query_params,
        "responses": {
            "200": {
                "description": "\u67e5\u8be2\u6210\u529f",
                "content": {
                    "application/json": {
                        "schema": query_schema
                    }
                },
            }
        },
        "security": [{"BearerAuth": []}],
    }


def _augment_vendor_video_modes(out: Dict[str, Any], seedance_demo: Dict[str, str], veo3_demo: Dict[str, str]) -> None:
    tags = out.get("tags")
    if not isinstance(tags, list):
        tags = []
        out["tags"] = tags
    paths = out.get("paths")
    if not isinstance(paths, dict):
        paths = {}
        out["paths"] = paths

    # Global sort to establish dictionary order baseline.
    tags.sort(key=lambda x: str(x.get("name") or ""))

    # Precise relative ordering.
    _ensure_tag_before(tags, GEMINI_IMAGE_TAG, OPENAI_DALLE_IMAGE_TAG)
    _ensure_tag_after(tags, HAPPYHORSE_VIDEO_TAG, SORA_VIDEO_TAG)
    _ensure_tag_after(tags, VIDU_VIDEO_TAG, HAPPYHORSE_VIDEO_TAG)
    _ensure_tag_after(tags, SEEDANCE_VIDEO_TAG, SORA_VIDEO_TAG)
    _ensure_tag_after(tags, SEEDANCE_VIDEO_TAG, VIDU_VIDEO_TAG)
    _ensure_tag_after(tags, VEO3_VIDEO_TAG, SEEDANCE_VIDEO_TAG)

    happyhorse_models = [*SUPPORTED_HAPPYHORSE_MODELS, *SUPPORTED_WAN_MODELS, *HAPPYWAN_MODELS]
    happyhorse_desc = (
        "HappyHorse、Wan 与 HappyWan 视频生成接口，公开路径遵循 DashScope 官方协议。\n\n"
        "HappyHorse 支持 `happyhorse-1.0`、`happyhorse-1.0-i2v`、"
        "`happyhorse-1.0-t2v`、`happyhorse-1.0-r2v`、`happyhorse-1.0-video-edit`；"
        "Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`。"
        "其中 `happyhorse-1.0` 是聚合模型，需要通过 `mode` 区分 `t2v`、`i2v`、`r2v`、`video_edit`。"
        "Wan 三个模型分别固定 720P、480P、1080P，支持 2～30 秒及最多 10 图、5 视频、5 音频参考。"
        "\n\n"
        "公开接口保持官方端点格式；渠道专用前缀仅用于网关请求特定上游渠道时内部拼接。"
        "客户端不需要显式传 `X-DashScope-Async`，由网关或官方渠道适配层处理。"
    )
    happyhorse_request_schema = {
        "type": "object",
        "required": ["model", "input"],
        "properties": {
            "model": {"type": "string", "enum": happyhorse_models, "example": "happyhorse-1.0-t2v"},
            "mode": {"type": "string", "enum": ["t2v", "i2v", "r2v", "video_edit"], "description": "仅聚合模型 `happyhorse-1.0` 需要传。"},
            "input": {
                "type": "object",
                "required": ["prompt"],
                "properties": {
                    "prompt": {"type": "string", "example": "A white horse running through a neon city street, cinematic"},
                    "media": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["type", "url"],
                            "properties": {
                                "type": {
                                    "type": "string",
                                    "enum": [
                                        "first_frame",
                                        "last_frame",
                                        "reference_image",
                                        "reference_video",
                                        "reference_audio",
                                        "video",
                                        "audio",
                                    ],
                                },
                                "url": {"type": "string", "format": "uri"},
                            },
                        },
                    },
                },
            },
            "parameters": {
                "type": "object",
                "properties": {
                    "resolution": {
                        "type": "string",
                        "enum": ["480P", "720P", "1080P"],
                        "example": "720P",
                    },
                    "ratio": {"type": "string", "example": "16:9"},
                    "duration": {"type": "integer", "example": 5},
                    "watermark": {"type": "boolean"},
                    "seed": {"type": "integer"},
                },
            },
        },
    }
    happyhorse_full_example = {
        "model": "happyhorse-1.0-t2v",
        "input": {"prompt": "A white horse running through a neon city street, cinematic"},
        "parameters": {"resolution": "720P", "ratio": "16:9", "duration": 5},
    }
    happyhorse_query_schema = {
        "type": "object",
        "properties": {
            "output": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "string"},
                    "task_status": {"type": "string", "enum": ["PENDING", "RUNNING", "SUCCEEDED", "FAILED", "UNKNOWN"]},
                    "submit_time": {"type": "string"},
                    "scheduled_time": {"type": "string"},
                    "end_time": {"type": "string"},
                    "video_url": {"type": "string", "format": "uri"},
                    "code": {"type": "string"},
                    "message": {"type": "string"},
                },
            },
            "usage": {
                "type": "object",
                "properties": {
                    "duration": {"type": "integer", "description": "生成时长，单位秒。"},
                    "SR": {"type": "integer", "description": "输出分辨率档位。"},
                    "video_count": {"type": "integer"},
                },
            },
            "request_id": {"type": "string"},
        },
    }

    _inject_independent_video_mode(
        out=out,
        tag_name=HAPPYHORSE_VIDEO_TAG,
        task_path="/api/v1/services/aigc/video-generation/video-synthesis",
        create_summary="创建视频(HappyHorse与Wan)",
        query_summary="查询任务(HappyHorse与Wan)",
        common_desc=happyhorse_desc + "\n\n" + HAPPYWAN_DESCRIPTION,
        model_example="happyhorse-1.0-t2v",
        prompt_example="A white horse running through a neon city street, cinematic",
        full_example=happyhorse_full_example,
        request_schema_override=happyhorse_request_schema,
        query_schema_override=happyhorse_query_schema,
        query_url_override="/api/v1/tasks/{task_id}",
        model_enum=happyhorse_models,
    )

    vidu_models = list(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["vidu"])
    vidu_default_model = vidu_models[0] if vidu_models else "viduq3-turbo"
    vidu_desc = (
        "Vidu 官方视频生成接口，公开路径遵循 Vidu 官方协议。\n\n"
        "`viduq3-turbo`、`viduq2`、`vidu2.0` 按各自能力支持文生、图生、首尾帧或参考生视频，"
        "也可通过 `/v1/videos` Sora 兼容格式接入。\n\n" + VIDU_Q4_DESCRIPTION
    )
    vidu_common_properties: Dict[str, Any] = {
        "model": {"type": "string", "enum": vidu_models or [vidu_default_model], "example": vidu_default_model},
        "prompt": {"type": "string", "example": "A cinematic product ad with smooth camera motion"},
        "images": {
            "type": "array",
            "items": {"type": "string", "format": "uri"},
            "example": ["https://example.com/input.jpg"],
        },
        "videos": {
            "type": "array",
            "items": {"type": "string", "format": "uri"},
        },
        "subjects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "images": {"type": "array", "items": {"type": "string", "format": "uri"}},
                    "videos": {"type": "array", "items": {"type": "string", "format": "uri"}},
                    "voice_id": {"type": "string"},
                    "server_id": {"type": "string"},
                },
            },
        },
        "auto_subjects": {"type": "boolean"},
        "duration": {"type": "integer", "example": 5},
        "resolution": {"type": "string", "enum": ["540p", "720p", "1080p"], "example": "720p"},
        "aspect_ratio": {"type": "string", "enum": ["16:9", "9:16", "4:3", "3:4", "1:1"], "example": "16:9"},
        "seed": {"type": "integer"},
        "movement_amplitude": {"type": "string", "enum": ["auto", "small", "medium", "large"], "example": "auto"},
        "audio": {"type": "boolean"},
        "audio_urls": {"type": "array", "items": {"type": "string", "format": "uri"}, "maxItems": 3,
                       "description": "Vidu Q4 参考音频 URL，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"},
        "audio_type": {"type": "string", "enum": ["all", "speech_only", "sound_effect_only"]},
        "voice_id": {"type": "string"},
        "is_rec": {"type": "boolean"},
        "bgm": {"type": "boolean"},
        "payload": {"type": "string"},
        "off_peak": {"type": "boolean"},
        "watermark": {"type": "boolean"},
        "wm_position": {"type": "integer", "enum": [1, 2, 3, 4]},
        "wm_url": {"type": "string", "format": "uri"},
        "callback_url": {"type": "string", "format": "uri"},
    }

    def vidu_request_schema(required: List[str], image_count: Optional[int] = None, q4_supported: bool = False) -> Dict[str, Any]:
        props = copy.deepcopy(vidu_common_properties)
        if not q4_supported:
            props["model"]["enum"] = [model for model in vidu_models if model not in VIDU_Q4_MODELS]
        if image_count is not None:
            props["images"]["minItems"] = image_count
            props["images"]["maxItems"] = image_count
        return {"type": "object", "required": required, "properties": props}

    vidu_create_response_schema = {
        "type": "object",
        "required": ["task_id", "state"],
        "properties": {
            "task_id": {"type": "string", "description": "任务 ID，用于查询任务。"},
            "state": {"type": "string", "enum": ["created", "queueing", "processing", "success", "failed"]},
            "model": {"type": "string"},
            "prompt": {"type": "string"},
            "images": {"type": "array", "items": {"type": "string"}},
            "duration": {"type": "integer"},
            "resolution": {"type": "string"},
            "created_at": {"type": "string"},
        },
    }
    vidu_query_schema = {
        "type": "object",
        "properties": {
            "id": {"type": "string", "description": "任务 ID。"},
            "state": {"type": "string", "enum": ["created", "queueing", "processing", "success", "failed"]},
            "err_code": {"type": "string"},
            "payload": {"type": "string"},
            "creations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "url": {"type": "string", "format": "uri"},
                        "cover_url": {"type": "string", "format": "uri"},
                        "watermarked_url": {"type": "string", "format": "uri"},
                    },
                },
            },
        },
    }

    def set_vidu_create_path(
        path: str,
        summary: str,
        operation_id: str,
        schema: Dict[str, Any],
        example: Dict[str, Any],
    ) -> None:
        paths[path] = {
            "post": {
                "summary": summary,
                "description": vidu_desc,
                "operationId": operation_id,
                "tags": [VIDU_VIDEO_TAG],
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": schema,
                            "example": example,
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "任务创建成功",
                        "content": {"application/json": {"schema": vidu_create_response_schema}},
                    }
                },
                "security": [{"BearerAuth": []}],
            }
        }

    set_vidu_create_path(
        "/ent/v2/text2video",
        "创建文生视频(Vidu)",
        "createViduTextVideo",
        vidu_request_schema(["model", "prompt"]),
        {"model": vidu_default_model, "prompt": "A cinematic product ad with smooth camera motion", "duration": 5, "resolution": "720p", "aspect_ratio": "16:9"},
    )
    set_vidu_create_path(
        "/ent/v2/img2video",
        "创建图生视频(Vidu)",
        "createViduImageVideo",
        vidu_request_schema(["model", "images"], image_count=1, q4_supported=True),
        {"model": vidu_default_model, "images": ["https://example.com/product.jpg"], "prompt": "The product rotates slowly under studio light", "duration": 5, "resolution": "720p"},
    )
    set_vidu_create_path(
        "/ent/v2/start-end2video",
        "创建首尾帧视频(Vidu)",
        "createViduStartEndVideo",
        vidu_request_schema(["model", "images"], image_count=2),
        {"model": vidu_default_model, "images": ["https://example.com/start.jpg", "https://example.com/end.jpg"], "prompt": "A smooth camera move from first frame to final frame", "duration": 5, "resolution": "720p"},
    )
    set_vidu_create_path(
        "/ent/v2/reference2video",
        "创建参考生视频(Vidu)",
        "createViduReferenceVideo",
        vidu_request_schema(["model", "prompt", "images"], q4_supported=True),
        {"model": vidu_default_model, "images": ["https://example.com/ref-1.jpg", "https://example.com/ref-2.jpg", "https://example.com/ref-3.jpg"], "prompt": "Keep the same character and product style in a cinematic shot", "duration": 5, "resolution": "720p", "aspect_ratio": "16:9"},
    )
    paths["/ent/v2/tasks/{task_id}/creations"] = {
        "get": {
            "summary": "查询任务(Vidu)",
            "description": vidu_desc,
            "operationId": "queryViduTaskCreations",
            "tags": [VIDU_VIDEO_TAG],
            "parameters": [
                {
                    "name": "task_id",
                    "in": "path",
                    "required": True,
                    "schema": {"type": "string"},
                    "description": "任务 ID，来自创建任务返回的 `task_id`。",
                }
            ],
            "responses": {
                "200": {
                    "description": "查询成功",
                    "content": {"application/json": {"schema": vidu_query_schema}},
                }
            },
            "security": [{"BearerAuth": []}],
        }
    }

    seedance_model = seedance_demo.get("model") or "doubao-seedance-2-0-260128"
    seedance_models = list(SUPPORTED_SEEDANCE_MODELS) + [
        model for model in SUPPORTED_GEMINI_OMNI_MODELS if model not in SUPPORTED_SEEDANCE_MODELS
    ]
    for model in [
        *SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("kling", []),
        *SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("magi", []),
        *SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("happywan", []),
        *SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("minimax", []),
        *SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get("hailuo", []),
        *VIDU_Q4_MODELS,
    ]:
        if model not in seedance_models:
            seedance_models.append(model)
    if seedance_model not in seedance_models:
        seedance_model = seedance_models[0]
    seedance_prompt = seedance_demo.get("prompt") or "@角色A 在咖啡馆和 @角色B 聊天，@背景视频 作为场景，配上 @背景音乐 --ratio 16:9 --dur 10"
    seedance_desc = (
        "标准视频生成接口。支持 content 数组（混排文本与多媒体素材）和 OpenAI Sora 兼容格式。\n\n"
        "**主要参数说明**：\n"
        "- **model**: 模型名称，默认 doubao-seedance-2-0-fast-260128\n"
        "- **content**: 火山方舟内容数组，项类型支持 text、image_url、video_url、audio_url；媒体项推荐使用 `{ \"url\": \"...\" }` 对象写法，并可传 `role` 与 `name`\n"
        "- **function_mode**: 指定功能模式（不指定则自动推断）\n"
        "- **channel**: 渠道分组，默认 official\n\n"
        "**文本项 (text) 指令支持**：\n"
        "支持在提示词中嵌入特殊指令：--ratio (宽高比), --dur (时长), --fps (帧率), --res (分辨率)。\n\n"
        "**素材引用逻辑**：\n"
        "1. 在 content 中定义素材项并指定 **name**。\n"
        "2. 在文本项中使用 **@名称** 进行引用（例如：@角色A 在咖啡馆...）。\n"
        "3. 图片、视频、音频项可通过 **role** 标识用途，例如 reference_image、reference_video、reference_audio。"
        "\n\n"
        f"`{GEMINI_OMNI_MODEL}` 也可通过本任务接口调用：`mode=t2v` 用于文生视频，`mode=r2v` 用于参考图/参考素材生成，"
        "`mode=edit` 用于视频编辑；`duration` 或 `seconds` 会自动匹配到 4 / 6 / 8 / 10 秒档。"
        "\n\n"
        "`minimax-h3` 与 `hailuo-2.3` 也可通过本任务接口调用：`minimax-h3` 支持文生视频、图片参考和音频参考，"
        "`hailuo-2.3` 需要首帧图片；推荐使用 `content` 混排文本与素材，或使用 `image_urls`、`audio_urls` 等兼容字段。"
    )

    seedance_desc += (
        "\n\n`kling-4.0` 与 `kling-4.0-1080p` 也可通过本接口提交："
        "直接使用标准 `content` 与顶层 `duration/resolution/ratio/mode`，"
        "无需额外 `contents/settings/options`；查询使用相同任务路径。"
    )

    seedance_full_example = {
        "model": "doubao-seedance-2-0-260128",
        "prompt": "测试文字",
        "content": [
            {
                "type": "text",
                "text": "测试文字",
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/9979f1a754b3571d5e8bdcc397eedf53.png"
                },
                "role": "reference_image",
                "name": "1",
            },
            {
                "type": "video_url",
                "video_url": {
                    "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/1979f1a754b3571d5e8bdcc397eedf53.mp4"
                },
                "role": "reference_video",
                "name": "2",
            },
            {
                "type": "audio_url",
                "audio_url": {
                    "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/3979f1a754b3571d5e8bdcc397eedf53.mp3"
                },
                "role": "reference_audio",
                "name": "3",
            },
        ],
    }
    seedance_model_schema = {
        "type": "string",
        "example": seedance_model,
        "enum": seedance_models,
        "description": "模型名称。可传 Seedance、Kling 4.0、`gemini-omni`、`minimax-h3` 或 `hailuo-2.3` 对外模型。",
    }

    # Ark Seedance single-task query path and schema
    ark_query_params = [
        {"name": "task_id", "in": "path", "required": True, "schema": {"type": "string"}, "description": "Task ID"},
    ]
    ark_query_schema = {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "model": {"type": "string"},
            "status": {"type": "string", "enum": ["queued", "running", "succeeded", "failed", "cancelled", "expired"]},
            "error": {
                "type": "object",
                "nullable": True,
                "properties": {"code": {"type": "string"}, "message": {"type": "string"}}
            },
            "created_at": {"type": "integer"},
            "updated_at": {"type": "integer"},
            "content": {
                "type": "object",
                "properties": {
                    "video_url": {"type": "string"},
                    "last_frame_url": {"type": "string"}
                }
            },
            "usage": {
                "type": "object",
                "properties": {
                    "completion_tokens": {"type": "integer"},
                    "total_tokens": {"type": "integer"}
                }
            }
        }
    }
    seedance_request_schema = {
        "type": "object",
        "required": ["model"],
        "properties": {
            "model": seedance_model_schema,
            "prompt": {"type": "string", "description": "视频描述；与 content 中的非空 text 项至少提供一项。", "example": "参考素材生成一段剧情短视频"},
            "content": {
                "type": "array",
                "description": "火山方舟 content 数组，按顺序混排文本与素材项。文本项使用 type=text；媒体项使用 image_url/video_url/audio_url 对象并在其中放 url，可配合 role/name 描述素材用途和引用名称。",
                "items": {
                    "type": "object",
                    "required": ["type"],
                    "properties": {
                        "type": {"type": "string", "enum": ["text", "image_url", "video_url", "audio_url"], "description": "内容项类型。"},
                        "text": {"type": "string", "description": "文本内容，仅 type=text 时使用。"},
                        "image_url": {"oneOf": [{"type": "string"}, {"type": "object", "properties": {"url": {"type": "string"}}}], "description": "图片 URL，推荐对象写法：`{\"url\":\"https://...\"}`。"},
                        "video_url": {"oneOf": [{"type": "string"}, {"type": "object", "properties": {"url": {"type": "string"}}}], "description": "视频 URL，推荐对象写法：`{\"url\":\"https://...\"}`。"},
                        "audio_url": {"oneOf": [{"type": "string"}, {"type": "object", "properties": {"url": {"type": "string"}}}], "description": "音频 URL，推荐对象写法：`{\"url\":\"https://...\"}`。"},
                        "role": {"type": "string", "description": "素材用途标识，常见值如 reference_image、reference_video、reference_audio。"},
                        "name": {"type": "string", "description": "素材名称，可供文本提示词引用或区分多个素材。"},
                    },
                },
            },
            "contents": {
                "type": "array",
                "description": "Kling 4.0 新版内容项；可用 prompt、reference_image、reference_video、first_frame、last_frame。",
                "items": {"type": "object"},
            },
            "settings": {
                "type": "object",
                "description": "Kling 4.0 参数 duration、resolution、aspect_ratio；输出音轨与输入参考音频分开，未公开的音频开关请省略。",
            },
            "options": {"type": "object", "description": "Kling 4.0 扩展选项。"},
            "function_mode": {"type": "string"},
            "mode": {"type": "string"},
            "image_url": {"type": "string"},
            "image_urls": {"type": "array", "items": {"type": "string"}},
            "input_reference": {"type": "string"},
            "end_image_url": {"type": "string"},
            "last_image_url": {"type": "string"},
            "video_urls": {"type": "array", "items": {"type": "string"}},
            "audio_urls": {"type": "array", "items": {"type": "string"}},
            "seconds": {"oneOf": [{"type": "number"}, {"type": "string"}]},
            "duration": {"oneOf": [{"type": "number"}, {"type": "string"}]},
            "aspect_ratio": {"type": "string"},
            "ratio": {"type": "string"},
            "size": {"type": "string"},
            "quality": {"type": "string"},
            "resolution": {"type": "string"},
            "fps": {"type": "number"},
            "generate_audio": {"type": "boolean"},
            "watermark": {"type": "boolean"},
        },
    }

    _inject_independent_video_mode(
        out=out,
        tag_name=SEEDANCE_VIDEO_TAG,
        task_path="/api/v3/contents/generations/tasks",
        create_summary="创建视频（Seedance）",
        query_summary="查询任务（Seedance）",
        common_desc=seedance_desc,
        model_example=seedance_model,
        prompt_example=seedance_prompt,
        full_example=seedance_full_example,
        request_schema_override=seedance_request_schema,
        query_params_override=ark_query_params,
        query_schema_override=ark_query_schema,
        query_url_override="/api/v3/contents/generations/tasks/{task_id}",
        model_enum=seedance_models,
    )

    veo3_model = veo3_demo.get("model") or "veo3.1-fast"
    veo3_models = list(SUPPORTED_VEO_MODELS)
    if veo3_model not in veo3_models:
        veo3_model = "veo3.1-fast" if "veo3.1-fast" in veo3_models else veo3_models[0]
    veo3_prompt = veo3_demo.get("prompt") or "A cinematic aerial shot of a modern city at sunrise"
    omni_veo_endpoint_note = (
        f"重点：`{GEMINI_OMNI_MODEL}` 模型支持的端点是 Sora兼容格式 `POST /v1/videos` "
        "或 Seedance格式 `POST /api/v3/contents/generations/tasks`；"
        "不支持本页 Google 原生 Veo `predictLongRunning` 端点。"
    )
    veo3_desc = (
        "该接口专题页用于说明 Omni 与 Veo 相关视频格式，以及当前网关对 Veo 原生格式的支持状态。"
        "\n\n"
        "当前 Veo 系列对外请使用 OpenAI Sora 兼容模式：`POST /v1/videos`。"
        "\n\n"
        "Google 原生模式路径预留为：`POST /v1beta/models/{model}:predictLongRunning`。"
        "当前网关尚未接通 Veo 原生任务分发链路，因此按原生 `instances/parameters` 请求体调用暂不支持。"
        "\n\n"
        + omni_veo_endpoint_note
    )
    veo3_request_schema = {
        "type": "object",
        "required": ["instances"],
        "properties": {
            "instances": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "properties": {
                        "prompt": {"type": "string", "example": veo3_prompt, "description": "生成提示词"},
                        "referenceImages": {
                            "type": "array",
                            "description": "可选。1~3 张参考图，使用 Google 原生 `inlineData` 或文件 URI 结构。",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "image": {
                                        "type": "object",
                                        "properties": {
                                            "inlineData": {
                                                "type": "object",
                                                "properties": {
                                                    "mimeType": {"type": "string", "example": "image/png"},
                                                    "data": {"type": "string", "example": "BASE64_IMAGE_DATA"},
                                                },
                                            }
                                        },
                                    },
                                    "referenceType": {"type": "string", "example": "asset"},
                                },
                            },
                        },
                    },
                },
            },
            "parameters": {
                "type": "object",
                "properties": {
                    "aspectRatio": {"type": "string", "enum": ["16:9", "1:1", "9:16"], "default": "16:9"},
                    "durationSeconds": {"type": "integer", "enum": [5, 6, 8, 10], "default": 5},
                    "resolution": {"type": "string", "example": "720p"},
                },
            },
        },
    }
    veo3_full_example = {
        "instances": [
            {
                "prompt": veo3_prompt,
                "referenceImages": [
                    {
                        "image": {"inlineData": {"mimeType": "image/png", "data": "BASE64_IMAGE_DATA"}},
                        "referenceType": "asset",
                    }
                ],
            }
        ],
        "parameters": {"aspectRatio": "16:9", "durationSeconds": 5, "resolution": "720p"},
    }

    paths[GEMINI_PREDICT_LONG_RUNNING_PATH] = {
        "post": {
            "summary": "创建视频（Omni与Veo格式）",
            "description": veo3_desc,
            "operationId": "create_veo3_google_native_task",
            "tags": [VEO3_VIDEO_TAG],
            "parameters": [
                {
                    "name": "model",
                    "in": "path",
                    "required": True,
                    "schema": {
                        "type": "string",
                        "example": veo3_model,
                        "enum": [
                            *veo3_models,
                        ],
                    },
                    "description": "Veo 模型名称。",
                }
            ],
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": veo3_request_schema,
                        "example": veo3_full_example,
                    }
                },
            },
            "responses": {
                "200": {
                    "description": "预留中的成功响应结构。当前仅作协议说明，不支持实际调用。",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["name"],
                                "properties": {
                                    "name": {
                                        "type": "string",
                                        "example": "models/veo3.1-fast/operations/abc123",
                                        "description": "operation name，用于后续状态查询。",
                                    }
                                },
                            }
                        }
                    },
                }
            },
            "security": [{"BearerAuth": []}],
        }
    }

    paths[GEMINI_OPERATION_QUERY_PATH] = {
        "get": {
            "summary": "查询任务（Omni与Veo格式）",
            "description": (
                "该接口专题页用于说明 Omni 与 Veo 相关查询格式，以及 Veo 原生查询协议的预留状态。"
                "\n\n"
                "当前 Veo 系列请改用 `/v1/videos` 统一接口进行创建与查询。"
                "\n\n"
                "下述 `operation_name` 查询结构仅作为预留协议说明保留，暂不支持实际调用。"
                "\n\n"
                + omni_veo_endpoint_note
            ),
            "operationId": "query_veo3_google_native_task",
            "tags": [VEO3_VIDEO_TAG],
            "parameters": [
                {
                    "name": "operation_name",
                    "in": "path",
                    "required": True,
                    "schema": {
                        "type": "string",
                        "example": "models/veo3.1-fast/operations/abc123",
                    },
                    "description": "创建接口返回的完整 operation name。调用时需对 `/` 做 URL 编码。",
                }
            ],
            "responses": {
                "200": {
                    "description": "预留中的查询响应结构。当前仅作协议说明，不支持实际调用。",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["name", "done"],
                                "properties": {
                                    "name": {"type": "string", "description": "操作名称，与创建接口返回的 `name` 一致。"},
                                    "done": {"type": "boolean", "description": "任务是否完成。"},
                                    "response": {
                                        "type": "object",
                                        "description": "成功完成后的结果对象。",
                                        "properties": {
                                            "generatedVideos": {
                                                "type": "array",
                                                "items": {
                                                    "type": "object",
                                                    "properties": {
                                                        "video": {
                                                            "type": "object",
                                                            "properties": {
                                                                "uri": {
                                                                    "type": "string",
                                                                    "format": "uri",
                                                                    "description": "生成成功后的视频地址。",
                                                                }
                                                            },
                                                        }
                                                    },
                                                },
                                            }
                                        },
                                    },
                                    "error": {
                                        "type": "object",
                                        "description": "失败时的错误信息。",
                                        "properties": {"message": {"type": "string", "description": "错误描述。"}},
                                    },
                                },
                            },
                            "example": {
                                "name": "models/veo3.1-fast/operations/abc123",
                                "done": True,
                                "response": {
                                    "generatedVideos": [
                                        {"video": {"uri": "https://example.com/generated-video.mp4"}}
                                    ]
                                },
                            },
                        }
                    },
                }
            },
            "security": [{"BearerAuth": []}],
        }
    }



def _reorder_paths_for_api_ui(paths: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(paths, dict):
        return {}
    ordered_items = list(paths.items())
    path_keys = [k for k, _ in ordered_items]
    if GEMINI_GENERATE_CONTENT_PATH not in path_keys or OPENAI_IMAGE_GENERATIONS_PATH not in path_keys:
        return {k: v for k, v in ordered_items}

    idx_gemini = path_keys.index(GEMINI_GENERATE_CONTENT_PATH)
    idx_openai_image = path_keys.index(OPENAI_IMAGE_GENERATIONS_PATH)
    if idx_gemini < idx_openai_image:
        return {k: v for k, v in ordered_items}

    gemini_item = ordered_items.pop(idx_gemini)
    idx_openai_image = [k for k, _ in ordered_items].index(OPENAI_IMAGE_GENERATIONS_PATH)
    ordered_items.insert(idx_openai_image, gemini_item)
    return {k: v for k, v in ordered_items}


def _load_hm_alias_mapping_from_config(config_path: Path) -> Dict[str, str]:
    if not config_path.exists():
        return {}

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

    return alias_to_canonical


def _load_seedance_models_from_config(config_path: Path) -> List[str]:
    alias_to_canonical = _load_hm_alias_mapping_from_config(config_path)
    models = sorted({v for v in alias_to_canonical.values() if str(v).startswith("doubao-seedance-")})
    return models


def _replace_model_aliases(obj: Any, alias_to_canonical: Dict[str, str]) -> Any:
    if not alias_to_canonical:
        return obj
    if isinstance(obj, dict):
        return {k: _replace_model_aliases(v, alias_to_canonical) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_replace_model_aliases(v, alias_to_canonical) for v in obj]
    if isinstance(obj, str):
        updated = obj
        for alias, canonical in alias_to_canonical.items():
            if alias in updated:
                updated = updated.replace(alias, canonical)
        return updated
    return obj


def _scrub_public_upstream_mentions(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _scrub_public_upstream_mentions(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_scrub_public_upstream_mentions(v) for v in obj]
    if isinstance(obj, str):
        text = obj.replace("LITELLM_API_KEY", "YOUR_API_KEY")
        text = PUBLIC_UPSTREAM_NAME_PATTERN.sub("", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
    return obj


def _json_request_body(schema: Dict[str, Any], example: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "required": True,
        "content": {
            "application/json": {
                "schema": schema,
                "example": example,
            }
        },
    }


def _json_ok_response(schema: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "description": "OK",
        "content": {
            "application/json": {
                "schema": schema or {"type": "object"},
            }
        },
    }


def _task_response_schema() -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "code": {"type": "string", "example": "success"},
            "message": {"type": "string"},
            "data": {"type": "object"},
        },
    }


def _openai_response_schema() -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "id": {"type": "string", "example": "resp_xxx"},
            "object": {"type": "string", "example": "response"},
            "created_at": {"type": "integer"},
            "status": {"type": "string", "example": "in_progress"},
            "model": {"type": "string"},
            "output": {"type": "array", "items": {"type": "object"}},
            "metadata": {"type": "object"},
            "error": {"type": "object", "nullable": True},
        },
    }


def _add_synthetic_public_paths(paths: Dict[str, Any]) -> None:
    if not isinstance(paths, dict):
        return

    paths.setdefault(
        "/v1/responses/{response_id}",
        {
            "get": {
                "summary": "\u67e5\u8be2\u54cd\u5e94 (OpenAI Responses API)",
                "description": "OpenAI Responses API \u5f02\u6b65\u4efb\u52a1\u67e5\u8be2\u63a5\u53e3\u3002`response_id` \u4f7f\u7528\u521b\u5efa\u54cd\u5e94\u65f6\u8fd4\u56de\u7684\u5b8c\u6574 `id`\uff0c\u4e0d\u8981\u622a\u65ad\u6216\u91cd\u5199\u3002",
                "tags": [OPENAI_RESPONSES_TAG],
                "parameters": [
                    {
                        "name": "response_id",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string", "example": "resp_xxx"},
                        "description": "\u521b\u5efa\u54cd\u5e94\u8fd4\u56de\u7684\u5b8c\u6574 id\u3002",
                    }
                ],
                "responses": {"200": _json_ok_response(_openai_response_schema())},
            }
        },
    )

    suno_speech_extra_params_schema = {
        "type": "object",
        "description": "MiniMax Speech 2.8 HD 语音参数；未传时由服务端补充默认值。",
        "properties": {
            "voice": {
                "type": "string",
                "default": "moss_audio_ce44fc67-7ce3-11f0-8de5-96e35d26fb85",
            },
            "outputFormat": {"type": "string", "default": "mp3"},
            "sampleRate": {"type": "integer", "default": 32000},
            "speed": {"type": "number", "default": 1},
            "volume": {"type": "number", "default": 1},
            "pitch": {"type": "number", "default": 0},
        },
        "additionalProperties": True,
    }
    suno_submit_schema = {
        "type": "object",
        "required": ["model", "prompt"],
        "properties": {
            "model": {"type": "string", "example": "suno_music"},
            "upstream_model": {
                "type": "string",
                "example": "suno-v6",
                "description": "子模型名称，例如 `suno-v6`、`suno-v5.5` 或 `sd-music-1.0-preview`。未传时默认 `suno-v5.5`。",
            },
            "prompt": {"type": "string", "description": "SeedMusic 提示词长度为 1～4000 个字符。"},
            "duration": {"type": "integer", "minimum": 30, "maximum": 360, "description": "SeedMusic 单首时长，单位为秒。省略时生成 30 秒。"},
            "extraParams": suno_speech_extra_params_schema,
            "make_instrumental": {"type": "boolean", "default": False},
            "light_music": {"type": "boolean", "description": "\u662f\u5426\u6309\u8f7b\u97f3\u4e50/\u80cc\u666f\u97f3\u4e50\u65b9\u5411\u751f\u6210\u3002"},
            "pure_music": {"type": "boolean", "description": "\u662f\u5426\u6309\u7eaf\u97f3\u4e50\u65b9\u5411\u751f\u6210\u3002"},
            "custom_mode": {"type": "boolean"},
            "title": {"type": "string"},
            "tags": {"type": "string"},
            "lyrics": {"type": "string"},
        },
    }
    paths.setdefault(
        "/suno/submit/music",
        {
            "post": {
                "summary": "创建音乐或声音生成任务",
                "description": "音乐与声音生成提交接口，兼容旧 `/suno/submit/music` 路径。返回任务 ID，后续通过 `/suno/fetch/{task_id}` 查询。",
                "tags": [SUNO_MUSIC_TAG],
                "requestBody": _json_request_body(
                    suno_submit_schema,
                    {
                        "model": "suno_music",
                        "upstream_model": "suno-v6",
                        "prompt": "Imitating \"Billie Jean,\" create a DJ song with the theme of \"the artificial intelligence revolution.\"",
                        "make_instrumental": False,
                    },
                ),
                "responses": {"200": _json_ok_response(_task_response_schema())},
            }
        },
    )

    paths.setdefault(
        "/suno/fetch/{task_id}",
        {
            "get": {
                "summary": "\u6309 ID \u67e5\u8be2\u97f3\u4e50\u4efb\u52a1",
                "description": "\u901a\u8fc7 path `task_id` \u67e5\u8be2\u97f3\u4e50\u751f\u6210\u4efb\u52a1\u3002",
                "tags": [SUNO_MUSIC_TAG],
                "parameters": [
                    {
                        "name": "task_id",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string", "example": "task_xxx"},
                        "description": "\u63d0\u4ea4\u97f3\u4e50\u4efb\u52a1\u8fd4\u56de\u7684\u4efb\u52a1 ID\u3002",
                    }
                ],
                "responses": {"200": _json_ok_response(_task_response_schema())},
            }
        },
    )


def export_public_openapi(
    source: Path,
    output: Path,
    title: str,
    version: str,
    server_url: str,
    seedance_demo_path: Optional[Path] = None,
    veo3_demo_path: Optional[Path] = None,
    api_contract_path: Optional[Path] = None,
    drift_report_path: Optional[Path] = None,
    interface_extensions_path: Optional[Path] = None,
) -> Dict[str, Any]:
    spec = json.loads(source.read_text(encoding="utf-8"))
    paths = spec.get("paths") or {}
    _add_synthetic_public_paths(paths)
    paths.update(native_paths())
    lang_path = output.parent.name
    sora_doc_href = f"/api-reference/{lang_path}/视频生成sora兼容格式/创建视频"

    public_paths: Dict[str, Any] = {}
    used_tags: set[str] = set()
    drift_report = _load_drift_report(drift_report_path)
    interface_extensions = _load_interface_extensions(interface_extensions_path)
    endpoint_extensions = interface_extensions.get("endpoints") if isinstance(interface_extensions, dict) else {}
    if not isinstance(endpoint_extensions, dict):
        endpoint_extensions = {}

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        if not _is_public_path(path):
            continue
        if _contains_qwen_api(path, path_item):
            continue

        cloned_path_item = copy.deepcopy(path_item)
        for method in ("get", "post", "put", "patch", "delete", "options", "head"):
            op = cloned_path_item.get(method)
            if not isinstance(op, dict):
                continue
            op_tags = [str(t) for t in (op.get("tags") or [])]
            op_tags = [t for t in op_tags if not t.startswith("\u672a\u5b9e\u73b0")]
            if path.startswith("/v1/images"):
                op_tags = [OPENAI_DALLE_IMAGE_TAG]
                if "/generations" in path:
                    op["summary"] = "\u751f\u6210\u56fe\u50cf\uff08OpenAI Dall-E\u517c\u5bb9\uff09"
                    op["description"] = "OpenAI Dall-E\u683c\u5f0f\u56fe\u7247\u751f\u6210\u63a5\u53e3\u3002"
                elif "/edits" in path:
                    op["summary"] = "\u7f16\u8f91\u56fe\u50cf\uff08OpenAI Dall-E\u517c\u5bb9\uff09"
                    op["description"] = "OpenAI Dall-E\u683c\u5f0f\u56fe\u7247\u7f16\u8f91\u63a5\u53e3\u3002"
            if path == "/v1beta/models/{model}:generateContent":
                summary = str(op.get("summary") or "")
                if "Nano Banana" in summary or "Gemini \u56fe\u7247" in summary:
                    op_tags = [GEMINI_IMAGE_TAG]
                    op["description"] = (
                        "Gemini \u56fe\u7247\u751f\u6210\u3002\n\n"
                        "Nano Banana\u7cfb\u5217\u652f\u6301OpenAI Dall-E\u683c\u5f0f"
                        f"\uff08\u8be6\u89c1\u94fe\u63a5 [{OPENAI_DALLE_IMAGE_TAG}]({_tag_anchor(OPENAI_DALLE_IMAGE_TAG)})\uff09\u3002"
                    )
            if op_tags:
                op_tags = _canonicalize_tag_list(op_tags)
                op["tags"] = op_tags
                used_tags.update(op_tags)
            elif "tags" in op:
                del op["tags"]
            _prepend_sora_reference_note(op, sora_doc_href)
            drift = _op_drift_info(drift_report, method, path)
            op["x-doc-source"] = "relay-openapi+contract-transform"
            op["x-drift-status"] = drift.get("status")
            op["x-drift-count"] = int(drift.get("count") or 0)
            op["x-drift-types"] = drift.get("types") or []
            if op.get("x-drift-count", 0) > 0:
                note = "Warning: This endpoint has known doc/runtime drift risks. See doc_drift_report.json for details."
                desc = str(op.get("description") or "").strip()
                if note not in desc:
                    op["description"] = (desc + "\n\n" + note).strip()
        public_paths[path] = cloned_path_item

    components = copy.deepcopy(spec.get("components") or {})
    valid_schemes = _sanitize_security_schemes(components)

    global_security = _sanitize_security_reqs(spec.get("security") or [], valid_schemes)
    for path_item in public_paths.values():
        if not isinstance(path_item, dict):
            continue
        for method in ("get", "post", "put", "patch", "delete", "options", "head"):
            op = path_item.get(method)
            if isinstance(op, dict) and "security" in op:
                op["security"] = _sanitize_security_reqs(op.get("security"), valid_schemes)

    out = {
        "openapi": "3.0.0",
        "info": {
            "title": title,
            "version": version,
            "description": "Public AI Gateway API Reference",
        },
        "servers": [{"url": server_url}],
        "paths": public_paths,
        "components": components,
        "security": global_security,
        "tags": _normalize_tags(spec.get("tags") or [], used_tags),
        "x-doc-drift-summary": (drift_report.get("summary") if isinstance(drift_report, dict) else {}),
    }

    seedance_demo = _load_demo(seedance_demo_path, fallback_globs=("hmapi_seedance*Demo.md", "*seedance*????*.md"))
    veo3_demo = _load_demo(veo3_demo_path, fallback_globs=("*veo*????*.md", "*veo*????*.md"))
    api_contract = _load_api_contract(api_contract_path)
    _enhance_dalle_image_paths(out.get("paths") or {})
    _enhance_sora_video_paths(out.get("paths") or {}, api_contract=api_contract)
    _enhance_sora_video_query_paths(out.get("paths") or {})
    _remove_chat_reasoning_effort(out.get("paths") or {})
    _augment_vendor_video_modes(out, seedance_demo, veo3_demo)
    _enhance_kling_4_video_docs(out.get("paths") or {})
    enhance_vidu_q4_shared_parameters(out.get("paths") or {})
    for path, path_item in (out.get("paths") or {}).items():
        if not isinstance(path_item, dict):
            continue
        for method in ("get", "post", "put", "patch", "delete", "options", "head"):
            op = path_item.get(method)
            if isinstance(op, dict):
                path_ext = endpoint_extensions.get(path) if isinstance(endpoint_extensions.get(path), dict) else {}
                op_ext = path_ext.get(method) if isinstance(path_ext, dict) and isinstance(path_ext.get(method), dict) else {}
                if op_ext:
                    op["_interface_extension_private"] = copy.deepcopy(op_ext)
            _enhance_public_operation_from_extension(path_item, method)
            op = path_item.get(method)
            if isinstance(op, dict):
                _prepend_sora_reference_note(op, sora_doc_href)
                if "_interface_extension_private" in op:
                    del op["_interface_extension_private"]
    used_tags = _canonicalize_all_path_tags(out.get("paths") or {})
    out["tags"] = _normalize_tags(spec.get("tags") or [], used_tags)
    out["paths"] = _reorder_paths_for_api_ui(out.get("paths") or {})

    config_path = Path(__file__).resolve().parents[1] / "litellm_newapi_importer" / "config.yaml"
    alias_to_canonical = _load_hm_alias_mapping_from_config(config_path)
    out = _replace_model_aliases(out, alias_to_canonical)
    out = retire_legacy_kling_models(out)
    out = augment_december_models(out)
    out = augment_muse2_models(augment_sd26_models(out))
    out = _scrub_public_upstream_mentions(out)
    out = augment_reference_video_usage(out)
    out = scrub_public_billing_data(out)
    out = _format_json_code_fences_in_obj(out)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def _enhance_kling_4_video_docs(paths: Dict[str, Any]) -> None:
    """Keep typed Kling contents fields on both public video entry points."""
    for path in ("/api/v3/contents/generations/tasks", "/v1/videos"):
        operation = (paths.get(path) or {}).get("post")
        if not isinstance(operation, dict):
            continue
        media = operation.get("requestBody", {}).get("content", {}).get("application/json")
        if not isinstance(media, dict):
            continue
        schema = media.setdefault("schema", {"type": "object"})
        properties = schema.setdefault("properties", {})
        kling_properties = kling_request_properties()
        # content is shared with Seedance and other video models. Keep their
        # complete schema (including audio) while documenting Kling's subset.
        if isinstance(properties.get("content"), dict):
            original_content = copy.deepcopy(properties["content"])
            original_content["description"] = str(original_content.get("description") or "").strip() + "\n\n" + kling_properties["content"]["description"]
            kling_properties["content"] = original_content
        properties.update(kling_properties)
        model = properties.setdefault("model", {"type": "string"})
        if isinstance(model.get("enum"), list):
            for name in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"]:
                if name not in model["enum"]:
                    model["enum"].append(name)
        # Contents-format requests provide their prompt inside the contents array.
        required = [name for name in schema.get("required", []) if name != "prompt"]
        if required:
            schema["required"] = required
        else:
            schema.pop("required", None)
        examples = media.setdefault("examples", {})
        original_example = media.pop("example", None)
        if isinstance(original_example, dict):
            examples.setdefault("default", {"summary": "标准请求", "value": original_example})
        for name in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"]:
            primary = kling_sora_body(name) if path == "/v1/videos" else kling_seedance_body(name)
            examples[name] = {"summary": name + (" OpenAI/Sora" if path == "/v1/videos" else " Seedance"), "value": primary}
            examples[name + "_contents_compat"] = {"summary": name + " 旧信封兼容", "value": kling_contents_body(name)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Export public OpenAPI for new-api-docs.")
    parser.add_argument("--source", required=True, help="Source OpenAPI json path (relay.json)")
    parser.add_argument("--output-cn", required=True, help="Target OpenAPI json for CN docs")
    parser.add_argument("--output-en", required=True, help="Target OpenAPI json for EN docs")
    parser.add_argument("--server-url", default="https://api.aiid.edu.kg", help="Public API server URL")
    parser.add_argument("--seedance-demo", default="", help="Optional path to seedance demo markdown")
    parser.add_argument("--veo3-demo", default="", help="Optional path to veo3 demo markdown")
    parser.add_argument("--api-contract", default="", help="Optional path to generated public api contract json")
    parser.add_argument("--interface-extensions", default="", help="Optional path to generated interface extensions json")
    args = parser.parse_args()

    source = Path(args.source).resolve()
    cn_path = Path(args.output_cn).resolve()
    en_path = Path(args.output_en).resolve()
    seedance_demo = Path(args.seedance_demo).resolve() if args.seedance_demo else None
    veo3_demo = Path(args.veo3_demo).resolve() if args.veo3_demo else None
    api_contract = Path(args.api_contract).resolve() if args.api_contract else None
    interface_extensions = Path(args.interface_extensions).resolve() if args.interface_extensions else None

    export_public_openapi(
        source=source,
        output=cn_path,
        title="\u51fa\u6d77\u8425 API \u53c2\u8003\u6587\u6863",
        version="1.0.0",
        server_url=args.server_url,
        seedance_demo_path=seedance_demo,
        veo3_demo_path=veo3_demo,
        api_contract_path=api_contract,
        interface_extensions_path=interface_extensions,
    )
    export_public_openapi(
        source=source,
        output=en_path,
        title="Overseas API Reference",
        version="1.0.0",
        server_url=args.server_url,
        seedance_demo_path=seedance_demo,
        veo3_demo_path=veo3_demo,
        api_contract_path=api_contract,
        interface_extensions_path=interface_extensions,
    )
    print("OpenAPI exported:", cn_path, en_path)


if __name__ == "__main__":
    main()
