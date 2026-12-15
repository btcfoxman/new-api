#!/usr/bin/env python3
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import write_json


def _extract_struct(source: str, struct_name: str) -> str:
    pattern = re.compile(rf"type\s+{re.escape(struct_name)}\s+struct\s*\{{(.*?)\n\}}", re.DOTALL)
    m = pattern.search(source)
    if not m:
        return ""
    return m.group(1)


def _go_type_to_schema(go_type: str) -> Dict[str, Any]:
    t = go_type.strip()
    while t.startswith("*"):
        t = t[1:]
    if t.startswith("[]"):
        item_type = t[2:]
        return {"type": "array", "items": _go_type_to_schema(item_type)}
    if t.startswith("map["):
        return {"type": "object", "additionalProperties": True}

    lower = t.lower()
    if lower in {"string"}:
        return {"type": "string"}
    if lower in {"int", "int8", "int16", "int32", "int64", "uint", "uint8", "uint16", "uint32", "uint64"}:
        return {"type": "integer"}
    if lower in {"float32", "float64"}:
        return {"type": "number"}
    if lower in {"bool", "boolean"}:
        return {"type": "boolean"}
    return {"type": "object"}


def _parse_struct_fields(file_path: Path, struct_name: str) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    text = file_path.read_text(encoding="utf-8", errors="ignore")
    body = _extract_struct(text, struct_name)
    if not body:
        return {}, []

    properties: Dict[str, Dict[str, Any]] = {}
    required: List[str] = []
    field_pattern = re.compile(
        r'^\s*(\w+)\s+([^\s`]+)\s+`([^`]+)`(?:\s*//\s*(.*))?\s*$'
    )
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        m = field_pattern.match(raw)
        if not m:
            continue
        _, go_type, tags, inline_comment = m.groups()
        json_m = re.search(r'json:"([^"]+)"', tags)
        if not json_m:
            continue
        json_tag = json_m.group(1)
        json_name = json_tag.split(",")[0].strip()
        if not json_name or json_name == "-":
            continue
        omit_empty = "omitempty" in json_tag

        schema = _go_type_to_schema(go_type)
        ex_m = re.search(r'example:"([^"]*)"', tags)
        if ex_m:
            example_text = ex_m.group(1)
            if schema.get("type") == "integer":
                try:
                    schema["example"] = int(float(example_text))
                except ValueError:
                    schema["example"] = example_text
            elif schema.get("type") == "number":
                try:
                    schema["example"] = float(example_text)
                except ValueError:
                    schema["example"] = example_text
            elif schema.get("type") == "boolean":
                schema["example"] = example_text.lower() == "true"
            else:
                schema["example"] = example_text
        if inline_comment:
            schema["description"] = inline_comment.strip()

        properties[json_name] = schema
        if not omit_empty:
            required.append(json_name)

    return properties, required


def generate_contract(repo_root: Path) -> Dict[str, Any]:
    dto_video = repo_root / "new-api" / "dto" / "video.go"
    dto_openai_video = repo_root / "new-api" / "dto" / "openai_video.go"
    relay_info = repo_root / "new-api" / "relay" / "common" / "relay_info.go"

    task_props, task_required = _parse_struct_fields(relay_info, "TaskSubmitReq")
    video_props, video_required = _parse_struct_fields(dto_video, "VideoRequest")
    openai_video_props, openai_video_required = _parse_struct_fields(dto_openai_video, "OpenAIVideo")

    merged_props: Dict[str, Any] = {}
    merged_props.update(video_props)
    merged_props.update(task_props)
    if "input_reference" not in merged_props:
        merged_props["input_reference"] = {"type": "string", "format": "binary", "description": "Sora reference file"}
    if "image" in merged_props and merged_props["image"].get("type") == "string":
        merged_props["image"]["format"] = "binary"
    if "images" in merged_props:
        merged_props["images"] = {
            "type": "array",
            "description": "Multiple reference images (URL or uploaded files)",
            "items": {"type": "string"},
        }

    # /v1/videos OpenAI-compatible path is validated at runtime by model + prompt.
    # Do not over-constrain by reusing strict DTO-required fields that belong to other flows.
    merged_required = ["model", "prompt"]

    request_example = {
        "model": "sora-2",
        "prompt": "A cinematic drone shot over snowy mountains at sunrise",
        "seconds": "8",
        "size": "1280x720",
        "n": 1,
        "response_format": "url",
    }

    response_required = sorted(set(openai_video_required + ["id", "object", "model", "status"]))
    response_example = {
        "id": "video_abc123",
        "object": "video",
        "model": "sora-2",
        "status": "queued",
        "progress": 0,
        "created_at": 1764347090922,
        "seconds": "8",
    }

    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "sources": {
            "task_submit_req": str(relay_info),
            "video_request": str(dto_video),
            "openai_video": str(dto_openai_video),
        },
        "paths": {
            "/v1/videos": {
                "post": {
                    "summary": "创建视频",
                    "description": "OpenAI Sora 兼容格式的视频生成接口。支持文生视频与图/视频参考生成模式。",
                    "tag": "视频生成sora兼容格式",
                    "request": {
                        "content_type": "multipart/form-data",
                        "schema": {
                            "type": "object",
                            "properties": merged_props,
                            "required": merged_required,
                        },
                        "example": request_example,
                    },
                    "response_200": {
                        "description": "成功创建视频任务",
                        "schema": {
                            "type": "object",
                            "properties": openai_video_props,
                            "required": response_required,
                        },
                        "example": response_example,
                    },
                }
            }
        },
    }


def _deep_merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge_dict(out[k], v)
        else:
            out[k] = v
    return out


def _load_json_file(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _merge_litellm_contract(base_contract: Dict[str, Any], litellm_contract_path: Optional[Path]) -> Dict[str, Any]:
    if not litellm_contract_path or not litellm_contract_path.exists():
        return base_contract
    ext = _load_json_file(litellm_contract_path)
    if not ext:
        return base_contract

    merged = _deep_merge_dict(base_contract, ext)
    sources = merged.get("sources")
    if not isinstance(sources, dict):
        sources = {}
    sources["litellm_channel_contract"] = str(litellm_contract_path)
    merged["sources"] = sources
    return merged


def _get_op(contract: Dict[str, Any], path: str, method: str) -> Dict[str, Any]:
    paths = contract.get("paths")
    if not isinstance(paths, dict):
        return {}
    path_item = paths.get(path)
    if not isinstance(path_item, dict):
        return {}
    op = path_item.get(method.lower())
    return op if isinstance(op, dict) else {}


def _request_props(op: Dict[str, Any]) -> set[str]:
    req = op.get("request")
    if not isinstance(req, dict):
        return set()
    schema = req.get("schema")
    if not isinstance(schema, dict):
        return set()
    props = schema.get("properties")
    if not isinstance(props, dict):
        return set()
    return {str(k) for k in props.keys()}


def _response_props(op: Dict[str, Any]) -> set[str]:
    resp = op.get("response_200")
    if not isinstance(resp, dict):
        return set()
    schema = resp.get("schema")
    if not isinstance(schema, dict):
        return set()
    props = schema.get("properties")
    if not isinstance(props, dict):
        return set()
    return {str(k) for k in props.keys()}


def compare_contracts(middleware_contract: Dict[str, Any], litellm_contract: Dict[str, Any]) -> Dict[str, Any]:
    issues: List[Dict[str, Any]] = []
    litellm_paths = litellm_contract.get("paths")
    if not isinstance(litellm_paths, dict):
        return {"status": "no_litellm_paths", "issues": issues}

    for path, path_item in litellm_paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, _ in path_item.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete", "options", "head"}:
                continue
            l_op = _get_op(litellm_contract, path, method)
            m_op = _get_op(middleware_contract, path, method)
            if not m_op:
                issues.append(
                    {
                        "type": "missing_endpoint",
                        "severity": "needs_middleware_change",
                        "path": path,
                        "method": method.upper(),
                        "message": "LiteLLM endpoint exists but middleware contract does not expose it.",
                    }
                )
                continue

            l_req = _request_props(l_op)
            m_req = _request_props(m_op)
            req_gap = sorted(l_req - m_req)
            if req_gap:
                issues.append(
                    {
                        "type": "missing_request_fields",
                        "severity": "needs_middleware_change",
                        "path": path,
                        "method": method.upper(),
                        "fields": req_gap,
                        "message": "LiteLLM request fields are not supported by middleware contract.",
                    }
                )

            l_resp = _response_props(l_op)
            m_resp = _response_props(m_op)
            resp_gap = sorted(l_resp - m_resp)
            if resp_gap:
                issues.append(
                    {
                        "type": "missing_response_fields",
                        "severity": "needs_middleware_change",
                        "path": path,
                        "method": method.upper(),
                        "fields": resp_gap,
                        "message": "LiteLLM response fields are not represented in middleware contract.",
                    }
                )

    return {
        "status": "ok" if not issues else "incompatible",
        "issues": issues,
        "summary": {
            "issue_count": len(issues),
            "needs_middleware_change": len([x for x in issues if x.get("severity") == "needs_middleware_change"]),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate public API contract from upstream Go code.")
    parser.add_argument("--repo-root", default="", help="Repository root path")
    parser.add_argument("--output", required=True, help="Output contract json path")
    parser.add_argument(
        "--litellm-channel-contract",
        default="",
        help="Optional JSON contract exported from LiteLLM channels (higher priority than new-api extracted contract)",
    )
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[2]
    output = Path(args.output).resolve()
    litellm_contract = Path(args.litellm_channel_contract).resolve() if args.litellm_channel_contract else None

    contract = generate_contract(repo_root)
    contract = _merge_litellm_contract(contract, litellm_contract)
    write_json(output, contract)
    print(f"Public API contract generated: {output}")


if __name__ == "__main__":
    main()
