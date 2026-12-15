#!/usr/bin/env python3
import argparse
from pathlib import Path
from typing import Any, Dict, List

from common import write_json
from gen_openapi_pages import build_endpoint_page_groups
from gen_skills_docs import inject_skills_navigation


LANGUAGES = [
    {
        "code": "en",
        "path": "en",
        "guides_tab": "Guides",
        "api_tab": "API Reference",
        "groups": {"start": "Getting Started", "dev": "Developer Guide", "help": "Usage Tips", "tools": "Tools", "overview": "Overview"},
        "navbar": {"support": "Support", "pricing": "Pricing", "console": "Console"},
    },
    {
        "code": "cn",
        "path": "cn",
        "guides_tab": "开发文档",
        "api_tab": "API 参考",
        "groups": {
            "start": "快速开始",
            "dev": "开发指南",
            "help": "使用帮助",
            "tools": "集成与工具",
            "overview": "概览",
        },
        "navbar": {"support": "支持", "pricing": "价格", "console": "控制台"},
    },
    {
        "code": "zh-Hant",
        "path": "zh-tw",
        "guides_tab": "開發文檔",
        "api_tab": "API 參考",
        "groups": {
            "start": "快速開始",
            "dev": "開發指南",
            "help": "使用說明",
            "tools": "整合與工具",
            "overview": "概覽",
        },
        "navbar": {"support": "支援", "pricing": "價格", "console": "控制台"},
    },
    {
        "code": "fr",
        "path": "fr",
        "guides_tab": "Guides",
        "api_tab": "Référence API",
        "groups": {"start": "Démarrage", "dev": "Guide développeur", "help": "Aide", "tools": "Outils", "overview": "Aperçu"},
        "navbar": {"support": "Support", "pricing": "Tarifs", "console": "Console"},
    },
    {
        "code": "ja",
        "path": "ja",
        "guides_tab": "ガイド",
        "api_tab": "API リファレンス",
        "groups": {"start": "開始", "dev": "開発ガイド", "help": "ヘルプ", "tools": "ツール", "overview": "概要"},
        "navbar": {"support": "サポート", "pricing": "料金", "console": "コンソール"},
    },
    {
        "code": "ru",
        "path": "ru",
        "guides_tab": "Руководства",
        "api_tab": "Справочник API",
        "groups": {"start": "Начало работы", "dev": "Руководство разработчика", "help": "Справка", "tools": "Инструменты", "overview": "Обзор"},
        "navbar": {"support": "Поддержка", "pricing": "Тарифы", "console": "Консоль"},
    },
    {
        "code": "vi",
        "path": "vi",
        "guides_tab": "Hướng dẫn",
        "api_tab": "Tài liệu API",
        "groups": {"start": "Bắt đầu", "dev": "Hướng dẫn phát triển", "help": "Trợ giúp", "tools": "Công cụ", "overview": "Tổng quan"},
        "navbar": {"support": "Hỗ trợ", "pricing": "Bảng giá", "console": "Bảng điều khiển"},
    },
]


def _existing_pages(root: Path, pages: List[str]) -> List[str]:
    return [p for p in pages if (root / f"{p}.mdx").exists()]


def _language_tab(root: Path, cfg: Dict[str, Any]) -> Dict[str, Any] | None:
    prefix = f"{cfg['path']}/"
    api_prefix = f"api-reference/{cfg['path']}/"

    guide_groups = [
        {"group": cfg["groups"]["start"], "pages": _existing_pages(root, [f"{prefix}overview", f"{prefix}quickstart", f"{prefix}security"])} ,
        {"group": cfg["groups"]["dev"], "pages": _existing_pages(root, [f"{prefix}base-spec", f"{prefix}error-codes", f"{prefix}models", f"{prefix}multi-format"])} ,
        {"group": cfg["groups"]["help"], "pages": _existing_pages(root, [f"{prefix}online-debug", f"{prefix}ai-codegen"])} ,
        {
            "group": cfg["groups"]["tools"],
            "pages": _existing_pages(root, [f"{prefix}tools-cursor", f"{prefix}tools-claude-code", f"{prefix}tools-windsurf", f"{prefix}sdk-python", f"{prefix}sdk-nodejs", f"{prefix}sdk-go"]),
        },
    ]

    api_groups: List[Dict[str, Any]] = []
    modern_overview_candidates = [
        f"{api_prefix}conventions",
        f"{api_prefix}quickstart",
        f"{api_prefix}online-debug",
        f"{api_prefix}ai-codegen",
    ]
    legacy_overview_candidates = [f"{api_prefix}sign", f"{api_prefix}errors", f"{api_prefix}enums", f"{api_prefix}webhook"]
    overview_page_candidates = modern_overview_candidates if _existing_pages(root, modern_overview_candidates) else legacy_overview_candidates
    overview_pages = _existing_pages(root, overview_page_candidates)
    if overview_pages:
        api_groups.append({"group": cfg["groups"]["overview"], "pages": overview_pages})

    openapi_source = f"{api_prefix}openapi.json"
    if (root / openapi_source).exists():
        endpoint_groups = []
        for group in build_endpoint_page_groups(root / openapi_source, cfg["path"]):
            pages = _existing_pages(root, group.get("pages") or [])
            if pages:
                endpoint_groups.append({"group": group["group"], "pages": pages})
        if endpoint_groups:
            api_groups.extend(endpoint_groups)
        else:
            api_groups.append({"group": "API", "openapi": {"source": openapi_source, "directory": f"api-reference/{cfg['path']}"}})

    guide_groups = [g for g in guide_groups if g.get("pages")]
    tabs = []
    if api_groups:
        tabs.append({"tab": cfg["api_tab"], "groups": api_groups})
    if guide_groups:
        tabs.append({"tab": cfg["guides_tab"], "groups": guide_groups})
    if not tabs:
        return None
    nav_labels = cfg.get("navbar", {})
    return {
        "language": cfg["code"],
        "tabs": tabs,
        "navbar": {
            "links": [
                {"label": nav_labels.get("support", "Support"), "href": "mailto:support@aiid.edu.kg"},
                {"label": nav_labels.get("pricing", "Pricing"), "href": "https://aiid.edu.kg/pricing"},
            ],
            "primary": {
                "type": "button",
                "label": nav_labels.get("console", "Console"),
                "href": "https://aiid.edu.kg/console",
            },
        },
        "footer": {"socials": {"telegram": "https://t.me/overseas_api"}},
    }


def generate(docs_dir: Path) -> None:
    docs = {
        "$schema": "https://mintlify.com/docs.json",
        "theme": "mint",
        "name": "OverseasAPI",
        "description": "Overseas API documentation",
        "colors": {"primary": "#6d28d9", "light": "#f5f3ff", "dark": "#2e1065"},
        "favicon": {"light": "/public/assets/favicon.ico", "dark": "/public/assets/favicon.ico"},
        "logo": {"light": "/public/assets/logo.webp", "dark": "/public/assets/logo.webp"},
        "navigation": {"languages": [tab for cfg in LANGUAGES if (tab := _language_tab(docs_dir, cfg))]},
        "contextual": {"options": ["copy"]},
        "api": {"params": {"expanded": "all"}},
    }
    write_json(docs_dir / "docs.json", docs)
    inject_skills_navigation(docs_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenerate docs.json navigation for root-level docs structure.")
    parser.add_argument("--docs-dir", required=True)
    args = parser.parse_args()
    generate(Path(args.docs_dir).resolve())


if __name__ == "__main__":
    main()
