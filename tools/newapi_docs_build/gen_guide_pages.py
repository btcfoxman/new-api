#!/usr/bin/env python3
from pathlib import Path
from typing import Dict

from common import write_text


def _render_page(title: str, description: str, body: str) -> str:
    return (
        f"---\n"
        f'title: "{title}"\n'
        f'description: "{description}"\n'
        f"---\n\n"
        f"{body.strip()}\n"
    )


def _cn_pages(tmp_dir: Path) -> Dict[str, str]:
    del tmp_dir

    debug_sections = [
        (
            "## 使用步骤\n\n"
            "1. 打开目标接口页，点击 `试一试`。\n"
            "2. 在页面内填写 `api_key`。该值只保存在当前浏览器本地，不会同步到服务器，也不会在团队成员之间共享。\n"
            "3. 根据接口要求填写路径参数、查询参数或请求体。\n"
            "4. 点击 `发送`，查看返回结果与错误信息。"
        ),
        (
            "## 调试建议\n\n"
            "- 先确认 Base URL、接口路径和模型名称是否正确。\n"
            "- 对长任务接口，优先记录返回的 `task_id` 或 `operation_name`，再调用查询接口。\n"
            "- 若接口支持多个参数模式，优先使用文档示例请求体验证最小可用参数。"
        ),
        (
            "## 与 AI 生成代码配合使用\n\n"
            "建议先在文档页完成一次最小可用请求验证，再点击“复制页面”，把整页内容发给 AI 生成正式调用代码。\n"
            "这样 AI 拿到的是已经过人工确认的接口页面内容，路径、鉴权方式和参数模式更不容易出错。"
        ),
    ]

    codegen_sections = [
        (
            "## 推荐流程\n\n"
            "1. 打开目标接口页，点击页面右上角或上下文操作中的“复制页面”。\n"
            "2. 将复制得到的整页内容直接发给 GPT、Claude 或其他代码生成模型。\n"
            "3. 只补充你的目标语言、业务参数和需要的返回处理方式，无需手工再整理接口路径、请求体和响应结构。\n"
            "4. 将生成代码放回本地项目后，再回到文档页核对 Base URL、鉴权方式和必填字段。"
        ),
        (
            "## 提示词建议\n\n"
            "> 以下内容是我从 API 文档页直接复制的完整页面内容。\n"
            "> 请基于这些内容生成 Python/Node.js/Go 调用代码。\n"
            "> 要求：\n"
            "> 1. 使用 Bearer Token 鉴权\n"
            "> 2. Base URL 使用 https://api.aiid.edu.kg\n"
            "> 3. 保留完整请求体和错误处理\n"
            "> 4. 用注释标明需要替换的 model、API Key 和业务参数\n"
            "> 5. 若该接口是异步任务接口，补上查询任务结果的示例"
        ),
        (
            "## 交付前检查\n\n"
            "- 是否填写了正确的 Base URL\n"
            "- 是否使用了正确的接口路径\n"
            "- 是否带上了 `Authorization: Bearer YOUR_API_KEY`\n"
            "- 是否按文档要求传了必填字段"
        ),
    ]

    return {
        "online-debug": _render_page(
            "在线调试",
            "你可以直接在文档页的 API Playground 中发起请求，无需先写代码。",
            "\n\n".join(debug_sections),
        ),
        "ai-codegen": _render_page(
            "AI 生成调用代码",
            "你无需手工拆接口链接、请求体和响应结构。直接在文档页使用“复制页面”，把整页内容发给 AI 即可。",
            "\n\n".join(codegen_sections),
        ),
    }


def generate(output_dir: Path, repo_root: Path) -> None:
    tmp_dir = repo_root / "tmp"
    pages = _cn_pages(tmp_dir)
    cn_dir = output_dir / "cn"
    for slug, content in pages.items():
        write_text(cn_dir / f"{slug}.mdx", content)
    for obsolete in [cn_dir / "guide-access.mdx", cn_dir / "usage-tips.mdx"]:
        if obsolete.exists():
            obsolete.unlink()


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Generate extra guide pages for new-api-docs.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--repo-root", required=True)
    args = parser.parse_args()
    generate(Path(args.output).resolve(), Path(args.repo_root).resolve())


if __name__ == "__main__":
    main()
