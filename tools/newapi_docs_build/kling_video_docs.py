"""Public Kling 4.0 request fields and examples shared by docs generators."""

from copy import deepcopy
import json
from pathlib import Path
import re
from typing import Any, Dict, List

from common import SUPPORTED_V1_VIDEO_EXAMPLE_MODELS
from kling_native_docs import KLING_LEGACY_DOC_OPERATIONS, KLING_NATIVE_OPERATIONS, validate_native_docs

KLING_DOC_OPERATIONS = {
    **KLING_NATIVE_OPERATIONS,
    "/v1/videos": "post",
    "/api/v3/contents/generations/tasks": "post",
}
DOC_LANGUAGES = {"cn", "en", "zh-tw", "fr", "ja", "ru", "vi"}
KLING_MODES = ("t2v", "i2v", "i2v_first_last", "reference_images", "reference_material")
KLING_AUDIO_DESCRIPTION = (
    "Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL："
    "/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。"
    "三个原生专用入口当前不接收参考音频字段。"
)
KLING_MODE_DESCRIPTION = (
    "Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，"
    "或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。"
    "旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、"
    "i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、"
    "reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，"
    "有参考素材默认 reference_material，无任何参考素材默认 t2v。"
    "参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；"
    "首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。"
    + KLING_AUDIO_DESCRIPTION
)


def is_retired_kling_model(value: Any) -> bool:
    """Recognize model identifiers, never arbitrary prose mentioning Kling."""
    model = str(value or "").strip().lower()
    return bool(re.fullmatch(r"kling-[\w.*-]+", model)) and model not in (SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"] + SUPPORTED_V1_VIDEO_EXAMPLE_MODELS.get('kling_preview', []))


def retire_legacy_kling_text(text: str) -> str:
    # Prose is not a model field: slugs such as kling-format and
    # kling-image-to-video must not be mistaken for model identifiers.
    legacy = re.compile(r"(?<![\w-])kling-(?:image(?:-v3|-o1)?|omni-image|video|\*|v[1-3](?:[.\-][a-z0-9]+)*|[1-3](?:\.[0-9]+)+(?:-[a-z0-9]+)*)(?![\w.\-])", re.I)
    if not legacy.search(text) and not re.search(r"(?m)^Kling [^\n]*扩展参数", text):
        return text
    kept = []
    for block in re.split(r"(?m)(?=^#{1,6} )", text):
        title = block.splitlines()[0] if block else ""
        literals = re.findall(r"`([a-z][a-z0-9.*_-]*[-.][a-z0-9.*_-]+)`", block, re.I)
        other_models = [name for name in literals if not legacy.fullmatch(name)]
        if title.startswith("#") and re.search(r"kling", title, re.I) and legacy.search(block) and not other_models:
            continue
        paragraphs = re.split(r"(\n\s*\n)", block)
        for paragraph in paragraphs:
            if re.match(r"Kling [^\n]*扩展参数", paragraph):
                continue
            lines = []
            for line in paragraph.splitlines(keepends=True):
                names = re.findall(r"`([a-z][a-z0-9.*_-]*[-.][a-z0-9.*_-]+)`", line, re.I)
                # Retire one model-only list/table row, not the adjacent
                # non-Kling rows sharing its Markdown paragraph.
                if line.lstrip().startswith(("- ", "* ", "|")) and names and all(legacy.fullmatch(name) for name in names) and not re.search(r"\[[^]]+\]\([^)]+\)", line):
                    continue
                line = re.sub(r"`([^`]+)`", lambda match: "" if legacy.fullmatch(match[1]) else match[0], line)
                line = legacy.sub("", line)
                lines.append(line)
            kept.append("".join(lines))
    return "".join(kept)


def retire_legacy_kling_models(value: Any, _context: str = "") -> Any:
    """Remove retired model choices/examples while preserving other families."""
    def retired_request(item: Any) -> bool:
        if not isinstance(item, dict):
            return False
        body = item.get("value", item.get("__body", item))
        return isinstance(body, dict) and is_retired_kling_model(body.get("model"))

    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in {"default", "example"} and _context == "model_schema" and isinstance(item, str) and is_retired_kling_model(item):
                continue
            if key == "example" and retired_request(item):
                continue
            if _context == "examples" and retired_request(item):
                continue
            child_context = "model_schema" if _context == "properties" and key == "model" else ""
            if key == "properties":
                child_context = "properties"
            elif key in {"models", "supported_models"} or (key == "enum" and _context == "model_schema"):
                child_context = "model_choices"
            elif key in {"presets", "test_docs_presets", "cases", "examples"}:
                child_context = key
            elif _context == "model_schema":
                child_context = "model_schema"
            result[key] = retire_legacy_kling_text(item) if key in {"description", "public_description_md"} and isinstance(item, str) else retire_legacy_kling_models(item, child_context)
            if key == "enum" and _context == "model_schema" and result[key] == []:
                del result[key]
        return result
    if isinstance(value, list):
        result = []
        for item in value:
            if _context == "model_choices" and isinstance(item, str) and is_retired_kling_model(item):
                continue
            if _context in {"presets", "test_docs_presets", "cases", "examples"} and isinstance(item, dict):
                if retired_request(item):
                    continue
                models = item.get("models")
                if isinstance(models, list) and models and all(is_retired_kling_model(model) for model in models):
                    continue
            result.append(retire_legacy_kling_models(item, "model_schema" if _context == "model_schema" else ""))
        return result
    return value


def _retired_page_contents(relative: str, contents: bytes) -> bytes:
    if Path(relative).suffix in {".md", ".mdx"}:
        original = contents.decode("utf-8-sig")
        cleaned = retire_legacy_kling_text(original)
        if cleaned != original:
            return cleaned.encode("utf-8")
    return contents


def _generated_text_files(output_dir: Path) -> List[Path]:
    return [
        path for path in output_dir.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {".json", ".mdx", ".md", ".css", ".js", ".mjs"}
        and not {".git", "node_modules"}.intersection(path.relative_to(output_dir).parts)
        and (".mintlify" not in path.relative_to(output_dir).parts or path.relative_to(output_dir).parts[:2] == (".mintlify", "skills"))
    ]


def capture_kling_publish_baseline(output_dir: Path) -> Dict[str, bytes]:
    baseline = {path.relative_to(output_dir).as_posix(): path.read_bytes() for path in _generated_text_files(output_dir)}
    required = {f"api-reference/{language}/openapi.json" for language in DOC_LANGUAGES}
    if not required.issubset(baseline):
        raise ValueError("Kling-only publishing requires an existing published docs checkout with all seven OpenAPI files")
    return baseline


def _previous_kling_pages(previous: Dict[str, Any], baseline: Dict[str, bytes]) -> set[str]:
    """Use operation identity, rather than translated titles, to retire pages."""
    operations = {**KLING_LEGACY_DOC_OPERATIONS, **KLING_NATIVE_OPERATIONS}
    for path, item in previous.get("paths", {}).items():
        if path.startswith("/kling/") and isinstance(item, dict):
            operations.update({path: method for method in ("post", "get") if method in item})
    pages: set[str] = set()
    for path, method in operations.items():
        operation = previous.get("paths", {}).get(path, {}).get(method, {})
        href = (operation.get("x-mint") or {}).get("href")
        if isinstance(href, str) and href.startswith("/api-reference/"):
            relative = href.lstrip("/") + ".mdx"
            if ".." not in Path(relative).parts:
                pages.add(relative)
    # Older generated pages may predate x-mint links in the published spec.
    for relative, contents in baseline.items():
        if not relative.endswith(".mdx"):
            continue
        header = contents.decode("utf-8-sig").split("---", 2)
        if len(header) != 3 or "generated: true" not in header[1]:
            continue
        match = re.search(r"^openapi:.*\s(GET|POST)\s+(\S+)", header[1], re.M)
        if match and operations.get(match[2].rstrip("\"'")) == match[1].lower():
            pages.add(relative)
    return pages


def apply_kling_publish_scope(output_dir: Path, baseline: Dict[str, bytes]) -> Dict[str, int]:
    """Publish only Kling changes while preserving the current public contract."""
    replacements: Dict[str, bytes] = {}
    native_pages = set()
    previous_pages = set()
    for language in sorted(DOC_LANGUAGES):
        relative = f"api-reference/{language}/openapi.json"
        previous = json.loads(baseline[relative])
        generated = json.loads((output_dir / relative).read_bytes())
        previous_pages.update(_previous_kling_pages(previous, baseline))
        for endpoint in list(previous["paths"]):
            if endpoint in KLING_LEGACY_DOC_OPERATIONS or endpoint.startswith("/kling/"):
                previous["paths"].pop(endpoint, None)
        for endpoint, method in KLING_DOC_OPERATIONS.items():
            new_operation = generated["paths"][endpoint][method]
            if endpoint in KLING_NATIVE_OPERATIONS:
                previous["paths"].setdefault(endpoint, {})[method] = deepcopy(new_operation)
                href = (new_operation.get("x-mint") or {}).get("href")
                if href:
                    native_pages.add(str(href).lstrip("/") + ".mdx")
                continue
            old_operation = previous["paths"][endpoint][method]
            if endpoint not in KLING_NATIVE_OPERATIONS:
                # Preserve the shared endpoint's published branch byte-for-byte in
                # structure, including other models' fields and conditionals.
                old_media = old_operation["requestBody"]["content"]["application/json"]
                new_media = new_operation["requestBody"]["content"]["application/json"]
                original_schema = old_media["schema"]
                already_scoped = (
                    len(original_schema.get("anyOf", [])) == 2
                    and original_schema["anyOf"][1].get("x-kling-4-request") is True
                )
                if already_scoped:
                    original_schema = original_schema["anyOf"][0]
                original_schema = retire_legacy_kling_models(original_schema)
                kling_schema = deepcopy(new_media["schema"])
                kling_schema["title"] = "Kling 4.0"
                kling_schema["x-kling-4-request"] = True
                kling_schema["properties"]["model"]["enum"] = list(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"])
                kling_schema["properties"]["model"]["example"] = "kling-4.0"
                if "default" in kling_schema["properties"]["model"]:
                    kling_schema["properties"]["model"]["default"] = "kling-4.0"
                old_media["schema"] = {"anyOf": [deepcopy(original_schema), kling_schema]}
                # Refresh this model family's examples even when preset keys
                # changed. Retaining old Kling 4 examples can advertise flags
                # the new contract deliberately removed. Retired Kling models
                # are removed; other model families keep published examples.
                examples = old_media.setdefault("examples", {})
                for key in list(examples):
                    value = examples[key].get("value", {})
                    if isinstance(value, dict) and (value.get("model") in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"] or is_retired_kling_model(value.get("model"))):
                        del examples[key]
                singular = old_media.get("example")
                if isinstance(singular, dict) and (singular.get("model") in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"] or is_retired_kling_model(singular.get("model"))):
                    del old_media["example"]
                for key, example in new_media.get("examples", {}).items():
                    if example.get("value", {}).get("model") not in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"]:
                        continue
                    target_key = key
                    while target_key in examples and examples[target_key] != example and examples[target_key].get("value", {}).get("model") not in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"]:
                        target_key += "_kling4"
                    examples[target_key] = deepcopy(example)
                paragraphs = str(new_operation.get("description") or "").split("\n\n")
                kling_text = "\n\n".join(
                    paragraph for paragraph in paragraphs
                    if re.search(r"kling[-\s]*4\.0", paragraph, re.I)
                    and not paragraph.lstrip().startswith("### ")
                )
                description = str(old_operation.get("description") or "")
                if already_scoped:
                    description = description.rsplit("\n\n## Kling 4.0\n\n", 1)[0]
                old_operation["description"] = description + "\n\n## Kling 4.0\n\n" + kling_text
        previous = retire_legacy_kling_models(previous)
        validate_kling_video_docs(previous)
        replacements[relative] = (json.dumps(previous, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    # A renamed native page may deliberately reuse a retired compatibility
    # page's slug. Its newly generated content and navigation must survive.
    retired_pages = previous_pages - native_pages
    if "docs.json" in baseline:
        previous_navigation = json.loads(baseline["docs.json"])
        generated_navigation = json.loads((output_dir / "docs.json").read_bytes())
        native_routes = {relative[:-4] for relative in native_pages}
        retired_routes = {relative[:-4] for relative in retired_pages}

        def remove_retired_routes(node: Any) -> Any:
            if isinstance(node, dict):
                return {key: remove_retired_routes(value) for key, value in node.items()}
            if isinstance(node, list):
                return [remove_retired_routes(value) for value in node if not isinstance(value, str) or value not in retired_routes]
            return node

        previous_navigation = remove_retired_routes(previous_navigation)

        def selected(node: Any) -> bool:
            if isinstance(node, dict):
                return any(selected(value) for value in node.values())
            if isinstance(node, list):
                return any(selected(value) for value in node)
            return isinstance(node, str) and node in native_routes

        def merge_navigation(old: Dict[str, Any], new: Dict[str, Any]) -> None:
            for key, value in new.items():
                if not selected(value):
                    continue
                if key == "pages":
                    pages = old.setdefault(key, [])
                    pages.extend(page for page in value if page in native_routes and page not in pages)
                elif isinstance(value, dict):
                    merge_navigation(old.setdefault(key, {}), value)
                elif isinstance(value, list):
                    entries = old.setdefault(key, [])
                    for entry in value:
                        if not isinstance(entry, dict) or not selected(entry):
                            continue
                        identity = {name: entry[name] for name in ("language", "tab", "group") if name in entry}
                        existing = next((item for item in entries if isinstance(item, dict) and all(item.get(name) == label for name, label in identity.items())), None)
                        if existing is None:
                            existing = dict(identity)
                            entries.append(existing)
                        merge_navigation(existing, entry)

        merge_navigation(previous_navigation, generated_navigation)
        replacements["docs.json"] = (json.dumps(previous_navigation, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    def is_kling_guide(relative: str) -> bool:
        parts = Path(relative).parts
        return len(parts) == 2 and parts[0] in DOC_LANGUAGES and parts[1] in {"models.mdx", "overview.mdx", "multi-format.mdx"}

    restored = 0
    for path in _generated_text_files(output_dir):
        relative = path.relative_to(output_dir).as_posix()
        if relative in replacements or relative in native_pages or is_kling_guide(relative):
            continue
        if relative in baseline and relative not in retired_pages:
            path.write_bytes(_retired_page_contents(relative, baseline[relative]))
            restored += 1
        else:
            if not path.resolve().is_relative_to(output_dir.resolve()):
                raise ValueError("Generated artifact leaves output directory")
            path.unlink()
    for relative, original in baseline.items():
        path = output_dir / relative
        if not path.exists() and relative not in replacements and relative not in native_pages and relative not in retired_pages and not is_kling_guide(relative):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(_retired_page_contents(relative, original))
    for relative, contents in replacements.items():
        (output_dir / relative).write_bytes(contents)
    return {"openapi_count": len(DOC_LANGUAGES), "native_pages": len(native_pages), "retired_pages": len(retired_pages), "preserved_artifacts": restored}


def apply_kling_test_docs_scope(bundle_path: Path, baseline: bytes) -> Dict[str, int]:
    """Keep published debugger records outside Kling's documented entry points."""
    def parse(source: bytes) -> Dict[str, Any]:
        text = source.decode("utf-8-sig")
        prefix = "window.TEST_DOCS_DATA = "
        if not text.startswith(prefix):
            raise ValueError("Unsupported test docs bundle wrapper")
        value = json.loads(text[len(prefix):].strip().removesuffix(";"))
        if not isinstance(value, dict) or not isinstance(value.get("OPS"), list):
            raise ValueError("Test docs bundle requires an OPS array")
        return value

    previous, generated = parse(baseline), parse(bundle_path.read_bytes())
    selected = {(path, method.upper()) for path, method in KLING_DOC_OPERATIONS.items()}
    replacements = {(row.get("path"), row.get("method")): row for row in generated["OPS"]
                    if isinstance(row, dict) and (row.get("path"), row.get("method")) in selected}
    if set(replacements) != selected:
        raise ValueError("Generated test docs bundle is missing a Kling entry point")
    rows, replaced, preserved = [], set(), 0
    for row in previous["OPS"]:
        key = (row.get("path"), row.get("method"))
        if row.get("path") in KLING_LEGACY_DOC_OPERATIONS:
            continue
        if key in replacements:
            rows.append(deepcopy(replacements[key]))
            replaced.add(key)
        else:
            rows.append(deepcopy(row))
            preserved += 1
    rows.extend(deepcopy(row) for key, row in replacements.items() if key not in replaced)
    previous["OPS"] = retire_legacy_kling_models(sorted(rows, key=lambda row: (row["path"], row["method"])))
    bundle_path.write_text("window.TEST_DOCS_DATA = " + json.dumps(previous, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")
    return {"kling_entries": len(replacements), "preserved_entries": preserved, "total_entries": len(rows)}


def kling_resolution(model: str) -> str:
    return "1080p" if model.endswith("-1080p") else "720p"


def kling_contents_body(model: str, *, reference: bool = False) -> Dict[str, Any]:
    contents = [{"type": "prompt", "text": "A cinematic product shot with natural motion"}]
    if reference:
        contents.extend([
            {"type": "reference_image", "url": "https://example.com/product.jpg"},
            {"type": "reference_video", "url": "https://example.com/motion.mp4"},
        ])
    return {
        "model": model,
        "mode": "reference_material" if reference else "t2v",
        "contents": contents,
        "settings": {
            "duration": 4,
            "resolution": kling_resolution(model),
            "aspect_ratio": "16:9",
        },
        "options": {},
    }


def kling_seedance_body(model: str, mode: str = "reference_material") -> Dict[str, Any]:
    """One safe, independent Seedance-style scenario; no multi-submit cases."""
    if mode not in KLING_MODES:
        raise ValueError("unsupported Kling mode")
    content = [{"type": "text", "text": "A cinematic product shot with natural motion"}]
    if mode in {"i2v", "i2v_first_last"}:
        content.append({"type": "image_url", "image_url": {"url": "https://example.com/first-frame.jpg"}, "role": "first_frame"})
        if mode == "i2v_first_last":
            content.append({"type": "image_url", "image_url": {"url": "https://example.com/last-frame.jpg"}, "role": "last_frame"})
    elif mode in {"reference_images", "reference_material"}:
        content.append({"type": "image_url", "image_url": {"url": "https://example.com/product.jpg"}, "role": "reference_image"})
    body = {"model": model, "mode": mode, "duration": 4, "resolution": kling_resolution(model), "content": content}
    if mode not in {"i2v", "i2v_first_last"}:
        body["ratio"] = "16:9"
    return body


def kling_sora_body(model: str) -> Dict[str, Any]:
    return {"model": model, "prompt": "A cinematic product shot with natural motion", "seconds": "4",
            "size": "1920x1080" if kling_resolution(model) == "1080p" else "1280x720",
            "input_reference": "https://example.com/product.jpg"}


def kling_audio_reference_body(model: str, *, ark: bool = False) -> Dict[str, Any]:
    if ark:
        body = kling_seedance_body(model)
        body["content"].append({"type": "audio_url", "audio_url": {"url": "https://example.com/reference.mp3"}, "role": "reference_audio"})
        return body
    return {**kling_sora_body(model), "mode": "reference_material", "audio_urls": ["https://example.com/reference.mp3"]}


def kling_request_properties() -> Dict[str, Any]:
    return {
        "mode": {"type": "string", "description": KLING_MODE_DESCRIPTION,
                 "example": "reference_material", "x-kling-modes": list(KLING_MODES)},
        "content": {
            "type": "array", "minItems": 1,
            "description": "Seedance 格式也可调用 Kling 4.0；文本使用 text，图片/视频/音频使用 image_url/video_url/audio_url 对象。图片 role 为 first_frame、last_frame 或 reference_image，视频为 reference_video，音频为 reference_audio。参考音频须使用支持该能力的全能参考路由，不能由输出音轨推定所有路由均可输入音频。用 mode 区分生成场景。",
            "items": {"type": "object", "required": ["type"], "properties": {
                "type": {"type": "string", "enum": ["text", "image_url", "video_url", "audio_url"]},
                "text": {"type": "string"},
                "image_url": {"type": "object", "properties": {"url": {"type": "string", "format": "uri"}}},
                "video_url": {"type": "object", "properties": {"url": {"type": "string", "format": "uri"}}},
                "audio_url": {"type": "object", "properties": {"url": {"type": "string", "format": "uri"}}},
                "role": {"type": "string", "enum": ["first_frame", "last_frame", "reference_image", "reference_video", "reference_audio"]},
            }},
        },
        "audio_urls": {"type": "array", "items": {"type": "string", "format": "uri"},
                       "description": "标准 OpenAI/Sora、Seedance 的参考音频 URL 列表；仅用于支持音频参考的全能参考路由，与生成输出音轨开关不同。"},
        "contents": {
            "type": "array",
            "minItems": 1,
            "description": "旧信封兼容字段，可省略。OpenAI/Sora 使用 prompt/seconds/size/input_reference，Seedance 使用 content 与顶层配置，无需此字段。旧 prompt 项使用 text；媒体项使用 url。最多 10 张图片、5 段视频。生成视频音轨不代表本字段接受音频素材。",
            "items": {
                "type": "object",
                "required": ["type"],
                "properties": {
                    "type": {"type": "string", "enum": ["prompt", "reference_image", "reference_video", "first_frame", "last_frame"]},
                    "text": {"type": "string", "description": "type=prompt 时的文本描述。"},
                    "url": {"type": "string", "format": "uri", "description": "参考素材或首尾帧的可访问 URL。"},
                },
            },
        },
        "settings": {
            "type": "object",
            "description": "旧信封兼容设置，可省略。标准 OpenAI/Sora 使用 seconds/size，Seedance 使用顶层 duration/resolution/ratio。kling-4.0 使用 720p，kling-4.0-1080p 使用 1080p。",
            "properties": {
                "duration": {"type": "integer", "minimum": 4, "maximum": 30, "example": 4},
                "resolution": {"type": "string", "enum": ["720p", "1080p"]},
                "aspect_ratio": {"type": "string", "enum": ["21:9", "16:9", "9:16", "1:1"]},
            },
        },
        "options": {"type": "object", "maxProperties": 0, "description": "旧信封兼容字段；标准 OpenAI/Sora 和 Seedance 请求无需提供。可省略或传空对象。"},
    }


def kling_presets(*, ark: bool = False) -> List[Dict[str, Any]]:
    presets = []
    for model in SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"]:
        resolution = kling_resolution(model)
        suffix = "_1080p" if resolution == "1080p" else ""
        modes = [("ark_contents", "参考生成", True)] if ark else [
            ("text", "文生视频", False),
            ("reference", "参考生成", True),
            ("sora", "OpenAI 视频格式", True),
        ]
        for mode, label, reference in modes:
            body = kling_contents_body(model, reference=reference)
            if mode == "sora":
                body = kling_sora_body(model)
            presets.append({
                "key": f"kling_4_{mode}{suffix}",
                "label": f"Kling 4.0 {resolution} {label}" + ("（旧信封兼容）" if mode != "sora" else ""),
                "description": "标准 OpenAI/Sora prompt/seconds/size/input_reference 写法，无需 contents/settings/options。" if mode == "sora" else "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
                "models": [model],
                "content_type": "application/json",
                "cases": [{"__body": deepcopy(body)}],
            })
        labels = {"reference_material": "默认素材参考", "t2v": "纯文本", "i2v": "首帧图生", "i2v_first_last": "首尾帧", "reference_images": "参考图片"}
        for mode in ("reference_material", "t2v", "i2v", "i2v_first_last", "reference_images"):
            presets.append({
                "key": f"kling_4_seedance_{mode}{suffix}",
                "label": f"Kling 4.0 {resolution} Seedance · {labels[mode]}",
                "description": f"Seedance content 格式，mode={mode}。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
                "models": [model], "content_type": "application/json",
                "cases": [{"__body": kling_seedance_body(model, mode)}],
            })
        presets.append({
            "key": f"kling_4_reference_audio{suffix}",
            "label": f"Kling 4.0 {resolution} 全能参考音频 URL",
            "description": "全能参考音频 URL 示例；需选择支持音频素材的路由，并替换图片/音频 URL。此案例不会与默认案例同时提交。",
            "models": [model], "content_type": "application/json",
            "cases": [{"__body": kling_audio_reference_body(model, ark=ark)}],
        })
    return sorted(presets, key=lambda preset: 0 if "_sora" in preset["key"] else 1 if "_seedance_" in preset["key"] else 2)


def validate_kling_video_docs(spec: Dict[str, Any]) -> None:
    """Fail the one-shot build if a transform drops fields or mismatches aliases."""
    validate_native_docs(spec)
    expected_models = set(SUPPORTED_V1_VIDEO_EXAMPLE_MODELS["kling"])
    for path in ("/v1/videos", "/api/v3/contents/generations/tasks"):
        media = spec["paths"][path]["post"]["requestBody"]["content"]["application/json"]
        schema = media["schema"]
        if isinstance(schema.get("anyOf"), list):
            schema = next((branch for branch in schema["anyOf"] if branch.get("x-kling-4-request")), {})
        properties = schema.get("properties", {})
        for field, expected_type in (("contents", "array"), ("settings", "object"), ("options", "object")):
            if properties.get(field, {}).get("type") != expected_type:
                raise ValueError(f"Kling docs missing {field} schema on {path}")
        if properties.get("content", {}).get("type") != "array" or not set(KLING_MODES).issubset(properties.get("mode", {}).get("x-kling-modes", [])):
            raise ValueError(f"Kling docs missing Seedance mode schema on {path}")
        if "prompt" in schema.get("required", []):
            raise ValueError(f"Kling contents requests cannot require top-level prompt on {path}")
        found = set()
        for example in media.get("examples", {}).values():
            body = example.get("value", {})
            model = body.get("model")
            if model not in expected_models:
                continue
            expected = kling_resolution(model)
            actual = body.get("settings", {}).get("resolution") if "contents" in body else body.get("resolution") if "content" in body else {
                "1280x720": "720p", "1920x1080": "1080p",
            }.get(body.get("size"))
            if actual != expected:
                raise ValueError(f"Kling docs resolution mismatch for {model} on {path}")
            found.add(model)
        if found != expected_models:
            raise ValueError(f"Kling docs missing resolution-specific examples on {path}")
