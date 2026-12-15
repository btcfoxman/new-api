#!/usr/bin/env python3
import argparse
import re
from urllib.parse import quote
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import write_text
from i18n_route_segments import get_route_segment_map
from translation_runtime import BatchTranslator, MISSING_TRANSLATION_CONFIG_MESSAGE, TranslationError

TARGET_LANGS = {
    "en": "English",
    "zh-tw": "Traditional Chinese",
    "fr": "French",
    "ja": "Japanese",
    "ru": "Russian",
    "vi": "Vietnamese",
}

CODE_FENCE_RE = re.compile(r"^```")
TABLE_RULE_RE = re.compile(r"^\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?$")
INLINE_CODE_RE = re.compile(r"`[^`]+`")
MARKDOWN_URL_RE = re.compile(r"(\]\()([^)]+)(\))")
RAW_URL_RE = re.compile(r"https?://[^\s)]+")
CARD_TITLE_RE = re.compile(r'(title=")([^"]+)(")')
INTERNAL_PATH_REPLACEMENTS = [
    ("/api-reference/cn/", "/api-reference/{lang}/"),
    ("api-reference/cn/", "api-reference/{lang}/"),
    ("cn/", "{lang}/"),
]
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
PATH_RE = re.compile(r"(?P<prefix>\b|(?<=\())(?P<path>/?(?:api-reference/)?cn/[^\s)\"'>]+)")


def _parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}, text
    raw = text[4:end]
    body = text[end + 5 :]
    meta: Dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"')
    return meta, body


def _render_frontmatter(meta: Dict[str, str], body: str) -> str:
    lines = ["---"]
    for key, value in meta.items():
        escaped = value.replace('"', '\\"')
        lines.append(f'{key}: "{escaped}"')
    lines.append("---")
    lines.append("")
    lines.append(body.rstrip())
    lines.append("")
    return "\n".join(lines)


def _slugify_segment(text: str, lang_path: str) -> str:
    stripped = text.strip().strip("/")
    if not stripped:
        return stripped
    if lang_path == "en":
        slug = re.sub(r"[^a-z0-9]+", "-", stripped.lower())
        slug = re.sub(r"-{2,}", "-", slug).strip("-")
        return slug or "page"
    return quote(stripped, safe="-_.~")


def _translate_path_segment(segment: str, translator: BatchTranslator, target_language: str, lang_path: str) -> str:
    fixed = get_route_segment_map(lang_path).get(segment.strip().lower())
    if fixed:
        return fixed if lang_path == "en" else quote(fixed, safe="-_.~")
    if not segment or not CJK_RE.search(segment):
        return quote(segment, safe="-_.~") if lang_path != "en" else segment
    translated = translator.translate_texts(
        [segment],
        target_language=target_language,
        domain="route_segment_v2",
        context={"format": "internal docs route segment", "lang_path": lang_path},
    )[0]
    return _slugify_segment(translated, lang_path)


def _translate_rel_path(rel: Path, translator: BatchTranslator, target_language: str, lang_path: str) -> Path:
    parts = list(rel.parts)
    if not parts:
        return rel
    translated_parts: List[str] = []
    for idx, part in enumerate(parts):
        if idx == len(parts) - 1 and part.lower().endswith(".mdx"):
            stem = Path(part).stem
            suffix = Path(part).suffix
            translated_stem = _translate_path_segment(stem, translator, target_language, lang_path)
            translated_parts.append(translated_stem + suffix)
            continue
        translated_parts.append(_translate_path_segment(part, translator, target_language, lang_path))
    return Path(*translated_parts)


def _rewrite_internal_paths(text: str, translator: BatchTranslator, target_language: str, lang_path: str) -> str:
    def repl(match: re.Match[str]) -> str:
        prefix = match.group("prefix")
        path = match.group("path")
        leading_slash = "/" if path.startswith("/") else ""
        trimmed = path.lstrip("/")
        parts = trimmed.split("/")
        if not parts:
            return match.group(0)
        if parts[0] == "api-reference":
            head = ["api-reference", lang_path]
            tail = parts[2:]
        elif parts[0] == "cn":
            head = [lang_path]
            tail = parts[1:]
        else:
            return match.group(0)
        translated_tail = [
            _translate_path_segment(segment, translator, target_language, lang_path) for segment in tail
        ]
        new_path = leading_slash + "/".join(head + translated_tail)
        return prefix + new_path

    out = PATH_RE.sub(repl, text)
    for src, dst in INTERNAL_PATH_REPLACEMENTS:
        out = out.replace(src, dst.format(lang=lang_path))
    return out


def _mask_text(text: str) -> Tuple[str, Dict[str, str]]:
    mapping: Dict[str, str] = {}
    counter = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal counter
        key = f"[[KEEP_{counter}]]"
        counter += 1
        mapping[key] = match.group(0)
        return key

    masked = text
    masked = INLINE_CODE_RE.sub(repl, masked)

    def markdown_url_repl(match: re.Match[str]) -> str:
        nonlocal counter
        key = f"[[KEEP_{counter}]]"
        counter += 1
        mapping[key] = match.group(2)
        return match.group(1) + key + match.group(3)

    masked = MARKDOWN_URL_RE.sub(markdown_url_repl, masked)
    masked = RAW_URL_RE.sub(repl, masked)
    return masked, mapping


def _unmask_text(text: str, mapping: Dict[str, str]) -> str:
    out = text
    for key, value in mapping.items():
        out = out.replace(key, value)
        normalized = key.strip("[]")
        counter = normalized.split("_")[-1] if "_" in normalized else normalized.split("-")[-1]
        patterns = [
            rf"\[\[\s*KEEP[_-]?{re.escape(counter)}\s*\]\]",
            rf"\[\[\s*keep[_-]?{re.escape(counter)}\s*\]\]",
            rf"%5B%5B\s*KEEP[_-]?{re.escape(counter)}\s*%5D%5D",
            rf"%5b%5b\s*keep[_-]?{re.escape(counter)}\s*%5d%5d",
            rf"https://www\.google\.com/search\?q=%5B%5B\s*KEEP[_-]?{re.escape(counter)}\s*%5D%5D",
            rf"https://www\.google\.com/search\?q=%5b%5b\s*keep[_-]?{re.escape(counter)}\s*%5d%5d",
        ]
        for pattern in patterns:
            out = re.sub(pattern, value, out, flags=re.IGNORECASE)
    return out


def _translate_card_titles(lines: List[str], translator: BatchTranslator, target_language: str, lang_path: str) -> List[str]:
    indices: List[int] = []
    sources: List[str] = []
    for idx, line in enumerate(lines):
        match = CARD_TITLE_RE.search(line)
        if not match:
            continue
        indices.append(idx)
        sources.append(match.group(2))
    if not sources:
        return lines
    translated = translator.translate_texts(
        sources,
        target_language=target_language,
        domain="mdx_card_title_v2",
        context={"format": "mdx card title", "lang_path": lang_path},
    )
    out = list(lines)
    for idx, text in zip(indices, translated):
        out[idx] = CARD_TITLE_RE.sub(lambda m, t=text: m.group(1) + t + m.group(3), out[idx], count=1)
    return out


def _translate_body(body: str, translator: BatchTranslator, target_language: str, lang_path: str) -> str:
    lines = body.splitlines()
    lines = _translate_card_titles(lines, translator, target_language, lang_path)

    in_code = False
    tasks: List[str] = []
    task_meta: List[Tuple[int, Dict[str, str]]] = []
    output_lines = list(lines)

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if CODE_FENCE_RE.match(stripped):
            in_code = not in_code
            continue
        if in_code or not stripped or TABLE_RULE_RE.match(stripped) or stripped.startswith("<CardGroup") or stripped == "</CardGroup>" or stripped == "</Card>":
            continue
        prepared = _rewrite_internal_paths(raw_line, translator, target_language, lang_path)
        masked, mapping = _mask_text(prepared)
        tasks.append(masked)
        task_meta.append((idx, mapping))

    if tasks:
        translated = translator.translate_texts(
            tasks,
            target_language=target_language,
            domain="mdx_body_v2",
            context={"format": "mdx markdown lines", "lang_path": lang_path},
        )
        for (idx, mapping), text in zip(task_meta, translated):
            output_lines[idx] = _unmask_text(text, mapping)
    return "\n".join(output_lines).strip() + "\n"


def _translate_meta(meta: Dict[str, str], translator: BatchTranslator, target_language: str) -> Dict[str, str]:
    out = dict(meta)
    texts: List[str] = []
    keys: List[str] = []
    for key in ("title", "description"):
        value = meta.get(key)
        if value:
            keys.append(key)
            texts.append(value)
    if texts:
        translated = translator.translate_texts(
            texts,
            target_language=target_language,
            domain="mdx_frontmatter_v2",
            context={"format": "mdx frontmatter"},
        )
        for key, value in zip(keys, translated):
            out[key] = value
    return out


def _iter_cn_pages(output_dir: Path) -> List[Tuple[Path, Path]]:
    roots = [output_dir / "cn", output_dir / "api-reference" / "cn"]
    pairs: List[Tuple[Path, Path]] = []
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.mdx")):
            head = path.read_text(encoding="utf-8")[:500]
            if "generated: true" in head and "openapi:" in head:
                continue
            pairs.append((root, path))
    return pairs


def generate_i18n_pages(output_dir: Path, translator: Optional[BatchTranslator], languages: List[str]) -> Dict[str, Any]:
    if translator is None:
        raise TranslationError(MISSING_TRANSLATION_CONFIG_MESSAGE)

    pairs = _iter_cn_pages(output_dir)
    total = 0
    for lang_path in languages:
        target_language = TARGET_LANGS[lang_path]
        for root, src in pairs:
            rel = src.relative_to(root)
            if root.name == "cn" and root.parent == output_dir:
                target_root = output_dir / lang_path
            else:
                target_root = output_dir / "api-reference" / lang_path
            translated_rel = _translate_rel_path(rel, translator, target_language, lang_path)
            meta, body = _parse_frontmatter(src.read_text(encoding="utf-8"))
            translated_meta = _translate_meta(meta, translator, target_language)
            translated_body = _translate_body(body, translator, target_language, lang_path)
            write_text(target_root / translated_rel, _render_frontmatter(translated_meta, translated_body))
            total += 1
    translator.save_cache()
    return {"enabled": True, "languages": languages, "page_count": total}


def main() -> None:
    parser = argparse.ArgumentParser(description="Translate CN MDX pages into other languages.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--languages", nargs="+", default=["en", "zh-tw", "fr", "ja", "ru", "vi"])
    parser.add_argument("--api-base", default="")
    parser.add_argument("--api-key", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--batch-max-items", type=int, default=24)
    parser.add_argument("--batch-max-chars", type=int, default=6000)
    parser.add_argument("--cache", default="tools/newapi_docs_build/.generated/i18n_cache_pages.json")
    args = parser.parse_args()

    output_dir = Path(args.output).resolve()
    cache_path = Path(args.cache)
    if not cache_path.is_absolute():
        cache_path = (Path(__file__).resolve().parents[2] / cache_path).resolve()
    translator = BatchTranslator.from_env_or_args(
        cache_path=cache_path,
        api_base=args.api_base or None,
        api_key=args.api_key or None,
        model=args.model or None,
        timeout=args.timeout,
        max_retries=args.max_retries,
        batch_max_items=args.batch_max_items,
        batch_max_chars=args.batch_max_chars,
    )
    try:
        result = generate_i18n_pages(output_dir, translator, args.languages)
    except TranslationError as exc:
        raise SystemExit(str(exc)) from exc
    print(result)


if __name__ == "__main__":
    main()
