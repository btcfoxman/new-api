#!/usr/bin/env python3
import argparse
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import read_json, slugify, write_json, write_text
from i18n_route_segments import get_route_segment_map
from kling_native_docs import KLING_LEGACY_DOC_OPERATIONS, KLING_NATIVE_OPERATIONS

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "options", "head")
DEFAULT_PUBLIC_PREFIXES = ("/v1", "/v1beta", "/jimeng", "/kling", "/ent")
DEFAULT_PUBLIC_EXACT_PATHS = (
    *KLING_NATIVE_OPERATIONS,
    "/api/v1/services/aigc/video-generation/video-synthesis",
    "/api/v1/tasks/{task_id}",
    "/ent/v2/text2video",
    "/ent/v2/img2video",
    "/ent/v2/start-end2video",
    "/ent/v2/reference2video",
    "/ent/v2/tasks/{task_id}/creations",
)
GENERATED_ENDPOINT_FRONTMATTER = "generated: true"


def _is_public_path(path: str, prefixes: Tuple[str, ...], exact_paths: Tuple[str, ...]) -> bool:
    if path in exact_paths:
        return True
    return any(path.startswith(prefix) for prefix in prefixes)


def _collect_operations(
    spec: Dict[str, Any],
    spec_name: str,
    public_prefixes: Tuple[str, ...],
    public_exact_paths: Tuple[str, ...] = (),
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path, path_item in (spec.get("paths") or {}).items():
        if path in KLING_LEGACY_DOC_OPERATIONS:
            continue
        if (public_prefixes or public_exact_paths) and not _is_public_path(path, public_prefixes, public_exact_paths):
            continue
        if not isinstance(path_item, dict):
            continue
        for method in HTTP_METHODS:
            operation = path_item.get(method)
            if not isinstance(operation, dict):
                continue
            op_id = operation.get("operationId") or f"{method}_{path}"
            summary = operation.get("summary") or ""
            desc = operation.get("description") or ""
            tags = operation.get("tags") or ["default"]
            rows.append(
                {
                    "source": spec_name,
                    "path": path,
                    "method": method.upper(),
                    "operation_id": str(op_id),
                    "summary": str(summary),
                    "description": str(desc),
                    "tags": [str(t) for t in tags],
                    "parameters": operation.get("parameters") or [],
                    "requestBody": operation.get("requestBody"),
                    "responses": operation.get("responses") or {},
                }
            )
    rows.sort(key=lambda r: (r["tags"][0] if r["tags"] else "default", r["path"], r["method"]))
    return rows


def _yaml_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _route_segment(value: str, lang_path: str = "") -> str:
    text = str(value or "item").strip().lower()
    if lang_path:
        route_map = get_route_segment_map(lang_path)
        mapped = route_map.get(text) or route_map.get(text.replace(" ", "").replace("/", "").replace("-", ""))
        if mapped:
            text = mapped.strip().lower()
    text = re.sub(r"\s+", "-", text)
    text = text.replace("/", "-").replace("\\", "-")
    text = text.replace("(", "").replace(")", "")
    text = re.sub(r'[<>:"|?*\x00-\x1f]+', "", text)
    text = re.sub(r"-{2,}", "-", text).strip("-. ")
    return text or "item"


def _operation_title(row: Dict[str, Any]) -> str:
    return str(row.get("summary") or f"{row['method']} {row['path']}")


def _page_suffix(row: Dict[str, Any]) -> str:
    suffix = slugify(f"{row['method'].lower()}-{row['path']}").replace("/", "-")
    return suffix or row["method"].lower()


def build_endpoint_page_groups(openapi_path: Path, lang_path: str) -> List[Dict[str, Any]]:
    spec = read_json(openapi_path)
    rows = _collect_operations(spec, openapi_path.name, public_prefixes=())
    groups_by_tag: Dict[str, Dict[str, Any]] = {}
    used_pages: set[str] = set()

    for row in rows:
        tag = str((row.get("tags") or ["API"])[0] or "API")
        group = groups_by_tag.setdefault(tag, {"group": tag, "pages": []})
        tag_segment = _route_segment(tag, lang_path)
        operation_segment = _route_segment(_operation_title(row), lang_path)
        page_rel = f"api-reference/{lang_path}/{tag_segment}/{operation_segment}"
        if page_rel in used_pages:
            page_rel = f"{page_rel}-{_page_suffix(row)}"
        used_pages.add(page_rel)
        group["pages"].append(page_rel)

    return list(groups_by_tag.values())


def _iter_endpoint_pages(groups: List[Dict[str, Any]]) -> List[str]:
    pages: List[str] = []
    for group in groups:
        for page in group.get("pages") or []:
            pages.append(str(page))
    return pages


def _clear_generated_endpoint_pages(api_ref_dir: Path) -> None:
    if not api_ref_dir.exists():
        return
    for mdx_path in sorted(api_ref_dir.glob("*/*.mdx")):
        try:
            head = mdx_path.read_text(encoding="utf-8")[:500]
        except OSError:
            continue
        if GENERATED_ENDPOINT_FRONTMATTER in head and "openapi:" in head:
            mdx_path.unlink()
    for directory in sorted((p for p in api_ref_dir.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass


def _render_endpoint_page(row: Dict[str, Any], openapi_source: str) -> str:
    title = _operation_title(row)
    openapi_ref = f"{openapi_source} {row['method']} {row['path']}"
    return "\n".join(
        [
            "---",
            f"title: {_yaml_quote(title)}",
            f"openapi: {_yaml_quote(openapi_ref)}",
            GENERATED_ENDPOINT_FRONTMATTER,
            "---",
            "",
        ]
    )


def generate_api_reference_pages(
    output_dir: Path,
    languages: List[str],
    generated_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    manifest: Dict[str, Any] = {"languages": {}, "page_count": 0}

    for lang_path in languages:
        openapi_path = output_dir / "api-reference" / lang_path / "openapi.json"
        if not openapi_path.exists():
            continue

        spec = read_json(openapi_path)
        rows = _collect_operations(spec, openapi_path.name, public_prefixes=())
        groups = build_endpoint_page_groups(openapi_path, lang_path)
        pages = _iter_endpoint_pages(groups)
        api_ref_dir = output_dir / "api-reference" / lang_path
        _clear_generated_endpoint_pages(api_ref_dir)

        page_by_operation: Dict[Tuple[str, str], str] = {}
        row_iter = iter(rows)
        for page_rel in pages:
            row = next(row_iter)
            page_by_operation[(row["method"].lower(), row["path"])] = page_rel
            write_text(output_dir / f"{page_rel}.mdx", _render_endpoint_page(row, f"/api-reference/{lang_path}/openapi.json"))

        for path, path_item in (spec.get("paths") or {}).items():
            if not isinstance(path_item, dict):
                continue
            for method in HTTP_METHODS:
                operation = path_item.get(method)
                if not isinstance(operation, dict):
                    continue
                page_rel = page_by_operation.get((method, path))
                if not page_rel:
                    continue
                x_mint = operation.get("x-mint")
                if not isinstance(x_mint, dict):
                    x_mint = {}
                x_mint["href"] = f"/{page_rel}"
                operation["x-mint"] = x_mint

        write_json(openapi_path, spec)
        manifest["languages"][lang_path] = {"groups": groups, "page_count": len(pages)}
        manifest["page_count"] += len(pages)

    if generated_dir is not None:
        write_json(generated_dir / "api_reference_pages_manifest.json", manifest)
    return manifest


def clear_api_reference_pages(
    output_dir: Path,
    languages: List[str],
    generated_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    manifest: Dict[str, Any] = {
        "languages": {lang: {"groups": [], "page_count": 0} for lang in languages},
        "page_count": 0,
        "message": "generated_endpoint_pages_disabled",
    }

    for lang_path in languages:
        _clear_generated_endpoint_pages(output_dir / "api-reference" / lang_path)

    if generated_dir is not None:
        write_json(generated_dir / "api_reference_pages_manifest.json", manifest)
    return manifest


def _render_operation_page(row: Dict[str, Any]) -> str:
    title = row["summary"] or f'{row["method"]} {row["path"]}'
    lines = [
        f"# {title}",
        "",
        f"- Source: `{row['source']}`",
        f"- Method: `{row['method']}`",
        f"- Path: `{row['path']}`",
        f"- Operation ID: `{row['operation_id']}`",
        "",
    ]
    if row["description"]:
        lines.extend(["## 说明", "", row["description"], ""])

    params = row["parameters"] or []
    lines.extend(["## 参数", ""])
    if params:
        lines.append("| 名称 | 位置 | 必填 | 描述 |")
        lines.append("|---|---|---|---|")
        for p in params:
            lines.append(
                f"| {p.get('name','')} | {p.get('in','')} | {p.get('required', False)} | {str(p.get('description','')).replace('|','/')} |"
            )
    else:
        lines.append("无")
    lines.append("")

    lines.extend(["## 请求体", ""])
    if row["requestBody"]:
        lines.append("```json")
        lines.append(str(row["requestBody"]))
        lines.append("```")
    else:
        lines.append("无")
    lines.append("")

    lines.extend(["## 响应", ""])
    responses = row["responses"] or {}
    if responses:
        lines.append("| 状态码 | 说明 |")
        lines.append("|---|---|")
        for code, resp in responses.items():
            desc = ""
            if isinstance(resp, dict):
                desc = str(resp.get("description") or "")
            lines.append(f"| {code} | {desc.replace('|','/')} |")
    else:
        lines.append("无")
    lines.append("")
    return "\n".join(lines)


def generate(
    openapi_files: List[Path],
    output_dir: Path,
    public_prefixes: Tuple[str, ...],
    public_exact_paths: Tuple[str, ...] = DEFAULT_PUBLIC_EXACT_PATHS,
    generated_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    pages_dir = output_dir / "api-reference" / "generated"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages_dir.mkdir(parents=True, exist_ok=True)
    manifest: List[Tuple[str, str, str]] = []
    all_rows: List[Dict[str, Any]] = []

    for f in openapi_files:
        spec = read_json(f)
        rows = _collect_operations(
            spec,
            f.name,
            public_prefixes=public_prefixes,
            public_exact_paths=public_exact_paths,
        )
        all_rows.extend(rows)

    for row in all_rows:
        tag = (row["tags"][0] if row["tags"] else "default").lower()
        slug = slugify(f"{tag}/{row['method'].lower()}-{row['path']}")
        page_rel = f"api-reference/generated/{slug}"
        page_path = output_dir / f"{page_rel}.mdx"
        write_text(page_path, _render_operation_page(row))
        manifest.append((tag, page_rel, row["summary"] or f'{row["method"]} {row["path"]}'))

    manifest.sort(key=lambda x: (x[0], x[1]))
    index_lines = ["# API 参考总览", "", "以下页面由 OpenAPI 自动生成。", ""]
    current_tag = ""
    for tag, page_rel, title in manifest:
        if tag != current_tag:
            current_tag = tag
            index_lines.extend([f"## {tag}", ""])
        index_lines.append(f"- [{title}]({page_rel})")
    index_lines.append("")
    write_text(output_dir / "api-reference" / "generated" / "index.mdx", "\n".join(index_lines))

    result = {
        "openapi_sources": [str(p) for p in openapi_files],
        "generated_count": len(manifest),
        "pages": [{"tag": t, "page": p, "title": title} for t, p, title in manifest],
    }
    target_generated_dir = generated_dir or (output_dir / ".generated")
    write_json(target_generated_dir / "openapi_manifest.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Mintlify API pages from OpenAPI JSON.")
    parser.add_argument("--output", required=True, help="new-api-docs directory")
    parser.add_argument("--openapi", nargs="+", required=True, help="OpenAPI json files")
    parser.add_argument(
        "--public-prefixes",
        nargs="+",
        default=list(DEFAULT_PUBLIC_PREFIXES),
        help="Only generate paths that start with these prefixes.",
    )
    parser.add_argument(
        "--generated-dir",
        default="",
        help="Directory for generated metadata json files. Default: <output>/.generated",
    )
    args = parser.parse_args()
    output_dir = Path(args.output).resolve()
    openapi_files = [Path(p).resolve() for p in args.openapi]
    generated_dir = Path(args.generated_dir).resolve() if args.generated_dir else None
    generate(
        openapi_files,
        output_dir,
        public_prefixes=tuple(args.public_prefixes),
        public_exact_paths=DEFAULT_PUBLIC_EXACT_PATHS,
        generated_dir=generated_dir,
    )


if __name__ == "__main__":
    main()
