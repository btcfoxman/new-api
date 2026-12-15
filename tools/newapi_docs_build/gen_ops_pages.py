#!/usr/bin/env python3
import argparse
from pathlib import Path
from typing import List, Tuple

from common import write_text


def _parse_env_example(path: Path) -> List[Tuple[str, str]]:
    rows: List[Tuple[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#"):
            continue
        if "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        key = key.strip()
        if not key:
            continue
        rows.append((key, value.strip()))
    return rows


def generate(env_example: Path, output_dir: Path) -> None:
    vars_rows = _parse_env_example(env_example)
    vars_lines = [
        "# 环境变量",
        "",
        "本页由脚本自动生成，来源：`new-api/.env.example`。",
        "",
        "| 变量名 | 默认值示例 |",
        "|---|---|",
    ]
    for key, value in vars_rows:
        vars_lines.append(f"| {key} | `{value}` |")
    vars_lines.append("")
    write_text(output_dir / "ops" / "environment-variables.mdx", "\n".join(vars_lines))

    release_lines = [
        "# 部署与发布",
        "",
        "## 一键更新文档",
        "",
        "```bash",
        "python tools/newapi_docs_build/build_docs.py --output new-api-docs --db new-api/one-api.db",
        "```",
        "",
        "## 自动化流程",
        "",
        "1. CI 执行 `build_docs.py`。",
        "2. 执行 `mintlify validate`。",
        "3. 有变更则自动提交并触发部署。",
        "",
        "## 回滚",
        "",
        "1. 回滚文档仓库到上一提交。",
        "2. 重新触发部署。",
        "",
    ]
    write_text(output_dir / "ops" / "deploy-and-release.mdx", "\n".join(release_lines))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate ops docs.")
    parser.add_argument("--env-example", required=True, help="path to new-api/.env.example")
    parser.add_argument("--output", required=True, help="new-api-docs dir")
    args = parser.parse_args()
    generate(Path(args.env_example).resolve(), Path(args.output).resolve())


if __name__ == "__main__":
    main()
