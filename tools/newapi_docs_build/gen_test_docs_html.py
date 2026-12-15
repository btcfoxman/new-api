#!/usr/bin/env python3
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import write_text
from kling_native_docs import KLING_LEGACY_DOC_OPERATIONS, KLING_NATIVE_OPERATIONS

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


HTTP_METHODS: Tuple[str, ...] = ("get", "post", "put", "patch", "delete", "options", "head")
DEFAULT_LITELLM_BASE_URL = "http://119.29.24.33:4000"
DEFAULT_LITELLM_API_KEY = ""


def _json_schema_ref_name(ref: str) -> str:
    if not isinstance(ref, str):
        return ""
    if not ref.startswith("#/components/schemas/"):
        return ""
    return ref.rsplit("/", 1)[-1]


def _resolve_schema(schema: Any, spec: Dict[str, Any]) -> Any:
    if not isinstance(schema, dict):
        return schema
    ref_name = _json_schema_ref_name(str(schema.get("$ref") or ""))
    if not ref_name:
        return schema
    schemas = ((spec.get("components") or {}).get("schemas") or {})
    if not isinstance(schemas, dict):
        return schema
    target = schemas.get(ref_name)
    if isinstance(target, dict):
        return target
    return schema


def _example_from_schema(schema: Any, spec: Dict[str, Any], depth: int = 0) -> Any:
    if depth > 8:
        return None
    schema = _resolve_schema(schema, spec)
    if not isinstance(schema, dict):
        return None

    if "example" in schema:
        return schema["example"]

    enum_values = schema.get("enum")
    if isinstance(enum_values, list) and enum_values:
        return enum_values[0]

    schema_type = str(schema.get("type") or "")

    if schema_type == "object" or (not schema_type and isinstance(schema.get("properties"), dict)):
        properties = schema.get("properties") or {}
        if not isinstance(properties, dict):
            return {}
        out: Dict[str, Any] = {}
        for key, prop_schema in properties.items():
            if not isinstance(key, str):
                continue
            value = _example_from_schema(prop_schema, spec, depth + 1)
            if value is None:
                value = ""
            out[key] = value
        return out

    if schema_type == "array":
        items = schema.get("items") or {}
        return [_example_from_schema(items, spec, depth + 1)]

    if schema_type == "integer":
        return schema.get("default", 1)
    if schema_type == "number":
        return schema.get("default", 1.0)
    if schema_type == "boolean":
        return schema.get("default", True)
    if schema_type == "string":
        fmt = str(schema.get("format") or "")
        if fmt == "date-time":
            return "2026-01-01T00:00:00Z"
        if fmt == "uri":
            return "https://example.com"
        return schema.get("default", "")

    one_of = schema.get("oneOf")
    if isinstance(one_of, list) and one_of:
        return _example_from_schema(one_of[0], spec, depth + 1)

    any_of = schema.get("anyOf")
    if isinstance(any_of, list) and any_of:
        return _example_from_schema(any_of[0], spec, depth + 1)

    return None


def _build_request_variants(op: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    request_body = op.get("requestBody") or {}
    if not isinstance(request_body, dict):
        return [{}]

    content = request_body.get("content") or {}
    if not isinstance(content, dict) or not content:
        return [{}]

    preferred_ct = "application/json" if "application/json" in content else next(iter(content.keys()))
    media = content.get(preferred_ct) or {}
    if not isinstance(media, dict):
        return [{}]

    example_payloads: List[Dict[str, Any]] = []
    direct_example = media.get("example")
    if isinstance(direct_example, dict):
        example_payloads.append(direct_example)
    examples = media.get("examples")
    if isinstance(examples, dict):
        for example in examples.values():
            if isinstance(example, dict):
                value = example.get("value")
                if isinstance(value, dict):
                    example_payloads.append(value)
            elif isinstance(example, dict):
                example_payloads.append(example)

    if example_payloads:
        base_payload = example_payloads[0]
    else:
        schema = media.get("schema") or {}
        payload = _example_from_schema(schema, spec)
        if isinstance(payload, dict):
            base_payload = payload
        else:
            base_payload = {}

    variants: List[Dict[str, Any]] = list(example_payloads) if example_payloads else [base_payload]

    schema = _resolve_schema(media.get("schema") or {}, spec)
    props = schema.get("properties") if isinstance(schema, dict) else None
    if isinstance(props, dict):
        for key, prop in props.items():
            if not isinstance(key, str) or not isinstance(prop, dict):
                continue
            enum_values = prop.get("enum")
            if isinstance(enum_values, list) and len(enum_values) >= 2:
                alt = dict(base_payload)
                alt[key] = enum_values[1]
                variants.append(alt)
                break

    unique: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for item in variants:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique[:3] if unique else [{}]


def _pick_default_content_type(op: Dict[str, Any]) -> str:
    cts = op.get("request_content_types") or []
    if not isinstance(cts, list) or not cts:
        return ""
    if "application/json" in cts:
        return "application/json"
    return str(cts[0])


def _preset_by_key(presets: Any, key: str) -> Dict[str, Any]:
    if not isinstance(presets, list):
        return {}
    for preset in presets:
        if isinstance(preset, dict) and str(preset.get("key") or "") == key:
            return preset
    return {}


def _apply_preset_cases(preset: Dict[str, Any], fallback_content_type: str) -> Tuple[List[Dict[str, Any]], str]:
    preset_cases = preset.get("cases")
    cases = preset_cases if isinstance(preset_cases, list) and preset_cases else []
    content_type = str(preset.get("content_type") or fallback_content_type or "application/json")
    return cases, content_type


def _extract_body_schema(op: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
    request_body = op.get("requestBody")
    if not isinstance(request_body, dict):
        return {}
    content = request_body.get("content")
    if not isinstance(content, dict) or not content:
        return {}
    preferred = "application/json" if "application/json" in content else next(iter(content.keys()))
    media = content.get(preferred)
    if not isinstance(media, dict):
        return {}
    schema = media.get("schema") or {}
    schema = _resolve_schema(schema, spec)
    return schema if isinstance(schema, dict) else {}


def _extract_body_params(op: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    schema = _extract_body_schema(op, spec)
    props = schema.get("properties")
    if not isinstance(props, dict):
        return []
    required = schema.get("required") if isinstance(schema.get("required"), list) else []
    required_set = {str(x) for x in required if isinstance(x, str)}
    out: List[Dict[str, Any]] = []
    for name, item in props.items():
        if not isinstance(name, str) or not isinstance(item, dict):
            continue
        out.append(
            {
                "name": name,
                "required": name in required_set,
                "type": str(item.get("type") or ""),
                "description": str(item.get("description") or "").strip(),
            }
        )
    return out


def _extract_supported_models(op: Dict[str, Any], spec: Dict[str, Any], variants: List[Dict[str, Any]]) -> List[str]:
    models: List[str] = []
    schema = _extract_body_schema(op, spec)
    props = schema.get("properties")
    if isinstance(props, dict):
        model_schema = props.get("model")
        if isinstance(model_schema, dict):
            enum_vals = model_schema.get("enum")
            if isinstance(enum_vals, list):
                models.extend([str(v).strip() for v in enum_vals if str(v).strip()])
            if model_schema.get("example"):
                models.append(str(model_schema.get("example")).strip())
            if model_schema.get("default"):
                models.append(str(model_schema.get("default")).strip())

    for variant in variants:
        if not isinstance(variant, dict):
            continue
        model_val = variant.get("model")
        if isinstance(model_val, str) and model_val.strip():
            models.append(model_val.strip())

    unique: List[str] = []
    seen: set[str] = set()
    for m in models:
        if not m or m in seen:
            continue
        seen.add(m)
        unique.append(m)
    return unique[:20]


def _collect_ops(spec: Dict[str, Any], interface_extensions: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    paths = spec.get("paths") or {}
    if not isinstance(paths, dict):
        return []
    endpoint_extensions = (interface_extensions or {}).get("endpoints") if isinstance(interface_extensions, dict) else {}
    if not isinstance(endpoint_extensions, dict):
        endpoint_extensions = {}

    ops: List[Dict[str, Any]] = []
    global_security = spec.get("security")
    has_global_security = isinstance(global_security, list) and bool(global_security)

    for path, path_item in paths.items():
        if path in KLING_LEGACY_DOC_OPERATIONS:
            continue
        if not isinstance(path, str) or not isinstance(path_item, dict):
            continue

        for method in HTTP_METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue

            parameters = op.get("parameters") if isinstance(op.get("parameters"), list) else []
            path_params: List[Dict[str, Any]] = []
            query_params: List[Dict[str, Any]] = []
            header_params: List[Dict[str, Any]] = []

            for param in parameters:
                if not isinstance(param, dict):
                    continue
                param_name = str(param.get("name") or "").strip()
                if not param_name:
                    continue
                param_in = str(param.get("in") or "")
                schema = param.get("schema") or {}
                item = {
                    "name": param_name,
                    "required": bool(param.get("required")),
                    "schema": schema if isinstance(schema, dict) else {},
                    "description": str(param.get("description") or "").strip(),
                }
                if param_in == "path":
                    path_params.append(item)
                elif param_in == "query":
                    query_params.append(item)
                elif param_in == "header":
                    header_params.append(item)

            request_content_types: List[str] = []
            request_body = op.get("requestBody")
            if isinstance(request_body, dict):
                content = request_body.get("content")
                if isinstance(content, dict):
                    request_content_types = [str(k) for k in content.keys()]

            op_security = op.get("security")
            needs_auth = has_global_security or (isinstance(op_security, list) and bool(op_security))

            variants = _build_request_variants(op, spec) or [{}]
            body_params = _extract_body_params(op, spec)
            supported_models = _extract_supported_models(op, spec, variants)
            path_ext = endpoint_extensions.get(path) if isinstance(endpoint_extensions.get(path), dict) else {}
            interface_extension = path_ext.get(method) if isinstance(path_ext, dict) and isinstance(path_ext.get(method), dict) else {}
            demo_description = ""
            native_demo_presets = interface_extension.get("test_docs_presets")
            has_native_demo = KLING_NATIVE_OPERATIONS.get(path) == method and isinstance(native_demo_presets, list) and bool(native_demo_presets)
            if has_native_demo:
                # Keep debugger presets separate from the public OpenAPI examples.
                interface_extension = dict(interface_extension)
                demo_presets = interface_extension.pop("test_docs_presets", None)
                if isinstance(demo_presets, list) and demo_presets:
                    interface_extension["presets"] = demo_presets
                demo_description = str(interface_extension.pop("test_docs_description", "") or "")
                if demo_description:
                    interface_extension["description"] = (str(interface_extension.get("description") or "") + "\n\n" + demo_description).strip()
            ext_fields = interface_extension.get("base_request_fields") if isinstance(interface_extension, dict) else []
            if isinstance(ext_fields, list) and ext_fields:
                merged: Dict[str, Dict[str, Any]] = {}
                for item in body_params:
                    if isinstance(item, dict) and item.get("name"):
                        merged[str(item["name"])] = dict(item)
                for item in ext_fields:
                    if not isinstance(item, dict):
                        continue
                    name = str(item.get("name") or "").strip()
                    if not name:
                        continue
                    merged[name] = {
                        "name": name,
                        "required": bool(item.get("required")),
                        "type": str(item.get("type") or merged.get(name, {}).get("type") or ""),
                        "description": str(item.get("description") or merged.get(name, {}).get("description") or "").strip(),
                    }
                body_params = list(merged.values())

            ext_presets = interface_extension.get("presets") if isinstance(interface_extension, dict) else []
            if isinstance(ext_presets, list):
                seen_models = set(supported_models)
                for preset in ext_presets:
                    if not isinstance(preset, dict):
                        continue
                    for model in preset.get("models") or []:
                        model_name = str(model).strip()
                        if model_name and model_name not in seen_models:
                            seen_models.add(model_name)
                            supported_models.append(model_name)

            case_payloads = []
            for variant in variants:
                case_obj: Dict[str, Any] = {}
                if path_params:
                    case_obj["__path"] = {
                        p["name"]: _example_from_schema(p.get("schema") or {}, spec) or f"sample_{p['name']}"
                        for p in path_params
                    }
                if query_params:
                    case_obj["__query"] = {
                        q["name"]: _example_from_schema(q.get("schema") or {}, spec)
                        for q in query_params
                    }
                if header_params:
                    case_obj["__headers"] = {
                        h["name"]: _example_from_schema(h.get("schema") or {}, spec)
                        for h in header_params
                    }
                if isinstance(variant, dict) and variant:
                    case_obj["__body"] = variant
                case_payloads.append(case_obj)

            default_content_type = _pick_default_content_type({"request_content_types": request_content_types})

            if has_native_demo and isinstance(ext_presets, list) and ext_presets:
                preset_cases, default_content_type = _apply_preset_cases(ext_presets[0], default_content_type)
                if preset_cases:
                    # One demo request is the default even if more presets exist.
                    case_payloads = preset_cases[:1]
                if method == "get":
                    default_content_type = ""

            # Align /v1/videos validation payloads with LiteLLM unified API guidance.
            if path == "/v1/videos" and method == "post":
                if isinstance(ext_presets, list) and ext_presets and isinstance(ext_presets[0], dict):
                    first = ext_presets[0]
                    preset_cases = first.get("cases")
                    if isinstance(preset_cases, list) and preset_cases:
                        case_payloads = preset_cases
                    default_content_type = str(first.get("content_type") or "application/json")
                else:
                    default_content_type = "application/json"

            # The Seedance task endpoint also carries model-specific content presets
            # for Gemini Omni, MiniMax H3, and Hailuo 2.3.
            if path == "/api/v3/contents/generations/tasks" and method == "post":
                preset_cases: List[Dict[str, Any]] = []
                if isinstance(ext_presets, list):
                    for preset in ext_presets:
                        if not isinstance(preset, dict):
                            continue
                        cases = preset.get("cases")
                        if isinstance(cases, list):
                            preset_cases.extend(case for case in cases if isinstance(case, dict))
                if preset_cases:
                    case_payloads = preset_cases
                default_content_type = "application/json"

            # HappyHorse has optional media fields in the OpenAPI schema; schema-derived
            # examples would incorrectly put first_frame media on the t2v default case.
            if path == "/api/v1/services/aigc/video-generation/video-synthesis" and method == "post":
                if isinstance(ext_presets, list) and ext_presets and isinstance(ext_presets[0], dict):
                    first = ext_presets[0]
                    preset_cases = first.get("cases")
                    if isinstance(preset_cases, list) and preset_cases:
                        case_payloads = preset_cases
                    default_content_type = str(first.get("content_type") or "application/json")

            vidu_preset_key_by_path = {
                "/ent/v2/text2video": "vidu_native_t2v",
                "/ent/v2/img2video": "vidu_native_i2v",
                "/ent/v2/start-end2video": "vidu_native_start_end",
                "/ent/v2/reference2video": "vidu_native_reference",
            }
            vidu_preset_key = vidu_preset_key_by_path.get(path)
            if vidu_preset_key and method == "post":
                preset_cases, preset_content_type = _apply_preset_cases(_preset_by_key(ext_presets, vidu_preset_key), default_content_type)
                if preset_cases:
                    case_payloads = preset_cases
                default_content_type = preset_content_type

            # /v1/images/edits requires multipart file upload (image/mask as files).
            if path == "/v1/images/edits" and method == "post":
                model_example = (supported_models[0] if supported_models else "") or "dall-e-2"
                case_payloads = [
                    {
                        "__body": {
                            "model": model_example,
                            "prompt": "去掉背景",
                            "image": "@file:image",
                            "response_format": "url",
                        }
                    },
                    {
                        "__body": {
                            "model": model_example,
                            "prompt": "去掉背景",
                            "image": "@file:image",
                            "mask": "@file:mask",
                            "response_format": "url",
                        }
                    },
                ]
                default_content_type = "multipart/form-data"

            # Public /v1/chat/completions docs do not expose reasoning_effort.
            if path == "/v1/chat/completions" and method == "post":
                body_params = [item for item in body_params if str(item.get("name") or "") != "reasoning_effort"]
                cleaned_cases: List[Dict[str, Any]] = []
                for case_obj in case_payloads:
                    if not isinstance(case_obj, dict):
                        cleaned_cases.append(case_obj)
                        continue
                    case_copy = dict(case_obj)
                    body = case_copy.get("__body")
                    if isinstance(body, dict) and "reasoning_effort" in body:
                        body = dict(body)
                        body.pop("reasoning_effort", None)
                        case_copy["__body"] = body
                    cleaned_cases.append(case_copy)
                case_payloads = cleaned_cases

            ops.append(
                {
                    "id": f"{method.upper()} {path}",
                    "method": method.upper(),
                    "path": path,
                    "summary": str(op.get("summary") or "").strip(),
                    "description": (str(op.get("description") or "") + ("\n\n" + demo_description if demo_description else "")).strip(),
                    "tags": [str(t) for t in (op.get("tags") or []) if isinstance(t, str)],
                    "needs_auth": needs_auth,
                    "path_params": path_params,
                    "query_params": query_params,
                    "header_params": header_params,
                    "body_params": body_params,
                    "supported_models": supported_models,
                    "request_content_types": request_content_types,
                    "default_content_type": default_content_type,
                    "default_cases": case_payloads,
                    "drift_status": str(op.get("x-drift-status") or "ok"),
                    "drift_count": int(op.get("x-drift-count") or 0),
                    "drift_types": [str(x) for x in (op.get("x-drift-types") or []) if isinstance(x, str)],
                    "doc_source": str(op.get("x-doc-source") or ""),
                    "interface_extension": {
                        key: value
                        for key, value in interface_extension.items()
                        if key not in {"generated_from", "source_markdown"}
                    } if isinstance(interface_extension, dict) else {},
                }
            )

    ops.sort(key=lambda x: (x["path"], x["method"]))
    return ops


def _html_template(ops: List[Dict[str, Any]], base_url: str) -> str:
    ops_json = json.dumps(ops, ensure_ascii=False)
    base_url_json = json.dumps(base_url, ensure_ascii=False)

    return f"""<!-- Run locally: python -m http.server 5173 -->
<!doctype html>
<html lang=\"zh-CN\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>New API Test Docs</title>
  <style>
    :root {{ --bg:#f4f7fb; --card:#ffffff; --border:#d9e2ef; --text:#162032; --muted:#5f6f86; --primary:#0b5fff; --ok:#0a7a43; --err:#b42318; --warn:#b54708; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:"Segoe UI","PingFang SC",sans-serif; background:linear-gradient(180deg,#f4f7fb,#ebf1f8); color:var(--text); }}
    .page {{ max-width:1480px; margin:0 auto; padding:16px; }}
    .topbar {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-bottom:12px; }}
    .title {{ margin-right:auto; font-size:18px; font-weight:700; }}
    .btn {{ width:auto; cursor:pointer; background:white; border:1px solid var(--border); border-radius:8px; padding:8px 10px; font-size:13px; }}
    .btn.primary {{ background:var(--primary); color:#fff; border-color:var(--primary); }}
    .workspace {{ display:grid; grid-template-columns:1.5fr 1fr; gap:12px; min-height:70vh; }}
    .panel {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:12px; }}
    .head {{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-bottom:8px; }}
    .head-main {{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; min-width:0; }}
    .head-right {{ margin-left:auto; display:flex; align-items:center; gap:6px; }}
    .meta {{ font-size:12px; color:var(--muted); }}
    label {{ font-size:12px; color:var(--muted); display:block; margin-bottom:6px; }}
    input, textarea, select {{ width:100%; border:1px solid var(--border); border-radius:8px; padding:8px 10px; font-size:13px; }}
    textarea {{ min-height:130px; font-family:Consolas,monospace; }}
    .ops {{ display:grid; gap:10px; max-height:calc(100vh - 220px); overflow:auto; padding-right:4px; }}
    .op {{ border:1px solid var(--border); border-radius:10px; background:white; padding:12px; }}
    .m {{ font-family:Consolas,monospace; padding:2px 6px; border-radius:999px; background:#eef4ff; color:#174aa9; font-size:12px; }}
    .path {{ font-family:Consolas,monospace; font-size:13px; color:#1b5fd1; }}
    .path-blue {{ color:#1b5fd1; }}
    .chips {{ display:flex; gap:6px; flex-wrap:wrap; margin-top:6px; }}
    .chip {{ border:1px solid var(--border); border-radius:999px; padding:1px 8px; font-size:12px; background:#f7fbff; }}
    .chip.warn {{ background:#fff4e5; border-color:#f7c56d; color:#8a4b00; }}
    .chip.ok {{ background:#eafaf1; border-color:#9ad8b3; color:#0a7a43; }}
    .chip.tip {{ cursor:help; }}
    .recent-badge {{ border:1px solid var(--border); border-radius:999px; padding:2px 8px; font-size:12px; background:#f7fbff; color:#35506f; cursor:help; white-space:nowrap; }}
    .row.two {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:8px; }}
    .row.two.op-run-row {{ grid-template-columns:minmax(0,1fr) 141px; }}
    .row.two.op-run-row > div:nth-child(2) {{ width:141px; max-width:141px; min-width:0; }}
    .inline-tools {{ display:flex; gap:8px; align-items:center; margin-top:8px; }}
    .inline-tools select {{ flex:1; }}
    .file-tools {{ margin-top:8px; padding:8px; border:1px dashed var(--border); border-radius:8px; background:#fbfdff; }}
    .file-list {{ display:grid; gap:6px; margin-top:6px; }}
    .file-item {{ display:flex; justify-content:space-between; align-items:center; gap:8px; font-size:12px; }}
    .file-item .name {{ font-family:Consolas,monospace; }}
    .result {{ margin-top:8px; font-family:Consolas,monospace; font-size:12px; white-space:pre-wrap; background:#f8fbff; border:1px solid var(--border); border-radius:8px; padding:8px; max-height:220px; overflow:auto; }}
    .batch-list {{ display:grid; gap:10px; max-height:calc(100vh - 170px); overflow:auto; }}
    .batch {{ border:1px solid var(--border); border-radius:10px; background:#fbfdff; padding:10px; }}
    .batch.recent {{ background:#eef7ff; border-color:#9fc5ff; box-shadow:inset 3px 0 0 var(--primary); }}
    .batch-head {{ display:flex; justify-content:space-between; gap:8px; font-size:12px; align-items:center; }}
    .batch-items {{ margin-top:8px; display:grid; gap:8px; }}
    .entry {{ border:1px solid var(--border); border-radius:8px; padding:8px; background:#fff; }}
    .entry-head {{ display:flex; justify-content:space-between; align-items:center; gap:8px; font-family:Consolas,monospace; font-size:12px; }}
    .entry pre {{ margin:6px 0 0 0; white-space:pre-wrap; font-family:Consolas,monospace; font-size:12px; background:#f8fbff; border:1px solid var(--border); border-radius:6px; padding:6px; max-height:260px; overflow:auto; }}
    .tablebox {{ overflow:auto; border:1px solid var(--border); border-radius:10px; max-height:70vh; }}
    .api-table {{ width:100%; border-collapse:collapse; font-size:12px; }}
    .api-table th, .api-table td {{ border-bottom:1px solid var(--border); padding:8px; text-align:left; vertical-align:top; }}
    .api-table th {{ background:#f0f5ff; position:sticky; top:0; }}
    .modal {{ position:fixed; inset:0; background:rgba(8,18,40,.35); display:none; align-items:center; justify-content:center; padding:20px; z-index:99; }}
    .modal.open {{ display:flex; }}
    .modal-card {{ width:min(1100px,95vw); max-height:90vh; overflow:auto; background:white; border-radius:14px; border:1px solid var(--border); padding:14px; }}
    .ok {{ color:var(--ok); }} .err {{ color:var(--err); }} .warn {{ color:var(--warn); }}
    @media (max-width:1080px) {{ .workspace {{ grid-template-columns:1fr; }} .row.two {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
<div class=\"page\">
  <div class=\"topbar\">
    <div class=\"title\">New API 接口验证页</div>
    <button class=\"btn\" id=\"openSettings\">接口设置</button>
    <button class=\"btn\" id=\"openApiList\">接口清单</button>
    <button class=\"btn\" id=\"openOpFilter\">多选筛选</button>
  </div>
  <div class=\"meta\" id=\"summary\"></div>

  <div class=\"workspace\">
    <div class=\"panel\">
      <div class=\"head\">
        <label style=\"margin:0;min-width:72px\">过滤接口</label>
        <input id=\"filter\" placeholder=\"method/path/tag/summary\" />
      </div>
      <div class=\"ops\" id=\"ops\"></div>
    </div>

    <div class=\"panel\">
      <div class=\"head\" style=\"justify-content:space-between\">
        <strong>请求日志缓存（按请求次）</strong>
        <button class=\"btn\" id=\"clearBatches\">清空日志</button>
      </div>
      <div class=\"batch-list\" id=\"batchList\">暂无日志</div>
    </div>
  </div>
</div>

<div class=\"modal\" id=\"settingsModal\">
  <div class=\"modal-card\">
    <div class=\"head\" style=\"justify-content:space-between\">
      <strong>接口设置</strong>
      <button class=\"btn\" id=\"closeSettings\">关闭</button>
    </div>
    <div class=\"row two\" style=\"display:grid\">
      <div><label>Base URL</label><input id=\"baseUrl\" /></div>
      <div><label>Bearer Token (可空)</label><input id=\"token\" placeholder=\"sk-...\" /></div>
      <div><label>请求超时(ms)</label><input id=\"timeout\" value=\"300000\" /></div>
      <div>
        <label>默认 Content-Type</label>
        <select id=\"defaultContentType\">
          <option value=\"application/json\">application/json</option>
          <option value=\"multipart/form-data\">multipart/form-data</option>
          <option value=\"application/x-www-form-urlencoded\">application/x-www-form-urlencoded</option>
        </select>
      </div>
    </div>
    <div class=\"head\" style=\"margin-top:12px\"><button class=\"btn\" id=\"clearCache\">清空本地缓存</button></div>
  </div>
</div>

<div class=\"modal\" id=\"apiListModal\">
  <div class=\"modal-card\">
    <div class=\"head\" style=\"justify-content:space-between\">
      <strong>接口清单（名称 / 模型 / 参数）</strong>
      <button class=\"btn\" id=\"closeApiList\">关闭</button>
    </div>
    <div class=\"tablebox\" id=\"apiList\">加载中...</div>
  </div>
</div>

<div class=\"modal\" id=\"opFilterModal\">
  <div class=\"modal-card\">
    <div class=\"head\" style=\"justify-content:space-between\">
      <strong>接口多选筛选</strong>
      <button class=\"btn\" id=\"closeOpFilter\">关闭</button>
    </div>
    <div class=\"head\" style=\"gap:8px\">
      <input id=\"opFilterSearch\" placeholder=\"搜索 method/path/summary\" />
      <button class=\"btn\" id=\"selectAllFilteredOps\">勾选当前搜索结果</button>
      <button class=\"btn\" id=\"clearAllFilteredOps\">清空接口筛选</button>
    </div>
    <div class=\"tablebox\" id=\"opFilterList\">加载中...</div>
  </div>
</div>

<script>
const OPS = {ops_json};
const OPS_SIGNATURE = OPS.map(op => `${{op.method || ""}} ${{op.path || ""}}`).sort().join("|");
const DEFAULT_BASE_URL = {base_url_json};
const LS_KEY = "newapi_test_docs_state_v3";
const BATCH_LIMIT = 120;
const VIDEO_PRESET_DEFAULT = "openai_t2v";
const FILE_TOKEN_RE = /^@file:([A-Za-z0-9_.-]+)$/;
const VIDEOS_V1_EXTENSION = ((OPS.find(op => op.method === "POST" && op.path === "/v1/videos") || {{}}).interface_extension || {{}});
const VIDEO_MODE_ITEMS = Array.isArray(VIDEOS_V1_EXTENSION.presets) ? VIDEOS_V1_EXTENSION.presets : [];
const VIDEO_MODE_PRESETS = Object.fromEntries(
  VIDEO_MODE_ITEMS
    .filter(item => item && typeof item === "object" && item.key)
    .map(item => [item.key, Array.isArray(item.cases) ? item.cases : [{{}}]])
);
const VIDEO_PRESET_DEFAULT_KEY = VIDEO_MODE_PRESETS[VIDEO_PRESET_DEFAULT]
  ? VIDEO_PRESET_DEFAULT
  : (VIDEO_MODE_ITEMS[0] && VIDEO_MODE_ITEMS[0].key ? VIDEO_MODE_ITEMS[0].key : VIDEO_PRESET_DEFAULT);

const el = (id) => document.getElementById(id);
const opsRoot = el("ops");
const apiListRoot = el("apiList");
const batchListRoot = el("batchList");
const RUNTIME_FILES = Object.create(null);

function nowIso() {{ return new Date().toISOString(); }}
function uid() {{ return "req_" + Date.now() + "_" + Math.random().toString(16).slice(2, 8); }}

function safeJsonParse(text) {{
  try {{ return {{ ok: true, value: JSON.parse(text) }}; }}
  catch (err) {{ return {{ ok: false, error: String(err) }}; }}
}}

function defaultState() {{
  return {{
    global: {{
      baseUrl: DEFAULT_BASE_URL || "https://api.aiid.edu.kg",
      token: "",
      timeout: "300000",
      filter: "",
      selectedOps: [],
      opsSignature: OPS_SIGNATURE,
      defaultContentType: "application/json",
    }},
    ops: {{}},
    batches: [],
  }};
}}

function migrateLegacyBatches(parsed) {{
  const logs = Array.isArray(parsed.logs) ? parsed.logs : [];
  if (!logs.length) return [];
  return logs.map((x, i) => {{
    return {{
      id: `legacy_${{i}}`,
      time: x.time || nowIso(),
      mode: "legacy",
      target_count: 1,
      ok_count: String(x.status).startsWith("2") ? 1 : 0,
      fail_count: String(x.status).startsWith("2") ? 0 : 1,
      entries: [{{
        method: x.method || "",
        path: x.path || "",
        case_index: 1,
        status: x.status || "",
        cost_ms: x.cost_ms || 0,
        url: x.url || "",
        req_preview: x.req_preview || "",
        resp_preview: x.resp_preview || "",
      }}],
    }};
  }});
}}

function loadState() {{
  try {{
    const raw = localStorage.getItem(LS_KEY);
    if (!raw) return defaultState();
    const parsed = JSON.parse(raw);
    const base = defaultState();
    const global = {{ ...base.global, ...(parsed.global || {{}}) }};
    if (String(global.timeout || "").trim() === "30000") global.timeout = "300000";
    const savedSignature = String(global.opsSignature || "");
    if (savedSignature !== OPS_SIGNATURE) {{
      global.selectedOps = [];
      global.filter = "";
    }}
    global.opsSignature = OPS_SIGNATURE;
    return {{
      global,
      ops: parsed.ops && typeof parsed.ops === "object" ? parsed.ops : {{}},
      batches: (Array.isArray(parsed.batches) ? parsed.batches : migrateLegacyBatches(parsed)).slice(0, BATCH_LIMIT),
    }};
  }} catch (_err) {{
    return defaultState();
  }}
}}

let STATE = loadState();

function persistState() {{
  localStorage.setItem(LS_KEY, JSON.stringify(STATE));
}}

function opDefaultInput(op) {{
  return {{
    pick: true,
    contentType: (op.default_content_type || "").trim(),
    casesText: JSON.stringify(op.default_cases || [{{}}], null, 2),
    videoPreset: VIDEO_PRESET_DEFAULT_KEY,
    lastResult: "尚未执行",
    lastRunAt: "",
  }};
}}

function getOpInput(op) {{
  if (!STATE.ops[op.id]) {{
    STATE.ops[op.id] = opDefaultInput(op);
  }}
  return STATE.ops[op.id];
}}

function isRecentBatchTime(value, nowMs = Date.now()) {{
  const timeMs = Date.parse(String(value || ""));
  if (!Number.isFinite(timeMs)) return false;
  const ageMs = nowMs - timeMs;
  return ageMs >= 0 && ageMs <= 10 * 60 * 1000;
}}

function refreshRecentBatchClasses() {{
  const nowMs = Date.now();
  for (const node of Array.from(document.querySelectorAll(".batch[data-batch-time]"))) {{
    node.classList.toggle("recent", isRecentBatchTime(node.getAttribute("data-batch-time"), nowMs));
  }}
}}

function renderBatches() {{
  if (!STATE.batches.length) {{
    batchListRoot.textContent = "暂无日志";
    return;
  }}
  const esc = (v) => String(v ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
  const short = (v, max = 180) => {{
    const s = String(v ?? "");
    return s.length <= max ? s : (s.slice(0, max) + " ...");
  }};
  const nowMs = Date.now();
  const html = STATE.batches.map((b, idx) => {{
    const items = (b.entries || []).map((e, entryIdx) => {{
      const header = `[${{e.method}} ${{e.path}} case#${{e.case_index}}] status=${{e.status}} cost=${{e.cost_ms}}ms`;
      const reqFull = String(e.req_full ?? e.req_preview ?? "");
      const respFull = String(e.resp_full ?? e.resp_preview ?? "");
      const full = `URL=${{e.url}}\\nREQ=${{reqFull}}\\nRESP=${{respFull}}`;
      const isShort = full.length <= 900;
      const shown = isShort ? full : (full.slice(0, 900) + "\\n...<truncated>");
      const toggleBtn = isShort
        ? ""
        : `<button class="btn toggle-entry" data-expanded="0" data-batch-id="${{b.id}}" data-entry-idx="${{entryIdx}}" style="margin-left:8px;padding:2px 8px">展开</button>`;
      return `<div class="entry">
        <div class="entry-head">
          <span>[${{esc(e.method)}} <span class="path-blue">${{esc(e.path)}}</span> case#${{esc(e.case_index)}}] status=${{esc(e.status)}} cost=${{esc(e.cost_ms)}}ms</span>
          <div>
            ${{toggleBtn}}
            <button class="btn del-entry" data-batch-id="${{b.id}}" data-entry-idx="${{entryIdx}}" style="padding:2px 8px">删除</button>
          </div>
        </div>
        <pre class="entry-text">${{esc(shown)}}</pre>
      </div>`;
    }}).join("\\n\\n");
    const recentClass = isRecentBatchTime(b.time, nowMs) ? " recent" : "";
    return `<div class="batch${{recentClass}}" data-batch-time="${{esc(b.time)}}">
      <div class="batch-head">
        <div>#${{idx + 1}} ${{b.time}} | mode=${{b.mode}} | target=${{b.target_count}}</div>
        <div>
          <span class="ok">ok:${{b.ok_count || 0}}</span> / <span class="err">fail:${{b.fail_count || 0}}</span>
        </div>
      </div>
      <div class="batch-items">${{items || "(empty)"}}</div>
    </div>`;
  }}).join("");
  batchListRoot.innerHTML = html;
  refreshRecentBatchClasses();
  bindBatchActions();
}}

function bindBatchActions() {{
  const delEntries = Array.from(document.querySelectorAll(".del-entry"));
  for (const item of delEntries) {{
    item.addEventListener("click", () => {{
      const bid = item.getAttribute("data-batch-id");
      const entryIdx = Number(item.getAttribute("data-entry-idx") || "-1");
      if (!bid || entryIdx < 0) return;
      const batch = STATE.batches.find((b) => String(b.id) === String(bid));
      if (!batch || !Array.isArray(batch.entries)) return;
      batch.entries.splice(entryIdx, 1);
      batch.ok_count = batch.entries.filter((e) => String(e.status).startsWith("2")).length;
      batch.fail_count = batch.entries.length - batch.ok_count;
      if (batch.entries.length === 0) {{
        STATE.batches = STATE.batches.filter((b) => String(b.id) !== String(bid));
      }}
      persistState();
      renderBatches();
      renderOps();
    }});
  }}

  const toggles = Array.from(document.querySelectorAll(".toggle-entry"));
  for (const btn of toggles) {{
    btn.addEventListener("click", () => {{
      const entry = btn.closest(".entry");
      if (!entry) return;
      const pre = entry.querySelector(".entry-text");
      if (!pre) return;
      const bid = btn.getAttribute("data-batch-id");
      const entryIdx = Number(btn.getAttribute("data-entry-idx") || "-1");
      if (!bid || entryIdx < 0) return;
      const batch = STATE.batches.find((b) => String(b.id) === String(bid));
      if (!batch || !Array.isArray(batch.entries) || !batch.entries[entryIdx]) return;
      const log = batch.entries[entryIdx];
      const reqFull = String(log.req_full ?? log.req_preview ?? "");
      const respFull = String(log.resp_full ?? log.resp_preview ?? "");
      const full = `URL=${{log.url}}\\nREQ=${{reqFull}}\\nRESP=${{respFull}}`;
      const shortText = full.length <= 900 ? full : (full.slice(0, 900) + "\\n...<truncated>");
      const expanded = btn.getAttribute("data-expanded") === "1";
      if (expanded) {{
        pre.textContent = shortText;
        btn.setAttribute("data-expanded", "0");
        btn.textContent = "展开";
      }} else {{
        pre.textContent = full;
        btn.setAttribute("data-expanded", "1");
        btn.textContent = "收起";
      }}
    }});
  }}
}}

function initGlobalInputs() {{
  el("baseUrl").value = STATE.global.baseUrl || "";
  el("token").value = STATE.global.token || "";
  el("timeout").value = STATE.global.timeout || "300000";
  el("filter").value = STATE.global.filter || "";
  el("defaultContentType").value = STATE.global.defaultContentType || "application/json";

  ["baseUrl", "token", "timeout", "filter", "defaultContentType"].forEach((id) => {{
    el(id).addEventListener("input", () => {{
      STATE.global.baseUrl = el("baseUrl").value;
      STATE.global.token = el("token").value;
      STATE.global.timeout = el("timeout").value;
      STATE.global.filter = el("filter").value;
      STATE.global.defaultContentType = el("defaultContentType").value;
      persistState();
      if (id === "filter") renderOps();
    }});
  }});
}}

function getSelectedOpIds() {{
  const vals = STATE.global.selectedOps;
  return Array.isArray(vals) ? vals.map(String) : [];
}}

function renderOpFilterList() {{
  const q = (el("opFilterSearch").value || "").trim().toLowerCase();
  const selected = new Set(getSelectedOpIds());
  const rows = OPS
    .filter((op) => {{
      const hay = `${{op.method}} ${{op.path}} ${{op.summary || ""}} ${{(op.tags || []).join(" ")}}`.toLowerCase();
      return !q || hay.includes(q);
    }})
    .map((op) => {{
      const checked = selected.has(op.id) ? "checked" : "";
      return `<label class="file-item" style="align-items:flex-start;gap:8px">
        <input type="checkbox" class="op-filter-pick" data-op-id="${{op.id}}" ${{checked}} style="width:auto;margin-top:2px" />
        <span>
          <div><span class="m">${{op.method}}</span> <span class="path-blue">${{op.path}}</span></div>
          <div class="meta">${{op.summary || ""}}</div>
        </span>
      </label>`;
    }});
  el("opFilterList").innerHTML = rows.join("") || '<div class="meta">无匹配接口</div>';
  for (const item of Array.from(document.querySelectorAll(".op-filter-pick"))) {{
    item.addEventListener("change", () => {{
      const opId = item.getAttribute("data-op-id");
      if (!opId) return;
      const set = new Set(getSelectedOpIds());
      if (item.checked) set.add(opId); else set.delete(opId);
      STATE.global.selectedOps = Array.from(set);
      persistState();
      renderOps();
    }});
  }}
}}

function stripControlFields(obj) {{
  const out = {{}};
  for (const [k, v] of Object.entries(obj || {{}})) {{
    if (k.startsWith("__")) continue;
    out[k] = v;
  }}
  return out;
}}

function joinParamNames(arr) {{
  if (!Array.isArray(arr) || !arr.length) return "-";
  return arr.map(x => x.name + (x.required ? "*" : "")).join(", ");
}}

function joinModels(arr) {{
  if (!Array.isArray(arr) || !arr.length) return "-";
  return arr.join(", ");
}}

function shortListLabel(arr) {{
  if (!Array.isArray(arr) || !arr.length) return "-";
  return String(arr.length);
}}

function escapeHtml(value) {{
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}}

function isMultipartOp(op) {{
  const cts = Array.isArray(op?.request_content_types) ? op.request_content_types : [];
  return cts.includes("multipart/form-data") || (op?.default_content_type === "multipart/form-data");
}}

function isImagesEditsOp(op) {{
  return !!op && op.method === "POST" && op.path === "/v1/images/edits";
}}

function isVideosV1Op(op) {{
  return !!op && op.method === "POST" && op.path === "/v1/videos";
}}

function parseFileToken(value) {{
  const s = String(value || "").trim();
  const m = s.match(FILE_TOKEN_RE);
  if (!m) return null;
  return m[1];
}}

function getOpRuntimeFiles(opId) {{
  if (!RUNTIME_FILES[opId]) RUNTIME_FILES[opId] = {{}};
  return RUNTIME_FILES[opId];
}}

function extractFileFieldsFromCasesText(casesText) {{
  const parsed = safeJsonParse(casesText);
  if (!parsed.ok) return [];
  const cases = Array.isArray(parsed.value) ? parsed.value : [parsed.value];
  const fields = new Set();
  for (const c of cases) {{
    const raw = c && typeof c === "object" ? c : {{}};
    const payload = raw.__body && typeof raw.__body === "object" ? raw.__body : stripControlFields(raw);
    for (const [k, v] of Object.entries(payload || {{}})) {{
      if (typeof v !== "string") continue;
      const tokenField = parseFileToken(v);
      if (!tokenField) continue;
      fields.add(tokenField || k);
    }}
  }}
  return Array.from(fields);
}}

function getVideoPresetDefaultCasesText(key) {{
  const presetKey = key && VIDEO_MODE_PRESETS[key] ? key : VIDEO_PRESET_DEFAULT_KEY;
  const preset = VIDEO_MODE_PRESETS[presetKey] || [{{}}];
  return JSON.stringify(preset, null, 2);
}}

function normalizeVideoPresetState(st) {{
  if (!st || typeof st !== "object") return;
  if (!st.videoPreset || !VIDEO_MODE_PRESETS[st.videoPreset]) {{
    st.videoPreset = VIDEO_PRESET_DEFAULT_KEY;
  }}
  if (!st.videoPresetCases || typeof st.videoPresetCases !== "object") {{
    st.videoPresetCases = {{}};
  }}
}}

function videoPresetOptions(selected) {{
  const s = selected || VIDEO_PRESET_DEFAULT_KEY;
  return VIDEO_MODE_ITEMS
    .map((item) => `<option value="${{item.key}}" ${{item.key === s ? "selected" : ""}}>${{item.label || item.key}}</option>`)
    .join("");
}}

const COMMON_CONTENT_TYPES = [
  "application/json",
  "multipart/form-data",
  "application/x-www-form-urlencoded",
];

function contentTypeOptions(op, selected) {{
  const s = selected || "";
  const values = ["", s, op?.default_content_type || ""];
  if (Array.isArray(op?.request_content_types)) values.push(...op.request_content_types);
  values.push(...COMMON_CONTENT_TYPES);
  const unique = [];
  const seen = new Set();
  for (const value of values) {{
    const normalized = String(value || "").trim();
    if (seen.has(normalized)) continue;
    seen.add(normalized);
    unique.push(normalized);
  }}
  return unique
    .map((value) => `<option value="${{escapeHtml(value)}}" ${{value === s ? "selected" : ""}}>${{escapeHtml(value || "默认全局")}}</option>`)
    .join("");
}}

function ensureSelectOption(selectEl, value) {{
  const normalized = String(value || "").trim();
  if (!selectEl || !normalized) return;
  if (Array.from(selectEl.options).some((option) => option.value === normalized)) return;
  selectEl.appendChild(new Option(normalized, normalized));
}}

function renderApiList(filteredOps) {{
  const rows = filteredOps.map((op, idx) => {{
    const count = (op.path_params || []).length + (op.query_params || []).length + (op.header_params || []).length + (op.body_params || []).length;
    return `<tr>
      <td>${{idx + 1}}</td>
      <td><span class="m">${{op.method}}</span></td>
      <td><code>${{op.path}}</code></td>
      <td>${{op.summary || "(无名称)"}}</td>
      <td>${{joinModels(op.supported_models)}}</td>
      <td>${{count}}</td>
      <td>path: ${{joinParamNames(op.path_params)}}<br/>query: ${{joinParamNames(op.query_params)}}<br/>header: ${{joinParamNames(op.header_params)}}<br/>body: ${{joinParamNames(op.body_params)}}</td>
    </tr>`;
  }});
  apiListRoot.innerHTML = `<table class="api-table">
    <thead>
      <tr><th>#</th><th>Method</th><th>Path</th><th>名称</th><th>支持模型</th><th>参数数</th><th>参数明细(*必填)</th></tr>
    </thead>
    <tbody>${{rows.join("") || '<tr><td colspan="7">无匹配接口</td></tr>'}}</tbody>
  </table>`;
}}

function renderOps() {{
  const q = (el("filter").value || "").trim().toLowerCase();
  const selectedSet = new Set(getSelectedOpIds());
  const fragments = [];
  const filteredOps = [];
  let visible = 0;

  for (const op of OPS) {{
    const hay = `${{op.method}} ${{op.path}} ${{(op.tags || []).join(" ")}} ${{op.summary || ""}}`.toLowerCase();
    if (q && !hay.includes(q)) continue;
    if (selectedSet.size && !selectedSet.has(op.id)) continue;
    visible++;
    filteredOps.push(op);

    const tags = (op.tags || []).join(", ");
    const authHint = op.needs_auth ? "需要鉴权" : "可匿名";
    const modelsHint = joinModels(op.supported_models);
    const st = getOpInput(op);
    if (isVideosV1Op(op)) normalizeVideoPresetState(st);
    const pathHint = joinParamNames(op.path_params);
    const queryHint = joinParamNames(op.query_params);
    const headerHint = joinParamNames(op.header_params);
    const bodyHint = joinParamNames(op.body_params);
    const modelsLabel = shortListLabel(op.supported_models);
    const bodyLabel = shortListLabel(op.body_params);
    const displayedCasesText = isVideosV1Op(op)
      ? (st.videoPresetCases[st.videoPreset] || getVideoPresetDefaultCasesText(st.videoPreset))
      : (st.casesText || "[{{}}]");
    const driftCount = Number(op.drift_count || 0);
    const driftTypes = Array.isArray(op.drift_types) ? op.drift_types.join(", ") : "";
    const driftChip = driftCount > 0
      ? `<span class="chip warn">偏差告警: ${{driftCount}} (${{driftTypes || "unknown"}})</span>`
      : `<span class="chip ok">契约状态: 正常</span>`;
    const recentBadge = st.lastRunAt
      ? `<span class="recent-badge" title="${{escapeHtml(`${{st.lastRunAt}} | ${{st.lastResult || ""}}`)}}">最近 ⏱</span>`
      : "";

    const videoPresetMeta = isVideosV1Op(op)
      ? (VIDEO_MODE_ITEMS.find(item => item && item.key === st.videoPreset) || VIDEO_MODE_ITEMS[0] || null)
      : null;
    const videoPresetBlock = isVideosV1Op(op)
      ? `<div class="inline-tools">
          <select class="videoModeSelect">${{videoPresetOptions(st.videoPreset)}}</select>
          <button class="btn applyVideoMode">应用模式</button>
        </div>
        <div class="meta">${{(videoPresetMeta && videoPresetMeta.description) || "/v1/videos 快速参数模式：按扩展说明切换不同模型/渠道常见入参模板。"}}</div>`
      : "";
    const fileUploadBlock = isMultipartOp(op)
      ? `<div class="file-tools">
          <div class="head" style="margin-bottom:4px">
            <strong style="font-size:12px">文件占位上传</strong>
            <button class="btn scanFiles" style="padding:2px 8px">扫描@file占位</button>
          </div>
          <div class="meta">占位符格式：<code>@file:字段名</code>，例如 image 写 <code>@file:image</code>，mask 写 <code>@file:mask</code>。</div>
          <div class="file-list"></div>
          <input type="file" class="file-picker" style="display:none" />
        </div>`
      : "";
    const editsHint = isImagesEditsOp(op)
      ? `<div class="meta warn">/v1/images/edits 的 image 必须是文件上传，不支持 URL 字符串。</div>`
      : "";

    fragments.push(`
      <div class=\"op\" data-op-id=\"${{op.id}}\">
        <div class=\"head\">
          <div class=\"head-main\">
            <span class=\"m\">${{op.method}}</span>
            <span class=\"path\">${{op.path}}</span>
          </div>
          <div class=\"head-right\">${{recentBadge}}</div>
        </div>
        <div class=\"meta\">${{op.summary || "(无 summary)"}} | ${{authHint}}${{tags ? ` | tags: ${{tags}}` : ""}}</div>
        <div class=\"chips\">
          <span class=\"chip tip\" title="${{escapeHtml(modelsHint)}}">支持模型: ${{modelsLabel}}</span>
          ${{driftChip}}
          <span class=\"chip\">path: ${{pathHint}}</span>
          <span class=\"chip\">query: ${{queryHint}}</span>
          <span class=\"chip\">header: ${{headerHint}}</span>
          <span class=\"chip tip\" title="${{escapeHtml(bodyHint)}}">body: ${{bodyLabel}}</span>
        </div>
        <div class=\"row two op-run-row\" style=\"margin-top:8px\">
          <div>
            <label>自动填充参数用例(JSON，可多组 array)</label>
            <textarea class=\"cases\">${{displayedCasesText}}</textarea>
          </div>
          <div>
            <label>Content-Type</label>
            <select class=\"contentType\">${{contentTypeOptions(op, st.contentType)}}</select>
            ${{videoPresetBlock}}
            ${{fileUploadBlock}}
            ${{editsHint}}
            <div class=\"btns\">
              <button class=\"btn runOne\">验证该接口</button>
            </div>
          </div>
        </div>
        <div class=\"result\">${{st.lastResult || "尚未执行"}}</div>
      </div>
    `);
  }}

  opsRoot.innerHTML = fragments.join("\\n");
  renderApiList(filteredOps);
  bindCardInputs();
  bindRunOne();
  el("summary").textContent = `接口总数: ${{OPS.length}} | 当前可见: ${{visible}} | 多选筛选: ${{selectedSet.size || 0}} | 请求批次: ${{STATE.batches.length}}`;
}}

function bindCardInputs() {{
  const cards = Array.from(document.querySelectorAll(".op"));
  for (const card of cards) {{
    const opId = card.getAttribute("data-op-id");
    const op = OPS.find(x => x.id === opId);
    if (!op) continue;

    const casesEl = card.querySelector(".cases");
    const ctEl = card.querySelector(".contentType");
    const videoModeEl = card.querySelector(".videoModeSelect");
    const applyVideoModeEl = card.querySelector(".applyVideoMode");
    const scanFilesEl = card.querySelector(".scanFiles");
    const fileListEl = card.querySelector(".file-list");
    const filePickerEl = card.querySelector(".file-picker");
    const runtimeFiles = getOpRuntimeFiles(op.id);
    let currentPickField = "";

    const renderFileList = () => {{
      if (!fileListEl) return;
      const fields = extractFileFieldsFromCasesText(casesEl.value);
      if (!fields.length) {{
        fileListEl.innerHTML = '<div class="meta">当前用例未发现 @file:字段 占位。</div>';
        return;
      }}
      const rows = fields.map((field) => {{
        const f = runtimeFiles[field];
        const info = f ? `${{f.name}} (${{f.size}}B)` : "未选择文件";
        return `<div class="file-item" data-file-field="${{field}}">
          <span class="name">${{field}} -> ${{info}}</span>
          <span>
            <button class="btn pick-file" data-file-field="${{field}}" style="padding:2px 8px">选择文件</button>
            <button class="btn clear-file" data-file-field="${{field}}" style="padding:2px 8px">清除</button>
          </span>
        </div>`;
      }}).join("");
      fileListEl.innerHTML = rows;
    }};

    const save = () => {{
      const st = getOpInput(op);
      st.contentType = ctEl.value;
      if (videoModeEl && isVideosV1Op(op)) {{
        normalizeVideoPresetState(st);
        const key = videoModeEl.value || VIDEO_PRESET_DEFAULT_KEY;
        st.videoPreset = key;
        st.videoPresetCases[key] = casesEl.value;
        st.casesText = casesEl.value;
      }} else {{
        st.casesText = casesEl.value;
      }}
      persistState();
    }};

    casesEl.addEventListener("input", () => {{
      save();
      if (fileListEl) renderFileList();
    }});
    ctEl.addEventListener("change", save);
    if (videoModeEl && isVideosV1Op(op)) {{
      videoModeEl.addEventListener("change", () => {{
        const st = getOpInput(op);
        normalizeVideoPresetState(st);
        const prevKey = st.videoPreset || VIDEO_PRESET_DEFAULT_KEY;
        st.videoPresetCases[prevKey] = casesEl.value;
        const newKey = videoModeEl.value || VIDEO_PRESET_DEFAULT_KEY;
        const nextText = st.videoPresetCases[newKey] || getVideoPresetDefaultCasesText(newKey);
        casesEl.value = nextText;
        st.videoPreset = newKey;
        st.casesText = nextText;
        persistState();
      }});
    }} else if (videoModeEl) {{
      videoModeEl.addEventListener("change", save);
    }}
    if (applyVideoModeEl && videoModeEl) {{
      applyVideoModeEl.addEventListener("click", () => {{
        const key = videoModeEl.value || VIDEO_PRESET_DEFAULT_KEY;
        const st = getOpInput(op);
        normalizeVideoPresetState(st);
        casesEl.value = getVideoPresetDefaultCasesText(key);
        const presetMeta = VIDEO_MODE_ITEMS.find(item => item && item.key === key) || null;
        const nextContentType = (presetMeta && presetMeta.content_type) ? presetMeta.content_type : "application/json";
        ensureSelectOption(ctEl, nextContentType);
        ctEl.value = nextContentType;
        st.videoPresetCases[key] = casesEl.value;
        save();
        if (fileListEl) renderFileList();
      }});
    }}

    if (scanFilesEl) {{
      scanFilesEl.addEventListener("click", () => {{
        renderFileList();
      }});
    }}

    if (fileListEl && filePickerEl) {{
      fileListEl.addEventListener("click", (ev) => {{
        const target = ev.target;
        if (!(target instanceof HTMLElement)) return;
        const field = target.getAttribute("data-file-field") || "";
        if (!field) return;
        if (target.classList.contains("pick-file")) {{
          currentPickField = field;
          filePickerEl.click();
        }} else if (target.classList.contains("clear-file")) {{
          delete runtimeFiles[field];
          renderFileList();
        }}
      }});
      filePickerEl.addEventListener("change", () => {{
        const f = filePickerEl.files && filePickerEl.files[0];
        if (!f || !currentPickField) return;
        runtimeFiles[currentPickField] = f;
        currentPickField = "";
        filePickerEl.value = "";
        renderFileList();
      }});
      renderFileList();
    }}
  }}
}}

function normalizeCaseInput(oneCase) {{
  if (!oneCase || typeof oneCase !== "object") return {{}};
  if (oneCase.case && typeof oneCase.case === "object") return oneCase.case;
  return oneCase;
}}

function buildRequest(op, oneCase, contentType, token, baseUrl, runtimeFiles) {{
  const rawCase = normalizeCaseInput(oneCase);
  const pathVars = rawCase.__path && typeof rawCase.__path === "object" ? rawCase.__path : {{}};
  const queryVars = rawCase.__query && typeof rawCase.__query === "object" ? rawCase.__query : {{}};
  const extraHeaders = rawCase.__headers && typeof rawCase.__headers === "object" ? rawCase.__headers : {{}};

  let urlPath = op.path;
  for (const p of op.path_params || []) {{
    const name = p.name;
    const val = pathVars[name] ?? `sample_${{name}}`;
    urlPath = urlPath.split("{" + name + "}").join(encodeURIComponent(String(val)));
  }}

  const url = new URL((baseUrl || "").replace(/\\/$/, "") + urlPath);
  for (const p of op.query_params || []) {{
    const v = queryVars[p.name];
    if (v !== undefined && v !== null && String(v) !== "") {{
      url.searchParams.set(p.name, String(v));
    }}
  }}

  const headers = {{ ...extraHeaders }};
  if (token) headers["Authorization"] = `Bearer ${{token}}`;

  const init = {{ method: op.method, headers }};

  const fileSummary = {{}};
  if (!["GET", "HEAD"].includes(op.method)) {{
    const payload = rawCase.__body && typeof rawCase.__body === "object"
      ? rawCase.__body
      : stripControlFields(rawCase);

    const finalContentType = contentType || "application/json";

    if (finalContentType === "application/json") {{
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(payload);
    }} else if (finalContentType === "application/x-www-form-urlencoded") {{
      headers["Content-Type"] = "application/x-www-form-urlencoded";
      const usp = new URLSearchParams();
      for (const [k, v] of Object.entries(payload || {{}})) usp.set(k, String(v));
      init.body = usp.toString();
    }} else if (finalContentType === "multipart/form-data") {{
      const fd = new FormData();
      const missingFields = [];
      for (const [k, v] of Object.entries(payload || {{}})) {{
        if (v === null || v === undefined) continue;
        if (typeof v === "string") {{
          const tokenField = parseFileToken(v);
          if (tokenField) {{
            const f = runtimeFiles ? runtimeFiles[tokenField] : null;
            if (!f) {{
              missingFields.push(tokenField);
              continue;
            }}
            fd.append(k, f, f.name);
            fileSummary[k] = {{ name: f.name, size: f.size, type: f.type || "" }};
            continue;
          }}
        }}
        if (typeof v === "object") fd.append(k, JSON.stringify(v));
        else fd.append(k, String(v));
      }}
      if (missingFields.length) {{
        throw new Error(`缺少文件绑定: ${{Array.from(new Set(missingFields)).join(", ")}}`);
      }}
      init.body = fd;
    }} else {{
      headers["Content-Type"] = finalContentType;
      init.body = JSON.stringify(payload);
    }}
  }}

  return {{ url: url.toString(), init, fileSummary }};
}}

async function fetchWithTimeout(url, init, timeoutMs) {{
  const controller = new AbortController();
  const safeTimeout = normalizeTimeoutMs(timeoutMs);
  const t = setTimeout(() => controller.abort(), safeTimeout);
  try {{
    const resp = await fetch(url, {{ ...init, signal: controller.signal }});
    const text = await resp.text();
    let parsed = text;
    try {{ parsed = JSON.parse(text); }} catch (_err) {{}}
    return {{ ok: resp.ok, status: resp.status, data: parsed }};
  }} finally {{
    clearTimeout(t);
  }}
}}

function trimPreview(obj, max = 1200) {{
  let s = "";
  if (typeof obj === "string") s = obj;
  else s = JSON.stringify(obj, null, 2);
  return s.length <= max ? s : (s.slice(0, max) + " ...<truncated>");
}}

function toLogText(obj, max = 120000) {{
  let s = "";
  if (typeof obj === "string") s = obj;
  else s = JSON.stringify(obj, null, 2);
  if (s.length <= max) return s;
  return s.slice(0, max) + " ...<storage-truncated>";
}}

function normalizeTimeoutMs(value) {{
  const n = Number(value);
  if (!Number.isFinite(n) || n <= 0) return 300000;
  return Math.floor(n);
}}

function newBatch(mode, targetCount) {{
  return {{ id: uid(), time: nowIso(), mode, target_count: targetCount, ok_count: 0, fail_count: 0, entries: [] }};
}}

function commitBatch(batch) {{
  STATE.batches.unshift(batch);
  if (STATE.batches.length > BATCH_LIMIT) STATE.batches = STATE.batches.slice(0, BATCH_LIMIT);
  persistState();
  renderBatches();
  renderOps();
}}

async function executeOp(card, op, batch) {{
  const resultEl = card.querySelector(".result");
  const casesText = card.querySelector(".cases").value;
  const ct = (card.querySelector(".contentType").value || "").trim() || (el("defaultContentType").value || "application/json");
  const timeoutMs = normalizeTimeoutMs(el("timeout").value);
  const token = (el("token").value || "").trim();
  const baseUrl = (el("baseUrl").value || "").trim();
  const runtimeFiles = getOpRuntimeFiles(op.id);

  const parsed = safeJsonParse(casesText);
  if (!parsed.ok) {{
    const msg = `JSON 解析失败: ${{parsed.error}}`;
    resultEl.innerHTML = `<span class=\"err\">${{msg}}</span>`;
    const st = getOpInput(op);
    st.lastResult = msg;
    persistState();
    return;
  }}

  const cases = Array.isArray(parsed.value) ? parsed.value : [parsed.value];
  if (!cases.length) {{
    const msg = "未提供用例，跳过";
    resultEl.innerHTML = `<span class=\"warn\">${{msg}}</span>`;
    const st = getOpInput(op);
    st.lastResult = msg;
    persistState();
    return;
  }}

  let okCount = 0;
  let failCount = 0;
  for (let i = 0; i < cases.length; i++) {{
    const c = normalizeCaseInput(cases[i] || {{}});
    const t0 = performance.now();
    let reqUrl = op.path;
    try {{
      const req = buildRequest(op, c, ct, token, baseUrl, runtimeFiles);
      reqUrl = req.url;
      const resp = await fetchWithTimeout(req.url, req.init, timeoutMs);
      const cost = Math.round(performance.now() - t0);
      const reqFull = toLogText({{ case: c, files: req.fileSummary || {{}} }});
      const respFull = toLogText(resp.data);
      const reqPreview = trimPreview(reqFull);
      const respPreview = trimPreview(respFull);
      if (resp.ok) {{
        batch.ok_count += 1;
        okCount += 1;
      }} else {{
        batch.fail_count += 1;
        failCount += 1;
      }}
      batch.entries.push({{ method: op.method, path: op.path, case_index: i + 1, status: resp.status, cost_ms: cost, url: req.url, req_preview: reqPreview, resp_preview: respPreview, req_full: reqFull, resp_full: respFull }});
    }} catch (err) {{
      const cost = Math.round(performance.now() - t0);
      const e = String(err);
      const errorText = e.includes("AbortError")
        ? `${{e}} (timeout=${{timeoutMs}}ms，若上传较大文件请调大超时)`
        : e;
      batch.fail_count += 1;
      failCount += 1;
      const reqFull = toLogText(c);
      const respFull = toLogText(errorText);
      batch.entries.push({{ method: op.method, path: op.path, case_index: i + 1, status: "ERR", cost_ms: cost, url: reqUrl, req_preview: trimPreview(reqFull), resp_preview: trimPreview(respFull), req_full: reqFull, resp_full: respFull }});
    }}
  }}

  const finalText = `cases=${{cases.length}} | ok=${{okCount}} | fail=${{failCount}}`;
  resultEl.innerHTML = finalText;
  const st = getOpInput(op);
  st.casesText = casesText;
  st.contentType = card.querySelector(".contentType").value;
  st.lastResult = finalText;
  st.lastRunAt = nowIso();
  persistState();
}}

function bindRunOne() {{
  const cards = Array.from(document.querySelectorAll(".op"));
  for (const card of cards) {{
    const opId = card.getAttribute("data-op-id");
    const op = OPS.find(x => x.id === opId);
    if (!op) continue;
    card.querySelector(".runOne").addEventListener("click", async () => {{
      const batch = newBatch("single", 1);
      await executeOp(card, op, batch);
      commitBatch(batch);
    }});
  }}
}}

el("clearBatches").addEventListener("click", () => {{
  STATE.batches = [];
  persistState();
  renderBatches();
  renderOps();
}});
el("openSettings").addEventListener("click", () => el("settingsModal").classList.add("open"));
el("closeSettings").addEventListener("click", () => el("settingsModal").classList.remove("open"));
el("openApiList").addEventListener("click", () => el("apiListModal").classList.add("open"));
el("closeApiList").addEventListener("click", () => el("apiListModal").classList.remove("open"));
el("openOpFilter").addEventListener("click", () => {{
  el("opFilterModal").classList.add("open");
  renderOpFilterList();
}});
el("closeOpFilter").addEventListener("click", () => el("opFilterModal").classList.remove("open"));
el("opFilterSearch").addEventListener("input", () => renderOpFilterList());
el("selectAllFilteredOps").addEventListener("click", () => {{
  const q = (el("opFilterSearch").value || "").trim().toLowerCase();
  const set = new Set(getSelectedOpIds());
  for (const op of OPS) {{
    const hay = `${{op.method}} ${{op.path}} ${{op.summary || ""}} ${{(op.tags || []).join(" ")}}`.toLowerCase();
    if (!q || hay.includes(q)) set.add(op.id);
  }}
  STATE.global.selectedOps = Array.from(set);
  persistState();
  renderOpFilterList();
  renderOps();
}});
el("clearAllFilteredOps").addEventListener("click", () => {{
  STATE.global.selectedOps = [];
  persistState();
  renderOpFilterList();
  renderOps();
}});
el("clearCache").addEventListener("click", () => {{
  localStorage.removeItem(LS_KEY);
  STATE = defaultState();
  initGlobalInputs();
  persistState();
  renderBatches();
  renderOps();
}});

setInterval(refreshRecentBatchClasses, 60 * 1000);
initGlobalInputs();
renderBatches();
renderOps();
</script>
</body>
</html>
"""


def _build_test_docs_data_js(ops: List[Dict[str, Any]], base_url: str) -> str:
    payload = {
        "OPS": ops,
        "DEFAULT_BASE_URL": base_url,
        "DEFAULT_LITELLM_BASE_URL": DEFAULT_LITELLM_BASE_URL,
        "DEFAULT_LITELLM_API_KEY": DEFAULT_LITELLM_API_KEY,
    }
    payload = _format_json_code_fences_in_obj(payload)
    return "window.TEST_DOCS_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n"


def generate_test_docs_html(
    spec: Dict[str, Any],
    output: Path,
    interface_extensions: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    servers = spec.get("servers") or []
    base_url = ""
    if isinstance(servers, list) and servers and isinstance(servers[0], dict):
        base_url = str(servers[0].get("url") or "")

    ops = _collect_ops(spec, interface_extensions=interface_extensions)
    data_js = _build_test_docs_data_js(ops, base_url=base_url)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(data_js, encoding="utf-8-sig")
    return {
        "output": str(output),
        "endpoint_count": len(ops),
        "base_url": base_url,
    }
