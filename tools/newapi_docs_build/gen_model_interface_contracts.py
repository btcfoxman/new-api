#!/usr/bin/env python3
import argparse
import copy
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import yaml

from common import write_json

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "options", "head")
CHANNEL_SUFFIX_RE = re.compile(r"-(wtapi|ywapi|bdwapi|aiapi|hmapi|dyuapi)(-(stable|official))?$", re.IGNORECASE)
OPENAI_DOWNSTREAM_PATHS = {
    "/v1/videos",
    "/v1/videos/{task_id}",
    "/v1/videos/{task_id}/content",
    "/v1/images/generations",
    "/v1/images/edits",
    "/v1beta/models",
}


def _is_openai_downstream_path(path: str) -> bool:
    p = str(path or "").strip().lower()
    if p in {x.lower() for x in OPENAI_DOWNSTREAM_PATHS}:
        return True
    if p.startswith("/v1/videos"):
        return True
    if p.startswith("/v1/images/"):
        return True
    if p.startswith("/v1beta/models"):
        return True
    return False


def normalize_model_name(name: str) -> str:
    s = str(name or "").strip().lower().replace("_", "-")
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-{2,}", "-", s)
    return s


def strip_channel_suffix(name: str) -> str:
    return CHANNEL_SUFFIX_RE.sub("", normalize_model_name(name))


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _walk(obj: Any) -> Iterable[Any]:
    yield obj
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk(item)


def _collect_models_from_schema(schema: Any) -> set[str]:
    out: set[str] = set()
    for node in _walk(schema):
        if not isinstance(node, dict):
            continue
        m = node.get("model")
        if isinstance(m, str) and m.strip():
            out.add(normalize_model_name(m))
        if "enum" in node and isinstance(node.get("enum"), list):
            # Heuristic: when node itself is model schema, enum values are model IDs.
            enum_values = [str(x) for x in node["enum"] if isinstance(x, (str, int, float))]
            if enum_values and any("veo" in x.lower() or "sora" in x.lower() or "seedance" in x.lower() or "banana" in x.lower() or "kling" in x.lower() for x in enum_values):
                out.update(normalize_model_name(x) for x in enum_values)
        props = node.get("properties")
        if isinstance(props, dict):
            model_prop = props.get("model")
            if isinstance(model_prop, dict):
                enum = model_prop.get("enum")
                if isinstance(enum, list):
                    out.update(normalize_model_name(str(x)) for x in enum if str(x).strip())
                for key in ("example", "default", "const"):
                    v = model_prop.get(key)
                    if isinstance(v, str) and v.strip():
                        out.add(normalize_model_name(v))
    return out


def _extract_request_schema(op: Dict[str, Any]) -> Dict[str, Any]:
    rb = _as_dict(op.get("requestBody"))
    content = _as_dict(rb.get("content"))
    for media in ("application/json", "multipart/form-data", "application/x-www-form-urlencoded"):
        media_obj = _as_dict(content.get(media))
        schema = media_obj.get("schema")
        if isinstance(schema, dict):
            return schema
    for media_obj in content.values():
        if isinstance(media_obj, dict) and isinstance(media_obj.get("schema"), dict):
            return media_obj["schema"]
    return {}


def _extract_response_schema(op: Dict[str, Any]) -> Dict[str, Any]:
    responses = _as_dict(op.get("responses"))
    resp_200 = _as_dict(responses.get("200") or responses.get("201") or responses.get("default"))
    content = _as_dict(resp_200.get("content"))
    app_json = _as_dict(content.get("application/json"))
    schema = app_json.get("schema")
    if isinstance(schema, dict):
        return schema
    for media_obj in content.values():
        if isinstance(media_obj, dict) and isinstance(media_obj.get("schema"), dict):
            return media_obj["schema"]
    return {}


def _extract_examples(op: Dict[str, Any]) -> Any:
    rb = _as_dict(op.get("requestBody"))
    content = _as_dict(rb.get("content"))
    result: Dict[str, Any] = {}
    for media, media_obj in content.items():
        if not isinstance(media_obj, dict):
            continue
        if "example" in media_obj:
            result[f"{media}.example"] = media_obj["example"]
        if "examples" in media_obj:
            result[f"{media}.examples"] = media_obj["examples"]
    return result


def _resolve_ref(spec: Dict[str, Any], schema: Any, depth: int = 0) -> Any:
    if depth > 12:
        return schema
    if isinstance(schema, dict):
        ref = schema.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/"):
            node: Any = spec
            ok = True
            for part in ref.lstrip("#/").split("/"):
                if isinstance(node, dict) and part in node:
                    node = node[part]
                else:
                    ok = False
                    break
            if ok:
                return _resolve_ref(spec, copy.deepcopy(node), depth + 1)
            return schema
        out: Dict[str, Any] = {}
        for k, v in schema.items():
            if k == "$ref":
                continue
            out[k] = _resolve_ref(spec, v, depth + 1)
        return out
    if isinstance(schema, list):
        return [_resolve_ref(spec, x, depth + 1) for x in schema]
    return schema


def _flatten_schema_types(schema: Any, prefix: str = "") -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not isinstance(schema, dict):
        return out
    t = str(schema.get("type") or "").strip()
    if prefix:
        out[prefix] = t or "object"
    props = schema.get("properties")
    if isinstance(props, dict):
        for name, child in props.items():
            if not isinstance(name, str):
                continue
            # Skip malformed pseudo keys from loose upstream specs, e.g. "-- 参数"
            if name.strip().startswith("--") or re.search(r"\s", name):
                continue
            child_prefix = f"{prefix}.{name}" if prefix else str(name)
            out.update(_flatten_schema_types(child, child_prefix))
    items = schema.get("items")
    if isinstance(items, dict):
        arr_prefix = f"{prefix}[]" if prefix else "[]"
        out.update(_flatten_schema_types(items, arr_prefix))
    for k in ("oneOf", "anyOf", "allOf"):
        vals = schema.get(k)
        if isinstance(vals, list):
            for idx, child in enumerate(vals):
                branch_prefix = f"{prefix}<{k}:{idx}>" if prefix else f"<{k}:{idx}>"
                out.update(_flatten_schema_types(child, branch_prefix))
    return out


def _flatten_required_paths(schema: Any, prefix: str = "") -> Set[str]:
    required_paths: Set[str] = set()
    if not isinstance(schema, dict):
        return required_paths
    required = schema.get("required")
    props = schema.get("properties")
    if isinstance(required, list):
        for name in required:
            if isinstance(name, str):
                if name.strip().startswith("--") or re.search(r"\s", name):
                    continue
                required_paths.add(f"{prefix}.{name}" if prefix else name)
    if isinstance(props, dict):
        for name, child in props.items():
            if not isinstance(name, str):
                continue
            if name.strip().startswith("--") or re.search(r"\s", name):
                continue
            child_prefix = f"{prefix}.{name}" if prefix else str(name)
            required_paths |= _flatten_required_paths(child, child_prefix)
    items = schema.get("items")
    if isinstance(items, dict):
        arr_prefix = f"{prefix}[]" if prefix else "[]"
        required_paths |= _flatten_required_paths(items, arr_prefix)
    return required_paths


def _collect_models_from_op(op: Dict[str, Any]) -> set[str]:
    req_schema = _extract_request_schema(op)
    models = _collect_models_from_schema(req_schema)
    models.update(_collect_models_from_schema(_extract_examples(op)))
    return {m for m in models if m}


def extract_ops_from_openapi(spec: Dict[str, Any], source: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    paths = spec.get("paths")
    if not isinstance(paths, dict):
        return out
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method in HTTP_METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            request_schema = _extract_request_schema(op)
            response_schema = _extract_response_schema(op)
            request_schema_resolved = _resolve_ref(spec, request_schema)
            response_schema_resolved = _resolve_ref(spec, response_schema)
            models = sorted(_collect_models_from_op(op))
            out.append(
                {
                    "source": source,
                    "path": path,
                    "method": method.upper(),
                    "summary": str(op.get("summary") or ""),
                    "tags": [str(x) for x in (op.get("tags") or []) if str(x).strip()],
                    "model_candidates": models,
                    "request_schema": request_schema_resolved,
                    "response_schema_200": response_schema_resolved,
                    "request_field_types": _flatten_schema_types(request_schema_resolved),
                    "response_field_types_200": _flatten_schema_types(response_schema_resolved),
                    "request_required_fields": sorted(_flatten_required_paths(request_schema_resolved)),
                    "response_required_fields_200": sorted(_flatten_required_paths(response_schema_resolved)),
                }
            )
    return out


def extract_upstream_ops_from_markdown(tmp_dir: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for md in sorted(tmp_dir.glob("*.md")):
        text = md.read_text(encoding="utf-8", errors="ignore")
        blocks = re.findall(r"```yaml\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
        for idx, block in enumerate(blocks):
            try:
                spec = yaml.safe_load(block)
            except Exception:
                continue
            if not isinstance(spec, dict) or "paths" not in spec:
                continue
            source = f"{md.name}#block{idx}"
            out.extend(extract_ops_from_openapi(spec, source=source))
    return out


def _split_litellm_and_upstream_ops(tmp_ops: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    litellm_ops: List[Dict[str, Any]] = []
    upstream_ops: List[Dict[str, Any]] = []
    for op in tmp_ops:
        path = str(op.get("path") or "").lower()
        if path.startswith("/volc/") or path.startswith("/seedance/") or path.startswith("/fal-ai/"):
            upstream_ops.append(op)
        else:
            litellm_ops.append(op)
    if not upstream_ops:
        # fallback: if no explicit vendor path found, treat all tmp ops as litellm outputs
        upstream_ops = []
    return litellm_ops, upstream_ops


def load_fallback_map(seed_plan: Path) -> Dict[str, List[str]]:
    if not seed_plan.exists():
        return {}
    payload = json.loads(seed_plan.read_text(encoding="utf-8"))
    fallback_map = (((payload.get("litellm") or {}).get("fallback_map")) or {})
    out: Dict[str, List[str]] = {}
    if isinstance(fallback_map, dict):
        for k, v in fallback_map.items():
            key = normalize_model_name(k)
            if isinstance(v, list):
                out[key] = [normalize_model_name(str(x)) for x in v if str(x).strip()]
    return out


def _family_hint(model: str) -> str:
    m = normalize_model_name(model)
    if any(x in m for x in ("banana", "image", "dall-e", "qwen-image")):
        return "image"
    if any(x in m for x in ("veo", "sora", "seedance", "kling", "video")):
        return "video"
    return ""


def _score_model_to_op(model: str, op: Dict[str, Any]) -> int:
    target = normalize_model_name(model)
    target_base = strip_channel_suffix(target)
    candidates = [normalize_model_name(x) for x in (op.get("model_candidates") or [])]
    candidates_base = [strip_channel_suffix(x) for x in candidates]

    score = 0
    if target in candidates:
        score = max(score, 100)
    if target_base in candidates:
        score = max(score, 95)
    if target in candidates_base or target_base in candidates_base:
        score = max(score, 90)

    for c in candidates + candidates_base:
        if c.startswith(target_base) or target_base.startswith(c):
            score = max(score, 70)
        if target_base and (target_base in c or c in target_base):
            score = max(score, 60)

    family = _family_hint(target)
    path_lower = str(op.get("path") or "").lower()
    summary_lower = str(op.get("summary") or "").lower()
    tags_lower = " ".join(str(x).lower() for x in (op.get("tags") or []))
    op_blob = f"{path_lower} {summary_lower} {tags_lower}"
    if family == "image" and "image" in path_lower + summary_lower:
        score += 8
    if family == "video" and "video" in path_lower + summary_lower:
        score += 8

    # Vendor/model-family hints to avoid mapping all video models to /v1/videos.
    if "seedance" in target and ("seedance" in op_blob or "/api/v3/contents" in path_lower):
        score += 60
    if "veo" in target and ("veo" in op_blob or "/api/v3/veo" in path_lower):
        score += 60
    if "sora" in target and ("/v1/videos" in path_lower or "sora" in op_blob):
        score += 40
    if "kling" in target and ("kling" in op_blob):
        score += 50
    if "banana" in target and ("gemini" in op_blob or "/v1beta/models/{model}:generatecontent" in path_lower):
        score += 50
    return score


def map_model_to_ops(model: str, ops: List[Dict[str, Any]], top_k: int = 3) -> List[Dict[str, Any]]:
    scored: List[Tuple[int, Dict[str, Any]]] = []
    for op in ops:
        s = _score_model_to_op(model, op)
        if s > 0:
            scored.append((s, op))
    scored.sort(key=lambda x: x[0], reverse=True)
    result: List[Dict[str, Any]] = []
    for score, op in scored[:top_k]:
        item = dict(op)
        item["confidence"] = score
        result.append(item)
    return result


def _best_upstream_for_alias(alias: str, upstream_ops: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    hits = map_model_to_ops(alias, upstream_ops, top_k=1)
    return hits[0] if hits else None


def _compare_interface_fields(
    model: str,
    middleware_op: Dict[str, Any],
    upstream_op: Dict[str, Any],
    upstream_alias: str,
) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []
    middleware_path = str(middleware_op.get("path") or "")
    upstream_path = str(upstream_op.get("path") or "")
    ignore_param_diff = _is_openai_downstream_path(middleware_path) and upstream_path != middleware_path

    mid_req_types = {str(k): str(v) for k, v in _as_dict(middleware_op.get("request_field_types")).items()}
    up_req_types = {str(k): str(v) for k, v in _as_dict(upstream_op.get("request_field_types")).items()}
    mid_res_types = {str(k): str(v) for k, v in _as_dict(middleware_op.get("response_field_types_200")).items()}
    up_res_types = {str(k): str(v) for k, v in _as_dict(upstream_op.get("response_field_types_200")).items()}

    mid_req_required = set(str(x) for x in (middleware_op.get("request_required_fields") or []))
    up_req_required = set(str(x) for x in (upstream_op.get("request_required_fields") or []))
    mid_res_required = set(str(x) for x in (middleware_op.get("response_required_fields_200") or []))
    up_res_required = set(str(x) for x in (upstream_op.get("response_required_fields_200") or []))

    if not ignore_param_diff:
        missing_req_fields = sorted(set(up_req_types.keys()) - set(mid_req_types.keys()))
        for field in missing_req_fields:
            issues.append(
                {
                    "type": "missing_request_field",
                    "severity": "needs_middleware_change",
                    "model": model,
                    "upstream_model": upstream_alias,
                    "field_path": field,
                    "middleware_path": middleware_op.get("path"),
                    "upstream_path": upstream_op.get("path"),
                    "message": "Request field exists upstream but is missing in middleware interface.",
                }
            )

    missing_resp_fields = sorted(set(up_res_types.keys()) - set(mid_res_types.keys()))
    for field in missing_resp_fields:
        issues.append(
            {
                "type": "missing_response_field",
                "severity": "needs_middleware_change",
                "model": model,
                "upstream_model": upstream_alias,
                "field_path": field,
                "middleware_path": middleware_op.get("path"),
                "upstream_path": upstream_op.get("path"),
                "message": "Response field exists upstream but is missing in middleware interface.",
            }
        )

    if not ignore_param_diff:
        for field in sorted(set(up_req_types.keys()) & set(mid_req_types.keys())):
            if up_req_types[field] and mid_req_types[field] and up_req_types[field] != mid_req_types[field]:
                issues.append(
                    {
                        "type": "request_field_type_mismatch",
                        "severity": "needs_middleware_change",
                        "model": model,
                        "upstream_model": upstream_alias,
                        "field_path": field,
                        "upstream_type": up_req_types[field],
                        "middleware_type": mid_req_types[field],
                        "middleware_path": middleware_op.get("path"),
                        "upstream_path": upstream_op.get("path"),
                        "message": "Request field type mismatch between upstream and middleware interface.",
                    }
                )

    for field in sorted(set(up_res_types.keys()) & set(mid_res_types.keys())):
        if up_res_types[field] and mid_res_types[field] and up_res_types[field] != mid_res_types[field]:
            issues.append(
                {
                    "type": "response_field_type_mismatch",
                    "severity": "needs_middleware_change",
                    "model": model,
                    "upstream_model": upstream_alias,
                    "field_path": field,
                    "upstream_type": up_res_types[field],
                    "middleware_type": mid_res_types[field],
                    "middleware_path": middleware_op.get("path"),
                    "upstream_path": upstream_op.get("path"),
                    "message": "Response field type mismatch between upstream and middleware interface.",
                }
            )

    if not ignore_param_diff:
        for field in sorted(up_req_required - mid_req_required):
            issues.append(
                {
                    "type": "request_required_mismatch",
                    "severity": "needs_middleware_change",
                    "model": model,
                    "upstream_model": upstream_alias,
                    "field_path": field,
                    "middleware_path": middleware_op.get("path"),
                    "upstream_path": upstream_op.get("path"),
                    "message": "Field is required upstream but not required in middleware interface.",
                }
            )
    for field in sorted(up_res_required - mid_res_required):
        issues.append(
            {
                "type": "response_required_mismatch",
                "severity": "needs_middleware_change",
                "model": model,
                "upstream_model": upstream_alias,
                "field_path": field,
                "middleware_path": middleware_op.get("path"),
                "upstream_path": upstream_op.get("path"),
                "message": "Response field is required upstream but not required in middleware interface.",
            }
        )

    return issues


def generate_model_interface_contracts(
    relay_openapi_path: Path,
    seed_plan_path: Path,
    tmp_dir: Path,
    output_dir: Path,
) -> Dict[str, Any]:
    relay = json.loads(relay_openapi_path.read_text(encoding="utf-8"))
    middleware_ops = extract_ops_from_openapi(relay, source=str(relay_openapi_path))
    tmp_ops = extract_upstream_ops_from_markdown(tmp_dir)
    litellm_ops, upstream_ops = _split_litellm_and_upstream_ops(tmp_ops)
    fallback_map = load_fallback_map(seed_plan_path)

    middleware_models: Dict[str, Any] = {}
    litellm_models: Dict[str, Any] = {}
    upstream_models: Dict[str, Any] = {}
    mapping_report: Dict[str, Any] = {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "summary": {
            "model_count": len(fallback_map),
            "missing_middleware_models": 0,
            "missing_litellm_models": 0,
            "missing_upstream_aliases": 0,
            "field_level_issues": 0,
            "middleware_vs_litellm_issues": 0,
            "litellm_vs_upstream_issues": 0,
        },
        "issues": [],
    }

    for model, upstream_aliases in sorted(fallback_map.items()):
        mid_hits = map_model_to_ops(model, middleware_ops, top_k=5)
        llm_hits = map_model_to_ops(model, litellm_ops, top_k=5)
        middleware_models[model] = {
            "model": model,
            "interfaces": mid_hits,
        }
        litellm_models[model] = {
            "model": model,
            "interfaces": llm_hits,
        }
        if not mid_hits:
            mapping_report["summary"]["missing_middleware_models"] += 1
            mapping_report["issues"].append(
                {
                    "type": "missing_middleware_interface",
                    "model": model,
                    "message": "No middleware interface found for model.",
                }
            )
        if not llm_hits:
            mapping_report["summary"]["missing_litellm_models"] += 1
            mapping_report["issues"].append(
                {
                    "type": "missing_litellm_interface",
                    "model": model,
                    "message": "No LiteLLM transit interface found for model.",
                }
            )

        up_items: List[Dict[str, Any]] = []
        best_mid = mid_hits[0] if mid_hits else None
        best_llm = llm_hits[0] if llm_hits else None
        if best_mid and best_llm:
            field_issues = _compare_interface_fields(model, best_mid, best_llm, "litellm-transit")
            mapping_report["issues"].extend(field_issues)
            mapping_report["summary"]["field_level_issues"] += len(field_issues)
            mapping_report["summary"]["middleware_vs_litellm_issues"] += len(field_issues)
        for alias in upstream_aliases:
            llm_match = _best_upstream_for_alias(alias, litellm_ops)
            match = _best_upstream_for_alias(alias, upstream_ops) if upstream_ops else None
            if not llm_match and not match:
                # neither transit nor upstream source has a matched op for this alias
                mapping_report["summary"]["missing_upstream_aliases"] += 1
                mapping_report["issues"].append(
                    {
                        "type": "missing_upstream_interface",
                        "model": model,
                        "upstream_model": alias,
                        "message": "No LiteLLM transit/upstream interface found for mapped upstream model alias.",
                    }
                )
                up_items.append({"upstream_model": alias, "matched": False})
                continue

            if match:
                if llm_match:
                    field_issues = _compare_interface_fields(model, llm_match, match, alias)
                    mapping_report["issues"].extend(field_issues)
                    mapping_report["summary"]["field_level_issues"] += len(field_issues)
                    mapping_report["summary"]["litellm_vs_upstream_issues"] += len(field_issues)
                up_items.append(
                    {
                        "upstream_model": alias,
                        "matched": True,
                        "litellm_interface": llm_match,
                        "interface": match,
                    }
                )
            else:
                up_items.append(
                    {
                        "upstream_model": alias,
                        "matched": True,
                        "litellm_interface": llm_match,
                        "interface": None,
                        "note": "No explicit upstream-source interface parsed; transit layer only.",
                    }
                )
        upstream_models[model] = {
            "model": model,
            "upstream_aliases": up_items,
        }

    middleware_json = {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "source": str(relay_openapi_path),
        "models": middleware_models,
    }
    litellm_json = {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "source": str(tmp_dir),
        "models": litellm_models,
    }
    upstream_json = {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "source": {
            "seed_plan": str(seed_plan_path),
            "tmp_dir": str(tmp_dir),
        },
        "models": upstream_models,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "middleware_model_interfaces.json", middleware_json)
    write_json(output_dir / "litellm_model_interfaces.json", litellm_json)
    write_json(output_dir / "upstream_model_interfaces.json", upstream_json)
    write_json(output_dir / "model_interface_mapping_report.json", mapping_report)

    return {
        "middleware_models": len(middleware_models),
        "litellm_models": len(litellm_models),
        "upstream_models": len(upstream_models),
        "issues": len(mapping_report.get("issues") or []),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate middleware/upstream model interface contracts automatically.")
    parser.add_argument("--relay-openapi", required=True, help="Path to new-api relay openapi json")
    parser.add_argument("--seed-plan", required=True, help="Path to litellm importer seed plan json")
    parser.add_argument("--tmp-dir", default="tmp", help="Path to upstream markdown directory")
    parser.add_argument("--output-dir", required=True, help="Output directory for generated json files")
    args = parser.parse_args()

    summary = generate_model_interface_contracts(
        relay_openapi_path=Path(args.relay_openapi).resolve(),
        seed_plan_path=Path(args.seed_plan).resolve(),
        tmp_dir=Path(args.tmp_dir).resolve(),
        output_dir=Path(args.output_dir).resolve(),
    )
    print(summary)


if __name__ == "__main__":
    main()
