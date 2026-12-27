#!/usr/bin/env python3
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from common import find_public_pricing_rule_text, write_json, write_text
from export_public_openapi import export_public_openapi
from gen_cn_docs_pages import generate as gen_cn_docs_pages
from gen_interface_extensions import generate_interface_extensions
from gen_i18n_pages import generate_i18n_pages
from gen_public_api_contract import compare_contracts, generate_contract, _merge_litellm_contract
from gen_index import generate as gen_index
from gen_skills_docs import generate as gen_skills_docs
from gen_guide_pages import generate as gen_guide_pages
from gen_model_interface_contracts import generate_model_interface_contracts
from gen_openapi_pages import clear_api_reference_pages, generate as gen_openapi, generate_api_reference_pages
from gen_test_docs_html import generate_test_docs_html
from kling_video_docs import apply_kling_publish_scope, apply_kling_test_docs_scope, capture_kling_publish_baseline, validate_kling_video_docs
from translate_openapi_display_text import translate_openapi_display_text
from translation_runtime import BatchTranslator, MISSING_TRANSLATION_CONFIG_MESSAGE, TranslationError

I18N_LANGUAGES = ["en", "zh-tw", "fr", "ja", "ru", "vi"]
BAD_KEEP_SEARCH_RE = re.compile(r"https://www\.google\.com/search\?q=%5B%5BKEEP[_-]?\d+%5D%5D", re.I)
BAD_KEEP_GLUE_RE = re.compile(r"(?:\[\[KEEP[_-]?\d+\]\]|%5B%5BKEEP[_-]?\d+%5D%5D)\d", re.I)


def _run(args: List[str], cwd: Path) -> None:
    if args:
        resolved = shutil.which(args[0])
        if resolved:
            args = [resolved, *args[1:]]
    subprocess.run(args, cwd=str(cwd), check=True)


def _validate_mintlify(output_dir: Path) -> None:
    docs_json = output_dir / "docs.json"
    if not docs_json.exists():
        raise SystemExit(
            f"Mintlify validate requires docs.json in output dir: {output_dir}. "
            "Run build_docs.py with --output pointing at the generated new-api-docs directory."
        )
    _run(["npx", "-y", "mintlify@latest", "validate"], cwd=output_dir)


def _validate_no_pricing_rules(output_dir: Path, extra_paths: Optional[List[Path]] = None) -> None:
    candidates = [
        path
        for path in output_dir.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {".json", ".mdx"}
        and ".mintlify" not in path.parts
    ]
    candidates.extend(path for path in (extra_paths or []) if path.exists())

    leaks: List[str] = []
    for path in candidates:
        text = path.read_text(encoding="utf-8", errors="replace")
        match = find_public_pricing_rule_text(text)
        if match:
            matched_text, line = match
            leaks.append(f"{path}:{line} ({matched_text})")
            if len(leaks) >= 20:
                break
    if leaks:
        details = "\n".join(f"- {item}" for item in leaks)
        raise SystemExit(f"Public docs contain concrete pricing rules:\n{details}")


def _create_required_translator(cache_path: Path, args: argparse.Namespace) -> BatchTranslator:
    translator = BatchTranslator.from_env_or_args(
        cache_path=cache_path,
        api_base=args.translate_api_base or None,
        api_key=args.translate_api_key or None,
        model=args.translate_model or None,
        timeout=args.translate_timeout,
        max_retries=args.translate_max_retries,
        batch_max_items=args.translate_batch_max_items,
        batch_max_chars=args.translate_batch_max_chars,
        allow_cache_only=True,
    )
    if translator is None:
        raise SystemExit(MISSING_TRANSLATION_CONFIG_MESSAGE)
    return translator


def _format_translation_failure(stage: str, args: argparse.Namespace, exc: TranslationError) -> str:
    return (
        f"文档翻译失败（{stage}）：{exc}\n"
        f"当前翻译配置：api_base={args.translate_api_base or '<empty>'}, "
        f"model={args.translate_model or '<empty>'}。\n"
        "请检查大模型翻译 API URL / API Key / 模型名是否可用；"
        "如果上游返回 503，需要先恢复翻译服务或更换 --translate-api-base / --translate-model 后重试。"
    )


def _sanitize_translation_cache_file(path: Path) -> int:
    if not path.exists():
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return 0
    if not isinstance(data, dict):
        return 0
    items = data.get("items")
    if not isinstance(items, dict):
        return 0
    cleaned: Dict[str, Any] = {}
    removed = 0
    for key, value in items.items():
        translated = str((value or {}).get("translated") or "") if isinstance(value, dict) else ""
        if BAD_KEEP_SEARCH_RE.search(translated) or BAD_KEEP_GLUE_RE.search(translated):
            removed += 1
            continue
        cleaned[key] = value
    if removed:
        data["items"] = cleaned
        write_json(path, data)
    return removed


def _reset_i18n_targets(output_dir: Path, languages: List[str]) -> None:
    for lang in languages:
        for target in [output_dir / lang, output_dir / "api-reference" / lang]:
            if target.exists():
                shutil.rmtree(target)


def _reset_legacy_openapi_pages(output_dir: Path) -> None:
    legacy_dir = output_dir / "api-reference" / "generated"
    if legacy_dir.exists():
        shutil.rmtree(legacy_dir)


def _write_docs_style(output_dir: Path) -> None:
    css = """html {
  font-size: 15px;
}

#content-area,
#body-content,
.mdx-content,
.api-section,
.request-example,
.response-example,
#api-playground-input {
  font-size: 0.9rem;
}

.api-section pre,
.request-example pre,
.response-example pre,
code {
  font-size: 0.85em;
}

.api-section h1,
.api-section h2,
.api-section h3,
#page-title {
  letter-spacing: -0.01em;
}
"""
    write_text(output_dir / "style.css", css)


def _replace_all(text: str, mapping: dict[str, str]) -> str:
    out = text
    for src in sorted(mapping.keys(), key=len, reverse=True):
        out = out.replace(src, mapping[src])
    return out


def _translate_obj(value: object, mapping: dict[str, str]) -> object:
    if isinstance(value, str):
        return _replace_all(value, mapping)
    if isinstance(value, list):
        return [_translate_obj(v, mapping) for v in value]
    if isinstance(value, dict):
        return {k: _translate_obj(v, mapping) for k, v in value.items()}
    return value


def _replace_sora_doc_links(value: object, lang_path: str) -> object:
    route_map = get_route_segment_map(lang_path)
    sora_segment = route_map.get("视频生成sora兼容格式", "视频生成sora兼容格式")
    create_segment = route_map.get("创建视频", "创建视频")
    target = f"/api-reference/{lang_path}/{sora_segment}/{create_segment}"
    if isinstance(value, str):
        out = value
        lang_prefix = r"/api-reference/(?:cn|en|zh-tw|fr|ja|ru|vi)/"
        replacements = [
            (r"视频生成sora兼容格式", r"创建视频"),
            (r"video-generation-sora-compatible-format", r"create-video"),
        ]
        for tag_segment, operation_segment in replacements:
            out = re.sub(lang_prefix + tag_segment + "/" + operation_segment, target, out)
        return out
    if isinstance(value, list):
        return [_replace_sora_doc_links(v, lang_path) for v in value]
    if isinstance(value, dict):
        return {k: _replace_sora_doc_links(v, lang_path) for k, v in value.items()}
    return value


def _rewrite_openapi_route_labels(spec: Dict[str, Any], lang: str) -> Dict[str, Any]:
    route_map = get_route_segment_map(lang)

    def translate_label(text: Any) -> Any:
        if not isinstance(text, str):
            return text
        out = text
        for src, dst in sorted((ROUTE_SEGMENT_MAP.get(lang) or {}).items(), key=lambda kv: len(kv[0]), reverse=True):
            out = out.replace(src, dst)
        if out != text:
            return out
        direct = route_map.get(text.strip().lower())
        if direct:
            return direct
        normalized = text.strip().lower().replace(" ", "").replace("/", "").replace("-", "")
        direct = route_map.get(normalized)
        if direct:
            return direct
        if lang != "cn" and any("\u4e00" <= ch <= "\u9fff" for ch in text):
            guessed = slugify(text)
            if guessed:
                return guessed
        return text

    for _, path_item in (spec.get("paths") or {}).items():
        if not isinstance(path_item, dict):
            continue
        for _, op in path_item.items():
            if not isinstance(op, dict):
                continue
            if "summary" in op:
                op["summary"] = translate_label(op.get("summary"))
            tags = op.get("tags")
            if isinstance(tags, list):
                op["tags"] = [translate_label(tag) for tag in tags]

    tags = spec.get("tags")
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, dict) and "name" in tag:
                tag["name"] = translate_label(tag.get("name"))
    return spec


def _clone_openapi_langs(output_dir: Path, languages: Optional[List[str]] = None, overwrite: bool = True) -> int:
    raise RuntimeError(MISSING_TRANSLATION_CONFIG_MESSAGE)

    cn_path = output_dir / "api-reference" / "cn" / "openapi.json"

    cn_spec = json.loads(cn_path.read_text(encoding="utf-8"))

    cn_to_en = {
        "出海营 API 参考文档": "Overseas API Reference",
        "签名与鉴权": "Authentication",
        "错误处理": "Error Handling",
        "枚举说明": "Enum Reference",
        "回调通知说明": "Webhook callbacks",
        "常见错误码与处理建议": "Common error codes and remediation",
        "常用枚举字段": "Common enum fields",
        "API 请求鉴权说明": "API authentication requirements",
        "Public AI Gateway API Reference": "Overseas API Reference",
        "Access Token认证，格式: Bearer {access_token}，通过 /api/user/token 接口生成": "Access token auth format: Bearer {access_token}, generated via /api/user/token.",
    }
    en_spec = _translate_obj(copy.deepcopy(cn_spec), cn_to_en)  # type: ignore[assignment]

    targets = {
        "en": (en_spec, "Overseas API Reference"),
        "zh-tw": (cn_spec, "\u51fa\u6d77\u71df API \u53c3\u8003\u6587\u4ef6"),
        "fr": (en_spec, "Overseas API Reference"),
        "ja": (en_spec, "Overseas API Reference"),
        "ru": (en_spec, "Overseas API Reference"),
        "vi": (en_spec, "Overseas API Reference"),
    }

    lang_maps = {
        "zh-tw": {
            "出海营 API 参考文档": "出海營 API 參考文件",
            "签名与鉴权": "簽名與驗證",
            "错误处理": "錯誤處理",
            "枚举说明": "枚舉說明",
            "回调通知说明": "回調通知說明",
            "常见错误码与处理建议": "常見錯誤碼與處理建議",
            "常用枚举字段": "常用枚舉欄位",
            "API 请求鉴权说明": "API 請求驗證說明",
            "认证": "驗證",
            "通过": "透過",
            "接口": "介面",
            "格式": "格式",
        },
        "fr": {
            "Authentication": "Authentification",
            "Error Handling": "Gestion des erreurs",
            "Enum Reference": "Référence des enums",
            "Webhook callbacks": "Rappels Webhook",
            "Common error codes and remediation": "Codes d'erreur courants et remédiation",
            "Common enum fields": "Champs enum courants",
            "API authentication requirements": "Exigences d'authentification API",
            "Overseas API Reference": "Référence API Overseas",
        },
        "ja": {
            "Authentication": "認証",
            "Error Handling": "エラー処理",
            "Enum Reference": "列挙リファレンス",
            "Webhook callbacks": "Webhook コールバック",
            "Common error codes and remediation": "一般的なエラーコードと対処",
            "Common enum fields": "一般的な列挙フィールド",
            "API authentication requirements": "API 認証要件",
            "Overseas API Reference": "Overseas API リファレンス",
        },
        "ru": {
            "Authentication": "Аутентификация",
            "Error Handling": "Обработка ошибок",
            "Enum Reference": "Справочник перечислений",
            "Webhook callbacks": "Webhook-колбэки",
            "Common error codes and remediation": "Типовые коды ошибок и устранение",
            "Common enum fields": "Типовые поля enum",
            "API authentication requirements": "Требования к аутентификации API",
            "Overseas API Reference": "Справочник API Overseas",
        },
        "vi": {
            "Authentication": "Xác thực",
            "Error Handling": "Xử lý lỗi",
            "Enum Reference": "Tham chiếu enum",
            "Webhook callbacks": "Webhook callback",
            "Common error codes and remediation": "Mã lỗi phổ biến và cách khắc phục",
            "Common enum fields": "Trường enum phổ biến",
            "API authentication requirements": "Yêu cầu xác thực API",
            "Overseas API Reference": "Tài liệu API Overseas",
        },
    }

    allowed = set(languages) if languages is not None else None
    written = 0
    for lang, (base, title) in targets.items():
        if allowed is not None and lang not in allowed:
            continue
        spec = copy.deepcopy(base)
        spec = _rewrite_openapi_route_labels(spec, lang)  # type: ignore[assignment]
        mapping = lang_maps.get(lang)
        if mapping:
            spec = _translate_obj(spec, mapping)  # type: ignore[assignment]
        spec = _replace_sora_doc_links(spec, lang)  # type: ignore[assignment]
        spec = apply_non_chinese_openapi_fallbacks(spec, lang)  # type: ignore[assignment]
        spec.setdefault("info", {})
        spec["info"]["title"] = title
        spec["servers"] = [{"url": "https://api.aiid.edu.kg"}]
        path = output_dir / "api-reference" / lang / "openapi.json"
        if path.exists() and not overwrite:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written += 1
    return written


def _safe_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _safe_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _issue_bucket() -> Dict[str, Any]:
    return {
        "issue_count": 0,
        "types": [],
        "fields": [],
        "messages": [],
        "sources": [],
    }


def _append_issue(target: Dict[str, Any], issue_type: str, field: str, message: str, source: str) -> None:
    target["issue_count"] = int(target.get("issue_count") or 0) + 1
    if issue_type and issue_type not in target["types"]:
        target["types"].append(issue_type)
    if field and field not in target["fields"]:
        target["fields"].append(field)
    if message and message not in target["messages"]:
        target["messages"].append(message)
    if source and source not in target["sources"]:
        target["sources"].append(source)


def _build_doc_drift_report(compat_report: Dict[str, Any], model_mapping_report: Dict[str, Any]) -> Dict[str, Any]:
    by_operation: Dict[str, Dict[str, Any]] = {}
    by_path: Dict[str, Dict[str, Any]] = {}
    normalized_issues: List[Dict[str, Any]] = []
    type_counts: Dict[str, int] = {}

    def add_issue(issue: Dict[str, Any], source: str) -> None:
        issue_type = str(issue.get("type") or "unknown")
        message = str(issue.get("message") or "")
        field = str(issue.get("field_path") or "")
        path = str(issue.get("path") or issue.get("middleware_path") or "").strip()
        method = str(issue.get("method") or "").strip().upper()
        if method in {"", "NONE", "NULL"}:
            method = ""
        op_key = f"{method} {path}".strip() if path else ""
        type_counts[issue_type] = int(type_counts.get(issue_type) or 0) + 1

        normalized = dict(issue)
        normalized["source"] = source
        normalized["path"] = path
        normalized["method"] = method
        normalized_issues.append(normalized)

        if op_key:
            if op_key not in by_operation:
                by_operation[op_key] = _issue_bucket()
            _append_issue(by_operation[op_key], issue_type, field, message, source)
        if path:
            if path not in by_path:
                by_path[path] = _issue_bucket()
            _append_issue(by_path[path], issue_type, field, message, source)

    for item in _safe_list(_safe_dict(compat_report).get("issues")):
        if isinstance(item, dict):
            add_issue(item, "middleware_compat")
    for item in _safe_list(_safe_dict(model_mapping_report).get("issues")):
        if isinstance(item, dict):
            add_issue(item, "model_interface_mapping")

    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "policy": "warn_only",
        "summary": {
            "total_issues": len(normalized_issues),
            "affected_operations": len(by_operation),
            "affected_paths": len(by_path),
            "type_counts": type_counts,
        },
        "by_operation": by_operation,
        "by_path": by_path,
        "issues": normalized_issues,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="One-shot documentation build pipeline for new-api-docs.")
    parser.add_argument("--output", required=True, help="path to new-api-docs")
    parser.add_argument("--only-reference-video-usage", action="store_true",
                        help="Regenerate the reference-video duration estimate field over published docs with reviewed translations.")
    parser.add_argument(
        "--only-model-family", choices=["kling", "happywan", "december", "sd26", "muse2", "tripo"],
        help="Publish only the selected video family over an existing published docs checkout; preserve other API contracts and pages.",
    )
    parser.add_argument(
        "--docs-base-url",
        default=os.getenv("NEWAPI_DOCS_BASE_URL") or "https://docs.aiid.edu.kg",
        help="Public documentation base URL used by generated Skills installation instructions.",
    )
    parser.add_argument(
        "--api-base-url",
        default=os.getenv("NEWAPI_API_BASE_URL") or "https://api.aiid.edu.kg",
        help="Public API base URL used by generated Skills clients.",
    )
    parser.add_argument("--db", default="", help="Deprecated compatibility option; public docs do not generate pricing pages.")
    parser.add_argument("--api-openapi", default="new-api/docs/openapi/api.json")
    parser.add_argument("--relay-openapi", default="new-api/docs/openapi/relay.json")
    parser.add_argument("--seedance-demo", default="docs/upstream_docs/hmapi_seedance完整调用Demo.md")
    parser.add_argument("--veo3-demo", default="")
    parser.add_argument("--api-contract", default="", help="Optional path to public_api_contract.json")
    parser.add_argument(
        "--litellm-channel-contract",
        default="tools/litellm_newapi_importer/out/upstream_endpoint_schema_merged.json",
        help="Optional LiteLLM-side endpoint contract path; when exists it overrides new-api extracted contract.",
    )
    parser.add_argument("--env-example", default="new-api/.env.example")
    parser.add_argument("--seed-plan", default="tools/litellm_newapi_importer/out/seed.plan.json")
    parser.add_argument("--upstream-md-dir", default="docs/upstream_docs")
    parser.add_argument("--public-prefixes", nargs="+", default=["/v1", "/v1beta", "/jimeng", "/kling"])
    parser.add_argument("--include-internal-pages", action="store_true", help="Generate internal operations pages.")
    parser.add_argument(
        "--generate-api-reference-pages",
        dest="generate_api_reference_pages",
        action="store_true",
        default=True,
        help="Generate explicit per-endpoint API reference MDX pages (default: enabled).",
    )
    parser.add_argument(
        "--no-generate-api-reference-pages",
        dest="generate_api_reference_pages",
        action="store_false",
        help="Disable explicit per-endpoint API reference MDX pages and use only Mintlify OpenAPI directory mode.",
    )
    parser.add_argument("--generate-legacy-openapi-pages", action="store_true", help="Also generate api-reference/generated pages.")
    parser.add_argument("--validate-mintlify", action="store_true")
    parser.add_argument(
        "--translate-api-base",
        default=os.getenv("NEWAPI_DOCS_TRANSLATE_API_BASE") or os.getenv("LITELLM_BASE_URL") or "https://api.aiid.edu.kg",
        help="Translation LiteLLM base URL; defaults to env NEWAPI_DOCS_TRANSLATE_API_BASE, LITELLM_BASE_URL, then https://api.aiid.edu.kg",
    )
    parser.add_argument(
        "--translate-api-key",
        default=os.getenv("NEWAPI_DOCS_TRANSLATE_API_KEY") or os.getenv("LITELLM_API_KEY") or "",
        help="Translation LiteLLM API key; required for non-CN docs. Defaults to env NEWAPI_DOCS_TRANSLATE_API_KEY or LITELLM_API_KEY",
    )
    parser.add_argument(
        "--translate-model",
        default=os.getenv("LITELLM_CHAT_MODEL") or os.getenv("NEWAPI_DOCS_TRANSLATE_MODEL") or "gemini-fast-api",
        help="Translation model name; defaults to env LITELLM_CHAT_MODEL, then NEWAPI_DOCS_TRANSLATE_MODEL, then gemini-fast-api",
    )
    parser.add_argument("--translate-timeout", type=int, default=120)
    parser.add_argument("--translate-max-retries", type=int, default=1)
    parser.add_argument("--translate-batch-max-items", type=int, default=24)
    parser.add_argument("--translate-batch-max-chars", type=int, default=6000)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    output_dir = Path(args.output).resolve()
    if args.only_model_family == "tripo":
        from tripo_docs import publish
        print(json.dumps(publish(output_dir)))
        if args.validate_mintlify:
            _validate_mintlify(output_dir)
        return
    if args.only_model_family == "muse2":
        from muse2_docs_release import build_muse2_scope
        print(json.dumps(build_muse2_scope(repo_root, output_dir), ensure_ascii=False))
        if args.validate_mintlify:
            _validate_mintlify(output_dir)
        return
    if args.only_model_family == "sd26":
        from sd26_docs_release import build_sd26_scope
        print(json.dumps(build_sd26_scope(repo_root, output_dir), ensure_ascii=False))
        if args.validate_mintlify:
            _validate_mintlify(output_dir)
        return
    if args.only_model_family == "december":
        from december_docs_release import build_december_scope
        print(json.dumps(build_december_scope(repo_root, output_dir), ensure_ascii=False))
        if args.validate_mintlify:
            _validate_mintlify(output_dir)
        return
    if args.only_reference_video_usage:
        if args.only_model_family:
            parser.error("--only-reference-video-usage cannot be combined with --only-model-family")
        from reference_video_usage_docs import build_reference_video_usage_scope
        print(json.dumps(build_reference_video_usage_scope(repo_root, output_dir), ensure_ascii=False))
        if args.validate_mintlify:
            _validate_mintlify(output_dir)
        return
    if args.only_model_family == "happywan":
        from happywan_docs_release import build_happywan_scope
        print(json.dumps(build_happywan_scope(repo_root, output_dir), ensure_ascii=False))
        if args.validate_mintlify:
            _validate_mintlify(output_dir)
        return
    publish_baseline = capture_kling_publish_baseline(output_dir) if args.only_model_family == "kling" else None
    test_docs_bundle = Path(__file__).resolve().parent / "test_docs.data.js"
    test_docs_baseline = test_docs_bundle.read_bytes() if publish_baseline is not None else None

    api_openapi = Path(args.api_openapi)
    if not api_openapi.is_absolute():
        api_openapi = (repo_root / api_openapi).resolve()

    relay_openapi = Path(args.relay_openapi)
    if not relay_openapi.is_absolute():
        relay_openapi = (repo_root / relay_openapi).resolve()

    env_example = Path(args.env_example)
    if not env_example.is_absolute():
        env_example = (repo_root / env_example).resolve()
    seed_plan = Path(args.seed_plan)
    if not seed_plan.is_absolute():
        seed_plan = (repo_root / seed_plan).resolve()
    upstream_md_dir = Path(args.upstream_md_dir)
    if not upstream_md_dir.is_absolute():
        upstream_md_dir = (repo_root / upstream_md_dir).resolve()
    seedance_demo = Path(args.seedance_demo)
    if not seedance_demo.is_absolute():
        seedance_demo = (repo_root / seedance_demo).resolve()
    veo3_demo = Path(args.veo3_demo).resolve() if args.veo3_demo else None

    generated_dir = Path(__file__).resolve().parent / ".generated"
    _sanitize_translation_cache_file(generated_dir / "i18n_cache_pages.json")
    _sanitize_translation_cache_file(generated_dir / "i18n_cache_openapi.json")
    page_translator = _create_required_translator(generated_dir / "i18n_cache_pages.json", args)
    openapi_translator = _create_required_translator(generated_dir / "i18n_cache_openapi.json", args)
    api_contract_path = Path(args.api_contract).resolve() if args.api_contract else (generated_dir / "public_api_contract.json")
    litellm_contract_path = Path(args.litellm_channel_contract)
    if not litellm_contract_path.is_absolute():
        litellm_contract_path = (repo_root / litellm_contract_path).resolve()
    if not litellm_contract_path.exists():
        litellm_contract_path = None
    compat_report: Dict[str, Any]
    if not args.api_contract:
        middleware_contract = generate_contract(repo_root)
        contract = _merge_litellm_contract(middleware_contract, litellm_contract_path)
        write_json(api_contract_path, contract)
        if litellm_contract_path and litellm_contract_path.exists():
            litellm_contract = json.loads(litellm_contract_path.read_text(encoding="utf-8"))
            compat = compare_contracts(middleware_contract, litellm_contract if isinstance(litellm_contract, dict) else {})
            write_json(generated_dir / "middleware_compat_report.json", compat)
            compat_report = compat if isinstance(compat, dict) else {}
            if compat.get("status") == "incompatible":
                count = int(((compat.get("summary") or {}).get("needs_middleware_change")) or 0)
                print(f"[compat-warning] LiteLLM vs middleware contract has {count} issue(s). Middleware adaptation is required.")
        else:
            compat_report = {
                "status": "no_litellm_contract",
                "issues": [],
                "summary": {"issue_count": 0, "needs_middleware_change": 0},
                "message": "LiteLLM channel contract not provided; compatibility check skipped.",
            }
            write_json(generated_dir / "middleware_compat_report.json", compat_report)
    else:
        compat_report = _safe_dict(json.loads((generated_dir / "middleware_compat_report.json").read_text(encoding="utf-8"))) if (generated_dir / "middleware_compat_report.json").exists() else {}

    model_interface_summary = generate_model_interface_contracts(
        relay_openapi_path=relay_openapi,
        seed_plan_path=seed_plan,
        tmp_dir=upstream_md_dir,
        output_dir=generated_dir,
    )
    interface_extensions = generate_interface_extensions(repo_root)
    interface_extensions_path = generated_dir / "interface_extensions.json"
    write_json(interface_extensions_path, interface_extensions)
    mapping_report_path = generated_dir / "model_interface_mapping_report.json"
    model_mapping_report = _safe_dict(json.loads(mapping_report_path.read_text(encoding="utf-8"))) if mapping_report_path.exists() else {}
    doc_drift_report = _build_doc_drift_report(compat_report, model_mapping_report)
    write_json(generated_dir / "doc_drift_report.json", doc_drift_report)
    drift_count = int((_safe_dict(doc_drift_report.get("summary")).get("total_issues")) or 0)
    if drift_count > 0:
        print(f"[doc-drift-warning] Found {drift_count} doc/API drift issue(s). See {generated_dir / 'doc_drift_report.json'}")

    cn_spec = export_public_openapi(
        source=relay_openapi,
        output=output_dir / "api-reference" / "cn" / "openapi.json",
        title="\u51fa\u6d77\u8425 API \u53c2\u8003\u6587\u6863",
        version="1.0.0",
        server_url="https://api.aiid.edu.kg",
        seedance_demo_path=seedance_demo,
        veo3_demo_path=veo3_demo,
        api_contract_path=api_contract_path,
        drift_report_path=generated_dir / "doc_drift_report.json",
        interface_extensions_path=interface_extensions_path,
    )
    validate_kling_video_docs(cn_spec)
    gen_cn_docs_pages(output_dir, output_dir / "api-reference" / "cn" / "openapi.json")
    gen_guide_pages(output_dir, repo_root)
    gen_skills_docs(
        output_dir=output_dir,
        docs_base_url=args.docs_base_url,
        api_base_url=args.api_base_url,
    )
    _reset_i18n_targets(output_dir, I18N_LANGUAGES)
    try:
        page_i18n_summary = generate_i18n_pages(
            output_dir=output_dir,
            translator=page_translator,
            languages=I18N_LANGUAGES,
        )
    except TranslationError as exc:
        raise SystemExit(_format_translation_failure("页面 MDX", args, exc))
    sanitized_i18n_pages = 0
    try:
        openapi_i18n_summary = translate_openapi_display_text(
            cn_openapi_path=output_dir / "api-reference" / "cn" / "openapi.json",
            output_dir=output_dir,
            translator=openapi_translator,
            languages=I18N_LANGUAGES,
        )
    except TranslationError as exc:
        raise SystemExit(_format_translation_failure("OpenAPI 文案", args, exc))
    if args.generate_api_reference_pages:
        api_reference_pages = generate_api_reference_pages(output_dir, ["cn"] + I18N_LANGUAGES, generated_dir=generated_dir)
    else:
        api_reference_pages = clear_api_reference_pages(output_dir, ["cn"] + I18N_LANGUAGES, generated_dir=generated_dir)
    openapi_pages = 0
    if args.generate_legacy_openapi_pages:
        openapi_result = gen_openapi(
            [output_dir / "api-reference" / "cn" / "openapi.json"],
            output_dir,
            public_prefixes=tuple(args.public_prefixes),
            generated_dir=generated_dir,
        )
        openapi_pages = int(openapi_result.get("generated_count", 0))
    test_docs_summary = generate_test_docs_html(
        cn_spec,
        output=Path(__file__).resolve().parent / "test_docs.data.js",
        interface_extensions=interface_extensions,
    )

    if args.include_internal_pages:
        from gen_ops_pages import generate as gen_ops

        gen_ops(env_example, output_dir)

    from tripo_docs import publish as publish_tripo
    if (output_dir / "docs.json").exists():
        publish_tripo(output_dir)
    gen_index(output_dir)
    _write_docs_style(output_dir)
    publish_scope_summary = apply_kling_publish_scope(output_dir, publish_baseline) if publish_baseline is not None else None
    test_docs_scope_summary = apply_kling_test_docs_scope(test_docs_bundle, test_docs_baseline) if test_docs_baseline is not None else None
    _validate_no_pricing_rules(
        output_dir,
        extra_paths=[Path(__file__).resolve().parent / "test_docs.data.js"],
    )

    summary = {
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "output_dir": str(output_dir),
        "only_model_family": args.only_model_family,
        "publish_scope_summary": publish_scope_summary,
        "test_docs_scope_summary": test_docs_scope_summary,
        "openapi_pages": openapi_pages,
        "include_internal_pages": bool(args.include_internal_pages),
        "generate_api_reference_pages": bool(args.generate_api_reference_pages),
        "generate_legacy_openapi_pages": bool(args.generate_legacy_openapi_pages),
        "api_reference_pages": api_reference_pages,
        "model_interface_summary": model_interface_summary,
        "interface_extensions_count": len(_safe_dict(interface_extensions.get("endpoints"))),
        "doc_drift_summary": _safe_dict(doc_drift_report.get("summary")),
        "page_i18n_summary": page_i18n_summary,
        "sanitized_i18n_pages": sanitized_i18n_pages,
        "openapi_i18n_summary": openapi_i18n_summary,
        "test_docs_summary": test_docs_summary,
    }
    write_json(generated_dir / "build_summary.json", summary)

    if args.validate_mintlify:
        _validate_mintlify(output_dir)

    print(json.dumps(summary, ensure_ascii=True))


if __name__ == "__main__":
    main()
