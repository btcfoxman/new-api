#!/usr/bin/env python3
import json
import re
from pathlib import Path
from typing import Any

GEMINI_OMNI_MODEL = "gemini-omni"

PUBLIC_BILLING_FIELD_TOKENS = frozenset(
    {
        "billing",
        "cost",
        "credit",
        "credits",
        "price",
        "pricing",
        "quota",
    }
)
PUBLIC_PRICING_RULE_HEADING_PATTERN = re.compile(
    r"(?:固定计价|价格表|(?:计价|计费|价格|收费|费用).*(?:规则|明细|标准|公式|计算))|"
    r"^(?:pricing|price\s+list)$|"
    r"^(?:pricing|billing|cost)\s+(?:rules?|details?|table|formula|calculation)\b",
    re.IGNORECASE,
)
PUBLIC_PRICING_TABLE_PATTERN = re.compile(
    r"计价|计费|价格|收费|费用|积分|额度|"
    r"\b(?:billing|costs?|credits?|prices?|pricing|quotas?)\b|"
    r"(?:¥|￥|\$)\s*\d",
    re.IGNORECASE,
)
PUBLIC_PRICING_RULE_TEXT_PATTERN = re.compile(
    r"(?:¥|￥)\s*\d+(?:\.\d+)?|"
    r"\$\s*\d+(?:\.\d+)?(?![\d.])(?!\s*;)|"
    r"\b(?:USD|CNY|RMB)\s*\d+(?:\.\d+)?\b|"
    r"(?<![A-Za-z0-9_/])\d+(?:\.\d+)?\s*/\s*(?:次|秒|分钟|张|个|s|sec|secs|request|requests|second|seconds|minute|minutes|image|images)\b|"
    r"按(?:次|秒|分钟|张|字符|token)\s*(?:计价|计费|收费)|"
    r"固定\s*\d+(?:\.\d+)?\s*(?:credits?|积分|元|美元)|"
    r"\b(?:ceil|floor|max|min)\s*\([^)]*(?:prompt_chars|tokens?)[^)]*\)",
    re.IGNORECASE,
)

PUBLIC_DOC_MODEL_GROUPS = [
    ('PixVerse V7', ['pixverse-v7-480p','pixverse-v7','pixverse-v7-1080p','pixverse-v7-2k']),
    ('Kling 4.5 Preview', ['kling-pre-4.5-480p','kling-pre-4.5-1080p']),
    ('MJ V8.2', ['mj-v8.2']),
    ("SeedMusic", ["sd-music-1.0-preview"]),
    ("Seedream", ["seedream-5.0-flash", "seedream-5.0-pro", "seedream-5.5"]),
    ("Magi", ["magi-2-1080p"]),
    ("HappyWan", ["happywan-480p", "happywan", "happywan-1080p"]),
    (
        "Nano Banana",
        [
            "nano-banana",
            "nano-banana-2",
            "nano-banana-2-2k",
            "nano-banana-2-4k",
            "nano-banana-pro",
            "nano-banana-pro-2k",
            "nano-banana-pro-4k",
        ],
    ),
    (
        "Sora",
        [
            "sora-2",
            "sora-2-pro",
        ],
    ),
    (
        "Gemini Omni",
        [
            GEMINI_OMNI_MODEL,
        ],
    ),
    (
        "HappyHorse",
        [
            "happyhorse-1.0",
            "happyhorse-1.0-i2v",
            "happyhorse-1.0-t2v",
            "happyhorse-1.0-r2v",
            "happyhorse-1.0-video-edit",
            "happyhorse-1.1",
            "happyhorse-1.1-1080p",
        ],
    ),
    (
        "Wan",
        [
            "wan-3.0",
            "wan-3.0-480p",
            "wan-3.0-1080p",
            "wan-3.0-prime",
            "wan-3.0-prime-1080p",
        ],
    ),
    (
        "Veo",
        [
            "veo3",
            "veo3-fast",
            "veo3-fast-frames",
            "veo3-frames",
            "veo3-pro",
            "veo3-pro-frames",
            "veo3.1",
            "veo3.1-4k",
            "veo3.1-components",
            "veo3.1-fast",
            "veo3.1-pro",
            "veo3.1-pro-4k",
        ],
    ),
    (
        "Grok",
        [
            "grok-imagine-1.0-video",
            "grok-imagine-video-1.5-preview",
            "grok-video-3",
        ],
    ),
    (
        "Seedance",
        [
            "sd-2-6", "sd-2-6-1080p", "sd-2-6-4k", "sd-2-6-flash", "sd-2-6-flash-1080p",
            "sd-2-5-4k",
            "sd-2-5-flash",
            "sd-2-5-flash-480p",
            "doubao-seedance-1-0-lite-i2v-250428",
            "doubao-seedance-1-0-lite-t2v-250428",
            "doubao-seedance-1-0-pro-250528",
            "doubao-seedance-1-0-pro-fast-251015",
            "doubao-seedance-1-5-pro-251215",
            "doubao-seedance-2-0-260128",
            "doubao-seedance-2-0-fast-260128",
        ],
    ),
    (
        "Kolors Virtual Try-On",
        [
            "kolors-virtual-try-on-v1",
            "kolors-virtual-try-on-v1-5",
        ],
    ),
    (
        "Kling Videos",
        [
            "kling-4.0",
            "kling-4.0-1080p",
        ],
    ),
    (
        "MiniMax / Hailuo",
        [
            "minimax-h3",
            "hailuo-2.3",
            "hailuo*",
        ],
    ),
    (
        "Vidu",
        [
            "vidu-q4",
            "vidu-q4-540p",
            "viduq3-turbo",
            "viduq2",
            "vidu2.0",
            "vidu*",
        ],
    ),
]

SUPPORTED_VEO_MODELS = [
    "veo3",
    "veo3-fast",
    "veo3-fast-frames",
    "veo3-frames",
    "veo3-pro",
    "veo3-pro-frames",
    "veo3.1",
    "veo3.1-4k",
    "veo3.1-components",
    "veo3.1-fast",
    "veo3.1-pro",
    "veo3.1-pro-4k",
]

SUPPORTED_SORA_MODELS = [
    "sora-2",
    "sora-2-pro",
]

SUPPORTED_GEMINI_OMNI_MODELS = [
    GEMINI_OMNI_MODEL,
]

SUPPORTED_HAPPYHORSE_MODELS = [
    "happyhorse-1.0",
    "happyhorse-1.0-i2v",
    "happyhorse-1.0-t2v",
    "happyhorse-1.0-r2v",
    "happyhorse-1.0-video-edit",
    "happyhorse-1.1",
    "happyhorse-1.1-1080p",
]

SUPPORTED_WAN_MODELS = [
    "wan-3.0",
    "wan-3.0-480p",
    "wan-3.0-1080p",
    "wan-3.0-prime",
    "wan-3.0-prime-1080p",
]

SUPPORTED_SEEDANCE_MODELS = [
    "sd-2-6", "sd-2-6-1080p", "sd-2-6-4k", "sd-2-6-flash", "sd-2-6-flash-1080p",
    "doubao-seedance-1-0-lite-i2v-250428",
    "doubao-seedance-1-0-lite-t2v-250428",
    "doubao-seedance-1-0-pro-250528",
    "doubao-seedance-1-0-pro-fast-251015",
    "doubao-seedance-1-5-pro-251215",
    "doubao-seedance-2-0-260128",
    "doubao-seedance-2-0-fast-260128",
    "sd-2-5",
    "sd-2-5-4k",
    "sd-2-5-flash",
    "sd-2-5-flash-480p",
]

SUPPORTED_V1_VIDEO_EXAMPLE_MODELS = {
    'sd26': ['sd-2-6','sd-2-6-1080p','sd-2-6-4k','sd-2-6-flash','sd-2-6-flash-1080p'],
    'pixverse': ['pixverse-v7-480p','pixverse-v7','pixverse-v7-1080p','pixverse-v7-2k'],
    'kling_preview': ['kling-pre-4.5-480p','kling-pre-4.5-1080p'],
    "happywan": ["happywan-480p", "happywan", "happywan-1080p"],
    "magi": ["magi-2-1080p"],
    "kling": ["kling-4.0", "kling-4.0-1080p"],
    "minimax": ["minimax-h3"],
    "hailuo": ["hailuo-2.3"],
    "vidu": ["viduq3-turbo", "vidu-q4", "vidu-q4-540p", "viduq2", "vidu2.0"],
    "grok": ["grok-imagine-1.0-video", "grok-imagine-video-1.5-preview", "grok-video-3"],
}

SUPPORTED_V1_IMAGE_EXAMPLE_MODELS = {
    'midjourney': ['mj-v8.2'],
    "virtual_try_on": ["kolors-virtual-try-on-v1", "kolors-virtual-try-on-v1-5"],
    "nano_banana": ["nano-banana"],
    "seedream": ["doubao-seedream-3-0-t2i-250415", "seedream-5.0-flash", "seedream-5.0-pro", "seedream-5.5"],
}


def is_public_billing_field(value: Any) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(value or "").lower()).strip("_")
    parts = normalized.split("_")
    if normalized.endswith("_ms"):
        return False
    if any(token in {"notice", "reminder", "warning", "help", "url", "href", "link"} for token in parts):
        return False
    return any(token in PUBLIC_BILLING_FIELD_TOKENS for token in parts)


def find_public_pricing_rule_text(value: Any) -> tuple[str, int] | None:
    for line_number, raw in enumerate(str(value or "").splitlines(), start=1):
        stripped = raw.strip()
        heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading and PUBLIC_PRICING_RULE_HEADING_PATTERN.search(heading.group(2)):
            return heading.group(2), line_number
        if stripped.startswith("|") and PUBLIC_PRICING_TABLE_PATTERN.search(stripped):
            return stripped, line_number
        match = PUBLIC_PRICING_RULE_TEXT_PATTERN.search(stripped)
        if match:
            return match.group(0), line_number
    return None


def strip_public_billing_text(value: Any) -> str:
    text = str(value or "")
    lines = text.splitlines()
    output: list[str] = []
    skipped_heading_level: int | None = None
    index = 0

    while index < len(lines):
        raw = lines[index]
        stripped = raw.strip()
        heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if skipped_heading_level is not None:
            if heading and len(heading.group(1)) <= skipped_heading_level:
                skipped_heading_level = None
            else:
                index += 1
                continue
        if heading and PUBLIC_PRICING_RULE_HEADING_PATTERN.search(heading.group(2)):
            skipped_heading_level = len(heading.group(1))
            index += 1
            continue

        if stripped.startswith("|"):
            table: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table.append(lines[index])
                index += 1
            if any(PUBLIC_PRICING_TABLE_PATTERN.search(line) for line in table):
                continue
            output.extend(table)
            continue

        if PUBLIC_PRICING_RULE_TEXT_PATTERN.search(stripped):
            index += 1
            continue
        output.append(raw)
        index += 1

    cleaned = "\n".join(output)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def scrub_public_billing_data(value: Any) -> Any:
    if isinstance(value, dict):
        output = {}
        for key, item in value.items():
            if is_public_billing_field(key):
                continue
            if key == "required" and isinstance(item, list):
                output[key] = [
                    entry
                    for entry in item
                    if not (isinstance(entry, str) and is_public_billing_field(entry))
                ]
                continue
            output[key] = scrub_public_billing_data(item)
        return output
    if isinstance(value, list):
        output = []
        for item in value:
            if isinstance(item, dict) and is_public_billing_field(item.get("name")):
                continue
            cleaned = scrub_public_billing_data(item)
            if isinstance(cleaned, str) and not cleaned:
                continue
            output.append(cleaned)
        return output
    if isinstance(value, str):
        return strip_public_billing_text(value)
    return value


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_json(path: Path, value: Any, pretty: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if pretty:
        payload = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    else:
        payload = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    path.write_text(payload, encoding="utf-8")


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"\[\[\s*keep[-_ ]*\d+\s*\]\]", "", value, flags=re.IGNORECASE)
    value = re.sub(r"%5b%5b\s*keep[-_ ]*\d+\s*%5d%5d", "", value, flags=re.IGNORECASE)
    value = re.sub(r"[^a-z0-9/_-]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value or "item"
