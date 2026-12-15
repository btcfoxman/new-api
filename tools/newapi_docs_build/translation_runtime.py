#!/usr/bin/env python3
import hashlib
import ast
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import requests

from common import write_json

TRANSLATION_SYSTEM_PROMPT = """You are a professional localization engine for developer documentation.

Task:
Translate a batch of related text items into the target language.
Keep terminology, button wording, API naming style, and tone consistent across the batch.

Hard requirements:
1. Preserve each input item's id exactly.
2. Do not omit, merge, or add items.
3. Output must be valid JSON only.
4. Preserve placeholders like [[KEEP_0]] exactly.
5. Preserve code identifiers, API paths, model names, parameter names, JSON keys, URLs, and markdown structure unless the text itself should be translated.
6. If markdown syntax exists, keep it valid.
7. Return strictly:
{
  "target_language": "string",
  "results": [
    {
      "id": "string",
      "source": "string",
      "translated": "string"
    }
  ]
}
"""


class TranslationError(RuntimeError):
    pass


MISSING_TRANSLATION_CONFIG_MESSAGE = (
    "缺少文档翻译配置：生成非中文文档必须配置大模型翻译 API URL 和 API Key。"
    "请设置 NEWAPI_DOCS_TRANSLATE_API_BASE / NEWAPI_DOCS_TRANSLATE_API_KEY，"
    "或 LITELLM_BASE_URL / LITELLM_API_KEY，"
    "也可以通过 --translate-api-base / --translate-api-key 传入。"
)


CODE_FENCE_JSON_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)
HTML_START_RE = re.compile(r"^\s*<!doctype html>|^\s*<html", re.I)
CHINESE_CHAR_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")
PATH_ONLY_RE = re.compile(r"^/?[A-Za-z0-9._~:/?#[\]@!$&'()*+,;={}%-]+$")
MODEL_LIKE_RE = re.compile(r"^(?:[a-z0-9]+(?:[._-][a-z0-9*]+)+|\w+\*)$", re.I)
UPPER_TOKEN_RE = re.compile(r"^[A-Z0-9_./:-]{2,}$")
CODE_LIKE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_./:-]*$")
ENGLISH_LABEL_RE = re.compile(r"^[A-Za-z0-9 ()/+._:-]{1,80}$")
ID_FIELD_RE = r'["\']?id["\']?\s*:\s*["\']{item_id}["\']'
BAD_KEEP_SEARCH_RE = re.compile(r"https://www\.google\.com/search\?q=%5B%5BKEEP[_-]?\d+%5D%5D", re.I)
BAD_KEEP_GLUE_RE = re.compile(r"(?:\[\[KEEP[_-]?\d+\]\]|%5B%5BKEEP[_-]?\d+%5D%5D)\d", re.I)
PROTECTED_TERMS = [
    "OpenAI",
    "Sora",
    "HappyHorse",
    "DashScope",
    "Alibaba",
    "Seedance",
    "Veo",
    "Kling",
    "Nano Banana",
    "Grok",
    "Vidu",
    "Hailuo",
    "HTTP",
    "API",
    "SDK",
    "Base URL",
    "Bearer Token",
    "YOUR_API_KEY",
    "task_id",
    "operation_name",
    "response_format",
]


class BatchTranslator:
    def __init__(
        self,
        api_base: str,
        api_key: str,
        model: str,
        cache_path: Path,
        timeout: int = 120,
        max_retries: int = 1,
        batch_max_items: int = 24,
        batch_max_chars: int = 6000,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.cache_path = cache_path
        self.timeout = timeout
        self.max_retries = max_retries
        self.batch_max_items = batch_max_items
        self.batch_max_chars = batch_max_chars
        self.cache = self._load_cache()

    @classmethod
    def from_env_or_args(
        cls,
        cache_path: Path,
        api_base: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 120,
        max_retries: int = 1,
        batch_max_items: int = 24,
        batch_max_chars: int = 6000,
        allow_cache_only: bool = False,
    ) -> Optional["BatchTranslator"]:
        base = api_base or os.getenv("NEWAPI_DOCS_TRANSLATE_API_BASE") or os.getenv("LITELLM_BASE_URL")
        key = api_key or os.getenv("NEWAPI_DOCS_TRANSLATE_API_KEY") or os.getenv("LITELLM_API_KEY")
        mdl = model or os.getenv("LITELLM_CHAT_MODEL") or os.getenv("NEWAPI_DOCS_TRANSLATE_MODEL") or "gemini-fast-api"
        if not base or not key:
            if not allow_cache_only:
                return None
            base = base or ""
            key = key or ""
        return cls(
            api_base=base,
            api_key=key,
            model=mdl,
            cache_path=cache_path,
            timeout=timeout,
            max_retries=max_retries,
            batch_max_items=batch_max_items,
            batch_max_chars=batch_max_chars,
        )

    def _load_cache(self) -> Dict[str, Any]:
        if not self.cache_path.exists():
            return {"version": 1, "items": {}}
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except Exception:
            return {"version": 1, "items": {}}
        if not isinstance(data, dict):
            return {"version": 1, "items": {}}
        items = data.get("items")
        if not isinstance(items, dict):
            data["items"] = {}
            return data
        cleaned: Dict[str, Any] = {}
        for key, value in items.items():
            if self._is_poisoned_cache_entry(value):
                continue
            cleaned[key] = value
        data["items"] = cleaned
        return data

    def _is_poisoned_cache_entry(self, value: Any) -> bool:
        if not isinstance(value, dict):
            return False
        translated = str(value.get("translated") or "")
        if not translated:
            return False
        if BAD_KEEP_SEARCH_RE.search(translated):
            return True
        if BAD_KEEP_GLUE_RE.search(translated):
            return True
        return False

    def save_cache(self) -> None:
        write_json(self.cache_path, self.cache)

    def _cache_key(self, target_language: str, domain: str, source_text: str) -> str:
        h = hashlib.sha256()
        h.update(target_language.encode("utf-8"))
        h.update(b"\n")
        h.update(domain.encode("utf-8"))
        h.update(b"\n")
        h.update(source_text.encode("utf-8"))
        return h.hexdigest()

    def _chunk_items(self, items: List[Dict[str, str]]) -> Iterable[List[Dict[str, str]]]:
        batch: List[Dict[str, str]] = []
        chars = 0
        for item in items:
            item_chars = len(item.get("text") or "")
            if batch and (len(batch) >= self.batch_max_items or chars + item_chars > self.batch_max_chars):
                yield batch
                batch = []
                chars = 0
            batch.append(item)
            chars += item_chars
        if batch:
            yield batch

    def _parse_json_content(self, content: str) -> Dict[str, Any]:
        payload = content.strip()
        if not payload:
            raise TranslationError("empty translation response")
        fence_match = CODE_FENCE_JSON_RE.match(payload)
        if fence_match:
            payload = fence_match.group(1).strip()
        candidates: List[str] = [payload]
        repaired = self._repair_common_json_issues(payload)
        if repaired not in candidates:
            candidates.append(repaired)
        start = payload.find("{")
        end = payload.rfind("}")
        if start >= 0 and end > start:
            sliced = payload[start : end + 1]
            if sliced not in candidates:
                candidates.append(sliced)
            sliced_repaired = self._repair_common_json_issues(sliced)
            if sliced_repaired not in candidates:
                candidates.append(sliced_repaired)

        last_exc: Optional[Exception] = None
        for candidate in candidates:
            try:
                data = json.loads(candidate)
                if isinstance(data, dict):
                    return data
            except Exception as exc:
                last_exc = exc
            repaired_candidate = self._repair_relaxed_object_notation(candidate)
            if repaired_candidate != candidate:
                try:
                    data = json.loads(repaired_candidate)
                    if isinstance(data, dict):
                        return data
                except Exception as exc:
                    last_exc = exc
                try:
                    data = self._parse_python_like_object(repaired_candidate)
                    if isinstance(data, dict):
                        return data
                except Exception as exc:
                    last_exc = exc
            try:
                data = self._parse_python_like_object(candidate)
                if isinstance(data, dict):
                    return data
            except Exception as exc:
                last_exc = exc
        if last_exc:
            raise last_exc
        raise TranslationError("failed to parse translation response JSON")

    def _repair_common_json_issues(self, payload: str) -> str:
        chars: List[str] = []
        in_string = False
        escape = False
        i = 0
        n = len(payload)
        while i < n:
            ch = payload[i]
            if not in_string:
                chars.append(ch)
                if ch == '"':
                    in_string = True
                i += 1
                continue

            if escape:
                chars.append(ch)
                escape = False
                i += 1
                continue

            if ch == "\\":
                chars.append(ch)
                escape = True
                i += 1
                continue

            if ch == '"':
                j = i + 1
                while j < n and payload[j].isspace():
                    j += 1
                next_char = payload[j] if j < n else ""
                # Treat quotes inside string content as literal when they are not
                # followed by valid JSON structural delimiters.
                if next_char and next_char not in [",", "}", "]", ":"]:
                    chars.append('\\"')
                    i += 1
                    continue
                chars.append(ch)
                in_string = False
                i += 1
                continue

            chars.append(ch)
            i += 1
        return "".join(chars)

    def _repair_relaxed_object_notation(self, payload: str) -> str:
        text = payload
        text = re.sub(r",(\s*[}\]])", r"\1", text)
        text = self._quote_bare_object_keys(text)
        return text

    def _quote_bare_object_keys(self, text: str) -> str:
        chars: List[str] = []
        in_double = False
        in_single = False
        escape = False
        i = 0
        n = len(text)

        while i < n:
            ch = text[i]
            if escape:
                chars.append(ch)
                escape = False
                i += 1
                continue
            if ch == "\\":
                chars.append(ch)
                escape = True
                i += 1
                continue
            if ch == '"' and not in_single:
                in_double = not in_double
                chars.append(ch)
                i += 1
                continue
            if ch == "'" and not in_double:
                in_single = not in_single
                chars.append(ch)
                i += 1
                continue

            if not in_double and not in_single and ch in "{,":
                chars.append(ch)
                i += 1
                while i < n and text[i].isspace():
                    chars.append(text[i])
                    i += 1
                start = i
                if i < n and re.match(r"[A-Za-z_]", text[i]):
                    i += 1
                    while i < n and re.match(r"[A-Za-z0-9_.-]", text[i]):
                        i += 1
                    j = i
                    while j < n and text[j].isspace():
                        j += 1
                    if j < n and text[j] == ":":
                        key = text[start:i]
                        chars.append(json.dumps(key))
                        while i < j:
                            chars.append(text[i])
                            i += 1
                        continue
                i = start
                continue

            chars.append(ch)
            i += 1
        return "".join(chars)

    def _parse_python_like_object(self, payload: str) -> Dict[str, Any]:
        python_like = payload
        python_like = re.sub(r"\btrue\b", "True", python_like)
        python_like = re.sub(r"\bfalse\b", "False", python_like)
        python_like = re.sub(r"\bnull\b", "None", python_like)
        value = ast.literal_eval(python_like)
        if isinstance(value, dict):
            return value
        raise TranslationError("python-like translation payload is not an object")

    def _protect_fixed_terms(self, text: str) -> Tuple[str, Dict[str, str]]:
        mapping: Dict[str, str] = {}
        out = text
        for idx, term in enumerate(sorted(PROTECTED_TERMS, key=len, reverse=True)):
            placeholder = f"[[TERM_{idx}]]"
            if term in out:
                out = out.replace(term, placeholder)
                mapping[placeholder] = term
        return out, mapping

    def _truncate(self, value: str, limit: int = 500) -> str:
        text = value.strip()
        if len(text) <= limit:
            return text
        return text[:limit] + "...<truncated>"

    def _should_translate_text(self, text: str) -> bool:
        stripped = text.strip()
        if not stripped:
            return False
        if PATH_ONLY_RE.fullmatch(stripped):
            return False
        if MODEL_LIKE_RE.fullmatch(stripped):
            return False
        if UPPER_TOKEN_RE.fullmatch(stripped):
            return False
        if CODE_LIKE_RE.fullmatch(stripped):
            return False
        if ENGLISH_LABEL_RE.fullmatch(stripped) and not CHINESE_CHAR_RE.search(stripped):
            return False
        chinese_count = len(CHINESE_CHAR_RE.findall(stripped))
        if chinese_count == 0:
            return False
        latin_count = len(LATIN_WORD_RE.findall(stripped))
        # Translate if Chinese is clearly present; mixed technical text still qualifies.
        return chinese_count >= max(1, latin_count // 2)

    def _candidate_chat_urls(self) -> List[str]:
        base = self.api_base.rstrip("/")
        candidates: List[str] = []
        if base.endswith("/v1"):
            candidates.append(f"{base}/chat/completions")
        else:
            candidates.append(f"{base}/v1/chat/completions")
        seen: set[str] = set()
        out: List[str] = []
        for url in candidates:
            if url not in seen:
                seen.add(url)
                out.append(url)
        return out

    def _extract_message_content(self, data: Dict[str, Any]) -> str:
        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict):
                    content = message.get("content")
                    if isinstance(content, str):
                        return content
                    if isinstance(content, list):
                        parts: List[str] = []
                        for item in content:
                            if isinstance(item, str):
                                parts.append(item)
                            elif isinstance(item, dict):
                                text = item.get("text")
                                if isinstance(text, str):
                                    parts.append(text)
                                elif isinstance(item.get("content"), str):
                                    parts.append(str(item.get("content")))
                        if parts:
                            return "\n".join(parts)
                delta = first.get("delta")
                if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                    return str(delta.get("content"))
                text = first.get("text")
                if isinstance(text, str):
                    return text
        if isinstance(data.get("output_text"), str):
            return str(data.get("output_text"))
        raise TranslationError(f"invalid LiteLLM response structure: {self._truncate(json.dumps(data, ensure_ascii=False))}")

    def _validate_results(self, items: List[Dict[str, str]], result_json: Dict[str, Any]) -> Dict[str, str]:
        results = result_json.get("results")
        if not isinstance(results, list):
            raise TranslationError("translation results missing")
        if len(results) != len(items):
            raise TranslationError("translation result count mismatch")
        req_map = {item["id"]: item["text"] for item in items}
        out: Dict[str, str] = {}
        seen_ids: set[str] = set()
        for row in results:
            if not isinstance(row, dict):
                raise TranslationError("invalid translation result item")
            item_id = str(row.get("id") or "")
            translated = str(row.get("translated") or "")
            if item_id not in req_map:
                raise TranslationError(f"unexpected translation id: {item_id}")
            if item_id in seen_ids:
                raise TranslationError(f"duplicate translation id: {item_id}")
            seen_ids.add(item_id)
            if not translated.strip():
                raise TranslationError(f"empty translation for id: {item_id}")
            out[item_id] = translated
        if set(req_map.keys()) != seen_ids:
            raise TranslationError("translation result id mismatch")
        return out

    def _extract_relaxed_quoted_value(self, text: str, start_idx: int) -> Tuple[str, int]:
        if start_idx >= len(text):
            return "", start_idx
        quote = text[start_idx]
        if quote not in {"'", '"'}:
            return "", start_idx
        chars: List[str] = []
        escape = False
        i = start_idx + 1
        n = len(text)
        while i < n:
            ch = text[i]
            if escape:
                chars.append(ch)
                escape = False
                i += 1
                continue
            if ch == "\\":
                escape = True
                i += 1
                continue
            if ch == quote:
                j = i + 1
                while j < n and text[j].isspace():
                    j += 1
                next_char = text[j] if j < n else ""
                if next_char in {"", ",", "}", "]"}:
                    return "".join(chars), i + 1
            chars.append(ch)
            i += 1
        return "".join(chars), n

    def _extract_field_value_from_block(self, block: str, field_name: str) -> Optional[str]:
        pattern = re.compile(rf'["\']?{re.escape(field_name)}["\']?\s*:\s*', re.I)
        match = pattern.search(block)
        if not match:
            return None
        idx = match.end()
        while idx < len(block) and block[idx].isspace():
            idx += 1
        if idx >= len(block):
            return None
        if block[idx] in {"'", '"'}:
            value, _ = self._extract_relaxed_quoted_value(block, idx)
            return value
        end = idx
        while end < len(block) and block[end] not in ",}\n\r":
            end += 1
        return block[idx:end].strip()

    def _parse_translation_results_fuzzy(self, content: str, items: List[Dict[str, str]]) -> Dict[str, str]:
        payload = content.strip()
        fence_match = CODE_FENCE_JSON_RE.match(payload)
        if fence_match:
            payload = fence_match.group(1).strip()

        id_matches: List[Tuple[int, str]] = []
        for item in items:
            item_id = item["id"]
            pattern = re.compile(ID_FIELD_RE.format(item_id=re.escape(item_id)), re.I)
            match = pattern.search(payload)
            if match:
                id_matches.append((match.start(), item_id))
        if len(id_matches) != len(items):
            raise TranslationError("fuzzy parser could not locate all item ids")

        id_matches.sort(key=lambda x: x[0])
        out: Dict[str, str] = {}
        for idx, (pos, item_id) in enumerate(id_matches):
            end = id_matches[idx + 1][0] if idx + 1 < len(id_matches) else len(payload)
            block = payload[pos:end]
            translated = self._extract_field_value_from_block(block, "translated")
            if translated is None or not translated.strip():
                raise TranslationError(f"fuzzy parser missing translated field for {item_id}")
            out[item_id] = translated
        return out

    def _call_model(
        self,
        target_language: str,
        source_language: str,
        items: List[Dict[str, str]],
        domain: str,
        context: Optional[Dict[str, Any]] = None,
        tone: str = "accurate, concise, natural",
    ) -> Dict[str, str]:
        if not self.api_base or not self.api_key:
            raise TranslationError(MISSING_TRANSLATION_CONFIG_MESSAGE)
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": TRANSLATION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "target_language": target_language,
                            "source_language": source_language,
                            "domain": domain,
                            "tone": tone,
                            "context": context or {},
                            "items": items,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        last_error = "translation_failed"
        for _ in range(self.max_retries + 1):
            for url in self._candidate_chat_urls():
                try:
                    resp = requests.post(
                        url,
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                        timeout=self.timeout,
                    )
                    resp.raise_for_status()
                    body_text = resp.text or ""
                    if HTML_START_RE.search(body_text):
                        raise TranslationError(
                            f"translation API returned HTML, current base likely points to a web site instead of LiteLLM/OpenAI API: url={url}; body={self._truncate(body_text)}"
                        )
                    try:
                        data = resp.json()
                    except Exception as exc:
                        raise TranslationError(
                            f"invalid JSON response: {exc}; url={url}; body={self._truncate(body_text)}"
                        ) from exc
                    content = self._extract_message_content(data)
                    try:
                        result_json = self._parse_json_content(content)
                        return self._validate_results(items, result_json)
                    except Exception as parse_exc:
                        try:
                            return self._parse_translation_results_fuzzy(content, items)
                        except Exception as fuzzy_exc:
                            raise TranslationError(
                                f"{parse_exc}; fuzzy_parse={fuzzy_exc}; content={self._truncate(content, 1200)}"
                            ) from fuzzy_exc
                except Exception as exc:
                    last_error = str(exc)
        raise TranslationError(last_error)

    def translate_texts(
        self,
        texts: List[str],
        target_language: str,
        source_language: str = "zh-CN",
        domain: str = "docs",
        context: Optional[Dict[str, Any]] = None,
        tone: str = "accurate, concise, natural",
    ) -> List[str]:
        outputs: List[str] = [""] * len(texts)
        uncached: List[Dict[str, str]] = []
        index_to_id: Dict[int, str] = {}
        term_maps: Dict[int, Dict[str, str]] = {}
        items_cache = self.cache.setdefault("items", {})
        for idx, text in enumerate(texts):
            if not text:
                outputs[idx] = text
                continue
            if not self._should_translate_text(text):
                outputs[idx] = text
                continue
            protected_text, protected_map = self._protect_fixed_terms(text)
            term_maps[idx] = protected_map
            key = self._cache_key(target_language, domain, protected_text)
            cached = items_cache.get(key)
            if isinstance(cached, dict) and cached.get("translated"):
                translated_text = str(cached.get("translated"))
                for placeholder, original in protected_map.items():
                    translated_text = translated_text.replace(placeholder, original)
                outputs[idx] = translated_text
                continue
            item_id = f"item_{idx}"
            index_to_id[idx] = item_id
            uncached.append({"id": item_id, "text": protected_text})

        for chunk in self._chunk_items(uncached):
            translated = self._call_model(
                target_language=target_language,
                source_language=source_language,
                items=chunk,
                domain=domain,
                context=context,
                tone=tone,
            )
            for item in chunk:
                key = self._cache_key(target_language, domain, item["text"])
                result = translated[item["id"]]
                items_cache[key] = {
                    "target_language": target_language,
                    "domain": domain,
                    "source": item["text"],
                    "translated": result,
                }
            self.save_cache()

        for idx, text in enumerate(texts):
            if outputs[idx]:
                continue
            if not text:
                outputs[idx] = text
                continue
            key = self._cache_key(target_language, domain, text)
            protected_text, protected_map = self._protect_fixed_terms(text)
            cached = items_cache.get(self._cache_key(target_language, domain, protected_text))
            if not isinstance(cached, dict) or not cached.get("translated"):
                raise TranslationError(f"missing cached translation for item {idx}")
            translated_text = str(cached.get("translated"))
            for placeholder, original in protected_map.items():
                translated_text = translated_text.replace(placeholder, original)
            outputs[idx] = translated_text
        return outputs
