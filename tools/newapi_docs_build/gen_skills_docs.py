#!/usr/bin/env python3
import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from common import write_json, write_text
from skills_catalog import SKILLS


DEFAULT_DOCS_BASE_URL = "https://docs.aiid.edu.kg"
DEFAULT_API_BASE_URL = "https://api.aiid.edu.kg"
LANGUAGE_CODES = {"cn", "en", "zh-tw", "fr", "ja", "ru", "vi"}
LANGUAGE_ALIASES = {
    "chinese": "cn", "简体中文": "cn", "中文": "cn",
    "english": "en", "traditional chinese": "zh-tw", "繁體中文": "zh-tw",
    "français": "fr", "french": "fr", "日本語": "ja", "japanese": "ja",
    "русский": "ru", "russian": "ru", "tiếng việt": "vi", "vietnamese": "vi",
}
GROUP_LABELS = {
    "cn": ("开始使用", "媒体 Skills"), "zh-tw": ("開始使用", "媒體 Skills"),
    "en": ("Get started", "Media Skills"), "fr": ("Bien démarrer", "Skills multimédias"),
    "ja": ("はじめに", "メディア Skills"), "ru": ("Начало работы", "Медиа Skills"),
    "vi": ("Bắt đầu", "Media Skills"),
}


def _clean_url(value: str, fallback: str) -> str:
    return (value or fallback).strip().rstrip("/")


def _frontmatter(title: str, description: str, body: str) -> str:
    return f'---\ntitle: "{title}"\ndescription: "{description}"\n---\n\n{body.strip()}\n'


def _load_and_validate_openapi(output_dir: Path) -> Dict[str, Any]:
    path = output_dir / "api-reference" / "cn" / "openapi.json"
    if not path.exists():
        raise RuntimeError(f"Skills generation requires public OpenAPI: {path}")
    spec = json.loads(path.read_text(encoding="utf-8"))
    paths = spec.get("paths") or {}
    missing: List[str] = []
    for skill in SKILLS:
        for capability in skill["capabilities"]:
            endpoint = capability["path"]
            method = capability["method"].lower()
            if endpoint not in paths or method not in (paths.get(endpoint) or {}):
                missing.append(f"{skill['slug']}: {method.upper()} {endpoint}")
    if missing:
        raise RuntimeError("Skills catalog references missing OpenAPI operations:\n- " + "\n- ".join(missing))
    return spec


def _overview_page(docs_url: str) -> str:
    return _frontmatter("Skills", "将 NewAPI 的图片、视频和音乐生成能力安装到 Agent 工具。", f"""
NewAPI Skills 为 Codex、Claude Code 等 Agent 提供稳定的媒体生成工作流。

## 可用 Skills

| Skill | 能力 |
| --- | --- |
| `newapi-image` | 图片生成、图片编辑、异步图片任务查询 |
| `newapi-video` | Sora 与 Seedance 视频任务创建、查询和结果获取 |
| `newapi-music` | 音乐任务创建和按 ID 查询 |

## 安装

```bash
npx skills add {docs_url}
```

安装完成后配置 `NEWAPI_API_KEY`，再按对应 Skill 的说明执行任务。

## 工作方式

- 模型在运行时通过 `/v1/models` 查询。
- 视频、音乐和异步图片任务采用创建与查询分离的方式。
- 复杂请求通过 JSON 文件传入。
- Skills 不会输出 API Key、完整 base64 或媒体二进制内容。
""")


def _quickstart_page(docs_url: str, api_url: str) -> str:
    return _frontmatter("快速安装", "安装 NewAPI Skills，配置 API Key，并验证 Agent 可以访问 NewAPI。", f"""
## 环境要求

- Node.js 18 或更高版本
- 有效的 NewAPI API Key
- 支持 Agent Skills 的工具

## 安装 Skills

```bash
npx skills add {docs_url}
```

## 配置环境变量

```bash
export NEWAPI_BASE_URL="{api_url}"
export NEWAPI_API_KEY="YOUR_API_KEY"
```

PowerShell：

```powershell
$env:NEWAPI_BASE_URL="{api_url}"
$env:NEWAPI_API_KEY="YOUR_API_KEY"
```

不要把真实 API Key 写入仓库、Skill 文件或聊天回复。配置后让 Agent 执行任意 Skill 的 `models` 命令进行验证。
""")


def _skill_page(skill: Dict[str, Any], api_url: str) -> str:
    rows = "\n".join(f"| `{item['id']}` | `{item['method']} {item['path']}` | {item['label']} |" for item in skill["capabilities"])
    commands = {
        "newapi-image": "models\ngenerate --json image-request.json\nedit --json edit-request.json\nresponses-create --json responses-request.json\nresponses-get --id resp_xxx",
        "newapi-video": "models\nsora-create --json video-request.json\nsora-status --id video_xxx\nseedance-create --json seedance-request.json\nseedance-status --id task_xxx",
        "newapi-music": "models\ncreate --json music-request.json\nstatus --id task_xxx",
    }[skill["slug"]]
    examples = "\n".join(f"node scripts/{skill['slug']}.mjs {line}" for line in commands.splitlines())
    return _frontmatter(skill["title"], skill["description"], f"""
`{skill['slug']}` 默认调用 `{api_url}`，并从 `NEWAPI_API_KEY` 读取鉴权信息。

## 支持的命令

| 命令 | API | 用途 |
| --- | --- | --- |
{rows}

## 调用示例

```bash
{examples}
```

创建任务后保存返回的任务 ID，再使用对应查询命令获取状态。长任务不要保持单次 HTTP 请求等待。
""")


def _agent_install_page(docs_url: str, api_url: str) -> str:
    return _frontmatter("让 Agent 自动安装", "复制本页指令，让 Agent 自动安装并配置 NewAPI Skills。", f"""
将下面的完整指令复制给你的 Agent：

```text
请为当前用户安装并验证 NewAPI Skills：
1. 检查 Node.js 版本，要求 Node.js 18 或更高版本。
2. 执行：npx skills add {docs_url}
3. 确认已发现并安装 newapi-image、newapi-video、newapi-music。
4. NEWAPI_BASE_URL 未配置时使用 {api_url}。
5. NEWAPI_API_KEY 未配置时，只提示我在本机安全设置，不要让我把密钥发到聊天中。
6. 使用任意 NewAPI Skill 的 models 命令调用 /v1/models 验证安装。
7. 不要把 API Key 写入仓库、日志、Skill 文件或回复正文。
8. 未获得确认时，不要提交会产生费用的媒体生成任务。
```
""")


def _security_page() -> str:
    return _frontmatter("Skills 安全说明", "NewAPI Skills 的 API Key、媒体内容和任务安全要求。", """
## API Key

- 只通过 `NEWAPI_API_KEY` 环境变量提供。
- 不要写入仓库、JSON 请求文件、Skill 文件或 Agent 回复。
- 怀疑泄露时立即撤销并重新生成。

## 媒体内容

- 优先使用可访问的 HTTPS 媒体链接。
- 不在日志中打印完整 base64、二进制数据或超长 Data URL。
- 仅提交有权处理的图片、音频和视频素材。

## 任务与费用

- Agent 提交前应确认模型、数量、时长和分辨率。
- 长任务应保存任务 ID，并通过查询接口获取状态。
- 单次查询失败不代表生成任务已经失败。
""")


def _write_cn_pages(output_dir: Path, docs_url: str, api_url: str) -> None:
    target = output_dir / "cn" / "skills"
    write_text(target / "overview.mdx", _overview_page(docs_url))
    write_text(target / "quickstart.mdx", _quickstart_page(docs_url, api_url))
    for skill in SKILLS:
        write_text(target / f"{skill['page']}.mdx", _skill_page(skill, api_url))
    write_text(target / "agent-install.mdx", _agent_install_page(docs_url, api_url))
    write_text(target / "security.mdx", _security_page())


def _commands(slug: str) -> Dict[str, Dict[str, Any]]:
    common = {"models": {"method": "GET", "path": "/v1/models"}}
    if slug == "newapi-image":
        return {**common, "generate": {"method": "POST", "path": "/v1/images/generations", "body": True}, "edit": {"method": "POST", "path": "/v1/images/edits", "body": True}, "responses-create": {"method": "POST", "path": "/v1/responses", "body": True}, "responses-get": {"method": "GET", "path": "/v1/responses/{response_id}", "id": "response_id"}}
    if slug == "newapi-video":
        return {**common, "sora-create": {"method": "POST", "path": "/v1/videos", "body": True}, "sora-status": {"method": "GET", "path": "/v1/videos/{task_id}", "id": "task_id"}, "sora-content": {"method": "GET", "path": "/v1/videos/{task_id}/content", "id": "task_id", "binary": True}, "seedance-create": {"method": "POST", "path": "/api/v3/contents/generations/tasks", "body": True}, "seedance-status": {"method": "GET", "path": "/api/v3/contents/generations/tasks/{task_id}", "id": "task_id"}}
    return {**common, "create": {"method": "POST", "path": "/suno/submit/music", "body": True}, "status": {"method": "GET", "path": "/suno/fetch/{task_id}", "id": "task_id"}}


SCRIPT_TEMPLATE = r'''#!/usr/bin/env node
import { readFile, writeFile } from "node:fs/promises";

const DEFAULT_BASE_URL = __DEFAULT_BASE_URL__;
const COMMANDS = __COMMANDS__;
const SLUG = __SLUG__;

function option(name) {
  const index = process.argv.indexOf(name);
  return index >= 0 ? process.argv[index + 1] : undefined;
}

function redact(value) {
  return String(value ?? "")
    .replace(/Bearer\s+[^\s"']+/gi, "Bearer [REDACTED]")
    .replace(/data:([a-z0-9.+-]+\/[a-z0-9.+-]+);base64,[a-z0-9+/=]+/gi, "data:$1;base64,[REDACTED]")
    .slice(0, 4000);
}

function usage() {
  console.error(`Usage: node scripts/${SLUG}.mjs <command> [--json request.json] [--id task_id] [--out output.file]\nCommands: ${Object.keys(COMMANDS).join(", ")}`);
}

async function main() {
  const command = process.argv[2];
  if (!command || command === "help" || process.argv.includes("--help")) {
    usage();
    process.exit(command === "help" || process.argv.includes("--help") ? 0 : 2);
  }
  const spec = COMMANDS[command];
  if (!spec) {
    usage();
    process.exit(2);
  }
  const apiKey = process.env.NEWAPI_API_KEY;
  if (!apiKey) throw new Error("NEWAPI_API_KEY is required");
  const baseURL = (process.env.NEWAPI_BASE_URL || DEFAULT_BASE_URL).replace(/\/+$/, "");
  let path = spec.path;
  if (spec.id) {
    const id = option("--id");
    if (!id) throw new Error(`--id is required for ${command}`);
    path = path.replace("{" + spec.id + "}", encodeURIComponent(id));
  }
  let body;
  if (spec.body) {
    const inputPath = option("--json");
    if (!inputPath) throw new Error(`--json is required for ${command}`);
    body = await readFile(inputPath, "utf8");
    JSON.parse(body);
  }
  const timeout = Number(process.env.NEWAPI_TIMEOUT_MS || 120000);
  const response = await fetch(baseURL + path, {
    method: spec.method,
    headers: { Authorization: `Bearer ${apiKey}`, Accept: "application/json", ...(body ? { "Content-Type": "application/json" } : {}) },
    body,
    signal: AbortSignal.timeout(timeout),
    redirect: "follow",
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}: ${redact(await response.text()) || response.statusText}`);
  if (spec.binary) {
    const outputPath = option("--out");
    if (!outputPath) throw new Error("--out is required when downloading video content");
    const data = Buffer.from(await response.arrayBuffer());
    await writeFile(outputPath, data);
    console.log(JSON.stringify({ ok: true, output: outputPath, bytes: data.length }, null, 2));
    return;
  }
  const contentType = response.headers.get("content-type") || "";
  console.log(contentType.includes("application/json") ? JSON.stringify(await response.json(), null, 2) : redact(await response.text()));
}

main().catch((error) => {
  console.error(redact(error?.message || error));
  process.exit(1);
});
'''


def _script_text(slug: str, api_url: str) -> str:
    return (SCRIPT_TEMPLATE
            .replace("__DEFAULT_BASE_URL__", json.dumps(api_url))
            .replace("__COMMANDS__", json.dumps(_commands(slug), ensure_ascii=False, indent=2))
            .replace("__SLUG__", json.dumps(slug)))


def _skill_md(skill: Dict[str, Any], docs_url: str, api_url: str) -> str:
    command_rows = "\n".join(f"- `{item['id']}`: {item['instruction']} Calls `{item['method']} {item['path']}`." for item in skill["capabilities"])
    return f'''---
name: {skill["slug"]}
description: {skill["description"]}
license: Proprietary
compatibility: Requires Node.js 18+ and a NewAPI API key.
metadata:
  author: NewAPI
  version: "1.0.0"
---

# {skill["title"]}

Use this skill when the user asks to create or inspect NewAPI {skill["page"]} tasks.

## Configuration

- Read the API key only from `NEWAPI_API_KEY`.
- Read the base URL from `NEWAPI_BASE_URL`; default to `{api_url}`.
- Discover models through `/v1/models`; do not rely on a hardcoded model list.
- Never print the API key, full base64 media, or binary payloads.

## Commands

{command_rows}

```bash
node scripts/{skill["slug"]}.mjs <command> [options]
```

Use `--json request.json` for request bodies and `--id <task_id>` for status commands. Creation and status checks are separate operations. Before a billable request, confirm cost-sensitive parameters with the user. Full documentation: {docs_url}.
'''


def _write_skills(output_dir: Path, docs_url: str, api_url: str) -> None:
    root = output_dir / ".mintlify" / "skills"
    for skill in SKILLS:
        target = root / skill["slug"]
        write_text(target / "SKILL.md", _skill_md(skill, docs_url, api_url))
        write_text(target / "scripts" / f"{skill['slug']}.mjs", _script_text(skill["slug"], api_url))


def _iter_pages(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _iter_pages(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _iter_pages(item)


def _language_code(entry: Dict[str, Any]) -> Optional[str]:
    raw = str(entry.get("language") or entry.get("lang") or "").strip().lower()
    if raw in LANGUAGE_CODES:
        return raw
    if raw in LANGUAGE_ALIASES:
        return LANGUAGE_ALIASES[raw]
    for page in _iter_pages(entry.get("tabs") or entry.get("groups") or entry.get("pages") or []):
        parts = page.strip("/").split("/")
        candidates = parts[1:2] if parts and parts[0] == "api-reference" else parts[:1]
        if candidates and candidates[0] in LANGUAGE_CODES:
            return candidates[0]
    return None


def inject_skills_navigation(output_dir: Path) -> None:
    path = output_dir / "docs.json"
    if not path.exists():
        return
    docs = json.loads(path.read_text(encoding="utf-8"))
    for entry in ((docs.get("navigation") or {}).get("languages") or []):
        if not isinstance(entry, dict):
            continue
        lang, tabs = _language_code(entry), entry.get("tabs")
        if not lang or not isinstance(tabs, list):
            continue
        start_label, media_label = GROUP_LABELS.get(lang, GROUP_LABELS["en"])
        skills_tab = {"tab": "Skills", "groups": [
            {"group": start_label, "pages": [f"{lang}/skills/overview", f"{lang}/skills/quickstart", f"{lang}/skills/agent-install", f"{lang}/skills/security"]},
            {"group": media_label, "pages": [f"{lang}/skills/image", f"{lang}/skills/video", f"{lang}/skills/music"]},
        ]}
        tabs[:] = [tab for tab in tabs if not (isinstance(tab, dict) and tab.get("tab") == "Skills")]
        tabs.insert(1 if tabs else 0, skills_tab)
    write_json(path, docs)


def generate(output_dir: Path, docs_base_url: str = DEFAULT_DOCS_BASE_URL, api_base_url: str = DEFAULT_API_BASE_URL) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    docs_url = _clean_url(docs_base_url, DEFAULT_DOCS_BASE_URL)
    api_url = _clean_url(api_base_url, DEFAULT_API_BASE_URL)
    _load_and_validate_openapi(output_dir)
    _write_cn_pages(output_dir, docs_url, api_url)
    _write_skills(output_dir, docs_url, api_url)
    return {"skills": [skill["slug"] for skill in SKILLS], "docs_base_url": docs_url, "api_base_url": api_url}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate NewAPI Skills docs and installable Skill packages.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--docs-base-url", default=os.getenv("NEWAPI_DOCS_BASE_URL") or DEFAULT_DOCS_BASE_URL)
    parser.add_argument("--api-base-url", default=os.getenv("NEWAPI_API_BASE_URL") or DEFAULT_API_BASE_URL)
    args = parser.parse_args()
    output_dir = Path(args.output).resolve()
    result = generate(output_dir, args.docs_base_url, args.api_base_url)
    inject_skills_navigation(output_dir)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
