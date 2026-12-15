#!/usr/bin/env python3
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from common import GEMINI_OMNI_MODEL, PUBLIC_DOC_MODEL_GROUPS, write_text
from magi_video_docs import MAGI_DESCRIPTION
from happywan_video_docs import HAPPYWAN_DESCRIPTION
from december_model_docs import PIXVERSE_DESCRIPTION, KLING_PREVIEW_DESCRIPTION, MJ_DESCRIPTION
from vidu_video_docs import VIDU_Q4_DESCRIPTION


def _render_page(title: str, description: str, body: str) -> str:
    return (
        f"---\n"
        f'title: "{title}"\n'
        f'description: "{description}"\n'
        f"---\n\n"
        f"{body.strip()}\n"
    )


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _route_hint(group_name: str, model_name: str = "") -> str:
    if group_name in {'PixVerse V7','Kling 4.5 Preview'}:
        return '`/v1/videos` / `/api/v3/contents/generations/tasks`'
    if group_name == 'MJ V8.2':
        return '`/v1/images/generations` / `/v1/images/edits` / `/v1/responses`'
    if group_name == "SeedMusic":
        return "`POST /suno/submit/music` / `GET /suno/fetch/{task_id}`"
    if group_name == "Seedream":
        return "`/v1/images/generations`"
    if model_name.startswith(("happyhorse-1.1", "wan-3.0-prime")):
        return "`/v1/videos` / `/api/v3/contents/generations/tasks`"
    if group_name == "Sora":
        return "`/v1/videos`"
    if group_name in {"Gemini Omni", "Magi"}:
        return "`/v1/videos` / `/api/v3/contents/generations/tasks`"
    if group_name == "HappyHorse":
        return "`/api/v1/services/aigc/video-generation/video-synthesis` / `/v1/videos`"
    if group_name == "Vidu":
        return "`/ent/v2/...` / `/v1/videos`"
    if group_name == "Veo":
        return "`/v1/videos` / `/v1beta/...`"
    if group_name == "Seedance":
        return "`/api/v3/contents/generations/tasks` / `/v1/videos`"
    if group_name == "MiniMax / Hailuo":
        return "`/v1/videos` / `/api/v3/contents/generations/tasks`"
    if group_name == "Kling Videos":
        return "`/api/v3/contents/generations/tasks` / `/v1/videos` / `/text-to-video/kling-4.0` / `/image-to-video/kling-4.0` / `/omni-video/kling-4.0`"
    if group_name == "Kolors Virtual Try-On":
        return "`/v1/images/generations`"
    if group_name == "Nano Banana":
        return "`/v1/images/generations` / `/v1/images/edits` / `/v1beta/...`"
    if group_name == "Grok":
        return "`/v1/videos`"
    return "`/v1/videos`"


def _write_cn_pages(output_dir: Path, openapi_spec: Dict[str, Any]) -> None:
    cn_dir = output_dir / "cn"
    api_ref_cn_dir = output_dir / "api-reference" / "cn"

    del openapi_spec
    model_groups = [(group_name, list(group_models)) for group_name, group_models in PUBLIC_DOC_MODEL_GROUPS]

    overview_sections: List[str] = [
        "<CardGroup cols={2}>",
        '  <Card title="统一接入" icon="code">',
        "    优先提供 OpenAI 兼容格式，已有基于 OpenAI SDK 或 HTTP 的应用通常只需要替换 Base URL 和 API Key。",
        "  </Card>",
        '  <Card title="多种视频协议" icon="film">',
        "    同时公开 `/v1/videos`、Seedance 原生格式、Omni 与 Veo 格式说明，以及部分模型专用视频接口。",
        "  </Card>",
        '  <Card title="图像能力" icon="image">',
        "    提供 OpenAI 图片生成与编辑接口，并保留 Gemini 图片生成等模型专用格式。",
        "  </Card>",
        '  <Card title="音乐生成" icon="music">',
        "    提供音乐生成任务接口，支持提示词描述、轻音乐/纯伴奏、歌词高级模式，并通过任务 ID 查询结果。",
        "  </Card>",
        '  <Card title="长任务查询" icon="clock">',
        "    视频、音乐与部分生成任务统一使用任务 ID、response id 或 operation name 查询，适合异步集成与回查。",
        "  </Card>",
        "</CardGroup>",
        "",
        "## 当前公开能力总览",
        "",
        "### 文本与响应",
        "- `POST /v1/chat/completions`",
        "- `POST /v1/responses`",
        "",
        "### 图像",
        "- `POST /v1/images/generations`",
        "- `POST /v1/images/edits`",
        "- `POST /v1beta/models/{model}:generateContent`",
        "",
        "### 音乐",
        "- `POST /suno/submit/music`",
        "- `GET /suno/fetch/{task_id}`",
        "",
        "### 视频",
        "- `POST /v1/videos`",
        "- `GET /v1/videos/{task_id}`",
        "- `POST /api/v3/contents/generations/tasks`",
        "- `GET /api/v3/contents/generations/tasks/{task_id}`",
        "- `POST /api/v1/services/aigc/video-generation/video-synthesis`",
        "- `GET /api/v1/tasks/{task_id}`",
        "- `POST /ent/v2/text2video`",
        "- `POST /ent/v2/img2video`",
        "- `POST /ent/v2/start-end2video`",
        "- `POST /ent/v2/reference2video`",
        "- `GET /ent/v2/tasks/{task_id}/creations`",
        "- `POST /v1beta/models/{model}:predictLongRunning`",
        "- `GET /v1beta/{operation_name}`",
        "- Kling 等模型专用视频接口",
        "",
        "## 当前公开模型族",
    ]
    for group_name, group_models in model_groups:
        overview_sections.append(f"### {group_name}")
        overview_sections.append(f"- 共 {len(group_models)} 个公开模型")
        overview_sections.append("- " + "、".join(f"`{m}`" for m in group_models))
        overview_sections.append("")

    models_sections: List[str] = [
        "## 模型分组",
    ]
    capability_map = {
        'PixVerse V7': PIXVERSE_DESCRIPTION,
        'Kling 4.5 Preview': KLING_PREVIEW_DESCRIPTION,
        'MJ V8.2': MJ_DESCRIPTION,
        "SeedMusic": "使用 Suno 客户端格式。提交时传 `model=suno_music` 和 `upstream_model=sd-music-1.0-preview`，通过任务 ID 查询单首音频。时长为 30～360 秒，按首计价。",
        "Seedream": "5.0 Flash 和 Pro 支持 1.5K、2K。5.5 支持 1.5K、2K。",
        "Sora": "优先走 `/v1/videos` OpenAI 视频兼容格式，适合统一视频接入。",
        "Gemini Omni": f"`{GEMINI_OMNI_MODEL}` 使用 new-api 对外公开模型名，可通过 `/v1/videos` 或 `/api/v3/contents/generations/tasks` 调用；使用 `mode=t2v/r2v/edit` 区分文生、参考生成和视频编辑，时长会自动匹配到 4 / 6 / 8 / 10 秒档。",
        "HappyHorse": "支持阿里 DashScope 官方视频生成格式，也支持通过 `/v1/videos` 兼容接入。",
        "Veo": f"Veo 主模型优先走 `/v1/videos` 兼容格式；`/v1beta/...` 为 Veo 原生协议预留说明。`{GEMINI_OMNI_MODEL}` 不走 Google 原生路径，请使用 `/v1/videos` 或 Seedance 任务格式。",
        "Seedance": f"支持 `/api/v3/contents/generations/tasks` 原生格式，也支持通过 `/v1/videos` 兼容接入；`{GEMINI_OMNI_MODEL}` 可复用该任务格式并用 `mode=t2v/r2v/edit` 区分能力。",
        "Kling Videos": "Kling 4.0 直接支持标准 OpenAI/Sora prompt/seconds/size/input_reference，以及 Seedance content/duration/resolution/ratio/mode，无需额外 contents/settings/options。旧信封继续兼容。mode=t2v/i2v/i2v_first_last/reference_images/reference_material 区分场景；有参考素材默认 reference_material，无素材默认 t2v。",
        "Kolors Virtual Try-On": "独立虚拟试衣服务，通过 `/v1/images/generations` 传人体图与服装图；不属于 Kling 4.0 视频模型。",
        "Magi": MAGI_DESCRIPTION.split("\n\n", 1)[1],
        "HappyWan": HAPPYWAN_DESCRIPTION.split("\n\n", 1)[1],
        "Vidu": VIDU_Q4_DESCRIPTION + "旧 Q3/Q2/V2 模型继续按各自能力使用原有接口。",
        "MiniMax / Hailuo": "使用统一视频能力接入。`minimax-h3` 支持文生视频、图片参考和音频参考；`hailuo-2.3` 需要首帧图片，适合首帧图生视频。",
        "Nano Banana": "主要用于图像生成与编辑，也支持 Gemini 原生格式接入。",
        "Grok": "当前公开的是视频生成模型，建议优先按统一视频接口接入。",
    }
    for group_name, group_models in model_groups:
        models_sections.append(f"### {group_name}")
        models_sections.append(capability_map.get(group_name, "以具体接口文档为准。"))
        models_sections.append("")
        models_sections.append("| 模型 | 主要接入方式 |")
        models_sections.append("|---|---|")
        for model in group_models:
            models_sections.append(f"| `{model}` | {_route_hint(group_name, model)} |")
        models_sections.append("")
    models_sections.append("如需计费信息，请访问：[计费页面](https://aiid.edu.kg/pricing)。")

    multi_format_body = """
## 1. OpenAI 兼容格式

适合大多数新接入场景，优先考虑：

- `POST /v1/chat/completions`
- `POST /v1/responses`
- `GET /v1/responses/{response_id}`
- `POST /v1/images/generations`
- `POST /v1/images/edits`
- `POST /v1/videos`
- `GET /v1/videos/{task_id}`

特点：
- SDK 生态成熟
- 字段风格统一
- 适合多模型切换

## 2. 模型原生格式

当模型本身需要专用字段、专用任务结构或原生查询协议时，公开原生接口：

- Seedance：`/api/v3/contents/generations/tasks`
- MiniMax / Hailuo：`minimax-h3` 和 `hailuo-2.3` 可使用 `/v1/videos`，也可通过 `/api/v3/contents/generations/tasks` 的任务格式接入
- HappyHorse：`/api/v1/services/aigc/video-generation/video-synthesis` 和 `/api/v1/tasks/{task_id}`
- Vidu：`/ent/v2/text2video`、`/ent/v2/img2video`、`/ent/v2/start-end2video`、`/ent/v2/reference2video` 和 `/ent/v2/tasks/{task_id}/creations`
- Omni 与 Veo：`gemini-omni` 使用 `/v1/videos` 或 `/api/v3/contents/generations/tasks`；Veo 原生预留路径为 `/v1beta/models/{model}:predictLongRunning` 和 `/v1beta/{operation_name}`
- Gemini 图片生成：`/v1beta/models/{model}:generateContent`
- 音乐生成：`/suno/submit/music` 和 `/suno/fetch/{task_id}`，支持提示词描述模式、轻音乐/纯伴奏、歌词高级模式

`gemini-omni` 是对外公开的视频模型名，不需要关心内部上游模型；视频调用优先使用 `/v1/videos`，也可使用 Seedance 任务格式 `/api/v3/contents/generations/tasks`。`mode=t2v/r2v/edit` 分别表示文生视频、参考生成和视频编辑，时长字段会自动匹配到 4 / 6 / 8 / 10 秒档。

适合：
- 模型特有字段较多
- 需要原生请求体结构
- 需要保持与上游官方格式接近

## 3. 模型专用视频接口

当前还公开少量模型专用接口，例如：

- Kling 4.0：`POST /api/v3/contents/generations/tasks` 或 `POST /v1/videos`，直接使用标准 Seedance `content/duration/resolution/ratio/mode` 或 OpenAI/Sora `prompt/seconds/size/input_reference`，无需额外 `contents/settings/options`；旧信封继续兼容。
- Kling 的 `mode` 可选 `t2v`、`i2v`、`i2v_first_last`、`reference_images`、`reference_material`。省略时有参考素材默认 `reference_material`，无参考素材默认 `t2v`；需要首尾帧时显式指定对应模式。
适合：
- 已经基于对应模型专用协议集成
- 需要使用该模型专用参数模式

## 4. 选择建议

1. 新项目优先使用 OpenAI 兼容格式。
2. 如果兼容格式无法覆盖模型特有字段，再切换到原生格式。
3. 长任务接口应明确区分“创建接口”和“查询接口”，保存 `task_id` 或 `operation_name`。
4. 同一模型存在多种调用格式时，以对应接口页的支持字段为准，不要混用请求体。
"""

    quickstart_body = """
## 第一步：获取 API Key

1. 登录 [出海营 API 控制台](https://aiid.edu.kg/console)
2. 进入令牌页面创建 API Key
3. 后续通过 `Authorization: Bearer YOUR_API_KEY` 使用

## 第二步：配置 Base URL

```bash
API_BASE_URL="https://api.aiid.edu.kg"
```

如果现有客户端默认写的是：

- `https://api.openai.com`
- `https://api.openai.com/v1`

则分别替换为：

- `https://api.aiid.edu.kg`
- `https://api.aiid.edu.kg`

## 第三步：发起第一个请求

### Python

```python
from openai import OpenAI

client = OpenAI(
    api_key="YOUR_API_KEY",
    base_url="https://api.aiid.edu.kg",
)

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello, what can you do?"}],
)

print(response.choices[0].message.content)
```

### cURL

```bash
curl https://api.aiid.edu.kg/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello world!"}]
  }'
```

## 接入建议

- 新项目优先从 OpenAI 兼容接口开始
- 图片编辑必须注意 `multipart/form-data` 与文件字段要求
- 视频任务接口应先保存 `task_id` 或 `operation_name` 再查询
- 调试失败时优先看 HTTP 状态码、`error.code` 和 `error.message`

## 下一步

- 在线调试：见 `cn/online-debug`
- AI 生成调用代码：见 `cn/ai-codegen`
- 模型分组与能力：见 `cn/models`
"""

    conventions_body = """
## 鉴权方式

所有公开接口默认使用 Bearer Token：

```http
Authorization: Bearer YOUR_API_KEY
```

基础地址：

```text
https://api.aiid.edu.kg
```

部分原生格式或模型专用接口虽然路径不同，但仍沿用同一套 API Key 鉴权方式。

## 错误结构

排查失败请求时，优先关注：

- HTTP 状态码
- `error.code`
- `error.message`

典型结构：

```json
{
  "error": {
    "code": "invalid_request_error",
    "message": "the reason why error occurred"
  }
}
```

## 常见状态码

| HTTP | 含义 | 建议 |
|---|---|---|
| 400 | 请求参数错误 | 检查必填字段、模型名、路径参数 |
| 401 | 鉴权失败 | 检查 API Key 是否有效 |
| 404 | 路径或任务不存在 | 检查查询路径和任务 ID |
| 429 | 触发限流 | 降低频率或重试 |
| 500 | 服务端错误 | 记录请求并重试或联系支持 |

## 常用状态枚举

常见角色枚举：

- `system`
- `user`
- `assistant`

常见长任务状态：

- `queued`
- `running`
- `succeeded`
- `failed`
- `in_progress`
- `completed`

不同视频接口返回的状态字段可能略有差异，但语义都围绕“排队 / 运行中 / 已完成 / 失败”。

## 异步任务查询

当前公开文档以“主动查询任务结果”为主，常见方式包括：

- `GET /v1/videos/{task_id}`
- `GET /v1/responses/{response_id}`
- `GET /api/v3/contents/generations/tasks/{task_id}`
- `GET /suno/fetch/{task_id}`
- `GET /ent/v2/tasks/{task_id}/creations`
- `GET /v1beta/{operation_name}`

接入侧建议：

- 对任务查询做重试与退避
- 持久化保存 `task_id` 或 `operation_name`
- 结果查询作为异步任务回查的兜底方式
"""

    api_ref_quickstart_body = """
## 必备信息

- Base URL：`https://api.aiid.edu.kg`
- 鉴权头：`Authorization: Bearer YOUR_API_KEY`
- 推荐起点：`POST /v1/chat/completions`

## 最小请求示例

```bash
curl https://api.aiid.edu.kg/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "hello"}]
  }'
```

## 进入其他接口前的检查项

- 是否替换了正确的 Base URL
- 是否带上了 Bearer Token
- 是否使用了接口页要求的请求格式
- 是否保存了视频任务查询所需的 `task_id` 或 `operation_name`
"""

    api_ref_online_debug_body = """
## 使用方式

1. 打开目标接口页并点击 `试一试`
2. 填写 `api_key`
3. 按接口要求填写路径参数、查询参数或请求体
4. 发送请求并查看返回结果

## 调试重点

- 先验证最小可用请求
- 长任务接口优先确认创建返回中的 `task_id` 或 `operation_name`
- 文件上传接口必须确认 `multipart/form-data` 和文件字段名正确
- 如果失败，先看 HTTP 状态码、`error.code`、`error.message`

## 与 AI 生成代码配合

建议先在当前接口页验证一次最小可用请求，再使用“复制页面”把整页内容发给 AI 生成代码。

这样能先确认：

- 路径和鉴权方式正确
- 当前参数模式可执行
- 异步任务接口需要保存什么查询标识
"""

    api_ref_ai_codegen_body = """
## 推荐做法

1. 打开目标接口页，直接点击“复制页面”
2. 将复制得到的整页内容整体发给 AI
3. 告诉 AI 你要使用的语言、业务参数和返回处理方式
4. 要求 AI 输出完整请求代码、错误处理，以及异步任务查询逻辑（若接口涉及任务查询）
5. 回到文档页或测试页核对字段名、路径和鉴权方式是否一致

## 提示词建议

> 以下内容是我从 API 文档页直接复制的完整页面内容。
> 请基于这些内容生成可运行的调用代码。
> 要求：
> 1. 使用 Bearer Token 鉴权
> 2. Base URL 使用 https://api.aiid.edu.kg
> 3. 保留完整请求体和错误处理
> 4. 用注释标明需要替换的 model、API Key 和业务参数
> 5. 如果这是长任务接口，请同时生成任务查询示例
"""

    write_text(
        cn_dir / "overview.mdx",
        _render_page("服务概览", "当前中文文档以 `new-api` 实际公开接口为准，同时保留更易理解的产品化概览，便于先理解能力范围，再进入具体接口页。", "\n".join(overview_sections)),
    )
    write_text(
        cn_dir / "models.mdx",
        _render_page("模型与能力矩阵", "当前页面展示的是 `new-api` 当前公开接口中已出现的模型，而不是静态示例清单。", "\n\n".join(models_sections)),
    )
    write_text(
        cn_dir / "multi-format.mdx",
        _render_page("多协议与多格式接入说明", "当前项目不是只有一种协议。为降低接入成本，公开文档优先提供统一格式；同时保留少量模型原生格式或专用格式。", multi_format_body),
    )
    write_text(
        cn_dir / "quickstart.mdx",
        _render_page("快速开始", "获取 API Key、替换 Base URL 并发起首个请求。", quickstart_body),
    )
    write_text(
        api_ref_cn_dir / "conventions.mdx",
        _render_page("调用约定", "鉴权、错误结构、常用枚举与异步任务查询说明。", conventions_body),
    )
    write_text(
        api_ref_cn_dir / "quickstart.mdx",
        _render_page("快速开始", "本页面面向 API 参考区使用者，目标是尽快发出第一条可验证请求。", api_ref_quickstart_body),
    )
    write_text(
        api_ref_cn_dir / "online-debug.mdx",
        _render_page("在线调试", "本页说明如何直接在文档页调试接口，而不是先写业务代码。", api_ref_online_debug_body),
    )
    write_text(
        api_ref_cn_dir / "ai-codegen.mdx",
        _render_page("AI 生成调用代码", "本页说明如何直接使用文档页的“复制页面”，让 AI 生成可运行的调用代码。", api_ref_ai_codegen_body),
    )

    for legacy_rel in [
        api_ref_cn_dir / "sign.mdx",
        api_ref_cn_dir / "errors.mdx",
        api_ref_cn_dir / "enums.mdx",
        api_ref_cn_dir / "webhook.mdx",
        cn_dir / "guide-access.mdx",
    ]:
        if legacy_rel.exists():
            legacy_rel.unlink()


def generate(output_dir: Path, cn_openapi_path: Path) -> None:
    spec = _load_json(cn_openapi_path)
    _write_cn_pages(output_dir, spec)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Generate CN docs pages from current public OpenAPI.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--cn-openapi", required=True)
    args = parser.parse_args()
    generate(Path(args.output).resolve(), Path(args.cn_openapi).resolve())


if __name__ == "__main__":
    main()
