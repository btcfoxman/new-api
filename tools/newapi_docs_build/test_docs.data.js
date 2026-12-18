window.TEST_DOCS_DATA = {
  "OPS": [
    {
      "id": "POST /api/v1/services/aigc/video-generation/video-synthesis",
      "method": "POST",
      "path": "/api/v1/services/aigc/video-generation/video-synthesis",
      "summary": "创建视频(HappyHorse与Wan)",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nHappyHorse 与 Wan 视频生成接口，公开路径遵循 DashScope 官方协议。\n\nHappyHorse 支持 `happyhorse-1.0`、`happyhorse-1.0-i2v`、`happyhorse-1.0-t2v`、`happyhorse-1.0-r2v`、`happyhorse-1.0-video-edit`；Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`。其中 `happyhorse-1.0` 是聚合模型，需要通过 `mode` 区分 `t2v`、`i2v`、`r2v`、`video_edit`。Wan 三个模型分别固定 720P、480P、1080P，支持 2～30 秒及最多 10 图、5 视频、5 音频参考。\n\n公开接口保持官方端点格式；渠道专用前缀仅用于网关请求特定上游渠道时内部拼接。客户端不需要显式传 `X-DashScope-Async`，由网关或官方渠道适配层处理。\n\n补充 HappyHorse 与 Wan 视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 DashScope 官方端点格式。\n\n支持模型：\nhappyhorse-1.0, happyhorse-1.0-t2v, happyhorse-1.0-i2v, happyhorse-1.0-r2v, happyhorse-1.0-video-edit, wan-3.0, wan-3.0-480p, wan-3.0-1080p\n\n统一请求字段：\n- `model` (string, 必填): HappyHorse 或 Wan 对外模型名。Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`；HappyHorse 聚合模型 `happyhorse-1.0` 需配合 `mode` 使用。\n- `mode` (string, 可选): 聚合模型模式，常见值为 `t2v`、`i2v`、`r2v`、`video_edit`。固定子模型可不传。\n- `input.prompt` (string, 必填): 视频生成或编辑提示词。\n- `input.media` (array[object], 可选): 多媒体输入。支持 `first_frame`、`last_frame`、`reference_image`、`reference_video`、`reference_audio`；Wan 最多支持 10 图、5 视频、5 音频。\n- `parameters.duration` (integer, 可选): 生成时长，单位秒。\n- `parameters.resolution` (string, 可选): 输出分辨率。Wan 三个模型分别固定 `720P`、`480P`、`1080P`；HappyHorse 常见值为 `720P`、`1080P`。\n- `parameters.ratio` (string, 可选): 输出宽高比，文生视频和参考生视频常用。\n- `parameters.watermark` (boolean, 可选): 是否添加水印。\n- `parameters.seed` (integer, 可选): 随机种子。\n\n常见模型/模式差异：\n- `HappyHorse 聚合模型`: 支持模型 happyhorse-1.0；聚合模型通过 mode 区分最终模型。\n- `HappyHorse 文生视频`: 支持模型 happyhorse-1.0-t2v；官方格式文生视频。\n- `HappyHorse 首帧图生视频`: 支持模型 happyhorse-1.0-i2v；官方格式首帧图生视频。\n- `HappyHorse 参考生视频`: 支持模型 happyhorse-1.0-r2v；官方格式多参考图生视频。\n- `HappyHorse 视频编辑`: 支持模型 happyhorse-1.0-video-edit；官方格式视频编辑。\n- `Wan 3.0 720P`: 支持模型 wan-3.0；Wan 3.0 官方格式多模态参考视频生成。\n- `Wan 3.0 480P`: 支持模型 wan-3.0-480p；固定 480P 的 Wan 3.0 官方格式调用。\n- `Wan 3.0 1080P`: 支持模型 wan-3.0-1080p；固定 1080P 的 Wan 3.0 官方格式调用。\n\n### 参考视频时长参数\n\n`input_video_seconds`\n\n可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。\n\n字段位于请求体顶层，与 model 同级。示例：实际提供 6 秒参考视频、要求输出 4 秒，input_video_seconds 传 0 时，先按 2 秒参考视频估算；最终仍以可信的 6 秒参考视频时长结算。图片、音频时长不计入本字段。\n\n```json\n{\n  \"input_video_seconds\": 0\n}\n```\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n```json\n{\n  \"model\": \"happywan-480p\",\n  \"input_video_seconds\": 6,\n  \"input\": {\n    \"prompt\": \"以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。\",\n    \"media\": [\n      {\n        \"type\": \"reference_image\",\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      {\n        \"type\": \"reference_video\",\n        \"url\": \"https://example.com/motion.mp4\"\n      },\n      {\n        \"type\": \"reference_audio\",\n        \"url\": \"https://example.com/rhythm.wav\"\n      }\n    ]\n  },\n  \"parameters\": {\n    \"resolution\": \"480P\",\n    \"ratio\": \"16:9\",\n    \"duration\": 4\n  }\n}\n```\n\n",
      "tags": [
        "视频生成HappyHorse与Wan"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "HappyHorse、Wan 或 HappyWan 对外模型名。HappyWan 支持 `happywan-480p`、`happywan`、`happywan-1080p`。Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`；HappyHorse 聚合模型 `happyhorse-1.0` 需配合 `mode` 使用。"
        },
        {
          "name": "mode",
          "required": false,
          "type": "string",
          "description": "聚合模型模式，常见值为 `t2v`、`i2v`、`r2v`、`video_edit`。固定子模型可不传。"
        },
        {
          "name": "input",
          "required": true,
          "type": "object",
          "description": ""
        },
        {
          "name": "parameters",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "input.prompt",
          "required": true,
          "type": "string",
          "description": "视频生成或编辑提示词。"
        },
        {
          "name": "input.media",
          "required": false,
          "type": "array[object]",
          "description": "多媒体输入。支持 `first_frame`、`last_frame`、`reference_image`、`reference_video`、`reference_audio`；Wan 最多支持 10 图、5 视频、5 音频；HappyWan 最多支持 50 图、10 视频、10 音频。"
        },
        {
          "name": "parameters.duration",
          "required": false,
          "type": "integer",
          "description": "生成时长，单位秒。HappyWan 支持 4～45 秒整数。"
        },
        {
          "name": "parameters.resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率。HappyWan 三档分别固定 `480P`、`720P`、`1080P`。Wan 三个模型分别固定 `720P`、`480P`、`1080P`；HappyHorse 常见值为 `720P`、`1080P`。"
        },
        {
          "name": "parameters.ratio",
          "required": false,
          "type": "string",
          "description": "输出宽高比，文生视频和参考生视频常用。"
        },
        {
          "name": "parameters.watermark",
          "required": false,
          "type": "boolean",
          "description": "是否添加水印。"
        },
        {
          "name": "parameters.seed",
          "required": false,
          "type": "integer",
          "description": "随机种子。"
        },
        {
          "name": "input_video_seconds",
          "type": "number",
          "required": false,
          "description": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
        }
      ],
      "supported_models": [
        "happyhorse-1.0",
        "happyhorse-1.0-t2v",
        "happyhorse-1.0-i2v",
        "happyhorse-1.0-r2v",
        "happyhorse-1.0-video-edit",
        "wan-3.0",
        "wan-3.0-480p",
        "wan-3.0-1080p",
        "happywan-480p",
        "happywan",
        "happywan-1080p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "happyhorse-1.0",
            "mode": "t2v",
            "input": {
              "prompt": "A white horse running through a neon city street, cinematic"
            },
            "parameters": {
              "resolution": "720P",
              "ratio": "16:9",
              "duration": 5
            }
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "description": "补充 HappyHorse 与 Wan 视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 DashScope 官方端点格式。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "HappyHorse、Wan 或 HappyWan 对外模型名。HappyWan 支持 `happywan-480p`、`happywan`、`happywan-1080p`。Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`；HappyHorse 聚合模型 `happyhorse-1.0` 需配合 `mode` 使用。"
          },
          {
            "name": "mode",
            "type": "string",
            "required": false,
            "description": "聚合模型模式，常见值为 `t2v`、`i2v`、`r2v`、`video_edit`。固定子模型可不传。"
          },
          {
            "name": "input.prompt",
            "type": "string",
            "required": true,
            "description": "视频生成或编辑提示词。"
          },
          {
            "name": "input.media",
            "type": "array[object]",
            "required": false,
            "description": "多媒体输入。支持 `first_frame`、`last_frame`、`reference_image`、`reference_video`、`reference_audio`；Wan 最多支持 10 图、5 视频、5 音频；HappyWan 最多支持 50 图、10 视频、10 音频。"
          },
          {
            "name": "parameters.duration",
            "type": "integer",
            "required": false,
            "description": "生成时长，单位秒。HappyWan 支持 4～45 秒整数。"
          },
          {
            "name": "parameters.resolution",
            "type": "string",
            "required": false,
            "description": "输出分辨率。HappyWan 三档分别固定 `480P`、`720P`、`1080P`。Wan 三个模型分别固定 `720P`、`480P`、`1080P`；HappyHorse 常见值为 `720P`、`1080P`。"
          },
          {
            "name": "parameters.ratio",
            "type": "string",
            "required": false,
            "description": "输出宽高比，文生视频和参考生视频常用。"
          },
          {
            "name": "parameters.watermark",
            "type": "boolean",
            "required": false,
            "description": "是否添加水印。"
          },
          {
            "name": "parameters.seed",
            "type": "integer",
            "required": false,
            "description": "随机种子。"
          },
          {
            "name": "input_video_seconds",
            "type": "number",
            "required": false,
            "description": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
          }
        ],
        "response_field_docs": {
          "output.task_id": "创建任务返回的任务 ID，用于查询任务。",
          "output.task_status": "任务状态，常见值 `PENDING`、`RUNNING`、`SUCCEEDED`、`FAILED`。",
          "output.video_url": "任务成功后的生成视频 URL。",
          "usage.duration": "生成时长，单位秒。",
          "usage.SR": "输出分辨率档位。"
        },
        "dynamic_notes": [
          "公开接口使用官方 DashScope 路径：`/api/v1/services/aigc/video-generation/video-synthesis`。",
          "Wan 支持 2～30 秒生成；`wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p` 分别固定 720P、480P、1080P。",
          "渠道内部需要的上游专用前缀只在请求特定上游时拼接，不出现在公开文档路径中。",
          "客户端不需要显式传 `X-DashScope-Async`，网关侧或官方渠道适配层负责补齐异步头。"
        ],
        "presets": [
          {
            "key": "happyhorse_native_aggregate_t2v",
            "label": "HappyHorse 聚合模型",
            "description": "聚合模型通过 mode 区分最终模型。",
            "models": [
              "happyhorse-1.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0",
                  "mode": "t2v",
                  "input": {
                    "prompt": "A white horse running through a neon city street, cinematic"
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_t2v",
            "label": "HappyHorse 文生视频",
            "description": "官方格式文生视频。",
            "models": [
              "happyhorse-1.0-t2v"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-t2v",
                  "input": {
                    "prompt": "A white horse running through a neon city street, cinematic"
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_i2v",
            "label": "HappyHorse 首帧图生视频",
            "description": "官方格式首帧图生视频。",
            "models": [
              "happyhorse-1.0-i2v"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-i2v",
                  "input": {
                    "prompt": "The subject walks forward naturally",
                    "media": [
                      {
                        "type": "first_frame",
                        "url": "https://example.com/first-frame.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_r2v",
            "label": "HappyHorse 参考生视频",
            "description": "官方格式多参考图生视频。",
            "models": [
              "happyhorse-1.0-r2v"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-r2v",
                  "input": {
                    "prompt": "Keep the character and product consistent in a cinematic shot",
                    "media": [
                      {
                        "type": "reference_image",
                        "url": "https://example.com/ref-1.jpg"
                      },
                      {
                        "type": "reference_image",
                        "url": "https://example.com/ref-2.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_video_edit",
            "label": "HappyHorse 视频编辑",
            "description": "官方格式视频编辑。",
            "models": [
              "happyhorse-1.0-video-edit"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-video-edit",
                  "input": {
                    "prompt": "Change the jacket to a striped sweater",
                    "media": [
                      {
                        "type": "video",
                        "url": "https://example.com/input.mp4"
                      },
                      {
                        "type": "reference_image",
                        "url": "https://example.com/reference.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P"
                  }
                }
              }
            ]
          },
          {
            "key": "wan_3_0_native",
            "label": "Wan 3.0 720P",
            "description": "Wan 3.0 官方格式多模态参考视频生成。",
            "models": [
              "wan-3.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0",
                  "input": {
                    "prompt": "Keep the character consistent across all references",
                    "media": [
                      {
                        "type": "reference_image",
                        "url": "https://example.com/reference.jpg"
                      },
                      {
                        "type": "reference_audio",
                        "url": "https://example.com/reference.mp3"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 10
                  }
                }
              }
            ]
          },
          {
            "key": "wan_3_0_480p_native",
            "label": "Wan 3.0 480P",
            "description": "固定 480P 的 Wan 3.0 官方格式调用。",
            "models": [
              "wan-3.0-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0-480p",
                  "input": {
                    "prompt": "Create a smooth transition",
                    "media": [
                      {
                        "type": "first_frame",
                        "url": "https://example.com/first.jpg"
                      },
                      {
                        "type": "last_frame",
                        "url": "https://example.com/last.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "480P",
                    "ratio": "16:9",
                    "duration": 10
                  }
                }
              }
            ]
          },
          {
            "key": "wan_3_0_1080p_native",
            "label": "Wan 3.0 1080P",
            "description": "固定 1080P 的 Wan 3.0 官方格式调用。",
            "models": [
              "wan-3.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0-1080p",
                  "input": {
                    "prompt": "Generate a cinematic reference video",
                    "media": [
                      {
                        "type": "reference_video",
                        "url": "https://example.com/reference.mp4"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "1080P",
                    "ratio": "16:9",
                    "duration": 10
                  }
                }
              }
            ]
          },
          {
            "key": "happywan_480p_dashscope",
            "label": "HappyWan 480p 图片、视频、音频参考",
            "description": "固定 480p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan-480p",
                  "input_video_seconds": 6,
                  "input": {
                    "prompt": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。",
                    "media": [
                      {
                        "type": "reference_image",
                        "url": "https://example.com/blocks.png"
                      },
                      {
                        "type": "reference_video",
                        "url": "https://example.com/motion.mp4"
                      },
                      {
                        "type": "reference_audio",
                        "url": "https://example.com/rhythm.wav"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "480P",
                    "ratio": "16:9",
                    "duration": 4
                  }
                }
              }
            ]
          },
          {
            "key": "happywan_720p_dashscope",
            "label": "HappyWan 720p 图片、视频、音频参考",
            "description": "固定 720p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan",
                  "input_video_seconds": 6,
                  "input": {
                    "prompt": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。",
                    "media": [
                      {
                        "type": "reference_image",
                        "url": "https://example.com/blocks.png"
                      },
                      {
                        "type": "reference_video",
                        "url": "https://example.com/motion.mp4"
                      },
                      {
                        "type": "reference_audio",
                        "url": "https://example.com/rhythm.wav"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 4
                  }
                }
              }
            ]
          },
          {
            "key": "happywan_1080p_dashscope",
            "label": "HappyWan 1080p 图片、视频、音频参考",
            "description": "固定 1080p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan-1080p",
                  "input_video_seconds": 6,
                  "input": {
                    "prompt": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。",
                    "media": [
                      {
                        "type": "reference_image",
                        "url": "https://example.com/blocks.png"
                      },
                      {
                        "type": "reference_video",
                        "url": "https://example.com/motion.mp4"
                      },
                      {
                        "type": "reference_audio",
                        "url": "https://example.com/rhythm.wav"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "1080P",
                    "ratio": "16:9",
                    "duration": 4
                  }
                }
              }
            ]
          }
        ],
        "request_field_docs": {
          "input_video_seconds": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
        },
        "public_description_md": "\n\n### 参考视频时长参数\n\n`input_video_seconds`\n\n可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。\n\n字段位于请求体顶层，与 model 同级。示例：实际提供 6 秒参考视频、要求输出 4 秒，input_video_seconds 传 0 时，先按 2 秒参考视频估算；最终仍以可信的 6 秒参考视频时长结算。图片、音频时长不计入本字段。\n\n```json\n{\n  \"input_video_seconds\": 0\n}\n```\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n```json\n{\n  \"model\": \"happywan-480p\",\n  \"input_video_seconds\": 6,\n  \"input\": {\n    \"prompt\": \"以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。\",\n    \"media\": [\n      {\n        \"type\": \"reference_image\",\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      {\n        \"type\": \"reference_video\",\n        \"url\": \"https://example.com/motion.mp4\"\n      },\n      {\n        \"type\": \"reference_audio\",\n        \"url\": \"https://example.com/rhythm.wav\"\n      }\n    ]\n  },\n  \"parameters\": {\n    \"resolution\": \"480P\",\n    \"ratio\": \"16:9\",\n    \"duration\": 4\n  }\n}\n```\n\n"
      }
    },
    {
      "id": "GET /api/v1/tasks/{task_id}",
      "method": "GET",
      "path": "/api/v1/tasks/{task_id}",
      "summary": "查询任务(HappyHorse与Wan)",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nHappyHorse 与 Wan 视频生成接口，公开路径遵循 DashScope 官方协议。\n\nHappyHorse 支持 `happyhorse-1.0`、`happyhorse-1.0-i2v`、`happyhorse-1.0-t2v`、`happyhorse-1.0-r2v`、`happyhorse-1.0-video-edit`；Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`。其中 `happyhorse-1.0` 是聚合模型，需要通过 `mode` 区分 `t2v`、`i2v`、`r2v`、`video_edit`。Wan 三个模型分别固定 720P、480P、1080P，支持 2～30 秒及最多 10 图、5 视频、5 音频参考。\n\n公开接口保持官方端点格式；渠道专用前缀仅用于网关请求特定上游渠道时内部拼接。客户端不需要显式传 `X-DashScope-Async`，由网关或官方渠道适配层处理。\n\n补充 HappyHorse 与 Wan 视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 DashScope 官方端点格式。\n\n支持模型：\nhappyhorse-1.0, happyhorse-1.0-t2v, happyhorse-1.0-i2v, happyhorse-1.0-r2v, happyhorse-1.0-video-edit, wan-3.0, wan-3.0-480p, wan-3.0-1080p\n\n统一请求字段：\n- `model` (string, 必填): HappyHorse 或 Wan 对外模型名。Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`；HappyHorse 聚合模型 `happyhorse-1.0` 需配合 `mode` 使用。\n- `mode` (string, 可选): 聚合模型模式，常见值为 `t2v`、`i2v`、`r2v`、`video_edit`。固定子模型可不传。\n- `input.prompt` (string, 必填): 视频生成或编辑提示词。\n- `input.media` (array[object], 可选): 多媒体输入。支持 `first_frame`、`last_frame`、`reference_image`、`reference_video`、`reference_audio`；Wan 最多支持 10 图、5 视频、5 音频。\n- `parameters.duration` (integer, 可选): 生成时长，单位秒。\n- `parameters.resolution` (string, 可选): 输出分辨率。Wan 三个模型分别固定 `720P`、`480P`、`1080P`；HappyHorse 常见值为 `720P`、`1080P`。\n- `parameters.ratio` (string, 可选): 输出宽高比，文生视频和参考生视频常用。\n- `parameters.watermark` (boolean, 可选): 是否添加水印。\n- `parameters.seed` (integer, 可选): 随机种子。\n\n常见模型/模式差异：\n- `HappyHorse 聚合模型`: 支持模型 happyhorse-1.0；聚合模型通过 mode 区分最终模型。\n- `HappyHorse 文生视频`: 支持模型 happyhorse-1.0-t2v；官方格式文生视频。\n- `HappyHorse 首帧图生视频`: 支持模型 happyhorse-1.0-i2v；官方格式首帧图生视频。\n- `HappyHorse 参考生视频`: 支持模型 happyhorse-1.0-r2v；官方格式多参考图生视频。\n- `HappyHorse 视频编辑`: 支持模型 happyhorse-1.0-video-edit；官方格式视频编辑。\n- `Wan 3.0 720P`: 支持模型 wan-3.0；Wan 3.0 官方格式多模态参考视频生成。\n- `Wan 3.0 480P`: 支持模型 wan-3.0-480p；固定 480P 的 Wan 3.0 官方格式调用。\n- `Wan 3.0 1080P`: 支持模型 wan-3.0-1080p；固定 1080P 的 Wan 3.0 官方格式调用。\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n",
      "tags": [
        "视频生成HappyHorse与Wan"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "task_id",
          "required": true,
          "schema": {
            "type": "string"
          },
          "description": "任务 ID，来自创建任务返回的 `id`。"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "HappyHorse 或 Wan 对外模型名。Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`；HappyHorse 聚合模型 `happyhorse-1.0` 需配合 `mode` 使用。"
        },
        {
          "name": "mode",
          "required": false,
          "type": "string",
          "description": "聚合模型模式，常见值为 `t2v`、`i2v`、`r2v`、`video_edit`。固定子模型可不传。"
        },
        {
          "name": "input.prompt",
          "required": true,
          "type": "string",
          "description": "视频生成或编辑提示词。"
        },
        {
          "name": "input.media",
          "required": false,
          "type": "array[object]",
          "description": "多媒体输入。支持 `first_frame`、`last_frame`、`reference_image`、`reference_video`、`reference_audio`；Wan 最多支持 10 图、5 视频、5 音频。"
        },
        {
          "name": "parameters.duration",
          "required": false,
          "type": "integer",
          "description": "生成时长，单位秒。"
        },
        {
          "name": "parameters.resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率。Wan 三个模型分别固定 `720P`、`480P`、`1080P`；HappyHorse 常见值为 `720P`、`1080P`。"
        },
        {
          "name": "parameters.ratio",
          "required": false,
          "type": "string",
          "description": "输出宽高比，文生视频和参考生视频常用。"
        },
        {
          "name": "parameters.watermark",
          "required": false,
          "type": "boolean",
          "description": "是否添加水印。"
        },
        {
          "name": "parameters.seed",
          "required": false,
          "type": "integer",
          "description": "随机种子。"
        }
      ],
      "supported_models": [
        "happyhorse-1.0",
        "happyhorse-1.0-t2v",
        "happyhorse-1.0-i2v",
        "happyhorse-1.0-r2v",
        "happyhorse-1.0-video-edit",
        "wan-3.0",
        "wan-3.0-480p",
        "wan-3.0-1080p",
        "happywan-480p",
        "happywan",
        "happywan-1080p"
      ],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "task_id": "sample_task_id"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "description": "补充 HappyHorse 与 Wan 视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 DashScope 官方端点格式。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "HappyHorse 或 Wan 对外模型名。Wan 支持 `wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p`；HappyHorse 聚合模型 `happyhorse-1.0` 需配合 `mode` 使用。"
          },
          {
            "name": "mode",
            "type": "string",
            "required": false,
            "description": "聚合模型模式，常见值为 `t2v`、`i2v`、`r2v`、`video_edit`。固定子模型可不传。"
          },
          {
            "name": "input.prompt",
            "type": "string",
            "required": true,
            "description": "视频生成或编辑提示词。"
          },
          {
            "name": "input.media",
            "type": "array[object]",
            "required": false,
            "description": "多媒体输入。支持 `first_frame`、`last_frame`、`reference_image`、`reference_video`、`reference_audio`；Wan 最多支持 10 图、5 视频、5 音频。"
          },
          {
            "name": "parameters.duration",
            "type": "integer",
            "required": false,
            "description": "生成时长，单位秒。"
          },
          {
            "name": "parameters.resolution",
            "type": "string",
            "required": false,
            "description": "输出分辨率。Wan 三个模型分别固定 `720P`、`480P`、`1080P`；HappyHorse 常见值为 `720P`、`1080P`。"
          },
          {
            "name": "parameters.ratio",
            "type": "string",
            "required": false,
            "description": "输出宽高比，文生视频和参考生视频常用。"
          },
          {
            "name": "parameters.watermark",
            "type": "boolean",
            "required": false,
            "description": "是否添加水印。"
          },
          {
            "name": "parameters.seed",
            "type": "integer",
            "required": false,
            "description": "随机种子。"
          }
        ],
        "response_field_docs": {
          "output.task_id": "创建任务返回的任务 ID，用于查询任务。",
          "output.task_status": "任务状态，常见值 `PENDING`、`RUNNING`、`SUCCEEDED`、`FAILED`。",
          "output.video_url": "任务成功后的生成视频 URL。",
          "usage.duration": "生成时长，单位秒。",
          "usage.SR": "输出分辨率档位。"
        },
        "dynamic_notes": [
          "公开接口使用官方 DashScope 路径：`/api/v1/services/aigc/video-generation/video-synthesis`。",
          "Wan 支持 2～30 秒生成；`wan-3.0`、`wan-3.0-480p`、`wan-3.0-1080p` 分别固定 720P、480P、1080P。",
          "渠道内部需要的上游专用前缀只在请求特定上游时拼接，不出现在公开文档路径中。",
          "客户端不需要显式传 `X-DashScope-Async`，网关侧或官方渠道适配层负责补齐异步头。"
        ],
        "presets": [
          {
            "key": "happyhorse_native_aggregate_t2v",
            "label": "HappyHorse 聚合模型",
            "description": "聚合模型通过 mode 区分最终模型。",
            "models": [
              "happyhorse-1.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0",
                  "mode": "t2v",
                  "input": {
                    "prompt": "A white horse running through a neon city street, cinematic"
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_t2v",
            "label": "HappyHorse 文生视频",
            "description": "官方格式文生视频。",
            "models": [
              "happyhorse-1.0-t2v"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-t2v",
                  "input": {
                    "prompt": "A white horse running through a neon city street, cinematic"
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_i2v",
            "label": "HappyHorse 首帧图生视频",
            "description": "官方格式首帧图生视频。",
            "models": [
              "happyhorse-1.0-i2v"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-i2v",
                  "input": {
                    "prompt": "The subject walks forward naturally",
                    "media": [
                      {
                        "type": "first_frame",
                        "url": "https://example.com/first-frame.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_r2v",
            "label": "HappyHorse 参考生视频",
            "description": "官方格式多参考图生视频。",
            "models": [
              "happyhorse-1.0-r2v"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-r2v",
                  "input": {
                    "prompt": "Keep the character and product consistent in a cinematic shot",
                    "media": [
                      {
                        "type": "reference_image",
                        "url": "https://example.com/ref-1.jpg"
                      },
                      {
                        "type": "reference_image",
                        "url": "https://example.com/ref-2.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 5
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_native_video_edit",
            "label": "HappyHorse 视频编辑",
            "description": "官方格式视频编辑。",
            "models": [
              "happyhorse-1.0-video-edit"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0-video-edit",
                  "input": {
                    "prompt": "Change the jacket to a striped sweater",
                    "media": [
                      {
                        "type": "video",
                        "url": "https://example.com/input.mp4"
                      },
                      {
                        "type": "reference_image",
                        "url": "https://example.com/reference.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P"
                  }
                }
              }
            ]
          },
          {
            "key": "wan_3_0_native",
            "label": "Wan 3.0 720P",
            "description": "Wan 3.0 官方格式多模态参考视频生成。",
            "models": [
              "wan-3.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0",
                  "input": {
                    "prompt": "Keep the character consistent across all references",
                    "media": [
                      {
                        "type": "reference_image",
                        "url": "https://example.com/reference.jpg"
                      },
                      {
                        "type": "reference_audio",
                        "url": "https://example.com/reference.mp3"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "16:9",
                    "duration": 10
                  }
                }
              }
            ]
          },
          {
            "key": "wan_3_0_480p_native",
            "label": "Wan 3.0 480P",
            "description": "固定 480P 的 Wan 3.0 官方格式调用。",
            "models": [
              "wan-3.0-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0-480p",
                  "input": {
                    "prompt": "Create a smooth transition",
                    "media": [
                      {
                        "type": "first_frame",
                        "url": "https://example.com/first.jpg"
                      },
                      {
                        "type": "last_frame",
                        "url": "https://example.com/last.jpg"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "480P",
                    "ratio": "16:9",
                    "duration": 10
                  }
                }
              }
            ]
          },
          {
            "key": "wan_3_0_1080p_native",
            "label": "Wan 3.0 1080P",
            "description": "固定 1080P 的 Wan 3.0 官方格式调用。",
            "models": [
              "wan-3.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0-1080p",
                  "input": {
                    "prompt": "Generate a cinematic reference video",
                    "media": [
                      {
                        "type": "reference_video",
                        "url": "https://example.com/reference.mp4"
                      }
                    ]
                  },
                  "parameters": {
                    "resolution": "1080P",
                    "ratio": "16:9",
                    "duration": 10
                  }
                }
              }
            ]
          }
        ],
        "public_description_md": "\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n"
      }
    },
    {
      "id": "POST /api/v3/contents/generations/tasks",
      "method": "POST",
      "path": "/api/v3/contents/generations/tasks",
      "summary": "创建视频（Seedance）",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\n用于创建视频生成任务，并通过任务 ID 查询状态与结果。\n\n创建任务核心字段：\n- `model`：必填，模型名称。\n- `prompt`：可选；不传时须在 `content` 中提供非空文本项。\n- `content`：可选，火山方舟 content 数组，混排文本、图片、视频、音频素材。\n- `function_mode`：可选，常用于全能参考等高级模式。\n\n兼容入参：\n\n以下字段主要用于历史客户端和旧协议适配。新接入请尽量采用本页“请求示例”中的标准格式：文本与参考素材使用 `content` 数组，生成配置使用顶层 `duration`、`ratio`、`resolution`、`fps` 等字段。\n\n- `mode`：`t2v / i2v / i2v_first_last / reference_images / reference_material`\n- `image_url / image_urls / input_reference`\n- `end_image_url / last_image_url`\n- `video_urls / audio_urls`\n- `seconds / duration`\n- `aspect_ratio / ratio / size`\n- `quality / resolution`\n- `fps`\n- `generate_audio / watermark`\n\n调用细节：\n- 当 `mode=reference_material` 或 `function_mode=omni_reference` 时，建议通过 `content` 传递文本与参考素材。\n- `content` 文本项写法为 `{ \"type\": \"text\", \"text\": \"测试文字\" }`。\n- `content` 图片、视频、音频素材项分别使用 `image_url`、`video_url`、`audio_url` 对象写法，例如 `{ \"type\": \"image_url\", \"image_url\": { \"url\": \"https://example.com/ref.png\" }, \"role\": \"reference_image\", \"name\": \"1\" }`。\n- `role` 可标识素材用途，`name` 可供提示词中按名称引用。\n- `ratio`、`duration`、`resolution`、`fps` 会影响最终生成配置。\n\nSeedance 2.5 图、视频、音频混合参考示例（素材 URL 为占位符，调用时请替换为实际可访问的链接）：\n\n```json\n{\n  \"model\": \"sd-2-5\",\n  \"ratio\": \"9:16\",\n  \"fps\": 24,\n  \"duration\": 10,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo1.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片1\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo2.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片2\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo3.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片3\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://video.mp4\"\n      },\n      \"role\": \"reference_video\",\n      \"name\": \"视频1\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://audio.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"音频1\"\n    }\n  ]\n}\n```\n\nGemini Omni 调用：\n- `gemini-omni` 也可通过本 Seedance 任务接口调用。\n- `mode=t2v` 用于文生视频，`mode=r2v` 用于参考图/参考素材生成，`mode=edit` 用于视频编辑。\n- 文本可放在 `prompt` 或 `content` 的 `text` 项；图片可放在 `image_url / image_urls / reference_images / input_reference / content`；视频可放在 `video_urls / content`。\n- 时长字段可用 `duration` 或 `seconds`，会自动匹配到 4 / 6 / 8 / 10 秒档。\n\nMiniMax / Hailuo 调用：\n- `minimax-h3` 可通过本任务接口调用，支持文生视频、图片参考和音频参考；文本可放在 `prompt` 或 `content` 文本项，素材可放在 `content`、`image_urls`、`audio_urls` 等字段。\n- `hailuo-2.3` 可通过本任务接口调用，需要首帧图片，建议在 `content` 中传 `role=first_frame` 的 `image_url` 项。\n- `minimax-h3` 常用 `duration=5~15`、`resolution=1440p`；`hailuo-2.3` 常用 `duration=6` 或 `10`、`resolution=768p`。\n\nKling 4.0 调用：`kling-4.0`（720p）与 `kling-4.0-1080p` 同时支持 Seedance `content/duration/resolution/ratio/mode` 格式、`contents/settings/options` 与 OpenAI 视频格式；两种统一视频入口可复用请求体。分辨率须与模型名一致。Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n### Magi-2 1080p\n\n`magi-2-1080p` 支持 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks` 两种格式，分别通过对应路径的 `GET /{task_id}` 查询。固定 1080p，生成时长 4～30 秒。支持 16:9、9:16、1:1、4:3、3:4、21:9；1:1 输出为 1440×1440。参考模式最多 10 张图片、5 段视频、5 段音频，共 20 份素材。每段视频和音频为 2～30 秒，所有视频累计不超过 30 秒，所有音频累计不超过 30 秒。图片上限 30 MB，视频 200 MB，音频 15 MB。首尾帧模式不能混入其他图片、视频或音频参考。提示词可用 `<<<image_1>>>`、`<<<video_1>>>`、`<<<audio_1>>>` 按各类素材输入顺序引用。当前不提供独立 sand.ai 官方格式入口。\n\n```json\n{\n  \"model\": \"magi-2-1080p\",\n  \"duration\": 4,\n  \"resolution\": \"1080p\",\n  \"ratio\": \"1:1\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      \"role\": \"reference_image\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/rotation.mp4\"\n      },\n      \"role\": \"reference_video\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      },\n      \"role\": \"reference_audio\"\n    }\n  ]\n}\n```\n\n查询结果关注字段：\n- `items[].status`\n- `items[].content.video_url` 或 `items[].video_url`\n- `items[].error`\n- `items[].progress`\n\nError fields: `error.code`, `error.message`.\n\n```json\n{\n  \"error\": {\n    \"code\": \"invalid_request_error\",\n    \"message\": \"requires at least one image in `images`\"\n  }\n}\n```\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n```json\n{\n  \"model\": \"happywan-480p\",\n  \"input_video_seconds\": 6,\n  \"duration\": 4,\n  \"resolution\": \"480p\",\n  \"ratio\": \"16:9\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      \"role\": \"reference_image\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/motion.mp4\"\n      },\n      \"role\": \"reference_video\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      },\n      \"role\": \"reference_audio\"\n    }\n  ]\n}\n```\n\n### 参考视频时长参数\n\n`input_video_seconds`\n\n可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。\n\n字段位于请求体顶层，与 model 同级。示例：实际提供 6 秒参考视频、要求输出 4 秒，input_video_seconds 传 0 时，先按 2 秒参考视频估算；最终仍以可信的 6 秒参考视频时长结算。图片、音频时长不计入本字段。\n\n```json\n{\n  \"input_video_seconds\": 0\n}\n```\n\n{/* december-models:start */}\n\n### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n`pixverse-v7-480p`, `pixverse-v7`, `pixverse-v7-1080p`, `pixverse-v7-2k`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16` · `3:2` · `2:3`\n\n```json\n{\n  \"model\": \"pixverse-v7-480p\",\n  \"duration\": 4,\n  \"input_video_seconds\": 3,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      }\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/motion.mp4\"\n      }\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      }\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。\n\n`kling-pre-4.5-480p`, `kling-pre-4.5-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks` · `POST /text-to-video/kling-pre-4.5` · `POST /image-to-video/kling-pre-4.5`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16`\n\n```json\n{\n  \"model\": \"kling-pre-4.5-480p\",\n  \"duration\": 4,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      }\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n{/* december-models:end */}\n\n{/* sd26:start */}\n\n### Seedance 2.6 / Flash\n\nSeedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。\n\n`sd-2-6`, `sd-2-6-1080p`, `sd-2-6-4k`, `sd-2-6-flash`, `sd-2-6-flash-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"sd-2-6-flash\",\n  \"duration\": 4,\n  \"resolution\": \"720p\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n{/* sd26:end */}\n\n{/* muse2:start */}\n\n### Muse Video 2\n\nMuse Video 2 固定 720p，输出为 5～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。\n\n`muse-video-2`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"muse-video-2\",\n  \"duration\": 5,\n  \"resolution\": \"720p\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n{/* muse2:end */}\n",
      "tags": [
        "视频生成Seedance格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "必填。模型名称。可传 Seedance、Kling 4.0、Vidu Q4、`gemini-omni`、`minimax-h3` 或 `hailuo-2.3` 对外模型。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "可选；标准 Seedance 请求可直接在 content 的非空 text 项中提供文本，或使用顶层 prompt。Kling 4.0 同样适用，无需 contents/settings/options。"
        },
        {
          "name": "content",
          "required": false,
          "type": "array",
          "description": "可选。火山方舟 content 数组，按顺序混排文本与素材项。文本项使用 `{ \"type\": \"text\", \"text\": \"...\" }`；图片、视频、音频项分别使用 `image_url`、`video_url`、`audio_url` 对象并在其中放 `url`，可配合 `role`（如 `reference_image`、`reference_video`、`reference_audio`）和 `name` 供文本引用。"
        },
        {
          "name": "contents",
          "required": false,
          "type": "array",
          "description": "Kling 4.0 旧信封兼容数组，标准 Seedance 请求无需提供；直接使用 content。"
        },
        {
          "name": "settings",
          "required": false,
          "type": "object",
          "description": "旧信封兼容设置；标准 Seedance 直接使用顶层 duration/resolution/ratio，无需提供。"
        },
        {
          "name": "options",
          "required": false,
          "type": "object",
          "description": "旧信封兼容字段；标准 Seedance 请求无需提供。"
        },
        {
          "name": "function_mode",
          "required": false,
          "type": "string",
          "description": "可选。高级功能模式，如 `omni_reference` 用于全能参考。"
        },
        {
          "name": "mode",
          "required": false,
          "type": "string",
          "description": "可选。兼容模式字段，如 `t2v`、`i2v`、`i2v_first_last`、`reference_images`、`reference_material`；`gemini-omni` 支持 `t2v`、`r2v`、`edit`。Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。"
        },
        {
          "name": "image_url",
          "required": false,
          "type": "string",
          "description": "可选。单张参考图 URL。"
        },
        {
          "name": "image_urls",
          "required": false,
          "type": "array",
          "description": "可选。多张参考图 URL 列表。"
        },
        {
          "name": "input_reference",
          "required": false,
          "type": "string",
          "description": "可选。兼容参考输入字段。"
        },
        {
          "name": "end_image_url",
          "required": false,
          "type": "string",
          "description": "可选。末帧参考图 URL。"
        },
        {
          "name": "last_image_url",
          "required": false,
          "type": "string",
          "description": "可选。末帧参考图 URL 别名。"
        },
        {
          "name": "video_urls",
          "required": false,
          "type": "array",
          "description": "可选。参考视频 URL 列表。"
        },
        {
          "name": "audio_urls",
          "required": false,
          "type": "array",
          "description": "可选。参考音频 URL 列表。"
        },
        {
          "name": "seconds",
          "required": false,
          "type": "",
          "description": "可选。视频时长，秒；与 `duration` 兼容。"
        },
        {
          "name": "duration",
          "required": false,
          "type": "",
          "description": "可选。视频时长，秒；与 `seconds` 兼容。"
        },
        {
          "name": "aspect_ratio",
          "required": false,
          "type": "string",
          "description": "可选。画幅比例，如 `16:9`。"
        },
        {
          "name": "ratio",
          "required": false,
          "type": "string",
          "description": "可选。画幅比例别名，如 `16:9`。"
        },
        {
          "name": "size",
          "required": false,
          "type": "string",
          "description": "可选。分辨率或尺寸兼容字段。"
        },
        {
          "name": "quality",
          "required": false,
          "type": "string",
          "description": "可选。生成质量配置。"
        },
        {
          "name": "resolution",
          "required": false,
          "type": "string",
          "description": "可选。输出分辨率。"
        },
        {
          "name": "fps",
          "required": false,
          "type": "number",
          "description": "可选。帧率。"
        },
        {
          "name": "generate_audio",
          "required": false,
          "type": "boolean",
          "description": "可选。是否生成音频。"
        },
        {
          "name": "watermark",
          "required": false,
          "type": "boolean",
          "description": "可选。是否添加水印。"
        },
        {
          "name": "input_video_seconds",
          "type": "number",
          "required": false,
          "description": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
        }
      ],
      "supported_models": [
        "kling-4.0",
        "kling-4.0-1080p",
        "vidu-q4",
        "vidu-q4-540p",
        "magi-2-1080p",
        "sd-2-5",
        "doubao-seedance-1-0-lite-i2v-250428",
        "doubao-seedance-1-0-lite-t2v-250428",
        "doubao-seedance-1-0-pro-250528",
        "doubao-seedance-1-0-pro-fast-251015",
        "doubao-seedance-1-5-pro-251215",
        "doubao-seedance-2-0-260128",
        "doubao-seedance-2-0-fast-260128",
        "sd-2-5-4k",
        "sd-2-5-flash",
        "sd-2-5-flash-480p",
        "minimax-h3",
        "hailuo-2.3",
        "wan-3.0-prime",
        "wan-3.0-prime-1080p",
        "happyhorse-1.1",
        "happyhorse-1.1-1080p",
        "gemini-omni",
        "happywan-480p",
        "happywan",
        "happywan-1080p",
        "pixverse-v7-480p",
        "pixverse-v7",
        "pixverse-v7-1080p",
        "pixverse-v7-2k",
        "kling-pre-4.5-480p",
        "kling-pre-4.5-1080p",
        "sd-2-6",
        "sd-2-6-1080p",
        "sd-2-6-4k",
        "sd-2-6-flash",
        "sd-2-6-flash-1080p",
        "muse-video-2"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "kling-4.0",
            "mode": "reference_material",
            "duration": 4,
            "resolution": "720p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                },
                "role": "reference_image"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "kling-4.0",
            "mode": "t2v",
            "duration": 4,
            "resolution": "720p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "kling-4.0",
            "mode": "i2v",
            "duration": 4,
            "resolution": "720p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/first-frame.jpg"
                },
                "role": "first_frame"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "kling-4.0",
            "mode": "i2v_first_last",
            "duration": 4,
            "resolution": "720p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/first-frame.jpg"
                },
                "role": "first_frame"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/last-frame.jpg"
                },
                "role": "last_frame"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "kling-4.0",
            "mode": "reference_images",
            "duration": 4,
            "resolution": "720p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                },
                "role": "reference_image"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "kling-4.0-1080p",
            "mode": "reference_material",
            "duration": 4,
            "resolution": "1080p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                },
                "role": "reference_image"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "kling-4.0-1080p",
            "mode": "t2v",
            "duration": 4,
            "resolution": "1080p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "kling-4.0-1080p",
            "mode": "i2v",
            "duration": 4,
            "resolution": "1080p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/first-frame.jpg"
                },
                "role": "first_frame"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "kling-4.0-1080p",
            "mode": "i2v_first_last",
            "duration": 4,
            "resolution": "1080p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/first-frame.jpg"
                },
                "role": "first_frame"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/last-frame.jpg"
                },
                "role": "last_frame"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "kling-4.0-1080p",
            "mode": "reference_images",
            "duration": 4,
            "resolution": "1080p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                },
                "role": "reference_image"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "kling-4.0",
            "mode": "reference_material",
            "contents": [
              {
                "type": "prompt",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "reference_image",
                "url": "https://example.com/product.jpg"
              },
              {
                "type": "reference_video",
                "url": "https://example.com/motion.mp4"
              }
            ],
            "settings": {
              "duration": 4,
              "resolution": "720p",
              "aspect_ratio": "16:9"
            },
            "options": {}
          }
        },
        {
          "__body": {
            "model": "kling-4.0",
            "mode": "reference_material",
            "duration": 4,
            "resolution": "720p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                },
                "role": "reference_image"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/reference.mp3"
                },
                "role": "reference_audio"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "kling-4.0-1080p",
            "mode": "reference_material",
            "contents": [
              {
                "type": "prompt",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "reference_image",
                "url": "https://example.com/product.jpg"
              },
              {
                "type": "reference_video",
                "url": "https://example.com/motion.mp4"
              }
            ],
            "settings": {
              "duration": 4,
              "resolution": "1080p",
              "aspect_ratio": "16:9"
            },
            "options": {}
          }
        },
        {
          "__body": {
            "model": "kling-4.0-1080p",
            "mode": "reference_material",
            "duration": 4,
            "resolution": "1080p",
            "content": [
              {
                "type": "text",
                "text": "A cinematic product shot with natural motion"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                },
                "role": "reference_image"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/reference.mp3"
                },
                "role": "reference_audio"
              }
            ],
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "vidu-q4",
            "duration": 3,
            "resolution": "720p",
            "mode": "reference_material",
            "content": [
              {
                "type": "text",
                "text": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/reference-1.jpg"
                },
                "role": "reference_image"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/reference-2.jpg"
                },
                "role": "reference_image"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/reference-1.mp3"
                },
                "role": "reference_audio"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/reference-2.mp3"
                },
                "role": "reference_audio"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "vidu-q4-540p",
            "duration": 3,
            "resolution": "540p",
            "mode": "reference_material",
            "content": [
              {
                "type": "text",
                "text": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/reference-1.jpg"
                },
                "role": "reference_image"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/reference-2.jpg"
                },
                "role": "reference_image"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/reference-1.mp3"
                },
                "role": "reference_audio"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/reference-2.mp3"
                },
                "role": "reference_audio"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "magi-2-1080p",
            "duration": 4,
            "resolution": "1080p",
            "ratio": "1:1",
            "content": [
              {
                "type": "text",
                "text": "以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/blocks.png"
                },
                "role": "reference_image"
              },
              {
                "type": "video_url",
                "video_url": {
                  "url": "https://example.com/rotation.mp4"
                },
                "role": "reference_video"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/rhythm.wav"
                },
                "role": "reference_audio"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "sd-2-5",
            "ratio": "9:16",
            "fps": 24,
            "duration": 10,
            "content": [
              {
                "type": "text",
                "text": "使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://demo1.png"
                },
                "role": "reference_image",
                "name": "图片1"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://demo2.png"
                },
                "role": "reference_image",
                "name": "图片2"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://demo3.png"
                },
                "role": "reference_image",
                "name": "图片3"
              },
              {
                "type": "video_url",
                "video_url": {
                  "url": "https://video.mp4"
                },
                "role": "reference_video",
                "name": "视频1"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://audio.mp3"
                },
                "role": "reference_audio",
                "name": "音频1"
              }
            ]
          }
        },
        {
          "__body": {
            "model": "doubao-seedance-1-0-lite-i2v-250428",
            "mode": "reference_material",
            "prompt": "测试文字",
            "content": [
              {
                "type": "text",
                "text": "测试文字"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/9979f1a754b3571d5e8bdcc397eedf53.png"
                },
                "role": "reference_image",
                "name": "1"
              },
              {
                "type": "video_url",
                "video_url": {
                  "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/1979f1a754b3571d5e8bdcc397eedf53.mp4"
                },
                "role": "reference_video",
                "name": "2"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/3979f1a754b3571d5e8bdcc397eedf53.mp3"
                },
                "role": "reference_audio",
                "name": "3"
              }
            ],
            "duration": 5,
            "size": "1280x720"
          }
        },
        {
          "__body": {
            "model": "minimax-h3",
            "prompt": "A cinematic product video with smooth camera motion",
            "content": [
              {
                "type": "text",
                "text": "Use the product image as reference and match the rhythm of the audio."
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                },
                "role": "reference_image",
                "name": "product"
              },
              {
                "type": "audio_url",
                "audio_url": {
                  "url": "https://example.com/music.mp3"
                },
                "role": "reference_audio",
                "name": "music"
              }
            ],
            "duration": 8,
            "resolution": "1440p",
            "ratio": "16:9",
            "generate_audio": true
          }
        },
        {
          "__body": {
            "model": "hailuo-2.3",
            "prompt": "The camera slowly pushes in, natural motion and cinematic lighting.",
            "content": [
              {
                "type": "text",
                "text": "The camera slowly pushes in, natural motion and cinematic lighting."
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/first-frame.jpg"
                },
                "role": "first_frame",
                "name": "first"
              }
            ],
            "duration": 10,
            "resolution": "768p",
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "wan-3.0-prime",
            "content": [
              {
                "type": "text",
                "text": "Gentle waves rolling onto a beach."
              }
            ],
            "duration": 5,
            "ratio": "16:9"
          }
        },
        {
          "__body": {
            "model": "gemini-omni",
            "mode": "t2v",
            "prompt": "A cinematic product video with smooth camera motion",
            "duration": 8,
            "size": "1280x720"
          }
        },
        {
          "__body": {
            "model": "gemini-omni",
            "mode": "r2v",
            "content": [
              {
                "type": "text",
                "text": "Keep the product consistent and create a short ad video"
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/product.jpg"
                }
              }
            ],
            "duration": 8,
            "size": "1280x720"
          }
        },
        {
          "__body": {
            "model": "gemini-omni",
            "mode": "edit",
            "content": [
              {
                "type": "text",
                "text": "Change the outfit color while keeping the motion natural"
              },
              {
                "type": "video_url",
                "video_url": {
                  "url": "https://example.com/input.mp4"
                }
              },
              {
                "type": "image_url",
                "image_url": {
                  "url": "https://example.com/style.jpg"
                }
              }
            ],
            "duration": 8,
            "size": "1280x720"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "public_description_md": "用于创建视频生成任务，并通过任务 ID 查询状态与结果。\n\n创建任务核心字段：\n- `model`：必填，模型名称。\n- `prompt`：可选；不传时须在 `content` 中提供非空文本项。\n- `content`：可选，火山方舟 content 数组，混排文本、图片、视频、音频素材。\n- `function_mode`：可选，常用于全能参考等高级模式。\n\n兼容入参：\n\n以下字段主要用于历史客户端和旧协议适配。新接入请尽量采用本页“请求示例”中的标准格式：文本与参考素材使用 `content` 数组，生成配置使用顶层 `duration`、`ratio`、`resolution`、`fps` 等字段。\n\n- `mode`：`t2v / i2v / i2v_first_last / reference_images / reference_material`\n- `image_url / image_urls / input_reference`\n- `end_image_url / last_image_url`\n- `video_urls / audio_urls`\n- `seconds / duration`\n- `aspect_ratio / ratio / size`\n- `quality / resolution`\n- `fps`\n- `generate_audio / watermark`\n\n调用细节：\n- 当 `mode=reference_material` 或 `function_mode=omni_reference` 时，建议通过 `content` 传递文本与参考素材。\n- `content` 文本项写法为 `{ \"type\": \"text\", \"text\": \"测试文字\" }`。\n- `content` 图片、视频、音频素材项分别使用 `image_url`、`video_url`、`audio_url` 对象写法，例如 `{ \"type\": \"image_url\", \"image_url\": { \"url\": \"https://example.com/ref.png\" }, \"role\": \"reference_image\", \"name\": \"1\" }`。\n- `role` 可标识素材用途，`name` 可供提示词中按名称引用。\n- `ratio`、`duration`、`resolution`、`fps` 会影响最终生成配置。\n\nSeedance 2.5 图、视频、音频混合参考示例（素材 URL 为占位符，调用时请替换为实际可访问的链接）：\n\n```json\n{\n  \"model\": \"sd-2-5\",\n  \"ratio\": \"9:16\",\n  \"fps\": 24,\n  \"duration\": 10,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo1.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片1\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo2.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片2\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo3.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片3\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://video.mp4\"\n      },\n      \"role\": \"reference_video\",\n      \"name\": \"视频1\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://audio.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"音频1\"\n    }\n  ]\n}\n```\n\nGemini Omni 调用：\n- `gemini-omni` 也可通过本 Seedance 任务接口调用。\n- `mode=t2v` 用于文生视频，`mode=r2v` 用于参考图/参考素材生成，`mode=edit` 用于视频编辑。\n- 文本可放在 `prompt` 或 `content` 的 `text` 项；图片可放在 `image_url / image_urls / reference_images / input_reference / content`；视频可放在 `video_urls / content`。\n- 时长字段可用 `duration` 或 `seconds`，会自动匹配到 4 / 6 / 8 / 10 秒档。\n\nMiniMax / Hailuo 调用：\n- `minimax-h3` 可通过本任务接口调用，支持文生视频、图片参考和音频参考；文本可放在 `prompt` 或 `content` 文本项，素材可放在 `content`、`image_urls`、`audio_urls` 等字段。\n- `hailuo-2.3` 可通过本任务接口调用，需要首帧图片，建议在 `content` 中传 `role=first_frame` 的 `image_url` 项。\n- `minimax-h3` 常用 `duration=5~15`、`resolution=1440p`；`hailuo-2.3` 常用 `duration=6` 或 `10`、`resolution=768p`。\n\nKling 4.0 调用：`kling-4.0`（720p）与 `kling-4.0-1080p` 同时支持 Seedance `content/duration/resolution/ratio/mode` 格式、`contents/settings/options` 与 OpenAI 视频格式；两种统一视频入口可复用请求体。分辨率须与模型名一致。Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n### Magi-2 1080p\n\n`magi-2-1080p` 支持 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks` 两种格式，分别通过对应路径的 `GET /{task_id}` 查询。固定 1080p，生成时长 4～30 秒。支持 16:9、9:16、1:1、4:3、3:4、21:9；1:1 输出为 1440×1440。参考模式最多 10 张图片、5 段视频、5 段音频，共 20 份素材。每段视频和音频为 2～30 秒，所有视频累计不超过 30 秒，所有音频累计不超过 30 秒。图片上限 30 MB，视频 200 MB，音频 15 MB。首尾帧模式不能混入其他图片、视频或音频参考。提示词可用 `<<<image_1>>>`、`<<<video_1>>>`、`<<<audio_1>>>` 按各类素材输入顺序引用。当前不提供独立 sand.ai 官方格式入口。\n\n```json\n{\n  \"model\": \"magi-2-1080p\",\n  \"duration\": 4,\n  \"resolution\": \"1080p\",\n  \"ratio\": \"1:1\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      \"role\": \"reference_image\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/rotation.mp4\"\n      },\n      \"role\": \"reference_video\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      },\n      \"role\": \"reference_audio\"\n    }\n  ]\n}\n```\n\n查询结果关注字段：\n- `items[].status`\n- `items[].content.video_url` 或 `items[].video_url`\n- `items[].error`\n- `items[].progress`\n\nError fields: `error.code`, `error.message`.\n\n```json\n{\n  \"error\": {\n    \"code\": \"invalid_request_error\",\n    \"message\": \"requires at least one image in `images`\"\n  }\n}\n```\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n```json\n{\n  \"model\": \"happywan-480p\",\n  \"input_video_seconds\": 6,\n  \"duration\": 4,\n  \"resolution\": \"480p\",\n  \"ratio\": \"16:9\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      \"role\": \"reference_image\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/motion.mp4\"\n      },\n      \"role\": \"reference_video\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      },\n      \"role\": \"reference_audio\"\n    }\n  ]\n}\n```\n\n### 参考视频时长参数\n\n`input_video_seconds`\n\n可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。\n\n字段位于请求体顶层，与 model 同级。示例：实际提供 6 秒参考视频、要求输出 4 秒，input_video_seconds 传 0 时，先按 2 秒参考视频估算；最终仍以可信的 6 秒参考视频时长结算。图片、音频时长不计入本字段。\n\n```json\n{\n  \"input_video_seconds\": 0\n}\n```\n\n{/* december-models:start */}\n\n### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n`pixverse-v7-480p`, `pixverse-v7`, `pixverse-v7-1080p`, `pixverse-v7-2k`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16` · `3:2` · `2:3`\n\n```json\n{\n  \"model\": \"pixverse-v7-480p\",\n  \"duration\": 4,\n  \"input_video_seconds\": 3,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      }\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/motion.mp4\"\n      }\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      }\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。\n\n`kling-pre-4.5-480p`, `kling-pre-4.5-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks` · `POST /text-to-video/kling-pre-4.5` · `POST /image-to-video/kling-pre-4.5`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16`\n\n```json\n{\n  \"model\": \"kling-pre-4.5-480p\",\n  \"duration\": 4,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      }\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n{/* december-models:end */}\n\n{/* sd26:start */}\n\n### Seedance 2.6 / Flash\n\nSeedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。\n\n`sd-2-6`, `sd-2-6-1080p`, `sd-2-6-4k`, `sd-2-6-flash`, `sd-2-6-flash-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"sd-2-6-flash\",\n  \"duration\": 4,\n  \"resolution\": \"720p\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n{/* sd26:end */}\n\n{/* muse2:start */}\n\n### Muse Video 2\n\nMuse Video 2 固定 720p，输出为 5～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。\n\n`muse-video-2`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"muse-video-2\",\n  \"duration\": 5,\n  \"resolution\": \"720p\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"彩色积木在柔和光线下缓慢旋转\"\n    }\n  ],\n  \"ratio\": \"16:9\"\n}\n```\n\n{/* muse2:end */}\n",
        "request_field_docs": {
          "model": "必填。模型名称。可传 Seedance、Kling 4.0、Vidu Q4、`gemini-omni`、`minimax-h3` 或 `hailuo-2.3` 对外模型。",
          "prompt": "可选；标准 Seedance 请求可直接在 content 的非空 text 项中提供文本，或使用顶层 prompt。Kling 4.0 同样适用，无需 contents/settings/options。",
          "content": "可选。火山方舟 content 数组，按顺序混排文本与素材项。文本项使用 `{ \"type\": \"text\", \"text\": \"...\" }`；图片、视频、音频项分别使用 `image_url`、`video_url`、`audio_url` 对象并在其中放 `url`，可配合 `role`（如 `reference_image`、`reference_video`、`reference_audio`）和 `name` 供文本引用。",
          "contents": "Kling 4.0 旧信封兼容数组，标准 Seedance 请求无需提供；直接使用 content。",
          "settings": "旧信封兼容设置；标准 Seedance 直接使用顶层 duration/resolution/ratio，无需提供。",
          "options": "旧信封兼容字段；标准 Seedance 请求无需提供。",
          "function_mode": "可选。高级功能模式，如 `omni_reference` 用于全能参考。",
          "mode": "可选。兼容模式字段，如 `t2v`、`i2v`、`i2v_first_last`、`reference_images`、`reference_material`；`gemini-omni` 支持 `t2v`、`r2v`、`edit`。Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。",
          "image_url": "可选。单张参考图 URL。",
          "image_urls": "可选。多张参考图 URL 列表。",
          "input_reference": "可选。兼容参考输入字段。",
          "end_image_url": "可选。末帧参考图 URL。",
          "last_image_url": "可选。末帧参考图 URL 别名。",
          "video_urls": "可选。参考视频 URL 列表。",
          "audio_urls": "可选。参考音频 URL 列表。",
          "seconds": "可选。视频时长，秒；与 `duration` 兼容。",
          "duration": "可选。视频时长，秒；与 `seconds` 兼容。",
          "aspect_ratio": "可选。画幅比例，如 `16:9`。",
          "ratio": "可选。画幅比例别名，如 `16:9`。",
          "size": "可选。分辨率或尺寸兼容字段。",
          "quality": "可选。生成质量配置。",
          "resolution": "可选。输出分辨率。",
          "fps": "可选。帧率。",
          "generate_audio": "可选。是否生成音频。",
          "watermark": "可选。是否添加水印。",
          "input_video_seconds": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
        },
        "response_field_docs": {
          "id": "任务 ID。",
          "status": "任务状态。",
          "created_at": "创建时间（Unix 秒）。",
          "items[].id": "任务 ID。",
          "items[].status": "任务状态，常见为 `queued`、`running`、`succeeded`、`failed`。",
          "items[].content.video_url": "视频结果地址。",
          "items[].video_url": "视频结果地址。",
          "items[].error": "失败时的错误信息。",
          "items[].progress": "任务进度。"
        },
        "status_enums": [
          "queued",
          "running",
          "succeeded",
          "failed"
        ],
        "error_description_md": "Error fields: `error.code`, `error.message`.\n\n```json\n{\n  \"error\": {\n    \"code\": \"invalid_request_error\",\n    \"message\": \"requires at least one image in `images`\"\n  }\n}\n```",
        "presets": [
          {
            "key": "kling_4_seedance_reference_material",
            "label": "Kling 4.0 720p Seedance · 默认素材参考",
            "description": "Seedance content 格式，mode=reference_material。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_t2v",
            "label": "Kling 4.0 720p Seedance · 纯文本",
            "description": "Seedance content 格式，mode=t2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "t2v",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v",
            "label": "Kling 4.0 720p Seedance · 首帧图生",
            "description": "Seedance content 格式，mode=i2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "i2v",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_first_last",
            "label": "Kling 4.0 720p Seedance · 首尾帧",
            "description": "Seedance content 格式，mode=i2v_first_last。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "i2v_first_last",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/last-frame.jpg"
                      },
                      "role": "last_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_images",
            "label": "Kling 4.0 720p Seedance · 参考图片",
            "description": "Seedance content 格式，mode=reference_images。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_images",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_material_1080p",
            "label": "Kling 4.0 1080p Seedance · 默认素材参考",
            "description": "Seedance content 格式，mode=reference_material。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_t2v_1080p",
            "label": "Kling 4.0 1080p Seedance · 纯文本",
            "description": "Seedance content 格式，mode=t2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "t2v",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_1080p",
            "label": "Kling 4.0 1080p Seedance · 首帧图生",
            "description": "Seedance content 格式，mode=i2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "i2v",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_first_last_1080p",
            "label": "Kling 4.0 1080p Seedance · 首尾帧",
            "description": "Seedance content 格式，mode=i2v_first_last。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "i2v_first_last",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/last-frame.jpg"
                      },
                      "role": "last_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_images_1080p",
            "label": "Kling 4.0 1080p Seedance · 参考图片",
            "description": "Seedance content 格式，mode=reference_images。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_images",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_ark_contents",
            "label": "Kling 4.0 720p 参考生成（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "reference_image",
                      "url": "https://example.com/product.jpg"
                    },
                    {
                      "type": "reference_video",
                      "url": "https://example.com/motion.mp4"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "720p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference_audio",
            "label": "Kling 4.0 720p 全能参考音频 URL",
            "description": "全能参考音频 URL 示例；需选择支持音频素材的路由，并替换图片/音频 URL。此案例不会与默认案例同时提交。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_ark_contents_1080p",
            "label": "Kling 4.0 1080p 参考生成（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "reference_image",
                      "url": "https://example.com/product.jpg"
                    },
                    {
                      "type": "reference_video",
                      "url": "https://example.com/motion.mp4"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "1080p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference_audio_1080p",
            "label": "Kling 4.0 1080p 全能参考音频 URL",
            "description": "全能参考音频 URL 示例；需选择支持音频素材的路由，并替换图片/音频 URL。此案例不会与默认案例同时提交。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_q4_seedance_720p_reference",
            "label": "Vidu Q4 720p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4",
                  "duration": 3,
                  "resolution": "720p",
                  "mode": "reference_material",
                  "content": [
                    {
                      "type": "text",
                      "text": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-1.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-2.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-1.mp3"
                      },
                      "role": "reference_audio"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-2.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "vidu_q4_seedance_540p_reference",
            "label": "Vidu Q4 540p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4-540p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4-540p",
                  "duration": 3,
                  "resolution": "540p",
                  "mode": "reference_material",
                  "content": [
                    {
                      "type": "text",
                      "text": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-1.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-2.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-1.mp3"
                      },
                      "role": "reference_audio"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-2.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "magi_2_1080p_seedance",
            "label": "Magi-2 1080p 图/视频/音频参考",
            "description": "4 秒混合参考示例，调用前替换为实际可访问的素材链接。",
            "models": [
              "magi-2-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "magi-2-1080p",
                  "duration": 4,
                  "resolution": "1080p",
                  "ratio": "1:1",
                  "content": [
                    {
                      "type": "text",
                      "text": "以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/rotation.mp4"
                      },
                      "role": "reference_video"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "seedance_sd25_mixed_content",
            "label": "Seedance 2.5 图/视频/音频混合参考",
            "description": "使用三个命名参考图、一个参考视频和一个参考音频创建 10 秒视频；调用前替换示例素材 URL。",
            "models": [
              "sd-2-5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-5",
                  "ratio": "9:16",
                  "fps": 24,
                  "duration": 10,
                  "content": [
                    {
                      "type": "text",
                      "text": "使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://demo1.png"
                      },
                      "role": "reference_image",
                      "name": "图片1"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://demo2.png"
                      },
                      "role": "reference_image",
                      "name": "图片2"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://demo3.png"
                      },
                      "role": "reference_image",
                      "name": "图片3"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://video.mp4"
                      },
                      "role": "reference_video",
                      "name": "视频1"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://audio.mp3"
                      },
                      "role": "reference_audio",
                      "name": "音频1"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "seedance_tasks_reference_material",
            "label": "Seedance content 任务",
            "description": "Seedance 任务接口 content[] 参考素材模式。",
            "models": [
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
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedance-1-0-lite-i2v-250428",
                  "mode": "reference_material",
                  "prompt": "测试文字",
                  "content": [
                    {
                      "type": "text",
                      "text": "测试文字"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/9979f1a754b3571d5e8bdcc397eedf53.png"
                      },
                      "role": "reference_image",
                      "name": "1"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/1979f1a754b3571d5e8bdcc397eedf53.mp4"
                      },
                      "role": "reference_video",
                      "name": "2"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/3979f1a754b3571d5e8bdcc397eedf53.mp3"
                      },
                      "role": "reference_audio",
                      "name": "3"
                    }
                  ],
                  "duration": 5,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "minimax_h3_tasks_content",
            "label": "MiniMax H3 content 任务",
            "description": "通过任务接口调用 minimax-h3，content[] 可混排文本、图片和音频参考素材。",
            "models": [
              "minimax-h3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "minimax-h3",
                  "prompt": "A cinematic product video with smooth camera motion",
                  "content": [
                    {
                      "type": "text",
                      "text": "Use the product image as reference and match the rhythm of the audio."
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image",
                      "name": "product"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/music.mp3"
                      },
                      "role": "reference_audio",
                      "name": "music"
                    }
                  ],
                  "duration": 8,
                  "resolution": "1440p",
                  "ratio": "16:9",
                  "generate_audio": true
                }
              }
            ]
          },
          {
            "key": "hailuo_2_3_tasks_first_frame",
            "label": "Hailuo 2.3 首帧图生视频",
            "description": "通过任务接口调用 hailuo-2.3，使用 content[] 传首帧图片。",
            "models": [
              "hailuo-2.3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "hailuo-2.3",
                  "prompt": "The camera slowly pushes in, natural motion and cinematic lighting.",
                  "content": [
                    {
                      "type": "text",
                      "text": "The camera slowly pushes in, natural motion and cinematic lighting."
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame",
                      "name": "first"
                    }
                  ],
                  "duration": 10,
                  "resolution": "768p",
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "canvas_ark_tier",
            "label": "固定分辨率视频任务",
            "description": "固定分辨率视频任务",
            "models": [
              "wan-3.0-prime",
              "wan-3.0-prime-1080p",
              "happyhorse-1.1",
              "happyhorse-1.1-1080p",
              "sd-2-5-4k",
              "sd-2-5-flash",
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0-prime",
                  "content": [
                    {
                      "type": "text",
                      "text": "Gentle waves rolling onto a beach."
                    }
                  ],
                  "duration": 5,
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_seedance_t2v",
            "label": "Gemini Omni t2v",
            "description": "通过 Seedance 任务接口调用 Gemini Omni 文生视频。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "t2v",
                  "prompt": "A cinematic product video with smooth camera motion",
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_seedance_r2v",
            "label": "Gemini Omni r2v",
            "description": "通过 Seedance 任务接口调用 Gemini Omni 参考图生成。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "r2v",
                  "content": [
                    {
                      "type": "text",
                      "text": "Keep the product consistent and create a short ad video"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      }
                    }
                  ],
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_seedance_edit",
            "label": "Gemini Omni edit",
            "description": "通过 Seedance 任务接口调用 Gemini Omni 视频编辑。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "edit",
                  "content": [
                    {
                      "type": "text",
                      "text": "Change the outfit color while keeping the motion natural"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/input.mp4"
                      }
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/style.jpg"
                      }
                    }
                  ],
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "happywan_480p_seedance",
            "label": "HappyWan 480p 图片、视频、音频参考",
            "description": "固定 480p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan-480p",
                  "input_video_seconds": 6,
                  "duration": 4,
                  "resolution": "480p",
                  "ratio": "16:9",
                  "content": [
                    {
                      "type": "text",
                      "text": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/motion.mp4"
                      },
                      "role": "reference_video"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "happywan_720p_seedance",
            "label": "HappyWan 720p 图片、视频、音频参考",
            "description": "固定 720p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan",
                  "input_video_seconds": 6,
                  "duration": 4,
                  "resolution": "720p",
                  "ratio": "16:9",
                  "content": [
                    {
                      "type": "text",
                      "text": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/motion.mp4"
                      },
                      "role": "reference_video"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "happywan_1080p_seedance",
            "label": "HappyWan 1080p 图片、视频、音频参考",
            "description": "固定 1080p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan-1080p",
                  "input_video_seconds": 6,
                  "duration": 4,
                  "resolution": "1080p",
                  "ratio": "16:9",
                  "content": [
                    {
                      "type": "text",
                      "text": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/motion.mp4"
                      },
                      "role": "reference_video"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7_480p",
            "label": "pixverse-v7-480p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7-480p",
                  "duration": 4,
                  "input_video_seconds": 3,
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      }
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/motion.mp4"
                      }
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      }
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7",
            "label": "pixverse-v7",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7",
                  "duration": 4,
                  "input_video_seconds": 3,
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      }
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/motion.mp4"
                      }
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      }
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7_1080p",
            "label": "pixverse-v7-1080p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7-1080p",
                  "duration": 4,
                  "input_video_seconds": 3,
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      }
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/motion.mp4"
                      }
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      }
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7_2k",
            "label": "pixverse-v7-2k",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7-2k"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7-2k",
                  "duration": 4,
                  "input_video_seconds": 3,
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      }
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/motion.mp4"
                      }
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      }
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "december_kling_pre_4_5_480p",
            "label": "kling-pre-4.5-480p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "kling-pre-4.5-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-pre-4.5-480p",
                  "duration": 4,
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      }
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "december_kling_pre_4_5_1080p",
            "label": "kling-pre-4.5-1080p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "kling-pre-4.5-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-pre-4.5-1080p",
                  "duration": 4,
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      }
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6",
            "label": "sd-2-6",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_1080p",
            "label": "sd-2-6-1080p",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-1080p",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_4k",
            "label": "sd-2-6-4k",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-4k"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-4k",
                  "duration": 4,
                  "resolution": "4k",
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_flash",
            "label": "sd-2-6-flash",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-flash"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-flash",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_flash_1080p",
            "label": "sd-2-6-flash-1080p",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-flash-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-flash-1080p",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "muse2_muse_video_2",
            "label": "muse-video-2",
            "description": "Muse Video 2 固定 720p，输出为 5～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。",
            "models": [
              "muse-video-2"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "muse-video-2",
                  "duration": 5,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "彩色积木在柔和光线下缓慢旋转"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          }
        ],
        "replace_description": true,
        "base_request_fields": [
          {
            "name": "input_video_seconds",
            "type": "number",
            "required": false,
            "description": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
          }
        ]
      }
    },
    {
      "id": "GET /api/v3/contents/generations/tasks/{task_id}",
      "method": "GET",
      "path": "/api/v3/contents/generations/tasks/{task_id}",
      "summary": "查询任务（Seedance）",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\n用于创建视频生成任务，并通过任务 ID 查询状态与结果。\n\n创建任务核心字段：\n- `model`：必填，模型名称。\n- `prompt`：可选；不传时须在 `content` 中提供非空文本项。\n- `content`：可选，火山方舟 content 数组，混排文本、图片、视频、音频素材。\n- `function_mode`：可选，常用于全能参考等高级模式。\n\n兼容入参：\n\n以下字段主要用于历史客户端和旧协议适配。新接入请尽量采用本页“请求示例”中的标准格式：文本与参考素材使用 `content` 数组，生成配置使用顶层 `duration`、`ratio`、`resolution`、`fps` 等字段。\n\n- `mode`：`t2v / i2v / i2v_first_last / reference_images / reference_material`\n- `image_url / image_urls / input_reference`\n- `end_image_url / last_image_url`\n- `video_urls / audio_urls`\n- `seconds / duration`\n- `aspect_ratio / ratio / size`\n- `quality / resolution`\n- `fps`\n- `generate_audio / watermark`\n\n调用细节：\n- 当 `mode=reference_material` 或 `function_mode=omni_reference` 时，建议通过 `content` 传递文本与参考素材。\n- `content` 文本项写法为 `{ \"type\": \"text\", \"text\": \"测试文字\" }`。\n- `content` 图片、视频、音频素材项分别使用 `image_url`、`video_url`、`audio_url` 对象写法，例如 `{ \"type\": \"image_url\", \"image_url\": { \"url\": \"https://example.com/ref.png\" }, \"role\": \"reference_image\", \"name\": \"1\" }`。\n- `role` 可标识素材用途，`name` 可供提示词中按名称引用。\n- `ratio`、`duration`、`resolution`、`fps` 会影响最终生成配置。\n\nSeedance 2.5 图、视频、音频混合参考示例（素材 URL 为占位符，调用时请替换为实际可访问的链接）：\n\n```json\n{\n  \"model\": \"sd-2-5\",\n  \"ratio\": \"9:16\",\n  \"fps\": 24,\n  \"duration\": 10,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo1.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片1\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo2.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片2\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo3.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片3\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://video.mp4\"\n      },\n      \"role\": \"reference_video\",\n      \"name\": \"视频1\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://audio.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"音频1\"\n    }\n  ]\n}\n```\n\nGemini Omni 调用：\n- `gemini-omni` 也可通过本 Seedance 任务接口调用。\n- `mode=t2v` 用于文生视频，`mode=r2v` 用于参考图/参考素材生成，`mode=edit` 用于视频编辑。\n- 文本可放在 `prompt` 或 `content` 的 `text` 项；图片可放在 `image_url / image_urls / reference_images / input_reference / content`；视频可放在 `video_urls / content`。\n- 时长字段可用 `duration` 或 `seconds`，会自动匹配到 4 / 6 / 8 / 10 秒档。\n\nMiniMax / Hailuo 调用：\n- `minimax-h3` 可通过本任务接口调用，支持文生视频、图片参考和音频参考；文本可放在 `prompt` 或 `content` 文本项，素材可放在 `content`、`image_urls`、`audio_urls` 等字段。\n- `hailuo-2.3` 可通过本任务接口调用，需要首帧图片，建议在 `content` 中传 `role=first_frame` 的 `image_url` 项。\n- `minimax-h3` 常用 `duration=5~15`、`resolution=1440p`；`hailuo-2.3` 常用 `duration=6` 或 `10`、`resolution=768p`。\n\nKling 4.0 调用：`kling-4.0`（720p）与 `kling-4.0-1080p` 同时支持 Seedance `content/duration/resolution/ratio/mode` 格式、`contents/settings/options` 与 OpenAI 视频格式；两种统一视频入口可复用请求体。分辨率须与模型名一致。Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n### Magi-2 1080p\n\n`magi-2-1080p` 支持 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks` 两种格式，分别通过对应路径的 `GET /{task_id}` 查询。固定 1080p，生成时长 4～30 秒。支持 16:9、9:16、1:1、4:3、3:4、21:9；1:1 输出为 1440×1440。参考模式最多 10 张图片、5 段视频、5 段音频，共 20 份素材。每段视频和音频为 2～30 秒，所有视频累计不超过 30 秒，所有音频累计不超过 30 秒。图片上限 30 MB，视频 200 MB，音频 15 MB。首尾帧模式不能混入其他图片、视频或音频参考。提示词可用 `<<<image_1>>>`、`<<<video_1>>>`、`<<<audio_1>>>` 按各类素材输入顺序引用。当前不提供独立 sand.ai 官方格式入口。\n\n```json\n{\n  \"model\": \"magi-2-1080p\",\n  \"duration\": 4,\n  \"resolution\": \"1080p\",\n  \"ratio\": \"1:1\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      \"role\": \"reference_image\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/rotation.mp4\"\n      },\n      \"role\": \"reference_video\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      },\n      \"role\": \"reference_audio\"\n    }\n  ]\n}\n```\n\n查询结果关注字段：\n- `items[].status`\n- `items[].content.video_url` 或 `items[].video_url`\n- `items[].error`\n- `items[].progress`\n\nError fields: `error.code`, `error.message`.\n\n```json\n{\n  \"error\": {\n    \"code\": \"invalid_request_error\",\n    \"message\": \"requires at least one image in `images`\"\n  }\n}\n```",
      "tags": [
        "视频生成Seedance格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "task_id",
          "required": true,
          "schema": {
            "type": "string"
          },
          "description": "Task ID"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [],
      "supported_models": [
        "kling-4.0",
        "kling-4.0-1080p",
        "vidu-q4",
        "vidu-q4-540p",
        "magi-2-1080p",
        "sd-2-5",
        "doubao-seedance-1-0-lite-i2v-250428",
        "doubao-seedance-1-0-lite-t2v-250428",
        "doubao-seedance-1-0-pro-250528",
        "doubao-seedance-1-0-pro-fast-251015",
        "doubao-seedance-1-5-pro-251215",
        "doubao-seedance-2-0-260128",
        "doubao-seedance-2-0-fast-260128",
        "sd-2-5-4k",
        "sd-2-5-flash",
        "sd-2-5-flash-480p",
        "minimax-h3",
        "hailuo-2.3",
        "wan-3.0-prime",
        "wan-3.0-prime-1080p",
        "happyhorse-1.1",
        "happyhorse-1.1-1080p",
        "gemini-omni"
      ],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "task_id": "sample_task_id"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "public_description_md": "用于创建视频生成任务，并通过任务 ID 查询状态与结果。\n\n创建任务核心字段：\n- `model`：必填，模型名称。\n- `prompt`：可选；不传时须在 `content` 中提供非空文本项。\n- `content`：可选，火山方舟 content 数组，混排文本、图片、视频、音频素材。\n- `function_mode`：可选，常用于全能参考等高级模式。\n\n兼容入参：\n\n以下字段主要用于历史客户端和旧协议适配。新接入请尽量采用本页“请求示例”中的标准格式：文本与参考素材使用 `content` 数组，生成配置使用顶层 `duration`、`ratio`、`resolution`、`fps` 等字段。\n\n- `mode`：`t2v / i2v / i2v_first_last / reference_images / reference_material`\n- `image_url / image_urls / input_reference`\n- `end_image_url / last_image_url`\n- `video_urls / audio_urls`\n- `seconds / duration`\n- `aspect_ratio / ratio / size`\n- `quality / resolution`\n- `fps`\n- `generate_audio / watermark`\n\n调用细节：\n- 当 `mode=reference_material` 或 `function_mode=omni_reference` 时，建议通过 `content` 传递文本与参考素材。\n- `content` 文本项写法为 `{ \"type\": \"text\", \"text\": \"测试文字\" }`。\n- `content` 图片、视频、音频素材项分别使用 `image_url`、`video_url`、`audio_url` 对象写法，例如 `{ \"type\": \"image_url\", \"image_url\": { \"url\": \"https://example.com/ref.png\" }, \"role\": \"reference_image\", \"name\": \"1\" }`。\n- `role` 可标识素材用途，`name` 可供提示词中按名称引用。\n- `ratio`、`duration`、`resolution`、`fps` 会影响最终生成配置。\n\nSeedance 2.5 图、视频、音频混合参考示例（素材 URL 为占位符，调用时请替换为实际可访问的链接）：\n\n```json\n{\n  \"model\": \"sd-2-5\",\n  \"ratio\": \"9:16\",\n  \"fps\": 24,\n  \"duration\": 10,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo1.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片1\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo2.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片2\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://demo3.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"图片3\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://video.mp4\"\n      },\n      \"role\": \"reference_video\",\n      \"name\": \"视频1\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://audio.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"音频1\"\n    }\n  ]\n}\n```\n\nGemini Omni 调用：\n- `gemini-omni` 也可通过本 Seedance 任务接口调用。\n- `mode=t2v` 用于文生视频，`mode=r2v` 用于参考图/参考素材生成，`mode=edit` 用于视频编辑。\n- 文本可放在 `prompt` 或 `content` 的 `text` 项；图片可放在 `image_url / image_urls / reference_images / input_reference / content`；视频可放在 `video_urls / content`。\n- 时长字段可用 `duration` 或 `seconds`，会自动匹配到 4 / 6 / 8 / 10 秒档。\n\nMiniMax / Hailuo 调用：\n- `minimax-h3` 可通过本任务接口调用，支持文生视频、图片参考和音频参考；文本可放在 `prompt` 或 `content` 文本项，素材可放在 `content`、`image_urls`、`audio_urls` 等字段。\n- `hailuo-2.3` 可通过本任务接口调用，需要首帧图片，建议在 `content` 中传 `role=first_frame` 的 `image_url` 项。\n- `minimax-h3` 常用 `duration=5~15`、`resolution=1440p`；`hailuo-2.3` 常用 `duration=6` 或 `10`、`resolution=768p`。\n\nKling 4.0 调用：`kling-4.0`（720p）与 `kling-4.0-1080p` 同时支持 Seedance `content/duration/resolution/ratio/mode` 格式、`contents/settings/options` 与 OpenAI 视频格式；两种统一视频入口可复用请求体。分辨率须与模型名一致。Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n### Magi-2 1080p\n\n`magi-2-1080p` 支持 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks` 两种格式，分别通过对应路径的 `GET /{task_id}` 查询。固定 1080p，生成时长 4～30 秒。支持 16:9、9:16、1:1、4:3、3:4、21:9；1:1 输出为 1440×1440。参考模式最多 10 张图片、5 段视频、5 段音频，共 20 份素材。每段视频和音频为 2～30 秒，所有视频累计不超过 30 秒，所有音频累计不超过 30 秒。图片上限 30 MB，视频 200 MB，音频 15 MB。首尾帧模式不能混入其他图片、视频或音频参考。提示词可用 `<<<image_1>>>`、`<<<video_1>>>`、`<<<audio_1>>>` 按各类素材输入顺序引用。当前不提供独立 sand.ai 官方格式入口。\n\n```json\n{\n  \"model\": \"magi-2-1080p\",\n  \"duration\": 4,\n  \"resolution\": \"1080p\",\n  \"ratio\": \"1:1\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/blocks.png\"\n      },\n      \"role\": \"reference_image\"\n    },\n    {\n      \"type\": \"video_url\",\n      \"video_url\": {\n        \"url\": \"https://example.com/rotation.mp4\"\n      },\n      \"role\": \"reference_video\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/rhythm.wav\"\n      },\n      \"role\": \"reference_audio\"\n    }\n  ]\n}\n```\n\n查询结果关注字段：\n- `items[].status`\n- `items[].content.video_url` 或 `items[].video_url`\n- `items[].error`\n- `items[].progress`\n\nError fields: `error.code`, `error.message`.\n\n```json\n{\n  \"error\": {\n    \"code\": \"invalid_request_error\",\n    \"message\": \"requires at least one image in `images`\"\n  }\n}\n```",
        "request_field_docs": {
          "model": "必填。模型名称。可传 Seedance、Kling 4.0、Vidu Q4、`gemini-omni`、`minimax-h3` 或 `hailuo-2.3` 对外模型。",
          "prompt": "可选；标准 Seedance 请求可直接在 content 的非空 text 项中提供文本，或使用顶层 prompt。Kling 4.0 同样适用，无需 contents/settings/options。",
          "content": "可选。火山方舟 content 数组，按顺序混排文本与素材项。文本项使用 `{ \"type\": \"text\", \"text\": \"...\" }`；图片、视频、音频项分别使用 `image_url`、`video_url`、`audio_url` 对象并在其中放 `url`，可配合 `role`（如 `reference_image`、`reference_video`、`reference_audio`）和 `name` 供文本引用。",
          "contents": "Kling 4.0 旧信封兼容数组，标准 Seedance 请求无需提供；直接使用 content。",
          "settings": "旧信封兼容设置；标准 Seedance 直接使用顶层 duration/resolution/ratio，无需提供。",
          "options": "旧信封兼容字段；标准 Seedance 请求无需提供。",
          "function_mode": "可选。高级功能模式，如 `omni_reference` 用于全能参考。",
          "mode": "可选。兼容模式字段，如 `t2v`、`i2v`、`i2v_first_last`、`reference_images`、`reference_material`；`gemini-omni` 支持 `t2v`、`r2v`、`edit`。Kling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。",
          "image_url": "可选。单张参考图 URL。",
          "image_urls": "可选。多张参考图 URL 列表。",
          "input_reference": "可选。兼容参考输入字段。",
          "end_image_url": "可选。末帧参考图 URL。",
          "last_image_url": "可选。末帧参考图 URL 别名。",
          "video_urls": "可选。参考视频 URL 列表。",
          "audio_urls": "可选。参考音频 URL 列表。",
          "seconds": "可选。视频时长，秒；与 `duration` 兼容。",
          "duration": "可选。视频时长，秒；与 `seconds` 兼容。",
          "aspect_ratio": "可选。画幅比例，如 `16:9`。",
          "ratio": "可选。画幅比例别名，如 `16:9`。",
          "size": "可选。分辨率或尺寸兼容字段。",
          "quality": "可选。生成质量配置。",
          "resolution": "可选。输出分辨率。",
          "fps": "可选。帧率。",
          "generate_audio": "可选。是否生成音频。",
          "watermark": "可选。是否添加水印。"
        },
        "response_field_docs": {
          "id": "任务 ID。",
          "status": "任务状态。",
          "created_at": "创建时间（Unix 秒）。",
          "items[].id": "任务 ID。",
          "items[].status": "任务状态，常见为 `queued`、`running`、`succeeded`、`failed`。",
          "items[].content.video_url": "视频结果地址。",
          "items[].video_url": "视频结果地址。",
          "items[].error": "失败时的错误信息。",
          "items[].progress": "任务进度。"
        },
        "status_enums": [
          "queued",
          "running",
          "succeeded",
          "failed"
        ],
        "error_description_md": "Error fields: `error.code`, `error.message`.\n\n```json\n{\n  \"error\": {\n    \"code\": \"invalid_request_error\",\n    \"message\": \"requires at least one image in `images`\"\n  }\n}\n```",
        "presets": [
          {
            "key": "kling_4_seedance_reference_material",
            "label": "Kling 4.0 720p Seedance · 默认素材参考",
            "description": "Seedance content 格式，mode=reference_material。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_t2v",
            "label": "Kling 4.0 720p Seedance · 纯文本",
            "description": "Seedance content 格式，mode=t2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "t2v",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v",
            "label": "Kling 4.0 720p Seedance · 首帧图生",
            "description": "Seedance content 格式，mode=i2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "i2v",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_first_last",
            "label": "Kling 4.0 720p Seedance · 首尾帧",
            "description": "Seedance content 格式，mode=i2v_first_last。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "i2v_first_last",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/last-frame.jpg"
                      },
                      "role": "last_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_images",
            "label": "Kling 4.0 720p Seedance · 参考图片",
            "description": "Seedance content 格式，mode=reference_images。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_images",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_material_1080p",
            "label": "Kling 4.0 1080p Seedance · 默认素材参考",
            "description": "Seedance content 格式，mode=reference_material。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_t2v_1080p",
            "label": "Kling 4.0 1080p Seedance · 纯文本",
            "description": "Seedance content 格式，mode=t2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "t2v",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_1080p",
            "label": "Kling 4.0 1080p Seedance · 首帧图生",
            "description": "Seedance content 格式，mode=i2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "i2v",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_first_last_1080p",
            "label": "Kling 4.0 1080p Seedance · 首尾帧",
            "description": "Seedance content 格式，mode=i2v_first_last。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "i2v_first_last",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/last-frame.jpg"
                      },
                      "role": "last_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_images_1080p",
            "label": "Kling 4.0 1080p Seedance · 参考图片",
            "description": "Seedance content 格式，mode=reference_images。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_images",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_ark_contents",
            "label": "Kling 4.0 720p 参考生成（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "reference_image",
                      "url": "https://example.com/product.jpg"
                    },
                    {
                      "type": "reference_video",
                      "url": "https://example.com/motion.mp4"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "720p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference_audio",
            "label": "Kling 4.0 720p 全能参考音频 URL",
            "description": "全能参考音频 URL 示例；需选择支持音频素材的路由，并替换图片/音频 URL。此案例不会与默认案例同时提交。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_ark_contents_1080p",
            "label": "Kling 4.0 1080p 参考生成（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "reference_image",
                      "url": "https://example.com/product.jpg"
                    },
                    {
                      "type": "reference_video",
                      "url": "https://example.com/motion.mp4"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "1080p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference_audio_1080p",
            "label": "Kling 4.0 1080p 全能参考音频 URL",
            "description": "全能参考音频 URL 示例；需选择支持音频素材的路由，并替换图片/音频 URL。此案例不会与默认案例同时提交。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_q4_seedance_720p_reference",
            "label": "Vidu Q4 720p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4",
                  "duration": 3,
                  "resolution": "720p",
                  "mode": "reference_material",
                  "content": [
                    {
                      "type": "text",
                      "text": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-1.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-2.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-1.mp3"
                      },
                      "role": "reference_audio"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-2.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "vidu_q4_seedance_540p_reference",
            "label": "Vidu Q4 540p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4-540p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4-540p",
                  "duration": 3,
                  "resolution": "540p",
                  "mode": "reference_material",
                  "content": [
                    {
                      "type": "text",
                      "text": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-1.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/reference-2.jpg"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-1.mp3"
                      },
                      "role": "reference_audio"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/reference-2.mp3"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "magi_2_1080p_seedance",
            "label": "Magi-2 1080p 图/视频/音频参考",
            "description": "4 秒混合参考示例，调用前替换为实际可访问的素材链接。",
            "models": [
              "magi-2-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "magi-2-1080p",
                  "duration": 4,
                  "resolution": "1080p",
                  "ratio": "1:1",
                  "content": [
                    {
                      "type": "text",
                      "text": "以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/blocks.png"
                      },
                      "role": "reference_image"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/rotation.mp4"
                      },
                      "role": "reference_video"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/rhythm.wav"
                      },
                      "role": "reference_audio"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "seedance_sd25_mixed_content",
            "label": "Seedance 2.5 图/视频/音频混合参考",
            "description": "使用三个命名参考图、一个参考视频和一个参考音频创建 10 秒视频；调用前替换示例素材 URL。",
            "models": [
              "sd-2-5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-5",
                  "ratio": "9:16",
                  "fps": 24,
                  "duration": 10,
                  "content": [
                    {
                      "type": "text",
                      "text": "使用 @图片1 @图片2 @图片3 @音频1 参考@视频1 生成视频"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://demo1.png"
                      },
                      "role": "reference_image",
                      "name": "图片1"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://demo2.png"
                      },
                      "role": "reference_image",
                      "name": "图片2"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://demo3.png"
                      },
                      "role": "reference_image",
                      "name": "图片3"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://video.mp4"
                      },
                      "role": "reference_video",
                      "name": "视频1"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://audio.mp3"
                      },
                      "role": "reference_audio",
                      "name": "音频1"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "seedance_tasks_reference_material",
            "label": "Seedance content 任务",
            "description": "Seedance 任务接口 content[] 参考素材模式。",
            "models": [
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
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedance-1-0-lite-i2v-250428",
                  "mode": "reference_material",
                  "prompt": "测试文字",
                  "content": [
                    {
                      "type": "text",
                      "text": "测试文字"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/9979f1a754b3571d5e8bdcc397eedf53.png"
                      },
                      "role": "reference_image",
                      "name": "1"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/1979f1a754b3571d5e8bdcc397eedf53.mp4"
                      },
                      "role": "reference_video",
                      "name": "2"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://imageproxy.zhongzhuan.chat/api/proxy/video/3979f1a754b3571d5e8bdcc397eedf53.mp3"
                      },
                      "role": "reference_audio",
                      "name": "3"
                    }
                  ],
                  "duration": 5,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "minimax_h3_tasks_content",
            "label": "MiniMax H3 content 任务",
            "description": "通过任务接口调用 minimax-h3，content[] 可混排文本、图片和音频参考素材。",
            "models": [
              "minimax-h3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "minimax-h3",
                  "prompt": "A cinematic product video with smooth camera motion",
                  "content": [
                    {
                      "type": "text",
                      "text": "Use the product image as reference and match the rhythm of the audio."
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image",
                      "name": "product"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/music.mp3"
                      },
                      "role": "reference_audio",
                      "name": "music"
                    }
                  ],
                  "duration": 8,
                  "resolution": "1440p",
                  "ratio": "16:9",
                  "generate_audio": true
                }
              }
            ]
          },
          {
            "key": "hailuo_2_3_tasks_first_frame",
            "label": "Hailuo 2.3 首帧图生视频",
            "description": "通过任务接口调用 hailuo-2.3，使用 content[] 传首帧图片。",
            "models": [
              "hailuo-2.3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "hailuo-2.3",
                  "prompt": "The camera slowly pushes in, natural motion and cinematic lighting.",
                  "content": [
                    {
                      "type": "text",
                      "text": "The camera slowly pushes in, natural motion and cinematic lighting."
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame",
                      "name": "first"
                    }
                  ],
                  "duration": 10,
                  "resolution": "768p",
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "canvas_ark_tier",
            "label": "固定分辨率视频任务",
            "description": "固定分辨率视频任务",
            "models": [
              "wan-3.0-prime",
              "wan-3.0-prime-1080p",
              "happyhorse-1.1",
              "happyhorse-1.1-1080p",
              "sd-2-5-4k",
              "sd-2-5-flash",
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "wan-3.0-prime",
                  "content": [
                    {
                      "type": "text",
                      "text": "Gentle waves rolling onto a beach."
                    }
                  ],
                  "duration": 5,
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_seedance_t2v",
            "label": "Gemini Omni t2v",
            "description": "通过 Seedance 任务接口调用 Gemini Omni 文生视频。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "t2v",
                  "prompt": "A cinematic product video with smooth camera motion",
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_seedance_r2v",
            "label": "Gemini Omni r2v",
            "description": "通过 Seedance 任务接口调用 Gemini Omni 参考图生成。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "r2v",
                  "content": [
                    {
                      "type": "text",
                      "text": "Keep the product consistent and create a short ad video"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      }
                    }
                  ],
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_seedance_edit",
            "label": "Gemini Omni edit",
            "description": "通过 Seedance 任务接口调用 Gemini Omni 视频编辑。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "edit",
                  "content": [
                    {
                      "type": "text",
                      "text": "Change the outfit color while keeping the motion natural"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/input.mp4"
                      }
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/style.jpg"
                      }
                    }
                  ],
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          }
        ],
        "replace_description": true
      }
    },
    {
      "id": "POST /ent/v2/img2video",
      "method": "POST",
      "path": "/ent/v2/img2video",
      "summary": "创建图生视频(Vidu)",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nVidu 官方视频生成接口，公开路径遵循 Vidu 官方协议。\n\n`viduq3-turbo`、`viduq2`、`vidu2.0` 按各自能力支持文生、图生、首尾帧或参考生视频，也可通过 `/v1/videos` Sora 兼容格式接入。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。\n\n支持模型：\nviduq3-turbo, viduq2, vidu2.0, vidu-q4, vidu-q4-540p\n\n统一请求字段：\n- `model` (string, 必填): Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。\n- `prompt` (string, 可选): 视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。\n- `images` (array[string], 可选): 图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。\n- `videos` (array[string], 可选): 仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。\n- `subjects` (array[object], 可选): 参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。\n- `duration` (integer, 可选): 视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。\n- `resolution` (string, 可选): 输出分辨率，常见值 `540p`、`720p`、`1080p`。\n- `aspect_ratio` (string, 可选): 输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。\n- `seed` (integer, 可选): 随机种子。\n- `movement_amplitude` (string, 可选): 运动幅度，常见值 `auto`、`small`、`medium`、`large`。\n- `audio` (boolean, 可选): 是否开启音视频直出。\n- `audio_urls` (array[string], 可选): Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。\n- `off_peak` (boolean, 可选): 是否使用错峰生成。\n- `watermark` (boolean, 可选): 是否添加水印。\n\n常见模型/模式差异：\n- `Vidu 文生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式文生视频。\n- `Vidu 图生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式单图图生视频。\n- `Vidu 首尾帧生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式首尾帧双图生视频。\n- `Vidu 参考生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式多参考图生视频。\n- `Vidu Q4 720p 单图`: 支持模型 vidu-q4；单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。\n- `Vidu Q4 540p 单图`: 支持模型 vidu-q4-540p；单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
      "tags": [
        "视频生成Vidu格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
        },
        {
          "name": "images",
          "required": false,
          "type": "array[string]",
          "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
        },
        {
          "name": "videos",
          "required": false,
          "type": "array[string]",
          "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
        },
        {
          "name": "subjects",
          "required": false,
          "type": "array[object]",
          "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
        },
        {
          "name": "auto_subjects",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "duration",
          "required": false,
          "type": "integer",
          "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
        },
        {
          "name": "resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
        },
        {
          "name": "aspect_ratio",
          "required": false,
          "type": "string",
          "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
        },
        {
          "name": "seed",
          "required": false,
          "type": "integer",
          "description": "随机种子。"
        },
        {
          "name": "movement_amplitude",
          "required": false,
          "type": "string",
          "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
        },
        {
          "name": "audio",
          "required": false,
          "type": "boolean",
          "description": "是否开启音视频直出。"
        },
        {
          "name": "audio_urls",
          "required": false,
          "type": "array[string]",
          "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
        },
        {
          "name": "audio_type",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "voice_id",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "is_rec",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "bgm",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "payload",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "off_peak",
          "required": false,
          "type": "boolean",
          "description": "是否使用错峰生成。"
        },
        {
          "name": "watermark",
          "required": false,
          "type": "boolean",
          "description": "是否添加水印。"
        },
        {
          "name": "wm_position",
          "required": false,
          "type": "integer",
          "description": ""
        },
        {
          "name": "wm_url",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "callback_url",
          "required": false,
          "type": "string",
          "description": ""
        }
      ],
      "supported_models": [
        "viduq3-turbo",
        "viduq2",
        "vidu2.0",
        "vidu-q4",
        "vidu-q4-540p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "viduq3-turbo",
            "images": [
              "https://example.com/product.jpg"
            ],
            "prompt": "The product rotates slowly under studio light",
            "duration": 5,
            "resolution": "720p"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "description": "补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
          },
          {
            "name": "images",
            "type": "array[string]",
            "required": false,
            "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
          },
          {
            "name": "videos",
            "type": "array[string]",
            "required": false,
            "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
          },
          {
            "name": "subjects",
            "type": "array[object]",
            "required": false,
            "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
          },
          {
            "name": "duration",
            "type": "integer",
            "required": false,
            "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
          },
          {
            "name": "resolution",
            "type": "string",
            "required": false,
            "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
          },
          {
            "name": "aspect_ratio",
            "type": "string",
            "required": false,
            "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
          },
          {
            "name": "seed",
            "type": "integer",
            "required": false,
            "description": "随机种子。"
          },
          {
            "name": "movement_amplitude",
            "type": "string",
            "required": false,
            "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
          },
          {
            "name": "audio",
            "type": "boolean",
            "required": false,
            "description": "是否开启音视频直出。"
          },
          {
            "name": "audio_urls",
            "type": "array[string]",
            "required": false,
            "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
          },
          {
            "name": "off_peak",
            "type": "boolean",
            "required": false,
            "description": "是否使用错峰生成。"
          },
          {
            "name": "watermark",
            "type": "boolean",
            "required": false,
            "description": "是否添加水印。"
          }
        ],
        "response_field_docs": {
          "task_id": "创建任务返回的任务 ID，用于查询任务。",
          "state": "任务状态，常见值 `created`、`queueing`、`processing`、`success`、`failed`。",
          "creations[].url": "任务成功后的生成视频 URL。",
          "creations[].cover_url": "任务成功后的封面 URL。",
          "creations[].watermarked_url": "带水印视频 URL。"
        },
        "dynamic_notes": [
          "公开接口使用 Vidu 官方路径：`/ent/v2/text2video`、`/ent/v2/img2video`、`/ent/v2/start-end2video`、`/ent/v2/reference2video`。",
          "查询任务使用 `/ent/v2/tasks/{task_id}/creations`，`task_id` 使用创建接口返回的公开任务 ID。",
          "旧模型也可通过 `/v1/videos` Sora 兼容格式接入，按模型能力选择 `t2v`、`i2v`、`i2v_first_last` 或 `reference_images`。",
          "Vidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。"
        ],
        "presets": [
          {
            "key": "vidu_native_t2v",
            "label": "Vidu 文生视频",
            "description": "官方格式文生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "prompt": "A cinematic product ad with smooth camera motion",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_native_i2v",
            "label": "Vidu 图生视频",
            "description": "官方格式单图图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/product.jpg"
                  ],
                  "prompt": "The product rotates slowly under studio light",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_start_end",
            "label": "Vidu 首尾帧生视频",
            "description": "官方格式首尾帧双图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/start.jpg",
                    "https://example.com/end.jpg"
                  ],
                  "prompt": "A smooth camera move from the first frame to the final frame",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_reference",
            "label": "Vidu 参考生视频",
            "description": "官方格式多参考图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg",
                    "https://example.com/ref-3.jpg"
                  ],
                  "prompt": "Keep the same character and product style in a cinematic shot",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_q4_vidu_720p_single",
            "label": "Vidu Q4 720p 单图",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4",
                  "prompt": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。",
                  "duration": 3,
                  "resolution": "720p",
                  "images": [
                    "https://example.com/reference-1.jpg"
                  ]
                }
              }
            ]
          },
          {
            "key": "vidu_q4_vidu_540p_single",
            "label": "Vidu Q4 540p 单图",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4-540p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4-540p",
                  "prompt": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。",
                  "duration": 3,
                  "resolution": "540p",
                  "images": [
                    "https://example.com/reference-1.jpg"
                  ]
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /ent/v2/reference2video",
      "method": "POST",
      "path": "/ent/v2/reference2video",
      "summary": "创建参考生视频(Vidu)",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nVidu 官方视频生成接口，公开路径遵循 Vidu 官方协议。\n\n`viduq3-turbo`、`viduq2`、`vidu2.0` 按各自能力支持文生、图生、首尾帧或参考生视频，也可通过 `/v1/videos` Sora 兼容格式接入。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。\n\n支持模型：\nviduq3-turbo, viduq2, vidu2.0, vidu-q4, vidu-q4-540p\n\n统一请求字段：\n- `model` (string, 必填): Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。\n- `prompt` (string, 可选): 视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。\n- `images` (array[string], 可选): 图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。\n- `videos` (array[string], 可选): 仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。\n- `subjects` (array[object], 可选): 参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。\n- `duration` (integer, 可选): 视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。\n- `resolution` (string, 可选): 输出分辨率，常见值 `540p`、`720p`、`1080p`。\n- `aspect_ratio` (string, 可选): 输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。\n- `seed` (integer, 可选): 随机种子。\n- `movement_amplitude` (string, 可选): 运动幅度，常见值 `auto`、`small`、`medium`、`large`。\n- `audio` (boolean, 可选): 是否开启音视频直出。\n- `audio_urls` (array[string], 可选): Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。\n- `off_peak` (boolean, 可选): 是否使用错峰生成。\n- `watermark` (boolean, 可选): 是否添加水印。\n\n常见模型/模式差异：\n- `Vidu 文生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式文生视频。\n- `Vidu 图生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式单图图生视频。\n- `Vidu 首尾帧生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式首尾帧双图生视频。\n- `Vidu 参考生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式多参考图生视频。\n- `Vidu Q4 720p 多图 / 音频参考`: 支持模型 vidu-q4；单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。\n- `Vidu Q4 540p 多图 / 音频参考`: 支持模型 vidu-q4-540p；单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
      "tags": [
        "视频生成Vidu格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
        },
        {
          "name": "images",
          "required": false,
          "type": "array[string]",
          "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
        },
        {
          "name": "videos",
          "required": false,
          "type": "array[string]",
          "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
        },
        {
          "name": "subjects",
          "required": false,
          "type": "array[object]",
          "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
        },
        {
          "name": "auto_subjects",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "duration",
          "required": false,
          "type": "integer",
          "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
        },
        {
          "name": "resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
        },
        {
          "name": "aspect_ratio",
          "required": false,
          "type": "string",
          "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
        },
        {
          "name": "seed",
          "required": false,
          "type": "integer",
          "description": "随机种子。"
        },
        {
          "name": "movement_amplitude",
          "required": false,
          "type": "string",
          "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
        },
        {
          "name": "audio",
          "required": false,
          "type": "boolean",
          "description": "是否开启音视频直出。"
        },
        {
          "name": "audio_urls",
          "required": false,
          "type": "array[string]",
          "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
        },
        {
          "name": "audio_type",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "voice_id",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "is_rec",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "bgm",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "payload",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "off_peak",
          "required": false,
          "type": "boolean",
          "description": "是否使用错峰生成。"
        },
        {
          "name": "watermark",
          "required": false,
          "type": "boolean",
          "description": "是否添加水印。"
        },
        {
          "name": "wm_position",
          "required": false,
          "type": "integer",
          "description": ""
        },
        {
          "name": "wm_url",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "callback_url",
          "required": false,
          "type": "string",
          "description": ""
        }
      ],
      "supported_models": [
        "viduq3-turbo",
        "viduq2",
        "vidu2.0",
        "vidu-q4",
        "vidu-q4-540p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "viduq3-turbo",
            "images": [
              "https://example.com/ref-1.jpg",
              "https://example.com/ref-2.jpg",
              "https://example.com/ref-3.jpg"
            ],
            "prompt": "Keep the same character and product style in a cinematic shot",
            "duration": 5,
            "resolution": "720p",
            "aspect_ratio": "16:9"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "description": "补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
          },
          {
            "name": "images",
            "type": "array[string]",
            "required": false,
            "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
          },
          {
            "name": "videos",
            "type": "array[string]",
            "required": false,
            "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
          },
          {
            "name": "subjects",
            "type": "array[object]",
            "required": false,
            "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
          },
          {
            "name": "duration",
            "type": "integer",
            "required": false,
            "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
          },
          {
            "name": "resolution",
            "type": "string",
            "required": false,
            "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
          },
          {
            "name": "aspect_ratio",
            "type": "string",
            "required": false,
            "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
          },
          {
            "name": "seed",
            "type": "integer",
            "required": false,
            "description": "随机种子。"
          },
          {
            "name": "movement_amplitude",
            "type": "string",
            "required": false,
            "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
          },
          {
            "name": "audio",
            "type": "boolean",
            "required": false,
            "description": "是否开启音视频直出。"
          },
          {
            "name": "audio_urls",
            "type": "array[string]",
            "required": false,
            "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
          },
          {
            "name": "off_peak",
            "type": "boolean",
            "required": false,
            "description": "是否使用错峰生成。"
          },
          {
            "name": "watermark",
            "type": "boolean",
            "required": false,
            "description": "是否添加水印。"
          }
        ],
        "response_field_docs": {
          "task_id": "创建任务返回的任务 ID，用于查询任务。",
          "state": "任务状态，常见值 `created`、`queueing`、`processing`、`success`、`failed`。",
          "creations[].url": "任务成功后的生成视频 URL。",
          "creations[].cover_url": "任务成功后的封面 URL。",
          "creations[].watermarked_url": "带水印视频 URL。"
        },
        "dynamic_notes": [
          "公开接口使用 Vidu 官方路径：`/ent/v2/text2video`、`/ent/v2/img2video`、`/ent/v2/start-end2video`、`/ent/v2/reference2video`。",
          "查询任务使用 `/ent/v2/tasks/{task_id}/creations`，`task_id` 使用创建接口返回的公开任务 ID。",
          "旧模型也可通过 `/v1/videos` Sora 兼容格式接入，按模型能力选择 `t2v`、`i2v`、`i2v_first_last` 或 `reference_images`。",
          "Vidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。"
        ],
        "presets": [
          {
            "key": "vidu_native_t2v",
            "label": "Vidu 文生视频",
            "description": "官方格式文生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "prompt": "A cinematic product ad with smooth camera motion",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_native_i2v",
            "label": "Vidu 图生视频",
            "description": "官方格式单图图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/product.jpg"
                  ],
                  "prompt": "The product rotates slowly under studio light",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_start_end",
            "label": "Vidu 首尾帧生视频",
            "description": "官方格式首尾帧双图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/start.jpg",
                    "https://example.com/end.jpg"
                  ],
                  "prompt": "A smooth camera move from the first frame to the final frame",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_reference",
            "label": "Vidu 参考生视频",
            "description": "官方格式多参考图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg",
                    "https://example.com/ref-3.jpg"
                  ],
                  "prompt": "Keep the same character and product style in a cinematic shot",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_q4_vidu_720p_reference",
            "label": "Vidu Q4 720p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4",
                  "prompt": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。",
                  "duration": 3,
                  "resolution": "720p",
                  "images": [
                    "https://example.com/reference-1.jpg",
                    "https://example.com/reference-2.jpg"
                  ],
                  "audio_urls": [
                    "https://example.com/reference-1.mp3",
                    "https://example.com/reference-2.mp3"
                  ]
                }
              }
            ]
          },
          {
            "key": "vidu_q4_vidu_540p_reference",
            "label": "Vidu Q4 540p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4-540p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4-540p",
                  "prompt": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。",
                  "duration": 3,
                  "resolution": "540p",
                  "images": [
                    "https://example.com/reference-1.jpg",
                    "https://example.com/reference-2.jpg"
                  ],
                  "audio_urls": [
                    "https://example.com/reference-1.mp3",
                    "https://example.com/reference-2.mp3"
                  ]
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /ent/v2/start-end2video",
      "method": "POST",
      "path": "/ent/v2/start-end2video",
      "summary": "创建首尾帧视频(Vidu)",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nVidu 官方视频生成接口，公开路径遵循 Vidu 官方协议。\n\n`viduq3-turbo`、`viduq2`、`vidu2.0` 按各自能力支持文生、图生、首尾帧或参考生视频，也可通过 `/v1/videos` Sora 兼容格式接入。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。\n\n支持模型：\nviduq3-turbo, viduq2, vidu2.0\n\n统一请求字段：\n- `model` (string, 必填): Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。\n- `prompt` (string, 可选): 视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。\n- `images` (array[string], 可选): 图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。\n- `videos` (array[string], 可选): 仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。\n- `subjects` (array[object], 可选): 参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。\n- `duration` (integer, 可选): 视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。\n- `resolution` (string, 可选): 输出分辨率，常见值 `540p`、`720p`、`1080p`。\n- `aspect_ratio` (string, 可选): 输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。\n- `seed` (integer, 可选): 随机种子。\n- `movement_amplitude` (string, 可选): 运动幅度，常见值 `auto`、`small`、`medium`、`large`。\n- `audio` (boolean, 可选): 是否开启音视频直出。\n- `audio_urls` (array[string], 可选): Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。\n- `off_peak` (boolean, 可选): 是否使用错峰生成。\n- `watermark` (boolean, 可选): 是否添加水印。\n\n常见模型/模式差异：\n- `Vidu 文生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式文生视频。\n- `Vidu 图生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式单图图生视频。\n- `Vidu 首尾帧生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式首尾帧双图生视频。\n- `Vidu 参考生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式多参考图生视频。",
      "tags": [
        "视频生成Vidu格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
        },
        {
          "name": "images",
          "required": false,
          "type": "array[string]",
          "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
        },
        {
          "name": "videos",
          "required": false,
          "type": "array[string]",
          "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
        },
        {
          "name": "subjects",
          "required": false,
          "type": "array[object]",
          "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
        },
        {
          "name": "auto_subjects",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "duration",
          "required": false,
          "type": "integer",
          "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
        },
        {
          "name": "resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
        },
        {
          "name": "aspect_ratio",
          "required": false,
          "type": "string",
          "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
        },
        {
          "name": "seed",
          "required": false,
          "type": "integer",
          "description": "随机种子。"
        },
        {
          "name": "movement_amplitude",
          "required": false,
          "type": "string",
          "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
        },
        {
          "name": "audio",
          "required": false,
          "type": "boolean",
          "description": "是否开启音视频直出。"
        },
        {
          "name": "audio_urls",
          "required": false,
          "type": "array[string]",
          "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
        },
        {
          "name": "audio_type",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "voice_id",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "is_rec",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "bgm",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "payload",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "off_peak",
          "required": false,
          "type": "boolean",
          "description": "是否使用错峰生成。"
        },
        {
          "name": "watermark",
          "required": false,
          "type": "boolean",
          "description": "是否添加水印。"
        },
        {
          "name": "wm_position",
          "required": false,
          "type": "integer",
          "description": ""
        },
        {
          "name": "wm_url",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "callback_url",
          "required": false,
          "type": "string",
          "description": ""
        }
      ],
      "supported_models": [
        "viduq3-turbo",
        "viduq2",
        "vidu2.0"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "viduq3-turbo",
            "images": [
              "https://example.com/start.jpg",
              "https://example.com/end.jpg"
            ],
            "prompt": "A smooth camera move from the first frame to the final frame",
            "duration": 5,
            "resolution": "720p"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "description": "补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
          },
          {
            "name": "images",
            "type": "array[string]",
            "required": false,
            "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
          },
          {
            "name": "videos",
            "type": "array[string]",
            "required": false,
            "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
          },
          {
            "name": "subjects",
            "type": "array[object]",
            "required": false,
            "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
          },
          {
            "name": "duration",
            "type": "integer",
            "required": false,
            "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
          },
          {
            "name": "resolution",
            "type": "string",
            "required": false,
            "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
          },
          {
            "name": "aspect_ratio",
            "type": "string",
            "required": false,
            "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
          },
          {
            "name": "seed",
            "type": "integer",
            "required": false,
            "description": "随机种子。"
          },
          {
            "name": "movement_amplitude",
            "type": "string",
            "required": false,
            "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
          },
          {
            "name": "audio",
            "type": "boolean",
            "required": false,
            "description": "是否开启音视频直出。"
          },
          {
            "name": "audio_urls",
            "type": "array[string]",
            "required": false,
            "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
          },
          {
            "name": "off_peak",
            "type": "boolean",
            "required": false,
            "description": "是否使用错峰生成。"
          },
          {
            "name": "watermark",
            "type": "boolean",
            "required": false,
            "description": "是否添加水印。"
          }
        ],
        "response_field_docs": {
          "task_id": "创建任务返回的任务 ID，用于查询任务。",
          "state": "任务状态，常见值 `created`、`queueing`、`processing`、`success`、`failed`。",
          "creations[].url": "任务成功后的生成视频 URL。",
          "creations[].cover_url": "任务成功后的封面 URL。",
          "creations[].watermarked_url": "带水印视频 URL。"
        },
        "dynamic_notes": [
          "公开接口使用 Vidu 官方路径：`/ent/v2/text2video`、`/ent/v2/img2video`、`/ent/v2/start-end2video`、`/ent/v2/reference2video`。",
          "查询任务使用 `/ent/v2/tasks/{task_id}/creations`，`task_id` 使用创建接口返回的公开任务 ID。",
          "旧模型也可通过 `/v1/videos` Sora 兼容格式接入，按模型能力选择 `t2v`、`i2v`、`i2v_first_last` 或 `reference_images`。",
          "Vidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。"
        ],
        "presets": [
          {
            "key": "vidu_native_t2v",
            "label": "Vidu 文生视频",
            "description": "官方格式文生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "prompt": "A cinematic product ad with smooth camera motion",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_native_i2v",
            "label": "Vidu 图生视频",
            "description": "官方格式单图图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/product.jpg"
                  ],
                  "prompt": "The product rotates slowly under studio light",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_start_end",
            "label": "Vidu 首尾帧生视频",
            "description": "官方格式首尾帧双图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/start.jpg",
                    "https://example.com/end.jpg"
                  ],
                  "prompt": "A smooth camera move from the first frame to the final frame",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_reference",
            "label": "Vidu 参考生视频",
            "description": "官方格式多参考图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg",
                    "https://example.com/ref-3.jpg"
                  ],
                  "prompt": "Keep the same character and product style in a cinematic shot",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "GET /ent/v2/tasks/{task_id}/creations",
      "method": "GET",
      "path": "/ent/v2/tasks/{task_id}/creations",
      "summary": "查询任务(Vidu)",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nVidu 官方视频生成接口，公开路径遵循 Vidu 官方协议。\n\n`viduq3-turbo`、`viduq2`、`vidu2.0` 按各自能力支持文生、图生、首尾帧或参考生视频，也可通过 `/v1/videos` Sora 兼容格式接入。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。\n\n支持模型：\nviduq3-turbo, viduq2, vidu2.0\n\n统一请求字段：\n- `model` (string, 必填): Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。\n- `prompt` (string, 可选): 视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。\n- `images` (array[string], 可选): 图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。\n- `videos` (array[string], 可选): 仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。\n- `subjects` (array[object], 可选): 参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。\n- `duration` (integer, 可选): 视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。\n- `resolution` (string, 可选): 输出分辨率，常见值 `540p`、`720p`、`1080p`。\n- `aspect_ratio` (string, 可选): 输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。\n- `seed` (integer, 可选): 随机种子。\n- `movement_amplitude` (string, 可选): 运动幅度，常见值 `auto`、`small`、`medium`、`large`。\n- `audio` (boolean, 可选): 是否开启音视频直出。\n- `audio_urls` (array[string], 可选): Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。\n- `off_peak` (boolean, 可选): 是否使用错峰生成。\n- `watermark` (boolean, 可选): 是否添加水印。\n\n常见模型/模式差异：\n- `Vidu 文生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式文生视频。\n- `Vidu 图生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式单图图生视频。\n- `Vidu 首尾帧生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式首尾帧双图生视频。\n- `Vidu 参考生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式多参考图生视频。",
      "tags": [
        "视频生成Vidu格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "task_id",
          "required": true,
          "schema": {
            "type": "string"
          },
          "description": "任务 ID，来自创建任务返回的 `task_id`。"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
        },
        {
          "name": "images",
          "required": false,
          "type": "array[string]",
          "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
        },
        {
          "name": "videos",
          "required": false,
          "type": "array[string]",
          "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
        },
        {
          "name": "subjects",
          "required": false,
          "type": "array[object]",
          "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
        },
        {
          "name": "duration",
          "required": false,
          "type": "integer",
          "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
        },
        {
          "name": "resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
        },
        {
          "name": "aspect_ratio",
          "required": false,
          "type": "string",
          "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
        },
        {
          "name": "seed",
          "required": false,
          "type": "integer",
          "description": "随机种子。"
        },
        {
          "name": "movement_amplitude",
          "required": false,
          "type": "string",
          "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
        },
        {
          "name": "audio",
          "required": false,
          "type": "boolean",
          "description": "是否开启音视频直出。"
        },
        {
          "name": "audio_urls",
          "required": false,
          "type": "array[string]",
          "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
        },
        {
          "name": "off_peak",
          "required": false,
          "type": "boolean",
          "description": "是否使用错峰生成。"
        },
        {
          "name": "watermark",
          "required": false,
          "type": "boolean",
          "description": "是否添加水印。"
        }
      ],
      "supported_models": [
        "viduq3-turbo",
        "viduq2",
        "vidu2.0"
      ],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "task_id": "sample_task_id"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "description": "补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
          },
          {
            "name": "images",
            "type": "array[string]",
            "required": false,
            "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
          },
          {
            "name": "videos",
            "type": "array[string]",
            "required": false,
            "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
          },
          {
            "name": "subjects",
            "type": "array[object]",
            "required": false,
            "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
          },
          {
            "name": "duration",
            "type": "integer",
            "required": false,
            "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
          },
          {
            "name": "resolution",
            "type": "string",
            "required": false,
            "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
          },
          {
            "name": "aspect_ratio",
            "type": "string",
            "required": false,
            "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
          },
          {
            "name": "seed",
            "type": "integer",
            "required": false,
            "description": "随机种子。"
          },
          {
            "name": "movement_amplitude",
            "type": "string",
            "required": false,
            "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
          },
          {
            "name": "audio",
            "type": "boolean",
            "required": false,
            "description": "是否开启音视频直出。"
          },
          {
            "name": "audio_urls",
            "type": "array[string]",
            "required": false,
            "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
          },
          {
            "name": "off_peak",
            "type": "boolean",
            "required": false,
            "description": "是否使用错峰生成。"
          },
          {
            "name": "watermark",
            "type": "boolean",
            "required": false,
            "description": "是否添加水印。"
          }
        ],
        "response_field_docs": {
          "task_id": "创建任务返回的任务 ID，用于查询任务。",
          "state": "任务状态，常见值 `created`、`queueing`、`processing`、`success`、`failed`。",
          "creations[].url": "任务成功后的生成视频 URL。",
          "creations[].cover_url": "任务成功后的封面 URL。",
          "creations[].watermarked_url": "带水印视频 URL。"
        },
        "dynamic_notes": [
          "公开接口使用 Vidu 官方路径：`/ent/v2/text2video`、`/ent/v2/img2video`、`/ent/v2/start-end2video`、`/ent/v2/reference2video`。",
          "查询任务使用 `/ent/v2/tasks/{task_id}/creations`，`task_id` 使用创建接口返回的公开任务 ID。",
          "旧模型也可通过 `/v1/videos` Sora 兼容格式接入，按模型能力选择 `t2v`、`i2v`、`i2v_first_last` 或 `reference_images`。",
          "Vidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。"
        ],
        "presets": [
          {
            "key": "vidu_native_t2v",
            "label": "Vidu 文生视频",
            "description": "官方格式文生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "prompt": "A cinematic product ad with smooth camera motion",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_native_i2v",
            "label": "Vidu 图生视频",
            "description": "官方格式单图图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/product.jpg"
                  ],
                  "prompt": "The product rotates slowly under studio light",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_start_end",
            "label": "Vidu 首尾帧生视频",
            "description": "官方格式首尾帧双图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/start.jpg",
                    "https://example.com/end.jpg"
                  ],
                  "prompt": "A smooth camera move from the first frame to the final frame",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_reference",
            "label": "Vidu 参考生视频",
            "description": "官方格式多参考图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg",
                    "https://example.com/ref-3.jpg"
                  ],
                  "prompt": "Keep the same character and product style in a cinematic shot",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /ent/v2/text2video",
      "method": "POST",
      "path": "/ent/v2/text2video",
      "summary": "创建文生视频(Vidu)",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nVidu 官方视频生成接口，公开路径遵循 Vidu 官方协议。\n\n`viduq3-turbo`、`viduq2`、`vidu2.0` 按各自能力支持文生、图生、首尾帧或参考生视频，也可通过 `/v1/videos` Sora 兼容格式接入。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。\n\n支持模型：\nviduq3-turbo, viduq2, vidu2.0\n\n统一请求字段：\n- `model` (string, 必填): Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。\n- `prompt` (string, 可选): 视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。\n- `images` (array[string], 可选): 图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。\n- `videos` (array[string], 可选): 仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。\n- `subjects` (array[object], 可选): 参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。\n- `duration` (integer, 可选): 视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。\n- `resolution` (string, 可选): 输出分辨率，常见值 `540p`、`720p`、`1080p`。\n- `aspect_ratio` (string, 可选): 输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。\n- `seed` (integer, 可选): 随机种子。\n- `movement_amplitude` (string, 可选): 运动幅度，常见值 `auto`、`small`、`medium`、`large`。\n- `audio` (boolean, 可选): 是否开启音视频直出。\n- `audio_urls` (array[string], 可选): Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。\n- `off_peak` (boolean, 可选): 是否使用错峰生成。\n- `watermark` (boolean, 可选): 是否添加水印。\n\n常见模型/模式差异：\n- `Vidu 文生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式文生视频。\n- `Vidu 图生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式单图图生视频。\n- `Vidu 首尾帧生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式首尾帧双图生视频。\n- `Vidu 参考生视频`: 支持模型 viduq3-turbo, viduq2, vidu2.0；官方格式多参考图生视频。",
      "tags": [
        "视频生成Vidu格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
        },
        {
          "name": "images",
          "required": false,
          "type": "array[string]",
          "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
        },
        {
          "name": "videos",
          "required": false,
          "type": "array[string]",
          "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
        },
        {
          "name": "subjects",
          "required": false,
          "type": "array[object]",
          "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
        },
        {
          "name": "auto_subjects",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "duration",
          "required": false,
          "type": "integer",
          "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
        },
        {
          "name": "resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
        },
        {
          "name": "aspect_ratio",
          "required": false,
          "type": "string",
          "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
        },
        {
          "name": "seed",
          "required": false,
          "type": "integer",
          "description": "随机种子。"
        },
        {
          "name": "movement_amplitude",
          "required": false,
          "type": "string",
          "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
        },
        {
          "name": "audio",
          "required": false,
          "type": "boolean",
          "description": "是否开启音视频直出。"
        },
        {
          "name": "audio_urls",
          "required": false,
          "type": "array[string]",
          "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
        },
        {
          "name": "audio_type",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "voice_id",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "is_rec",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "bgm",
          "required": false,
          "type": "boolean",
          "description": ""
        },
        {
          "name": "payload",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "off_peak",
          "required": false,
          "type": "boolean",
          "description": "是否使用错峰生成。"
        },
        {
          "name": "watermark",
          "required": false,
          "type": "boolean",
          "description": "是否添加水印。"
        },
        {
          "name": "wm_position",
          "required": false,
          "type": "integer",
          "description": ""
        },
        {
          "name": "wm_url",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "callback_url",
          "required": false,
          "type": "string",
          "description": ""
        }
      ],
      "supported_models": [
        "viduq3-turbo",
        "viduq2",
        "vidu2.0"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "viduq3-turbo",
            "prompt": "A cinematic product ad with smooth camera motion",
            "duration": 5,
            "resolution": "720p",
            "aspect_ratio": "16:9"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {
        "description": "补充 Vidu 官方视频生成格式的公开请求骨架、任务查询结构和推荐验证模板，公开路径保持 Vidu 官方端点格式。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "Vidu 对外模型名。Vidu Q4 仅支持带图片的图生与参考生视频；Q3/Q2/V2 沿用各自能力。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "视频生成提示词；文生视频必填，图生/首尾帧/参考生视频按业务需要传。"
          },
          {
            "name": "images",
            "type": "array[string]",
            "required": false,
            "description": "图片输入。单图图生 1 张；Vidu Q4 参考生成 1～15 张，且图片用于共同参考。旧模型首尾帧与参考数量按各自能力使用。"
          },
          {
            "name": "videos",
            "type": "array[string]",
            "required": false,
            "description": "仅按旧模型能力提供视频主体输入；Vidu Q4 不支持参考视频。"
          },
          {
            "name": "subjects",
            "type": "array[object]",
            "required": false,
            "description": "参考生视频主体库格式输入，可包含主体名称、图片、视频或音色等字段。"
          },
          {
            "name": "duration",
            "type": "integer",
            "required": false,
            "description": "视频时长，单位秒。`viduq3-turbo` 常用 5 秒，可按官方范围设置。"
          },
          {
            "name": "resolution",
            "type": "string",
            "required": false,
            "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
          },
          {
            "name": "aspect_ratio",
            "type": "string",
            "required": false,
            "description": "输出宽高比，文生/参考生视频常用，如 `16:9`、`9:16`、`1:1`。"
          },
          {
            "name": "seed",
            "type": "integer",
            "required": false,
            "description": "随机种子。"
          },
          {
            "name": "movement_amplitude",
            "type": "string",
            "required": false,
            "description": "运动幅度，常见值 `auto`、`small`、`medium`、`large`。"
          },
          {
            "name": "audio",
            "type": "boolean",
            "required": false,
            "description": "是否开启音视频直出。"
          },
          {
            "name": "audio_urls",
            "type": "array[string]",
            "required": false,
            "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。"
          },
          {
            "name": "off_peak",
            "type": "boolean",
            "required": false,
            "description": "是否使用错峰生成。"
          },
          {
            "name": "watermark",
            "type": "boolean",
            "required": false,
            "description": "是否添加水印。"
          }
        ],
        "response_field_docs": {
          "task_id": "创建任务返回的任务 ID，用于查询任务。",
          "state": "任务状态，常见值 `created`、`queueing`、`processing`、`success`、`failed`。",
          "creations[].url": "任务成功后的生成视频 URL。",
          "creations[].cover_url": "任务成功后的封面 URL。",
          "creations[].watermarked_url": "带水印视频 URL。"
        },
        "dynamic_notes": [
          "公开接口使用 Vidu 官方路径：`/ent/v2/text2video`、`/ent/v2/img2video`、`/ent/v2/start-end2video`、`/ent/v2/reference2video`。",
          "查询任务使用 `/ent/v2/tasks/{task_id}/creations`，`task_id` 使用创建接口返回的公开任务 ID。",
          "旧模型也可通过 `/v1/videos` Sora 兼容格式接入，按模型能力选择 `t2v`、`i2v`、`i2v_first_last` 或 `reference_images`。",
          "Vidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。"
        ],
        "presets": [
          {
            "key": "vidu_native_t2v",
            "label": "Vidu 文生视频",
            "description": "官方格式文生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "prompt": "A cinematic product ad with smooth camera motion",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_native_i2v",
            "label": "Vidu 图生视频",
            "description": "官方格式单图图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/product.jpg"
                  ],
                  "prompt": "The product rotates slowly under studio light",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_start_end",
            "label": "Vidu 首尾帧生视频",
            "description": "官方格式首尾帧双图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/start.jpg",
                    "https://example.com/end.jpg"
                  ],
                  "prompt": "A smooth camera move from the first frame to the final frame",
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_native_reference",
            "label": "Vidu 参考生视频",
            "description": "官方格式多参考图生视频。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg",
                    "https://example.com/ref-3.jpg"
                  ],
                  "prompt": "Keep the same character and product style in a cinematic shot",
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /image-to-video/kling-4.0",
      "method": "POST",
      "path": "/image-to-video/kling-4.0",
      "summary": "Kling 图生视频",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nKling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n图生视频的 contents 必须包含非空prompt与first_frame，可同时传last_frame；首尾帧各最多1张。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。不接受settings.aspect_ratio。\n\n调试默认仅提交一个720p、4秒案例；切换案例可选1080p或其它素材场景，不会同时提交所有分辨率。创建后复制返回的data.id，到GET /tasks中查询。素材URL可替换；参考视频案例中的URL必须先替换。",
      "tags": [
        "视频生成Kling格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "settings",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "options",
          "required": false,
          "type": "object",
          "description": "可省略、传空对象或明确关闭水印。"
        },
        {
          "name": "contents",
          "required": true,
          "type": "array",
          "description": "必须同时包含非空prompt和支持的媒体；图生视频必须包含first_frame。first_frame/last_frame不能与refer_image/feature_video混用，否则返回400。各媒体数量限制见接口说明。"
        }
      ],
      "supported_models": [
        "kling-4.0",
        "kling-4.0-1080p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "settings": {
              "resolution": "720p",
              "duration": 4
            },
            "options": {},
            "contents": [
              {
                "type": "prompt",
                "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
              },
              {
                "type": "first_frame",
                "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
              }
            ]
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "title": "Kling 图生视频",
        "description": "Kling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n图生视频的 contents 必须包含非空prompt与first_frame，可同时传last_frame；首尾帧各最多1张。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。不接受settings.aspect_ratio。\n\n调试默认仅提交一个720p、4秒案例；切换案例可选1080p或其它素材场景，不会同时提交所有分辨率。创建后复制返回的data.id，到GET /tasks中查询。素材URL可替换；参考视频案例中的URL必须先替换。",
        "public_description_md": "Kling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n图生视频的 contents 必须包含非空prompt与first_frame，可同时传last_frame；首尾帧各最多1张。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。不接受settings.aspect_ratio。",
        "supported_models": [
          "kling-4.0",
          "kling-4.0-1080p"
        ],
        "response_examples": [
          {
            "key": "success",
            "summary": "成功",
            "value": {
              "code": 0,
              "message": "SUCCEED",
              "request_id": "request_example",
              "data": {
                "id": "task_example",
                "status": "submitted",
                "create_time": 1792710000000,
                "update_time": 1792710000000,
                "external_id": ""
              }
            }
          }
        ],
        "request_content_types": [
          "application/json"
        ],
        "presets": [
          {
            "key": "kling4_native_720p_first_frame",
            "label": "Kling 首帧图生视频 · 720p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。图片使用公开示例URL，可替换为你有权使用且可公开访问的HTTP(S)图片URL。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "720p",
                    "duration": 4
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
                    },
                    {
                      "type": "first_frame",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling4_native_720p_first_last",
            "label": "Kling 首尾帧图生视频 · 720p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。图片使用公开示例URL，可替换为你有权使用且可公开访问的HTTP(S)图片URL。首尾帧暂用同一张图演示循环，可分别替换为目标首帧与尾帧URL；不能同时加入参考图或参考视频。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "720p",
                    "duration": 4
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Create subtle natural motion that returns to the original pose and framing"
                    },
                    {
                      "type": "first_frame",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    },
                    {
                      "type": "last_frame",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling4_native_1080p_first_frame",
            "label": "Kling 首帧图生视频 · 1080p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。图片使用公开示例URL，可替换为你有权使用且可公开访问的HTTP(S)图片URL。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "1080p",
                    "duration": 4
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
                    },
                    {
                      "type": "first_frame",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling4_native_1080p_first_last",
            "label": "Kling 首尾帧图生视频 · 1080p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。图片使用公开示例URL，可替换为你有权使用且可公开访问的HTTP(S)图片URL。首尾帧暂用同一张图演示循环，可分别替换为目标首帧与尾帧URL；不能同时加入参考图或参考视频。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "1080p",
                    "duration": 4
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Create subtle natural motion that returns to the original pose and framing"
                    },
                    {
                      "type": "first_frame",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    },
                    {
                      "type": "last_frame",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    }
                  ]
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /omni-video/kling-4.0",
      "method": "POST",
      "path": "/omni-video/kling-4.0",
      "summary": "Kling 全能参考",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nKling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n全能参考的 contents 必须包含非空prompt与至少一个支持的媒体。历史首尾帧场景可传first_frame、last_frame或两者，但处理能力以当前可用模型能力为准；能力不匹配时拒绝，不会把帧图静默改成普通参考图。首尾帧新接入推荐使用图生视频入口。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。参考场景可组合refer_image参考图与feature_video参考视频。first_frame、last_frame、refer_image各最多1项，feature_video最多5项。暂不支持依赖id引用的多参考图场景。\n\n调试默认仅提交一个720p、4秒案例；切换案例可选1080p或其它素材场景，不会同时提交所有分辨率。创建后复制返回的data.id，到GET /tasks中查询。素材URL可替换；参考视频案例中的URL必须先替换。",
      "tags": [
        "视频生成Kling格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "settings",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "options",
          "required": false,
          "type": "object",
          "description": "可省略、传空对象或明确关闭水印。"
        },
        {
          "name": "contents",
          "required": true,
          "type": "array",
          "description": "必须同时包含非空prompt和支持的媒体；图生视频必须包含first_frame。first_frame/last_frame不能与refer_image/feature_video混用，否则返回400。各媒体数量限制见接口说明。历史首尾帧请求按当前可用模型能力校验；首尾帧新接入推荐图生视频入口。"
        }
      ],
      "supported_models": [
        "kling-4.0",
        "kling-4.0-1080p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "settings": {
              "resolution": "720p",
              "duration": 4,
              "aspect_ratio": "16:9"
            },
            "options": {},
            "contents": [
              {
                "type": "prompt",
                "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
              },
              {
                "type": "refer_image",
                "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
              }
            ]
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "title": "Kling 全能参考",
        "description": "Kling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n全能参考的 contents 必须包含非空prompt与至少一个支持的媒体。历史首尾帧场景可传first_frame、last_frame或两者，但处理能力以当前可用模型能力为准；能力不匹配时拒绝，不会把帧图静默改成普通参考图。首尾帧新接入推荐使用图生视频入口。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。参考场景可组合refer_image参考图与feature_video参考视频。first_frame、last_frame、refer_image各最多1项，feature_video最多5项。暂不支持依赖id引用的多参考图场景。\n\n调试默认仅提交一个720p、4秒案例；切换案例可选1080p或其它素材场景，不会同时提交所有分辨率。创建后复制返回的data.id，到GET /tasks中查询。素材URL可替换；参考视频案例中的URL必须先替换。",
        "public_description_md": "Kling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n全能参考的 contents 必须包含非空prompt与至少一个支持的媒体。历史首尾帧场景可传first_frame、last_frame或两者，但处理能力以当前可用模型能力为准；能力不匹配时拒绝，不会把帧图静默改成普通参考图。首尾帧新接入推荐使用图生视频入口。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。参考场景可组合refer_image参考图与feature_video参考视频。first_frame、last_frame、refer_image各最多1项，feature_video最多5项。暂不支持依赖id引用的多参考图场景。",
        "supported_models": [
          "kling-4.0",
          "kling-4.0-1080p"
        ],
        "response_examples": [
          {
            "key": "success",
            "summary": "成功",
            "value": {
              "code": 0,
              "message": "SUCCEED",
              "request_id": "request_example",
              "data": {
                "id": "task_example",
                "status": "submitted",
                "create_time": 1792710000000,
                "update_time": 1792710000000,
                "external_id": ""
              }
            }
          }
        ],
        "request_content_types": [
          "application/json"
        ],
        "presets": [
          {
            "key": "kling4_native_720p_refer_image",
            "label": "Kling 全能参考图 · 720p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。图片使用公开示例URL，可替换为你有权使用且可公开访问的HTTP(S)图片URL。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "720p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
                    },
                    {
                      "type": "refer_image",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling4_native_720p_feature_video",
            "label": "Kling 全能参考视频（需替换URL） · 720p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。参考视频URL是占位值，提交前必须替换为可公开访问的HTTP(S)视频URL；此案例不会随默认参考图案例提交。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "720p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
                    },
                    {
                      "type": "feature_video",
                      "url": "https://example.com/replace-with-reference-video.mp4"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling4_native_1080p_refer_image",
            "label": "Kling 全能参考图 · 1080p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。图片使用公开示例URL，可替换为你有权使用且可公开访问的HTTP(S)图片URL。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "1080p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
                    },
                    {
                      "type": "refer_image",
                      "url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling4_native_1080p_feature_video",
            "label": "Kling 全能参考视频（需替换URL） · 1080p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。参考视频URL是占位值，提交前必须替换为可公开访问的HTTP(S)视频URL；此案例不会随默认参考图案例提交。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "1080p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"
                    },
                    {
                      "type": "feature_video",
                      "url": "https://example.com/replace-with-reference-video.mp4"
                    }
                  ]
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "GET /suno/fetch/{task_id}",
      "method": "GET",
      "path": "/suno/fetch/{task_id}",
      "summary": "按 ID 查询音乐任务",
      "description": "通过 path `task_id` 查询音乐生成任务。\n\n音乐生成任务查询接口。创建接口返回的 `data` 即任务 ID，通过 `GET /suno/fetch/{task_id}` 查询单个任务。\n\n## 查询方式\n\n```http\nGET /suno/fetch/task_xxx\n```\n\n## 查询输出\n\n外层保持 new-api 任务结构：\n\n- `code`：成功时为 `success`。\n- `message`：错误或提示信息。\n- `data.task_id`：任务 ID。\n- `data.status`：任务状态，常见值 `NOT_START`、`SUBMITTED`、`QUEUED`、`IN_PROGRESS`、`SUCCESS`、`FAILURE`。\n- `data.progress`：任务进度。\n- `data.result_url`：成功后可用的结果地址，若上游返回多首歌曲，以 `data.data` 内片段为准。\n- `data.data`：上游音乐结果原始数据，通常包含歌曲片段数组或对象。\n\n成功态示例：\n\n```json\n{\n  \"code\": \"success\",\n  \"message\": \"\",\n  \"data\": {\n    \"task_id\": \"task_xxx\",\n    \"platform\": \"suno\",\n    \"action\": \"MUSIC\",\n    \"status\": \"SUCCESS\",\n    \"progress\": \"100%\",\n    \"result_url\": \"https://example.com/audio.mp3\",\n    \"properties\": {\n      \"upstream_model_name\": \"suno_music\",\n      \"origin_model_name\": \"suno-v5.5\"\n    },\n    \"data\": [\n      {\n        \"id\": \"clip_xxx\",\n        \"title\": \"夏日海风\",\n        \"audio_url\": \"https://example.com/audio.mp3\",\n        \"image_url\": \"https://example.com/cover.jpg\",\n        \"model_name\": \"suno-v5.5\",\n        \"metadata\": {\n          \"duration\": 180,\n          \"prompt\": \"轻快电子流行，夏日海边，女声 旋律\"\n        }\n      }\n    ]\n  }\n}\n```",
      "tags": [
        "音乐生成任务格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "task_id",
          "required": true,
          "schema": {
            "type": "string",
            "example": "task_xxx"
          },
          "description": "提交音乐任务返回的任务 ID。"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "task_id",
          "required": true,
          "type": "string",
          "description": "提交接口返回的任务 ID。"
        },
        {
          "name": "id",
          "required": false,
          "type": "string",
          "description": "`task_id` 兼容别名。"
        }
      ],
      "supported_models": [
        "suno_music"
      ],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "task_id": "task_xxx"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "音乐生成任务查询接口。通过 path 传入 `task_id`。",
        "public_description_md": "音乐生成任务查询接口。创建接口返回的 `data` 即任务 ID，通过 `GET /suno/fetch/{task_id}` 查询单个任务。\n\n## 查询方式\n\n```http\nGET /suno/fetch/task_xxx\n```\n\n## 查询输出\n\n外层保持 new-api 任务结构：\n\n- `code`：成功时为 `success`。\n- `message`：错误或提示信息。\n- `data.task_id`：任务 ID。\n- `data.status`：任务状态，常见值 `NOT_START`、`SUBMITTED`、`QUEUED`、`IN_PROGRESS`、`SUCCESS`、`FAILURE`。\n- `data.progress`：任务进度。\n- `data.result_url`：成功后可用的结果地址，若上游返回多首歌曲，以 `data.data` 内片段为准。\n- `data.data`：上游音乐结果原始数据，通常包含歌曲片段数组或对象。\n\n成功态示例：\n\n```json\n{\n  \"code\": \"success\",\n  \"message\": \"\",\n  \"data\": {\n    \"task_id\": \"task_xxx\",\n    \"platform\": \"suno\",\n    \"action\": \"MUSIC\",\n    \"status\": \"SUCCESS\",\n    \"progress\": \"100%\",\n    \"result_url\": \"https://example.com/audio.mp3\",\n    \"properties\": {\n      \"upstream_model_name\": \"suno_music\",\n      \"origin_model_name\": \"suno-v5.5\"\n    },\n    \"data\": [\n      {\n        \"id\": \"clip_xxx\",\n        \"title\": \"夏日海风\",\n        \"audio_url\": \"https://example.com/audio.mp3\",\n        \"image_url\": \"https://example.com/cover.jpg\",\n        \"model_name\": \"suno-v5.5\",\n        \"metadata\": {\n          \"duration\": 180,\n          \"prompt\": \"轻快电子流行，夏日海边，女声 旋律\"\n        }\n      }\n    ]\n  }\n}\n```",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "task_id",
            "type": "string",
            "required": true,
            "description": "提交接口返回的任务 ID。"
          },
          {
            "name": "id",
            "type": "string",
            "required": false,
            "description": "`task_id` 兼容别名。"
          }
        ],
        "response_field_docs": {
          "code": "成功时为 `success`。",
          "data.task_id": "任务 ID。",
          "data.status": "任务状态，常见值 `NOT_START`、`SUBMITTED`、`QUEUED`、`IN_PROGRESS`、`SUCCESS`、`FAILURE`。",
          "data.progress": "任务进度。",
          "data.result_url": "成功后可用的结果地址。",
          "data.data[].audio_url": "歌曲音频 URL。",
          "data.data[].image_url": "歌曲封面 URL。",
          "data.data[].title": "歌曲标题。",
          "data.data[].metadata.duration": "音频时长。",
          "message": "错误或提示信息。"
        },
        "response_examples": [
          {
            "key": "music_fetch_success",
            "summary": "音乐任务查询成功",
            "value": {
              "code": "success",
              "message": "",
              "data": {
                "task_id": "task_xxx",
                "platform": "suno",
                "action": "MUSIC",
                "status": "SUCCESS",
                "progress": "100%",
                "result_url": "https://example.com/audio.mp3",
                "properties": {
                  "upstream_model_name": "suno_music",
                  "origin_model_name": "suno-v5.5"
                },
                "data": [
                  {
                    "id": "clip_xxx",
                    "title": "夏日海风",
                    "audio_url": "https://example.com/audio.mp3",
                    "image_url": "https://example.com/cover.jpg",
                    "model_name": "suno-v5.5",
                    "metadata": {
                      "duration": 180,
                      "prompt": "轻快电子流行，夏日海边，女声 旋律"
                    }
                  }
                ]
              }
            }
          }
        ],
        "presets": [
          {
            "key": "suno_music_fetch_by_id",
            "label": "按 ID 查询音乐任务",
            "description": "通过 path task_id 查询音乐任务。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__path": {
                  "task_id": "task_xxx"
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /suno/submit/music",
      "method": "POST",
      "path": "/suno/submit/music",
      "summary": "创建音乐或声音生成任务",
      "description": "音乐与声音生成提交接口，兼容旧 `/suno/submit/music` 路径。返回任务 ID，后续通过 `/suno/fetch/{task_id}` 查询。\n\n音乐与声音生成任务提交接口。通过 `upstream_model` 传子模型名称。创建接口返回 `task_id`，随后用 `/suno/fetch/{task_id}` 查询输出。\n\n未传 `upstream_model`（或只传 `{\"model\":\"suno_music\"}`）时，默认使用 Suno v5.5。需要继续使用旧版 Suno 时，请显式传 `\"upstream_model\":\"suno-v5\"`。\n\nSeedMusic 使用同一提交和查询路径。传 `model: \"suno_music\"`、`upstream_model: \"sd-music-1.0-preview\"`、`prompt` 和可选整数 `duration`（30～360 秒，默认 30 秒）。提示词为 1～4000 个字符，成功后从片段的 `audio_url` 读取音频。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"sd-music-1.0-preview\",\n  \"prompt\": \"安静的钢琴曲，伴有轻柔的雨声\",\n  \"duration\": 60\n}\n```\n\n## 可用子模型\n\n| 类型 | `upstream_model` |\n| --- | --- |\n| 音乐 | `suno-v6` |\n| 文本生成音乐 | `sd-music-1.0-preview` |\n| 音乐 | `suno-v5.5` |\n| 音乐 | `suno-v5` |\n| 音乐 | `lyria-3-pro` |\n| 声音 | `seed-audio-1.0` |\n| 声音 | `minimax-speech-2.8-hd` |\n\n## 提示词描述模式\n\n适合只描述风格、情绪、语言、歌手类型和场景，由模型自动生成歌曲内容。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"suno-v6\",\n  \"prompt\": \"Create an energetic retro-pop DJ song about the artificial intelligence revolution.\",\n  \"make_instrumental\": false\n}\n```\n\n## 声音生成\n\nMiniMax Speech 可通过 `extraParams` 设置语音参数。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"minimax-speech-2.8-hd\",\n  \"prompt\": \"欢迎使用新版语音生成服务。\",\n  \"extraParams\": {\n    \"voice\": \"moss_audio_ce44fc67-7ce3-11f0-8de5-96e35d26fb85\",\n    \"outputFormat\": \"mp3\",\n    \"sampleRate\": 32000,\n    \"speed\": 1,\n    \"volume\": 1,\n    \"pitch\": 0\n  }\n}\n```\n\nMiniMax Speech 未传语音参数时，服务端默认发送上例中的 `voice`、`outputFormat=mp3`、`sampleRate=32000`、`speed=1`、`volume=1` 和 `pitch=0`。\n\nLyria 3 Pro 使用 `upstream_model=lyria-3-pro`：\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"lyria-3-pro\",\n  \"prompt\": \"Cinematic orchestral music with a hopeful finale.\"\n}\n```\n\n## 轻音乐或纯伴奏\n\n可使用 `light_music=true` 或 `make_instrumental=true`。`light_music` 表示偏轻音乐/背景音乐，`make_instrumental` 表示不生成演唱人声。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"minimax-music-v2.6\",\n  \"prompt\": \"Warm cafe background music with soft piano and strings, relaxing and cinematic.\",\n  \"light_music\": true,\n  \"make_instrumental\": true\n}\n```\n\n## 歌词高级模式\n\n适合业务侧已经准备好歌词，需要指定标题和风格标签。传 `custom_mode=true`，并使用 `lyrics` 提交歌词。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"mureka-v9\",\n  \"custom_mode\": true,\n  \"title\": \"Summer Sea Breeze\",\n  \"tags\": \"electro pop, female vocal, bright summer\",\n  \"lyrics\": \"[Verse]\\nSea breeze moves across the white sand\\n[Chorus]\\nTurn the summer into a beam of light\"\n}\n```\n\n## 查询\n\n创建成功后保存返回的 `data` 任务 ID，例如 `task_xxx`，调用 `GET /suno/fetch/{task_id}` 查询状态、音频地址、封面、标题、歌词和上游返回的原始片段信息。",
      "tags": [
        "音乐生成任务格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "固定传 `suno_music`。"
        },
        {
          "name": "upstream_model",
          "required": false,
          "type": "string",
          "description": "可传 `sd-music-1.0-preview`、`suno-v6` 或 `suno-v5.5`，默认 `suno-v5.5`。"
        },
        {
          "name": "prompt",
          "required": true,
          "type": "string",
          "description": "音乐或声音的描述提示词。SeedMusic 支持 1～4000 个字符。"
        },
        {
          "name": "duration",
          "required": false,
          "type": "integer",
          "description": "SeedMusic 单首时长为 30～360 秒，默认 30 秒。"
        },
        {
          "name": "extraParams",
          "required": false,
          "type": "object",
          "description": "MiniMax Speech 2.8 HD 的 `voice`、`outputFormat`、`sampleRate`、`speed`、`volume`、`pitch` 参数。"
        },
        {
          "name": "make_instrumental",
          "required": false,
          "type": "boolean",
          "description": "是否生成纯伴奏。"
        },
        {
          "name": "light_music",
          "required": false,
          "type": "boolean",
          "description": "是否按轻音乐/背景音乐方向生成。"
        },
        {
          "name": "pure_music",
          "required": false,
          "type": "boolean",
          "description": "是否按纯音乐方向生成。"
        },
        {
          "name": "custom_mode",
          "required": false,
          "type": "boolean",
          "description": "是否使用自定义模式。"
        },
        {
          "name": "title",
          "required": false,
          "type": "string",
          "description": "歌曲标题。"
        },
        {
          "name": "tags",
          "required": false,
          "type": "string",
          "description": "风格标签，例如 `electro pop, female vocal`。"
        },
        {
          "name": "lyrics",
          "required": false,
          "type": "string",
          "description": "歌词内容。"
        }
      ],
      "supported_models": [
        "suno_music"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "suno_music",
            "upstream_model": "sd-music-1.0-preview",
            "duration": 60,
            "prompt": "A quiet piano piece with gentle rain."
          }
        },
        {
          "__body": {
            "model": "suno_music",
            "upstream_model": "suno-v6",
            "prompt": "Create an energetic retro-pop DJ song about the artificial intelligence revolution.",
            "make_instrumental": false
          }
        },
        {
          "__body": {
            "model": "suno_music",
            "upstream_model": "suno-v5.5",
            "prompt": "Imitating \"Billie Jean,\" create a DJ song with the theme of \"the artificial intelligence revolution.\"",
            "make_instrumental": false
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "音乐与声音生成任务提交接口。通过 `upstream_model` 选择子模型。",
        "public_description_md": "音乐与声音生成任务提交接口。通过 `upstream_model` 传子模型名称。创建接口返回 `task_id`，随后用 `/suno/fetch/{task_id}` 查询输出。\n\n未传 `upstream_model`（或只传 `{\"model\":\"suno_music\"}`）时，默认使用 Suno v5.5。需要继续使用旧版 Suno 时，请显式传 `\"upstream_model\":\"suno-v5\"`。\n\nSeedMusic 使用同一提交和查询路径。传 `model: \"suno_music\"`、`upstream_model: \"sd-music-1.0-preview\"`、`prompt` 和可选整数 `duration`（30～360 秒，默认 30 秒）。提示词为 1～4000 个字符，成功后从片段的 `audio_url` 读取音频。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"sd-music-1.0-preview\",\n  \"prompt\": \"安静的钢琴曲，伴有轻柔的雨声\",\n  \"duration\": 60\n}\n```\n\n## 可用子模型\n\n| 类型 | `upstream_model` |\n| --- | --- |\n| 音乐 | `suno-v6` |\n| 文本生成音乐 | `sd-music-1.0-preview` |\n| 音乐 | `suno-v5.5` |\n| 音乐 | `suno-v5` |\n| 音乐 | `lyria-3-pro` |\n| 声音 | `seed-audio-1.0` |\n| 声音 | `minimax-speech-2.8-hd` |\n\n## 提示词描述模式\n\n适合只描述风格、情绪、语言、歌手类型和场景，由模型自动生成歌曲内容。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"suno-v6\",\n  \"prompt\": \"Create an energetic retro-pop DJ song about the artificial intelligence revolution.\",\n  \"make_instrumental\": false\n}\n```\n\n## 声音生成\n\nMiniMax Speech 可通过 `extraParams` 设置语音参数。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"minimax-speech-2.8-hd\",\n  \"prompt\": \"欢迎使用新版语音生成服务。\",\n  \"extraParams\": {\n    \"voice\": \"moss_audio_ce44fc67-7ce3-11f0-8de5-96e35d26fb85\",\n    \"outputFormat\": \"mp3\",\n    \"sampleRate\": 32000,\n    \"speed\": 1,\n    \"volume\": 1,\n    \"pitch\": 0\n  }\n}\n```\n\nMiniMax Speech 未传语音参数时，服务端默认发送上例中的 `voice`、`outputFormat=mp3`、`sampleRate=32000`、`speed=1`、`volume=1` 和 `pitch=0`。\n\nLyria 3 Pro 使用 `upstream_model=lyria-3-pro`：\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"lyria-3-pro\",\n  \"prompt\": \"Cinematic orchestral music with a hopeful finale.\"\n}\n```\n\n## 轻音乐或纯伴奏\n\n可使用 `light_music=true` 或 `make_instrumental=true`。`light_music` 表示偏轻音乐/背景音乐，`make_instrumental` 表示不生成演唱人声。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"minimax-music-v2.6\",\n  \"prompt\": \"Warm cafe background music with soft piano and strings, relaxing and cinematic.\",\n  \"light_music\": true,\n  \"make_instrumental\": true\n}\n```\n\n## 歌词高级模式\n\n适合业务侧已经准备好歌词，需要指定标题和风格标签。传 `custom_mode=true`，并使用 `lyrics` 提交歌词。\n\n```json\n{\n  \"model\": \"suno_music\",\n  \"upstream_model\": \"mureka-v9\",\n  \"custom_mode\": true,\n  \"title\": \"Summer Sea Breeze\",\n  \"tags\": \"electro pop, female vocal, bright summer\",\n  \"lyrics\": \"[Verse]\\nSea breeze moves across the white sand\\n[Chorus]\\nTurn the summer into a beam of light\"\n}\n```\n\n## 查询\n\n创建成功后保存返回的 `data` 任务 ID，例如 `task_xxx`，调用 `GET /suno/fetch/{task_id}` 查询状态、音频地址、封面、标题、歌词和上游返回的原始片段信息。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "固定传 `suno_music`。"
          },
          {
            "name": "upstream_model",
            "type": "string",
            "required": false,
            "description": "可传 `sd-music-1.0-preview`、`suno-v6` 或 `suno-v5.5`，默认 `suno-v5.5`。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": true,
            "description": "音乐或声音的描述提示词。SeedMusic 支持 1～4000 个字符。"
          },
          {
            "name": "duration",
            "type": "integer",
            "required": false,
            "description": "SeedMusic 单首时长为 30～360 秒，默认 30 秒。"
          },
          {
            "name": "extraParams",
            "type": "object",
            "required": false,
            "description": "MiniMax Speech 2.8 HD 的 `voice`、`outputFormat`、`sampleRate`、`speed`、`volume`、`pitch` 参数。"
          },
          {
            "name": "make_instrumental",
            "type": "boolean",
            "required": false,
            "description": "是否生成纯伴奏。"
          },
          {
            "name": "light_music",
            "type": "boolean",
            "required": false,
            "description": "是否按轻音乐/背景音乐方向生成。"
          },
          {
            "name": "pure_music",
            "type": "boolean",
            "required": false,
            "description": "是否按纯音乐方向生成。"
          },
          {
            "name": "custom_mode",
            "type": "boolean",
            "required": false,
            "description": "是否使用自定义模式。"
          },
          {
            "name": "title",
            "type": "string",
            "required": false,
            "description": "歌曲标题。"
          },
          {
            "name": "tags",
            "type": "string",
            "required": false,
            "description": "风格标签，例如 `electro pop, female vocal`。"
          },
          {
            "name": "lyrics",
            "type": "string",
            "required": false,
            "description": "歌词内容。"
          }
        ],
        "response_field_docs": {
          "code": "成功时为 `success`。",
          "data": "任务 ID，用于后续查询。",
          "message": "错误或提示信息。"
        },
        "response_examples": [
          {
            "key": "music_submit_success",
            "summary": "音乐生成提交成功",
            "value": {
              "code": "success",
              "message": "",
              "data": "task_xxx"
            }
          }
        ],
        "presets": [
          {
            "key": "seedmusic_single_track",
            "label": "SeedMusic 单首音乐",
            "description": "SeedMusic 单首音乐",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "sd-music-1.0-preview",
                  "duration": 60,
                  "prompt": "A quiet piano piece with gentle rain."
                }
              }
            ]
          },
          {
            "key": "music_submit_suno_v6",
            "label": "Suno v6 音乐生成",
            "description": "指定 Suno v6 根据提示词生成歌曲。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "suno-v6",
                  "prompt": "Create an energetic retro-pop DJ song about the artificial intelligence revolution.",
                  "make_instrumental": false
                }
              }
            ]
          },
          {
            "key": "music_submit_prompt",
            "label": "Suno v5.5 音乐生成",
            "description": "使用默认新版 Suno v5.5 根据提示词生成歌曲。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "suno-v5.5",
                  "prompt": "Imitating \"Billie Jean,\" create a DJ song with the theme of \"the artificial intelligence revolution.\"",
                  "make_instrumental": false
                }
              }
            ]
          },
          {
            "key": "music_submit_lyria",
            "label": "Lyria 3 Pro 音乐生成",
            "description": "使用 Lyria 3 Pro 根据提示词生成音乐。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "lyria-3-pro",
                  "prompt": "Cinematic orchestral music with a hopeful finale."
                }
              }
            ]
          },
          {
            "key": "audio_submit_seed",
            "label": "Seed Audio 1.0 声音生成",
            "description": "使用 Seed Audio 1.0 根据提示词生成声音。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "seed-audio-1.0",
                  "prompt": "清晨海边的浪声与远处海鸥声。"
                }
              }
            ]
          },
          {
            "key": "audio_submit_minimax_speech",
            "label": "MiniMax Speech 2.8 HD",
            "description": "生成高清语音，并通过 extraParams 覆盖音色与输出参数。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "minimax-speech-2.8-hd",
                  "prompt": "欢迎使用新版语音生成服务。",
                  "extraParams": {
                    "voice": "moss_audio_ce44fc67-7ce3-11f0-8de5-96e35d26fb85",
                    "outputFormat": "mp3",
                    "sampleRate": 32000,
                    "speed": 1,
                    "volume": 1,
                    "pitch": 0
                  }
                }
              }
            ]
          },
          {
            "key": "music_submit_light",
            "label": "轻音乐生成",
            "description": "生成轻音乐或纯伴奏背景音乐。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "minimax-music-v2.6",
                  "prompt": "Warm cafe background music with soft piano and strings, relaxing and cinematic.",
                  "light_music": true,
                  "make_instrumental": true
                }
              }
            ]
          },
          {
            "key": "music_submit_lyrics",
            "label": "歌词高级模式",
            "description": "传入标题、风格标签和完整歌词生成歌曲。",
            "models": [
              "suno_music"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "suno_music",
                  "upstream_model": "mureka-v9",
                  "custom_mode": true,
                  "title": "Summer Sea Breeze",
                  "tags": "electro pop, female vocal, bright summer",
                  "lyrics": "[Verse]\nSea breeze moves across the white sand\n[Chorus]\nTurn the summer into a beam of light"
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "GET /tasks",
      "method": "GET",
      "path": "/tasks",
      "summary": "批量查询 Kling 任务",
      "description": "使用创建接口返回的本站任务ID。task_ids为逗号分隔的1至100个唯一ID；只查询当前令牌所属用户的Kling 4.0 / 4.5 Preview任务。任意ID不存在、不属于当前用户或不是Kling 4.0 / 4.5 Preview任务时整体返回404。data始终为数组，完成后的outputs包含视频URL。不支持external_task_ids或POST /tasks列表查询。\n\nKling 4.5 Preview: 使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
      "tags": [
        "视频生成Kling格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [
        {
          "name": "task_ids",
          "required": true,
          "schema": {
            "type": "string",
            "example": "task_example_1,task_example_2"
          },
          "description": ""
        }
      ],
      "header_params": [],
      "body_params": [],
      "supported_models": [
        "kling-4.0",
        "kling-4.0-1080p",
        "kling-pre-4.5-480p",
        "kling-pre-4.5-1080p"
      ],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__query": {
            "task_ids": "REPLACE_WITH_CREATED_TASK_ID"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "title": "批量查询 Kling 任务",
        "description": "使用创建接口返回的本站任务ID。task_ids为逗号分隔的1至100个唯一ID；只查询当前令牌所属用户的Kling 4.0 / 4.5 Preview任务。任意ID不存在、不属于当前用户或不是Kling 4.0 / 4.5 Preview任务时整体返回404。data始终为数组，完成后的outputs包含视频URL。不支持external_task_ids或POST /tasks列表查询。\n\nKling 4.5 Preview: 使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
        "public_description_md": "使用创建接口返回的本站任务ID。task_ids为逗号分隔的1至100个唯一ID；只查询当前令牌所属用户的Kling 4.0 / 4.5 Preview任务。任意ID不存在、不属于当前用户或不是Kling 4.0 / 4.5 Preview任务时整体返回404。data始终为数组，完成后的outputs包含视频URL。不支持external_task_ids或POST /tasks列表查询。\n\nKling 4.5 Preview: 使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
        "supported_models": [
          "kling-4.0",
          "kling-4.0-1080p",
          "kling-pre-4.5-480p",
          "kling-pre-4.5-1080p"
        ],
        "response_examples": [
          {
            "key": "success",
            "summary": "成功",
            "value": {
              "code": 0,
              "message": "SUCCEED",
              "request_id": "request_example",
              "data": [
                {
                  "id": "task_example",
                  "status": "succeeded",
                  "create_time": 1792710000000,
                  "update_time": 1792710000000,
                  "external_id": "",
                  "message": "",
                  "outputs": [
                    {
                      "type": "video",
                      "id": "video_example",
                      "url": "https://example.com/result.mp4",
                      "duration": "10"
                    }
                  ]
                }
              ]
            }
          }
        ],
        "presets": [
          {
            "key": "kling_native_query_single",
            "label": "查询一个任务",
            "description": "将 task_ids 替换为创建接口返回的 data.id。",
            "cases": [
              {
                "__query": {
                  "task_ids": "REPLACE_WITH_CREATED_TASK_ID"
                }
              }
            ]
          },
          {
            "key": "kling_native_query_batch",
            "label": "批量查询任务",
            "description": "填写同一用户创建的多个 data.id，以英文逗号分隔；这是一条批量查询请求。",
            "cases": [
              {
                "__query": {
                  "task_ids": "REPLACE_WITH_CREATED_TASK_ID_1,REPLACE_WITH_CREATED_TASK_ID_2"
                }
              }
            ]
          }
        ],
        "test_docs_presets": [
          {
            "key": "kling_native_query_single",
            "label": "查询一个任务",
            "description": "将 task_ids 替换为创建接口返回的 data.id。",
            "cases": [
              {
                "__query": {
                  "task_ids": "REPLACE_WITH_CREATED_TASK_ID"
                }
              }
            ]
          },
          {
            "key": "kling_native_query_batch",
            "label": "批量查询任务",
            "description": "填写同一用户创建的多个 data.id，以英文逗号分隔；这是一条批量查询请求。",
            "cases": [
              {
                "__query": {
                  "task_ids": "REPLACE_WITH_CREATED_TASK_ID_1,REPLACE_WITH_CREATED_TASK_ID_2"
                }
              }
            ]
          }
        ],
        "test_docs_description": "将task_ids中的占位值替换为创建接口返回的data.id；单个ID查询一个任务，多个ID用英文逗号分隔。无需model字段，不要填视频ID或外部任务ID。"
      }
    },
    {
      "id": "POST /text-to-video/kling-4.0",
      "method": "POST",
      "path": "/text-to-video/kling-4.0",
      "summary": "Kling 文生视频",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\nKling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n文生视频传顶层 prompt，不需要 contents。\n\n调试默认仅提交一个720p、4秒案例；切换案例可选1080p或其它素材场景，不会同时提交所有分辨率。创建后复制返回的data.id，到GET /tasks中查询。素材URL可替换；参考视频案例中的URL必须先替换。",
      "tags": [
        "视频生成Kling格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "settings",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "options",
          "required": false,
          "type": "object",
          "description": "可省略、传空对象或明确关闭水印。"
        },
        {
          "name": "prompt",
          "required": true,
          "type": "string",
          "description": ""
        }
      ],
      "supported_models": [
        "kling-4.0",
        "kling-4.0-1080p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "settings": {
              "resolution": "720p",
              "duration": 4,
              "aspect_ratio": "16:9"
            },
            "options": {},
            "prompt": "A cinematic coastal landscape, gentle waves and a slow smooth camera movement"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "title": "Kling 文生视频",
        "description": "Kling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n文生视频传顶层 prompt，不需要 contents。\n\n调试默认仅提交一个720p、4秒案例；切换案例可选1080p或其它素材场景，不会同时提交所有分辨率。创建后复制返回的data.id，到GET /tasks中查询。素材URL可替换；参考视频案例中的URL必须先替换。",
        "public_description_md": "Kling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。模型默认音画同出。当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。不支持 middle_frame、base_video、element、回调或自定义外部任务ID；非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。\n\n文生视频传顶层 prompt，不需要 contents。",
        "supported_models": [
          "kling-4.0",
          "kling-4.0-1080p"
        ],
        "response_examples": [
          {
            "key": "success",
            "summary": "成功",
            "value": {
              "code": 0,
              "message": "SUCCEED",
              "request_id": "request_example",
              "data": {
                "id": "task_example",
                "status": "submitted",
                "create_time": 1792710000000,
                "update_time": 1792710000000,
                "external_id": ""
              }
            }
          }
        ],
        "request_content_types": [
          "application/json"
        ],
        "presets": [
          {
            "key": "kling4_native_720p_text",
            "label": "Kling 文生视频 · 720p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "720p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "prompt": "A cinematic coastal landscape, gentle waves and a slow smooth camera movement"
                }
              }
            ]
          },
          {
            "key": "kling4_native_1080p_text",
            "label": "Kling 文生视频 · 1080p · 4秒",
            "description": "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "1080p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "prompt": "A cinematic coastal landscape, gentle waves and a slow smooth camera movement"
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /v1/chat/completions",
      "method": "POST",
      "path": "/v1/chat/completions",
      "summary": "创建聊天对话",
      "description": "根据对话历史创建模型响应。支持流式和非流式响应。\n\n兼容 OpenAI Chat Completions API。",
      "tags": [
        "OpenAI格式(Chat)"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "模型 ID"
        },
        {
          "name": "messages",
          "required": true,
          "type": "array",
          "description": "对话消息列表"
        },
        {
          "name": "temperature",
          "required": false,
          "type": "number",
          "description": "采样温度"
        },
        {
          "name": "top_p",
          "required": false,
          "type": "number",
          "description": "核采样参数"
        },
        {
          "name": "n",
          "required": false,
          "type": "integer",
          "description": "生成数量"
        },
        {
          "name": "stream",
          "required": false,
          "type": "boolean",
          "description": "是否流式响应"
        },
        {
          "name": "stream_options",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "stop",
          "required": false,
          "type": "",
          "description": "停止序列"
        },
        {
          "name": "max_tokens",
          "required": false,
          "type": "integer",
          "description": "最大生成 Token 数"
        },
        {
          "name": "max_completion_tokens",
          "required": false,
          "type": "integer",
          "description": "最大补全 Token 数"
        },
        {
          "name": "presence_penalty",
          "required": false,
          "type": "number",
          "description": ""
        },
        {
          "name": "frequency_penalty",
          "required": false,
          "type": "number",
          "description": ""
        },
        {
          "name": "logit_bias",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "user",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "tools",
          "required": false,
          "type": "array",
          "description": ""
        },
        {
          "name": "tool_choice",
          "required": false,
          "type": "",
          "description": ""
        },
        {
          "name": "response_format",
          "required": false,
          "type": "",
          "description": ""
        },
        {
          "name": "seed",
          "required": false,
          "type": "integer",
          "description": ""
        },
        {
          "name": "modalities",
          "required": false,
          "type": "array",
          "description": ""
        },
        {
          "name": "audio",
          "required": false,
          "type": "object",
          "description": ""
        }
      ],
      "supported_models": [
        "gpt-4"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "gpt-4",
            "messages": [
              {
                "role": "system",
                "content": "",
                "name": "",
                "tool_calls": [
                  {
                    "id": "",
                    "type": "function",
                    "function": {
                      "name": "",
                      "arguments": ""
                    }
                  }
                ],
                "tool_call_id": "",
                "reasoning_content": ""
              }
            ],
            "temperature": 1,
            "top_p": 1,
            "n": 1,
            "stream": false,
            "stream_options": {
              "include_usage": true
            },
            "stop": "",
            "max_tokens": 1,
            "max_completion_tokens": 1,
            "presence_penalty": 0,
            "frequency_penalty": 0,
            "logit_bias": {},
            "user": "",
            "tools": [
              {
                "type": "function",
                "function": {
                  "name": "",
                  "description": "",
                  "parameters": {}
                }
              }
            ],
            "tool_choice": "none",
            "response_format": {
              "type": "text",
              "json_schema": {}
            },
            "seed": 1,
            "modalities": [
              "text"
            ],
            "audio": {
              "voice": "",
              "format": ""
            }
          }
        },
        {
          "__body": {
            "model": "gpt-4",
            "messages": [
              {
                "role": "system",
                "content": "",
                "name": "",
                "tool_calls": [
                  {
                    "id": "",
                    "type": "function",
                    "function": {
                      "name": "",
                      "arguments": ""
                    }
                  }
                ],
                "tool_call_id": "",
                "reasoning_content": ""
              }
            ],
            "temperature": 1,
            "top_p": 1,
            "n": 1,
            "stream": false,
            "stream_options": {
              "include_usage": true
            },
            "stop": "",
            "max_tokens": 1,
            "max_completion_tokens": 1,
            "presence_penalty": 0,
            "frequency_penalty": 0,
            "logit_bias": {},
            "user": "",
            "tools": [
              {
                "type": "function",
                "function": {
                  "name": "",
                  "description": "",
                  "parameters": {}
                }
              }
            ],
            "tool_choice": "none",
            "response_format": {
              "type": "text",
              "json_schema": {}
            },
            "seed": 1,
            "modalities": [
              "text"
            ],
            "audio": {
              "voice": "",
              "format": ""
            }
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {}
    },
    {
      "id": "POST /v1/images/edits",
      "method": "POST",
      "path": "/v1/images/edits",
      "summary": "编辑图像（OpenAI Dall-E兼容）",
      "description": "OpenAI Dall-E格式图片编辑接口。\n\n- `POST /v1/images/edits`：编辑图片\n\n标准鉴权头：\n- `Content-Type: application/json`\n\n- `model: string`：必填，对外模型名\n- `prompt: string`：推荐，图片生成描述\n- `n: number`：可选，生成张数\n- `size: string`：可选，尺寸或分辨率表达\n- `quality: string`：可选，质量等级\n- `response_format: string`：可选，返回格式\n\n常用兼容扩展参数：\n- `image`\n- `image_url`\n- `image_urls`\n- `image_list`\n- `subject_image_list`\n- `scene_image`\n- `style_image`\n- `negative_prompt`\n- `aspect_ratio`\n- `resolution`\n- `callback_url`\n- `external_task_id`\n\n### 3.1 Nano Banana 系列\n\n对外模型：\n- `nano-banana`\n- `nano-banana-pro`\n- `nano-banana-pro-2k`\n- `nano-banana-pro-4k`\n- `nano-banana-2`\n- `nano-banana-2-2k`\n- `nano-banana-2-4k`\n\n能力说明：\n- `nano-banana`：基础文生图，也兼容图编辑\n- `nano-banana-pro*`：更高质量版本\n- `nano-banana-2*`：更新版本族\n- `*-2k` / `*-4k`：高分辨率型号\n\n常用参数：\n- 文生图：`model + prompt`\n- 图编辑：`model + prompt + image`，也兼容 `image_urls`\n- 常用扩展：`n` `size` `quality` `response_format`\n\n示例：\n\n```json\n{\n  \"model\": \"nano-banana\",\n  \"prompt\": \"a cute cat running in cloud\",\n  \"n\": 1,\n  \"size\": \"1024x1792\"\n}\n```\n\n```json\n{\n  \"model\": \"nano-banana-pro\",\n  \"prompt\": \"把主体改成赛博朋克夜景\",\n  \"image\": \"https://example.com/input.png\",\n  \"n\": 1\n}\n```\n\n### 3.2 Seedream 系列\n\n对外模型：\n- `doubao-seedream-3-0-t2i-250415`\n- `doubao-seedream-4-0-250828`\n- `doubao-seedream-4-5-251128`\n- `doubao-seedream-5-0-260128`\n\n能力说明：\n- 统一按文生图调用\n- 建议优先传标准参数：`prompt + model + size/aspect_ratio`\n\n常用参数：\n- `model + prompt`\n- 可选：`size` `aspect_ratio` `n`\n\n### 3.3 Kolors 虚拟试衣\n\n这是独立虚拟试衣服务，不属于 Kling 视频模型版本。\n支持 `kolors-virtual-try-on-v1`、`kolors-virtual-try-on-v1-5`。\n最小入参为 `model + human_image + cloth_image`，不需要 `model_name`。\n\n```json\n{\n  \"model\": \"kolors-virtual-try-on-v1\",\n  \"human_image\": \"https://example.com/human.jpg\",\n  \"cloth_image\": \"https://example.com/cloth.jpg\"\n}\n```\n\n{/* december-models:start */}\n\n### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。\n\n`mj-v8.2`\n\n`POST /v1/images/generations` · `POST /v1/images/edits` · `POST /v1/responses`\n\n`GET /v1/responses/{response_id}`\n\n```json\n{\n  \"model\": \"mj-v8.2\",\n  \"prompt\": \"四种简洁的几何海报构图\",\n  \"n\": 4,\n  \"ratio\": \"1:1\",\n  \"image_urls\": [\n    \"https://example.com/reference.png\"\n  ]\n}\n```\n\n{/* december-models:end */}\n",
      "tags": [
        "图片生成OpenAI DALL-E格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "对外图片模型名称。"
        },
        {
          "name": "image",
          "required": false,
          "type": "string|binary",
          "description": "单图输入，常用于图生图与扩图。"
        },
        {
          "name": "mask",
          "required": false,
          "type": "string",
          "description": "可选遮罩图"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "图片生成描述。"
        },
        {
          "name": "n",
          "required": false,
          "type": "integer",
          "description": "生成张数。"
        },
        {
          "name": "size",
          "required": false,
          "type": "string",
          "description": "尺寸或分辨率表达。"
        },
        {
          "name": "response_format",
          "required": false,
          "type": "string",
          "description": "返回格式。"
        },
        {
          "name": "user",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "quality",
          "required": false,
          "type": "string",
          "description": "质量等级。"
        },
        {
          "name": "image_urls",
          "required": false,
          "type": "array[string]",
          "description": "多图输入 URL 列表。"
        },
        {
          "name": "human_image",
          "required": false,
          "type": "string|binary",
          "description": "Kolors 虚拟试衣人体图。"
        },
        {
          "name": "cloth_image",
          "required": false,
          "type": "string|binary",
          "description": "Kolors 虚拟试衣服装图。"
        }
      ],
      "supported_models": [
        "nano-banana",
        "doubao-seedream-3-0-t2i-250415",
        "seedream-5.0-flash",
        "seedream-5.0-pro",
        "seedream-5.5",
        "kolors-virtual-try-on-v1",
        "kolors-virtual-try-on-v1-5",
        "dall-e-2",
        "mj-v8.2"
      ],
      "request_content_types": [
        "multipart/form-data",
        "application/json"
      ],
      "default_content_type": "multipart/form-data",
      "default_cases": [
        {
          "__body": {
            "model": "nano-banana",
            "prompt": "去掉背景",
            "image": "@file:image",
            "response_format": "url"
          }
        },
        {
          "__body": {
            "model": "nano-banana",
            "prompt": "去掉背景",
            "image": "@file:image",
            "mask": "@file:mask",
            "response_format": "url"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "补充 /v1/images/generations 与 /v1/images/edits 的公开请求骨架和推荐验证模板，供 new-api-docs 与 test_docs.html 共同读取。",
        "request_content_types": [
          "application/json",
          "multipart/form-data"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "对外图片模型名称。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "图片生成描述。"
          },
          {
            "name": "n",
            "type": "integer",
            "required": false,
            "description": "生成张数。"
          },
          {
            "name": "size",
            "type": "string",
            "required": false,
            "description": "尺寸或分辨率表达。"
          },
          {
            "name": "quality",
            "type": "string",
            "required": false,
            "description": "质量等级。"
          },
          {
            "name": "response_format",
            "type": "string",
            "required": false,
            "description": "返回格式。"
          },
          {
            "name": "image",
            "type": "string|binary",
            "required": false,
            "description": "单图输入，常用于图生图与扩图。"
          },
          {
            "name": "image_urls",
            "type": "array[string]",
            "required": false,
            "description": "多图输入 URL 列表。"
          },
          {
            "name": "human_image",
            "type": "string|binary",
            "required": false,
            "description": "Kolors 虚拟试衣人体图。"
          },
          {
            "name": "cloth_image",
            "type": "string|binary",
            "required": false,
            "description": "Kolors 虚拟试衣服装图。"
          }
        ],
        "dynamic_notes": [
          "图生图、多图生图和扩图按模型能力选择请求字段。",
          "当客户端需要上传本地图片时，优先使用 multipart/form-data；纯 URL 场景可直接使用 application/json。"
        ],
        "presets": [
          {
            "key": "nano_banana_text2img",
            "label": "Nano Banana 文生图",
            "description": "基础 OpenAI 图片生成示例。",
            "models": [
              "nano-banana"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "nano-banana",
                  "prompt": "a cute cat running in cloud",
                  "n": 1,
                  "size": "1024x1792"
                }
              }
            ]
          },
          {
            "key": "seedream_text2img",
            "label": "Seedream 文生图",
            "description": "豆包 Seedream 文生图示例。",
            "models": [
              "doubao-seedream-3-0-t2i-250415",
              "seedream-5.0-flash",
              "seedream-5.0-pro",
              "seedream-5.5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedream-3-0-t2i-250415",
                  "prompt": "一张电影感海边日落人像",
                  "size": "1536x1024",
                  "n": 1
                }
              }
            ]
          },
          {
            "key": "seedream_canvas_generation",
            "label": "Seedream 文生图",
            "description": "Seedream 文生图",
            "models": [
              "seedream-5.0-flash",
              "seedream-5.0-pro",
              "seedream-5.5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "seedream-5.5",
                  "prompt": "A mountain lake in morning light.",
                  "size": "2k"
                }
              }
            ]
          },
          {
            "key": "kolors_virtual_try_on",
            "label": "Kolors 虚拟试衣",
            "description": "独立虚拟试衣服务。",
            "models": [
              "kolors-virtual-try-on-v1",
              "kolors-virtual-try-on-v1-5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kolors-virtual-try-on-v1",
                  "human_image": "https://example.com/human.jpg",
                  "cloth_image": "https://example.com/cloth.jpg"
                }
              }
            ]
          },
          {
            "key": "december_mj_v8_2",
            "label": "mj-v8.2",
            "description": "### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。",
            "models": [
              "mj-v8.2"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "mj-v8.2",
                  "prompt": "四种简洁的几何海报构图",
                  "n": 4,
                  "ratio": "1:1",
                  "image_urls": [
                    "https://example.com/reference.png"
                  ]
                }
              }
            ]
          }
        ],
        "public_description_md": "- `POST /v1/images/edits`：编辑图片\n\n标准鉴权头：\n- `Content-Type: application/json`\n\n- `model: string`：必填，对外模型名\n- `prompt: string`：推荐，图片生成描述\n- `n: number`：可选，生成张数\n- `size: string`：可选，尺寸或分辨率表达\n- `quality: string`：可选，质量等级\n- `response_format: string`：可选，返回格式\n\n常用兼容扩展参数：\n- `image`\n- `image_url`\n- `image_urls`\n- `image_list`\n- `subject_image_list`\n- `scene_image`\n- `style_image`\n- `negative_prompt`\n- `aspect_ratio`\n- `resolution`\n- `callback_url`\n- `external_task_id`\n\n### 3.1 Nano Banana 系列\n\n对外模型：\n- `nano-banana`\n- `nano-banana-pro`\n- `nano-banana-pro-2k`\n- `nano-banana-pro-4k`\n- `nano-banana-2`\n- `nano-banana-2-2k`\n- `nano-banana-2-4k`\n\n能力说明：\n- `nano-banana`：基础文生图，也兼容图编辑\n- `nano-banana-pro*`：更高质量版本\n- `nano-banana-2*`：更新版本族\n- `*-2k` / `*-4k`：高分辨率型号\n\n常用参数：\n- 文生图：`model + prompt`\n- 图编辑：`model + prompt + image`，也兼容 `image_urls`\n- 常用扩展：`n` `size` `quality` `response_format`\n\n示例：\n\n```json\n{\n  \"model\": \"nano-banana\",\n  \"prompt\": \"a cute cat running in cloud\",\n  \"n\": 1,\n  \"size\": \"1024x1792\"\n}\n```\n\n```json\n{\n  \"model\": \"nano-banana-pro\",\n  \"prompt\": \"把主体改成赛博朋克夜景\",\n  \"image\": \"https://example.com/input.png\",\n  \"n\": 1\n}\n```\n\n### 3.2 Seedream 系列\n\n对外模型：\n- `doubao-seedream-3-0-t2i-250415`\n- `doubao-seedream-4-0-250828`\n- `doubao-seedream-4-5-251128`\n- `doubao-seedream-5-0-260128`\n\n能力说明：\n- 统一按文生图调用\n- 建议优先传标准参数：`prompt + model + size/aspect_ratio`\n\n常用参数：\n- `model + prompt`\n- 可选：`size` `aspect_ratio` `n`\n\n### 3.3 Kolors 虚拟试衣\n\n这是独立虚拟试衣服务，不属于 Kling 视频模型版本。\n支持 `kolors-virtual-try-on-v1`、`kolors-virtual-try-on-v1-5`。\n最小入参为 `model + human_image + cloth_image`，不需要 `model_name`。\n\n```json\n{\n  \"model\": \"kolors-virtual-try-on-v1\",\n  \"human_image\": \"https://example.com/human.jpg\",\n  \"cloth_image\": \"https://example.com/cloth.jpg\"\n}\n```\n\n{/* december-models:start */}\n\n### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。\n\n`mj-v8.2`\n\n`POST /v1/images/generations` · `POST /v1/images/edits` · `POST /v1/responses`\n\n`GET /v1/responses/{response_id}`\n\n```json\n{\n  \"model\": \"mj-v8.2\",\n  \"prompt\": \"四种简洁的几何海报构图\",\n  \"n\": 4,\n  \"ratio\": \"1:1\",\n  \"image_urls\": [\n    \"https://example.com/reference.png\"\n  ]\n}\n```\n\n{/* december-models:end */}\n",
        "request_field_docs": {
          "model: string": "必填，对外模型名",
          "prompt: string": "推荐，图片生成描述",
          "n: number": "可选，生成张数",
          "size: string": "可选，尺寸或分辨率表达",
          "quality: string": "可选，质量等级",
          "response_format: string": "可选，返回格式"
        },
        "response_field_docs": {},
        "error_description_md": "Error fields: `error.code`, `error.message`."
      }
    },
    {
      "id": "POST /v1/images/generations",
      "method": "POST",
      "path": "/v1/images/generations",
      "summary": "生成图像（OpenAI Dall-E兼容）",
      "description": "OpenAI Dall-E格式图片生成接口。\n\n- `POST /v1/images/generations`：创建图片生成任务\n\n标准鉴权头：\n- `Content-Type: application/json`\n\n- `model: string`：必填，对外模型名\n- `prompt: string`：推荐，图片生成描述\n- `n: number`：可选，生成张数\n- `size: string`：可选，尺寸或分辨率表达\n- `quality: string`：可选，质量等级\n- `response_format: string`：可选，返回格式\n\n常用兼容扩展参数：\n- `image`\n- `image_url`\n- `image_urls`\n- `image_list`\n- `subject_image_list`\n- `scene_image`\n- `style_image`\n- `negative_prompt`\n- `aspect_ratio`\n- `resolution`\n- `callback_url`\n- `external_task_id`\n\n### 3.1 Nano Banana 系列\n\n对外模型：\n- `nano-banana`\n- `nano-banana-pro`\n- `nano-banana-pro-2k`\n- `nano-banana-pro-4k`\n- `nano-banana-2`\n- `nano-banana-2-2k`\n- `nano-banana-2-4k`\n\n能力说明：\n- `nano-banana`：基础文生图，也兼容图编辑\n- `nano-banana-pro*`：更高质量版本\n- `nano-banana-2*`：更新版本族\n- `*-2k` / `*-4k`：高分辨率型号\n\n常用参数：\n- 文生图：`model + prompt`\n- 图编辑：`model + prompt + image`，也兼容 `image_urls`\n- 常用扩展：`n` `size` `quality` `response_format`\n\n示例：\n\n```json\n{\n  \"model\": \"nano-banana\",\n  \"prompt\": \"a cute cat running in cloud\",\n  \"n\": 1,\n  \"size\": \"1024x1792\"\n}\n```\n\n```json\n{\n  \"model\": \"nano-banana-pro\",\n  \"prompt\": \"把主体改成赛博朋克夜景\",\n  \"image\": \"https://example.com/input.png\",\n  \"n\": 1\n}\n```\n\n### 3.2 Seedream 系列\n\n对外模型：\n- `doubao-seedream-3-0-t2i-250415`\n- `doubao-seedream-4-0-250828`\n- `doubao-seedream-4-5-251128`\n- `doubao-seedream-5-0-260128`\n\n能力说明：\n- 统一按文生图调用\n- 建议优先传标准参数：`prompt + model + size/aspect_ratio`\n\n常用参数：\n- `model + prompt`\n- 可选：`size` `aspect_ratio` `n`\n\n### 3.3 Kolors 虚拟试衣\n\n这是独立虚拟试衣服务，不属于 Kling 视频模型版本。\n支持 `kolors-virtual-try-on-v1`、`kolors-virtual-try-on-v1-5`。\n最小入参为 `model + human_image + cloth_image`，不需要 `model_name`。\n\n```json\n{\n  \"model\": \"kolors-virtual-try-on-v1\",\n  \"human_image\": \"https://example.com/human.jpg\",\n  \"cloth_image\": \"https://example.com/cloth.jpg\"\n}\n```\n\n{/* december-models:start */}\n\n### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。\n\n`mj-v8.2`\n\n`POST /v1/images/generations` · `POST /v1/images/edits` · `POST /v1/responses`\n\n`GET /v1/responses/{response_id}`\n\n```json\n{\n  \"model\": \"mj-v8.2\",\n  \"prompt\": \"四种简洁的几何海报构图\",\n  \"n\": 4,\n  \"ratio\": \"1:1\"\n}\n```\n\n{/* december-models:end */}\n",
      "tags": [
        "图片生成OpenAI DALL-E格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "对外图片模型名称。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "图片生成描述。"
        },
        {
          "name": "n",
          "required": false,
          "type": "integer",
          "description": "生成张数。"
        },
        {
          "name": "size",
          "required": false,
          "type": "string",
          "description": "尺寸或分辨率表达。"
        },
        {
          "name": "quality",
          "required": false,
          "type": "string",
          "description": "质量等级。"
        },
        {
          "name": "style",
          "required": false,
          "type": "string",
          "description": "风格"
        },
        {
          "name": "response_format",
          "required": false,
          "type": "string",
          "description": "返回格式。"
        },
        {
          "name": "user",
          "required": false,
          "type": "string",
          "description": "用户标识"
        },
        {
          "name": "image",
          "required": false,
          "type": "string|binary",
          "description": "单图输入，常用于图生图与扩图。"
        },
        {
          "name": "image_urls",
          "required": false,
          "type": "array[string]",
          "description": "多图输入 URL 列表。"
        },
        {
          "name": "human_image",
          "required": false,
          "type": "string|binary",
          "description": "Kolors 虚拟试衣人体图。"
        },
        {
          "name": "cloth_image",
          "required": false,
          "type": "string|binary",
          "description": "Kolors 虚拟试衣服装图。"
        }
      ],
      "supported_models": [
        "nano-banana",
        "doubao-seedream-3-0-t2i-250415",
        "seedream-5.0-flash",
        "seedream-5.0-pro",
        "seedream-5.5",
        "kolors-virtual-try-on-v1",
        "kolors-virtual-try-on-v1-5",
        "dall-e-3",
        "mj-v8.2"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "nano-banana",
            "prompt": "a cute cat running in cloud",
            "n": 1,
            "size": "1024x1792"
          }
        },
        {
          "__body": {
            "model": "doubao-seedream-3-0-t2i-250415",
            "prompt": "一张电影感海边日落人像",
            "size": "1536x1024",
            "n": 1
          }
        },
        {
          "__body": {
            "model": "seedream-5.5",
            "prompt": "A mountain lake in morning light.",
            "size": "2k"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "补充 /v1/images/generations 与 /v1/images/edits 的公开请求骨架和推荐验证模板，供 new-api-docs 与 test_docs.html 共同读取。",
        "request_content_types": [
          "application/json",
          "multipart/form-data"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "对外图片模型名称。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "图片生成描述。"
          },
          {
            "name": "n",
            "type": "integer",
            "required": false,
            "description": "生成张数。"
          },
          {
            "name": "size",
            "type": "string",
            "required": false,
            "description": "尺寸或分辨率表达。"
          },
          {
            "name": "quality",
            "type": "string",
            "required": false,
            "description": "质量等级。"
          },
          {
            "name": "response_format",
            "type": "string",
            "required": false,
            "description": "返回格式。"
          },
          {
            "name": "image",
            "type": "string|binary",
            "required": false,
            "description": "单图输入，常用于图生图与扩图。"
          },
          {
            "name": "image_urls",
            "type": "array[string]",
            "required": false,
            "description": "多图输入 URL 列表。"
          },
          {
            "name": "human_image",
            "type": "string|binary",
            "required": false,
            "description": "Kolors 虚拟试衣人体图。"
          },
          {
            "name": "cloth_image",
            "type": "string|binary",
            "required": false,
            "description": "Kolors 虚拟试衣服装图。"
          }
        ],
        "dynamic_notes": [
          "图生图、多图生图和扩图按模型能力选择请求字段。",
          "当客户端需要上传本地图片时，优先使用 multipart/form-data；纯 URL 场景可直接使用 application/json。"
        ],
        "presets": [
          {
            "key": "nano_banana_text2img",
            "label": "Nano Banana 文生图",
            "description": "基础 OpenAI 图片生成示例。",
            "models": [
              "nano-banana"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "nano-banana",
                  "prompt": "a cute cat running in cloud",
                  "n": 1,
                  "size": "1024x1792"
                }
              }
            ]
          },
          {
            "key": "seedream_text2img",
            "label": "Seedream 文生图",
            "description": "豆包 Seedream 文生图示例。",
            "models": [
              "doubao-seedream-3-0-t2i-250415",
              "seedream-5.0-flash",
              "seedream-5.0-pro",
              "seedream-5.5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedream-3-0-t2i-250415",
                  "prompt": "一张电影感海边日落人像",
                  "size": "1536x1024",
                  "n": 1
                }
              }
            ]
          },
          {
            "key": "seedream_canvas_generation",
            "label": "Seedream 文生图",
            "description": "Seedream 文生图",
            "models": [
              "seedream-5.0-flash",
              "seedream-5.0-pro",
              "seedream-5.5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "seedream-5.5",
                  "prompt": "A mountain lake in morning light.",
                  "size": "2k"
                }
              }
            ]
          },
          {
            "key": "kolors_virtual_try_on",
            "label": "Kolors 虚拟试衣",
            "description": "独立虚拟试衣服务。",
            "models": [
              "kolors-virtual-try-on-v1",
              "kolors-virtual-try-on-v1-5"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kolors-virtual-try-on-v1",
                  "human_image": "https://example.com/human.jpg",
                  "cloth_image": "https://example.com/cloth.jpg"
                }
              }
            ]
          },
          {
            "key": "december_mj_v8_2",
            "label": "mj-v8.2",
            "description": "### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。",
            "models": [
              "mj-v8.2"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "mj-v8.2",
                  "prompt": "四种简洁的几何海报构图",
                  "n": 4,
                  "ratio": "1:1"
                }
              }
            ]
          }
        ],
        "public_description_md": "- `POST /v1/images/generations`：创建图片生成任务\n\n标准鉴权头：\n- `Content-Type: application/json`\n\n- `model: string`：必填，对外模型名\n- `prompt: string`：推荐，图片生成描述\n- `n: number`：可选，生成张数\n- `size: string`：可选，尺寸或分辨率表达\n- `quality: string`：可选，质量等级\n- `response_format: string`：可选，返回格式\n\n常用兼容扩展参数：\n- `image`\n- `image_url`\n- `image_urls`\n- `image_list`\n- `subject_image_list`\n- `scene_image`\n- `style_image`\n- `negative_prompt`\n- `aspect_ratio`\n- `resolution`\n- `callback_url`\n- `external_task_id`\n\n### 3.1 Nano Banana 系列\n\n对外模型：\n- `nano-banana`\n- `nano-banana-pro`\n- `nano-banana-pro-2k`\n- `nano-banana-pro-4k`\n- `nano-banana-2`\n- `nano-banana-2-2k`\n- `nano-banana-2-4k`\n\n能力说明：\n- `nano-banana`：基础文生图，也兼容图编辑\n- `nano-banana-pro*`：更高质量版本\n- `nano-banana-2*`：更新版本族\n- `*-2k` / `*-4k`：高分辨率型号\n\n常用参数：\n- 文生图：`model + prompt`\n- 图编辑：`model + prompt + image`，也兼容 `image_urls`\n- 常用扩展：`n` `size` `quality` `response_format`\n\n示例：\n\n```json\n{\n  \"model\": \"nano-banana\",\n  \"prompt\": \"a cute cat running in cloud\",\n  \"n\": 1,\n  \"size\": \"1024x1792\"\n}\n```\n\n```json\n{\n  \"model\": \"nano-banana-pro\",\n  \"prompt\": \"把主体改成赛博朋克夜景\",\n  \"image\": \"https://example.com/input.png\",\n  \"n\": 1\n}\n```\n\n### 3.2 Seedream 系列\n\n对外模型：\n- `doubao-seedream-3-0-t2i-250415`\n- `doubao-seedream-4-0-250828`\n- `doubao-seedream-4-5-251128`\n- `doubao-seedream-5-0-260128`\n\n能力说明：\n- 统一按文生图调用\n- 建议优先传标准参数：`prompt + model + size/aspect_ratio`\n\n常用参数：\n- `model + prompt`\n- 可选：`size` `aspect_ratio` `n`\n\n### 3.3 Kolors 虚拟试衣\n\n这是独立虚拟试衣服务，不属于 Kling 视频模型版本。\n支持 `kolors-virtual-try-on-v1`、`kolors-virtual-try-on-v1-5`。\n最小入参为 `model + human_image + cloth_image`，不需要 `model_name`。\n\n```json\n{\n  \"model\": \"kolors-virtual-try-on-v1\",\n  \"human_image\": \"https://example.com/human.jpg\",\n  \"cloth_image\": \"https://example.com/cloth.jpg\"\n}\n```\n\n{/* december-models:start */}\n\n### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。\n\n`mj-v8.2`\n\n`POST /v1/images/generations` · `POST /v1/images/edits` · `POST /v1/responses`\n\n`GET /v1/responses/{response_id}`\n\n```json\n{\n  \"model\": \"mj-v8.2\",\n  \"prompt\": \"四种简洁的几何海报构图\",\n  \"n\": 4,\n  \"ratio\": \"1:1\"\n}\n```\n\n{/* december-models:end */}\n",
        "request_field_docs": {
          "model: string": "必填，对外模型名",
          "prompt: string": "推荐，图片生成描述",
          "n: number": "可选，生成张数",
          "size: string": "可选，尺寸或分辨率表达",
          "quality: string": "可选，质量等级",
          "response_format: string": "可选，返回格式"
        },
        "response_field_docs": {},
        "error_description_md": "Error fields: `error.code`, `error.message`."
      }
    },
    {
      "id": "GET /v1/models",
      "method": "GET",
      "path": "/v1/models",
      "summary": "获取模型列表",
      "description": "获取当前可用的模型列表。\n\n根据请求头自动识别返回格式：\n- 包含 `x-api-key` 和 `anthropic-version` 头时返回 Anthropic 格式\n- 包含 `x-goog-api-key` 头或 `key` 查询参数时返回 Gemini 格式\n- 其他情况返回 OpenAI 格式",
      "tags": [
        "获取模型列表"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [
        {
          "name": "key",
          "required": false,
          "schema": {
            "type": "string"
          },
          "description": "Google API Key (用于 Gemini 格式)"
        }
      ],
      "header_params": [
        {
          "name": "x-api-key",
          "required": false,
          "schema": {
            "type": "string"
          },
          "description": "Anthropic API Key (用于 Claude 格式)"
        },
        {
          "name": "anthropic-version",
          "required": false,
          "schema": {
            "type": "string",
            "example": "2023-06-01"
          },
          "description": "Anthropic API 版本"
        },
        {
          "name": "x-goog-api-key",
          "required": false,
          "schema": {
            "type": "string"
          },
          "description": "Google API Key (用于 Gemini 格式)"
        }
      ],
      "body_params": [],
      "supported_models": [],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__query": {
            "key": ""
          },
          "__headers": {
            "x-api-key": "",
            "anthropic-version": "2023-06-01",
            "x-goog-api-key": ""
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {}
    },
    {
      "id": "POST /v1/responses",
      "method": "POST",
      "path": "/v1/responses",
      "summary": "创建响应 (OpenAI Responses API)",
      "description": "OpenAI Responses API，用于创建模型响应。\n支持多轮对话、工具调用、推理等功能。\n\n补充 OpenAI Responses API 的图片生成异步用例。`background=true` 用于提交后台任务，创建接口会立即返回 `status=queued` 和完整 `id`，随后使用该 `id` 调用 `GET /v1/responses/{response_id}` 查询结果。\n\n## 异步图片生成流程\n\n1. 调用 `POST /v1/responses`，请求体中传 `tools=[{ \"type\": \"image_generation\" }]` 且 `background=true`。\n2. 保存创建接口返回的完整 `id`，例如 `resp_xxx`。不要截断、重写或只保存 `metadata.task_id`。\n3. 调用 `GET /v1/responses/{response_id}` 查询，直到 `status=completed` 或 `status=failed`。\n4. 成功后读取 `output[].url` 获取图片链接。\n\n### 创建异步图片任务示例\n\n```http\nPOST /v1/responses\nContent-Type: application/json\n```\n\n```json\n{\n  \"model\": \"gpt-image-2-2k\",\n  \"input\": \"生成一张 2K 横屏产品海报，白色运动鞋，干净棚拍光线，高级商业摄影风格。\",\n  \"stream\": false,\n  \"tools\": [\n    {\n      \"type\": \"image_generation\"\n    }\n  ],\n  \"background\": true\n}\n```\n\n### 使用参考图编辑并指定画幅比例\n\n`input` 可传消息数组；在同一条用户消息的 `content` 中混排 `input_text` 和 `input_image`。`tools[].ratio` 指定生成画幅比例。\n\n```json\n{\n  \"model\": \"gpt-image-2-2k\",\n  \"input\": [\n    {\n      \"role\": \"user\",\n      \"content\": [\n        {\n          \"type\": \"input_text\",\n          \"text\": \"生成新图片 4K, 16:9\"\n        },\n        {\n          \"type\": \"input_image\",\n          \"image_url\": \"https://imageproxy.zhongzhuan.chat/api/proxy/image/70a98de9c9d48160812454b4ee21edbf.jpg\",\n          \"detail\": \"auto\"\n        }\n      ]\n    }\n  ],\n  \"stream\": false,\n  \"tools\": [\n    {\n      \"type\": \"image_generation\",\n      \"ratio\": \"16:9\"\n    }\n  ],\n  \"background\": true\n}\n```\n\n此例的 `model` 为 `gpt-image-2-2k`；若需要 4K 档，请改用 `gpt-image-2-4k`，不要只在提示词中写“4K”。\n\n创建接口返回示例：\n\n```json\n{\n  \"id\": \"resp_xxx\",\n  \"created_at\": 1780649146,\n  \"error\": null,\n  \"incomplete_details\": null,\n  \"instructions\": null,\n  \"metadata\": {\n    \"task_id\": \"010c31178d26436ca6194cde07931b33\"\n  },\n  \"model\": \"gpt-image-2-2k\",\n  \"object\": \"response\",\n  \"output\": [],\n  \"parallel_tool_calls\": true,\n  \"temperature\": null,\n  \"tool_choice\": null,\n  \"tools\": null,\n  \"top_p\": null,\n  \"max_output_tokens\": null,\n  \"previous_response_id\": null,\n  \"reasoning\": null,\n  \"status\": \"queued\",\n  \"text\": null,\n  \"truncation\": null,\n  \"usage\": null,\n  \"user\": null,\n  \"store\": null\n}\n```\n\n支持模型：`gpt-image-2-2k`、`gpt-image-2-4k`、`nano-banana-pro`。\n\n{/* december-models:start */}\n\n### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。\n\n`mj-v8.2`\n\n`POST /v1/images/generations` · `POST /v1/images/edits` · `POST /v1/responses`\n\n`GET /v1/responses/{response_id}`\n\n```json\n{\n  \"model\": \"mj-v8.2\",\n  \"n\": 4,\n  \"ratio\": \"1:1\",\n  \"input\": [\n    {\n      \"role\": \"user\",\n      \"content\": [\n        {\n          \"type\": \"input_text\",\n          \"text\": \"四种简洁的几何海报构图\"\n        }\n      ]\n    }\n  ],\n  \"tools\": [\n    {\n      \"type\": \"image_generation\"\n    }\n  ],\n  \"background\": true\n}\n```\n\n{/* december-models:end */}\n",
      "tags": [
        "OpenAI格式(Responses)"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "对外模型名，例如 `gpt-image-2-2k`。"
        },
        {
          "name": "input",
          "required": true,
          "type": "string|array",
          "description": "输入内容。可传文本，也可传包含 `input_text` 与 `input_image` 的消息数组。"
        },
        {
          "name": "instructions",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "max_output_tokens",
          "required": false,
          "type": "integer",
          "description": ""
        },
        {
          "name": "temperature",
          "required": false,
          "type": "number",
          "description": ""
        },
        {
          "name": "top_p",
          "required": false,
          "type": "number",
          "description": ""
        },
        {
          "name": "stream",
          "required": false,
          "type": "boolean",
          "description": "是否流式。图片生成异步验证建议传 `false`。"
        },
        {
          "name": "tools",
          "required": false,
          "type": "array[object]",
          "description": "图片生成传 `{ \"type\": \"image_generation\" }`；可在工具对象中加 `ratio`，例如 `16:9`。"
        },
        {
          "name": "tool_choice",
          "required": false,
          "type": "",
          "description": ""
        },
        {
          "name": "reasoning",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "previous_response_id",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "truncation",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "background",
          "required": false,
          "type": "boolean",
          "description": "设为 `true` 时后台异步执行，创建接口立即返回 response id。"
        }
      ],
      "supported_models": [
        "gpt-image-2-2k",
        "gpt-image-2-4k",
        "nano-banana-pro",
        "mj-v8.2"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "model": "gpt-image-2-2k",
            "input": "生成一张 2K 横屏产品海报，白色运动鞋，干净棚拍光线，高级商业摄影风格。",
            "stream": false,
            "tools": [
              {
                "type": "image_generation"
              }
            ],
            "background": true
          }
        },
        {
          "__body": {
            "model": "gpt-image-2-2k",
            "input": [
              {
                "role": "user",
                "content": [
                  {
                    "type": "input_text",
                    "text": "生成新图片 4K, 16:9"
                  },
                  {
                    "type": "input_image",
                    "image_url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/70a98de9c9d48160812454b4ee21edbf.jpg",
                    "detail": "auto"
                  }
                ]
              }
            ],
            "stream": false,
            "tools": [
              {
                "type": "image_generation",
                "ratio": "16:9"
              }
            ],
            "background": true
          }
        },
        {
          "__body": {
            "model": "gpt-image-2-2k",
            "input": "生成一张 2K 横屏产品海报，白色运动鞋，干净棚拍光线，高级商业摄影风格。",
            "stream": false,
            "tools": [
              {
                "type": "image_generation"
              }
            ],
            "background": true,
            "truncation": "disabled"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "补充 OpenAI Responses API 的图片生成异步用例。`background=true` 用于提交后台任务，随后使用返回的完整 `id` 调用 `GET /v1/responses/{response_id}` 查询。",
        "public_description_md": "补充 OpenAI Responses API 的图片生成异步用例。`background=true` 用于提交后台任务，创建接口会立即返回 `status=queued` 和完整 `id`，随后使用该 `id` 调用 `GET /v1/responses/{response_id}` 查询结果。\n\n## 异步图片生成流程\n\n1. 调用 `POST /v1/responses`，请求体中传 `tools=[{ \"type\": \"image_generation\" }]` 且 `background=true`。\n2. 保存创建接口返回的完整 `id`，例如 `resp_xxx`。不要截断、重写或只保存 `metadata.task_id`。\n3. 调用 `GET /v1/responses/{response_id}` 查询，直到 `status=completed` 或 `status=failed`。\n4. 成功后读取 `output[].url` 获取图片链接。\n\n### 创建异步图片任务示例\n\n```http\nPOST /v1/responses\nContent-Type: application/json\n```\n\n```json\n{\n  \"model\": \"gpt-image-2-2k\",\n  \"input\": \"生成一张 2K 横屏产品海报，白色运动鞋，干净棚拍光线，高级商业摄影风格。\",\n  \"stream\": false,\n  \"tools\": [\n    {\n      \"type\": \"image_generation\"\n    }\n  ],\n  \"background\": true\n}\n```\n\n### 使用参考图编辑并指定画幅比例\n\n`input` 可传消息数组；在同一条用户消息的 `content` 中混排 `input_text` 和 `input_image`。`tools[].ratio` 指定生成画幅比例。\n\n```json\n{\n  \"model\": \"gpt-image-2-2k\",\n  \"input\": [\n    {\n      \"role\": \"user\",\n      \"content\": [\n        {\n          \"type\": \"input_text\",\n          \"text\": \"生成新图片 4K, 16:9\"\n        },\n        {\n          \"type\": \"input_image\",\n          \"image_url\": \"https://imageproxy.zhongzhuan.chat/api/proxy/image/70a98de9c9d48160812454b4ee21edbf.jpg\",\n          \"detail\": \"auto\"\n        }\n      ]\n    }\n  ],\n  \"stream\": false,\n  \"tools\": [\n    {\n      \"type\": \"image_generation\",\n      \"ratio\": \"16:9\"\n    }\n  ],\n  \"background\": true\n}\n```\n\n此例的 `model` 为 `gpt-image-2-2k`；若需要 4K 档，请改用 `gpt-image-2-4k`，不要只在提示词中写“4K”。\n\n创建接口返回示例：\n\n```json\n{\n  \"id\": \"resp_xxx\",\n  \"created_at\": 1780649146,\n  \"error\": null,\n  \"incomplete_details\": null,\n  \"instructions\": null,\n  \"metadata\": {\n    \"task_id\": \"010c31178d26436ca6194cde07931b33\"\n  },\n  \"model\": \"gpt-image-2-2k\",\n  \"object\": \"response\",\n  \"output\": [],\n  \"parallel_tool_calls\": true,\n  \"temperature\": null,\n  \"tool_choice\": null,\n  \"tools\": null,\n  \"top_p\": null,\n  \"max_output_tokens\": null,\n  \"previous_response_id\": null,\n  \"reasoning\": null,\n  \"status\": \"queued\",\n  \"text\": null,\n  \"truncation\": null,\n  \"usage\": null,\n  \"user\": null,\n  \"store\": null\n}\n```\n\n支持模型：`gpt-image-2-2k`、`gpt-image-2-4k`、`nano-banana-pro`。\n\n{/* december-models:start */}\n\n### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。\n\n`mj-v8.2`\n\n`POST /v1/images/generations` · `POST /v1/images/edits` · `POST /v1/responses`\n\n`GET /v1/responses/{response_id}`\n\n```json\n{\n  \"model\": \"mj-v8.2\",\n  \"n\": 4,\n  \"ratio\": \"1:1\",\n  \"input\": [\n    {\n      \"role\": \"user\",\n      \"content\": [\n        {\n          \"type\": \"input_text\",\n          \"text\": \"四种简洁的几何海报构图\"\n        }\n      ]\n    }\n  ],\n  \"tools\": [\n    {\n      \"type\": \"image_generation\"\n    }\n  ],\n  \"background\": true\n}\n```\n\n{/* december-models:end */}\n",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "对外模型名，例如 `gpt-image-2-2k`。"
          },
          {
            "name": "input",
            "type": "string|array",
            "required": true,
            "description": "输入内容。可传文本，也可传包含 `input_text` 与 `input_image` 的消息数组。"
          },
          {
            "name": "tools",
            "type": "array[object]",
            "required": false,
            "description": "图片生成传 `{ \"type\": \"image_generation\" }`；可在工具对象中加 `ratio`，例如 `16:9`。"
          },
          {
            "name": "background",
            "type": "boolean",
            "required": false,
            "description": "设为 `true` 时后台异步执行，创建接口立即返回 response id。"
          },
          {
            "name": "stream",
            "type": "boolean",
            "required": false,
            "description": "是否流式。图片生成异步验证建议传 `false`。"
          }
        ],
        "response_field_docs": {
          "id": "Response ID。异步查询必须使用创建接口返回的完整 `id`。",
          "status": "任务状态，常见为 `queued`、`in_progress`、`completed`、`failed`。",
          "output[].url": "图片任务完成后的图片 URL。",
          "metadata.task_id": "上游任务 ID 元数据。",
          "error": "失败时的错误对象。"
        },
        "presets": [
          {
            "key": "responses_image_async",
            "label": "图片生成异步",
            "description": "通过 Responses API 提交图片生成后台任务。",
            "models": [
              "gpt-image-2-2k",
              "gpt-image-2-4k",
              "nano-banana-pro"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gpt-image-2-2k",
                  "input": "生成一张 2K 横屏产品海报，白色运动鞋，干净棚拍光线，高级商业摄影风格。",
                  "stream": false,
                  "tools": [
                    {
                      "type": "image_generation"
                    }
                  ],
                  "background": true
                }
              }
            ]
          },
          {
            "key": "responses_image_edit_async",
            "label": "参考图编辑异步",
            "description": "使用图片链接作为参考，指定生成比例并在后台执行。",
            "models": [
              "gpt-image-2-2k",
              "gpt-image-2-4k"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gpt-image-2-2k",
                  "input": [
                    {
                      "role": "user",
                      "content": [
                        {
                          "type": "input_text",
                          "text": "生成新图片 4K, 16:9"
                        },
                        {
                          "type": "input_image",
                          "image_url": "https://imageproxy.zhongzhuan.chat/api/proxy/image/70a98de9c9d48160812454b4ee21edbf.jpg",
                          "detail": "auto"
                        }
                      ]
                    }
                  ],
                  "stream": false,
                  "tools": [
                    {
                      "type": "image_generation",
                      "ratio": "16:9"
                    }
                  ],
                  "background": true
                }
              }
            ]
          },
          {
            "key": "december_mj_v8_2",
            "label": "mj-v8.2",
            "description": "### MJ V8.2\n\nMJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。",
            "models": [
              "mj-v8.2"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "mj-v8.2",
                  "n": 4,
                  "ratio": "1:1",
                  "input": [
                    {
                      "role": "user",
                      "content": [
                        {
                          "type": "input_text",
                          "text": "四种简洁的几何海报构图"
                        }
                      ]
                    }
                  ],
                  "tools": [
                    {
                      "type": "image_generation"
                    }
                  ],
                  "background": true
                }
              }
            ]
          }
        ],
        "response_examples": [
          {
            "key": "responses_image_async_queued",
            "summary": "图片生成异步创建返回",
            "value": {
              "id": "resp_xxx",
              "created_at": 1780649146,
              "error": null,
              "incomplete_details": null,
              "instructions": null,
              "metadata": {
                "task_id": "010c31178d26436ca6194cde07931b33"
              },
              "model": "gpt-image-2-2k",
              "object": "response",
              "output": [],
              "parallel_tool_calls": true,
              "temperature": null,
              "tool_choice": null,
              "tools": null,
              "top_p": null,
              "max_output_tokens": null,
              "previous_response_id": null,
              "reasoning": null,
              "status": "queued",
              "text": null,
              "truncation": null,
              "usage": null,
              "user": null,
              "store": null
            }
          }
        ]
      }
    },
    {
      "id": "GET /v1/responses/{response_id}",
      "method": "GET",
      "path": "/v1/responses/{response_id}",
      "summary": "查询响应 (OpenAI Responses API)",
      "description": "OpenAI Responses API 异步任务查询接口。`response_id` 使用创建响应时返回的完整 `id`，不要截断或重写。\n\n查询 OpenAI Responses API 异步图片任务。`response_id` 必须使用 `POST /v1/responses` 返回的完整 `id`，例如 `resp_xxx`。\n\n## 异步查询示例\n\n```http\nGET /v1/responses/resp_xxx\n```\n\n路径参数等价说明：\n\n```json\n{\n  \"response_id\": \"resp_xxx\"\n}\n```\n\n完成态返回示例：\n\n```json\n{\n  \"id\": \"resp_xxx\",\n  \"created_at\": 1780649146,\n  \"error\": null,\n  \"incomplete_details\": null,\n  \"instructions\": null,\n  \"metadata\": {},\n  \"model\": \"gpt-image-2-2k\",\n  \"object\": \"response\",\n  \"output\": [\n    {\n      \"id\": \"ig_010c31178d26436ca6194cde07931b33_0\",\n      \"result\": null,\n      \"status\": \"completed\",\n      \"type\": \"image_generation_call\",\n      \"url\": \"https://example.png\"\n    }\n  ],\n  \"parallel_tool_calls\": true,\n  \"temperature\": null,\n  \"tool_choice\": null,\n  \"tools\": null,\n  \"top_p\": null,\n  \"max_output_tokens\": null,\n  \"previous_response_id\": null,\n  \"reasoning\": null,\n  \"status\": \"completed\",\n  \"text\": null,\n  \"truncation\": null,\n  \"usage\": null,\n  \"user\": null,\n  \"store\": null\n}\n```",
      "tags": [
        "OpenAI格式(Responses)"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "response_id",
          "required": true,
          "schema": {
            "type": "string",
            "example": "resp_xxx"
          },
          "description": "创建响应返回的完整 id。"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [],
      "supported_models": [],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "response_id": "resp_xxx"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "查询 OpenAI Responses API 异步任务。`response_id` 必须使用创建接口返回的完整 `id`，用于保持 fallback 后的真实上游路由信息。",
        "public_description_md": "查询 OpenAI Responses API 异步图片任务。`response_id` 必须使用 `POST /v1/responses` 返回的完整 `id`，例如 `resp_xxx`。\n\n## 异步查询示例\n\n```http\nGET /v1/responses/resp_xxx\n```\n\n路径参数等价说明：\n\n```json\n{\n  \"response_id\": \"resp_xxx\"\n}\n```\n\n完成态返回示例：\n\n```json\n{\n  \"id\": \"resp_xxx\",\n  \"created_at\": 1780649146,\n  \"error\": null,\n  \"incomplete_details\": null,\n  \"instructions\": null,\n  \"metadata\": {},\n  \"model\": \"gpt-image-2-2k\",\n  \"object\": \"response\",\n  \"output\": [\n    {\n      \"id\": \"ig_010c31178d26436ca6194cde07931b33_0\",\n      \"result\": null,\n      \"status\": \"completed\",\n      \"type\": \"image_generation_call\",\n      \"url\": \"https://example.png\"\n    }\n  ],\n  \"parallel_tool_calls\": true,\n  \"temperature\": null,\n  \"tool_choice\": null,\n  \"tools\": null,\n  \"top_p\": null,\n  \"max_output_tokens\": null,\n  \"previous_response_id\": null,\n  \"reasoning\": null,\n  \"status\": \"completed\",\n  \"text\": null,\n  \"truncation\": null,\n  \"usage\": null,\n  \"user\": null,\n  \"store\": null\n}\n```",
        "response_field_docs": {
          "id": "Response ID。",
          "status": "任务状态，常见为 `queued`、`in_progress`、`completed`、`failed`。",
          "output[].url": "图片任务完成后的图片 URL。",
          "metadata.task_id": "上游任务 ID 元数据。",
          "error": "失败时的错误对象。"
        },
        "response_examples": [
          {
            "key": "responses_image_async_completed",
            "summary": "图片生成异步查询完成返回",
            "value": {
              "id": "resp_xxx",
              "created_at": 1780649146,
              "error": null,
              "incomplete_details": null,
              "instructions": null,
              "metadata": {},
              "model": "gpt-image-2-2k",
              "object": "response",
              "output": [
                {
                  "id": "ig_010c31178d26436ca6194cde07931b33_0",
                  "result": null,
                  "status": "completed",
                  "type": "image_generation_call",
                  "url": "https://example.png"
                }
              ],
              "parallel_tool_calls": true,
              "temperature": null,
              "tool_choice": null,
              "tools": null,
              "top_p": null,
              "max_output_tokens": null,
              "previous_response_id": null,
              "reasoning": null,
              "status": "completed",
              "text": null,
              "truncation": null,
              "usage": null,
              "user": null,
              "store": null
            }
          }
        ]
      }
    },
    {
      "id": "POST /v1/videos",
      "method": "POST",
      "path": "/v1/videos",
      "summary": "创建视频",
      "description": "OpenAI Sora 兼容格式的视频生成接口。支持文生视频与图/视频参考生成模式。\n\n- `POST /v1/videos`：创建视频任务\n- `GET /v1/videos/{video_id}`：查询任务状态\n- `GET /v1/videos/{video_id}/content`：获取视频二进制内容\n\n当前对外不提供：\n- `GET /v1/videos`\n- `POST /v1/videos/{video_id}/remix`\n\n标准鉴权头：\n- `Content-Type: application/json`\n\n1. `POST /v1/videos` 创建任务，获取 `id`\n2. 轮询 `GET /v1/videos/{id}` 直到 `completed` 或 `failed`\n3. 完成后优先使用返回中的 `video_url`\n4. 如需统一下载，调用 `GET /v1/videos/{id}/content`\n\n核心参数：\n- `model: string`：必填，对外模型名\n- `prompt: string`：推荐，视频生成描述\n- `seconds: number|string`：可选，目标时长\n- `duration: number|string`：可选，时长别名\n- `size: string`：可选，输出尺寸\n- `mode: string`：可选，常见值 `t2v` `i2v` `i2v_first_last` `reference_material`\n\n常用兼容参数：\n- `aspect_ratio`\n- `ratio`\n- `quality`\n- `resolution`\n- `fps`\n- `image`\n- `image_url`\n- `image_urls`\n- `images`\n- `reference_images`\n- `input_reference`\n- `end_image_url`\n- `last_image_url`\n- `video_urls`\n- `audio_urls`\n- `function_mode`\n- `content`\n- `callback_url`\n- `external_task_id`\n\nKling 4.0 直接使用标准视频参数；具体请求格式见 4.6 节。\n\n### 4.1 Veo 系列\n\n说明：`stable`、`official` 等表示不同分组，不是对外 `model` 后缀；调用时请保持 `model` 为基础模型名，由账户或令牌分组决定实际走哪个分组。\n\n#### Veo 3.x 主模型\n\n- `veo3`\n- `veo3-fast`\n- `veo3-fast-frames`\n- `veo3-frames`\n- `veo3-pro`\n- `veo3-pro-frames`\n- `veo3.1`\n- `veo3.1-fast`\n- `veo3.1-pro`\n- `veo3.1-components`\n- `veo3.1-4k`\n- `veo3.1-pro-4k`\n\n建议：\n- 纯文生视频优先使用 `veo3*` / `veo3.1*` 主模型\n- 图生或参考生视频场景，建议显式传 `mode + image_url/reference_images`\n\n### 4.2 Sora 系列\n\n基础模型：\n- `sora-2`\n- `sora-2-pro`\n\n建议：\n- `sora-2*` 适合通用调用\n- 如需使用 `stable` / `official` 等分组，请保持 `model` 为基础模型名，不要在模型名后追加后缀。\n\n请求示例：\n\n```json\n{\n  \"size\": \"1280x720\",\n  \"images\": [\n    \"https://example.png\"\n  ],\n  \"model\": \"sora-2\",\n  \"prompt\": \"this is an example\",\n  \"duration\": 12,\n  \"fps\": \"24\",\n  \"seed\": \"20231024\",\n  \"mode\": \"i2v\"\n}\n```\n\n### 4.3 HappyHorse 系列\n\n对外模型：\n- `happyhorse-1.0`\n\n建议：\n- `happyhorse-1.0` 通过 `mode` 区分 `t2v`、`i2v`、`r2v`、`video_edit`。\n- Sora 兼容格式中参考图建议使用 `content` 数组传递媒体项。\n- 文本项使用 `type=text`，媒体项使用 `type=image_url` 并可配合 `role`、`name` 标识素材用途。\n\n请求示例：\n\n```json\n{\n  \"size\": \"720x1280\",\n  \"model\": \"happyhorse-1.0\",\n  \"mode\": \"r2v\",\n  \"prompt\": \"this is an example\",\n  \"duration\": 15,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"this is an example\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"image1\"\n    }\n  ],\n  \"parameters\": {\n    \"resolution\": \"720P\",\n    \"ratio\": \"9:16\",\n    \"duration\": 15,\n    \"seed\": 1\n  }\n}\n```\n\n### 4.4 Seedance 系列\n\n对外模型：\n- `doubao-seedance-1-0-lite-t2v-250428`\n- `doubao-seedance-1-0-lite-i2v-250428`\n- `doubao-seedance-1-0-pro-250528`\n- `doubao-seedance-1-0-pro-fast-251015`\n- `doubao-seedance-1-5-pro-251215`\n- `doubao-seedance-2-0-260128`\n- `doubao-seedance-2-0-fast-260128`\n\n建议：\n- 文生视频优先 `*-t2v-*` 或 `pro / fast`\n- 图生视频优先 `*-i2v-*`\n- 复杂参考素材场景优先使用 `content`\n\n请求示例：\n\n```json\n{\n  \"size\": \"1280x720\",\n  \"model\": \"doubao-seedance-2-0-fast-260128\",\n  \"prompt\": \"this is an example\",\n  \"duration\": 15,\n  \"fps\": \"24\",\n  \"seed\": \"20231024\",\n  \"mode\": \"reference_material\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"this is an example\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"image1\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"audio1\"\n    }\n  ]\n}\n```\n\n### 4.5 Grok 视频系列\n\n对外模型：\n- `grok-imagine-1.0-video`\n- `grok-imagine-video-1.5-preview`\n- `grok-video-3`\n\n常用参数：\n- `prompt`\n- `ratio` / `aspect_ratio`\n- `resolution` / `size`\n- `seconds` / `duration`\n- `image` / `image_url` / `input_reference`\n- `reference_images`\n\n示例：\n\n```json\n{\n  \"model\": \"grok-imagine-1.0-video\",\n  \"prompt\": \"雨夜霓虹街道上的电影感推镜，光影丰富，运动自然\",\n  \"reference_images\": [\n    \"https://example.com/ref-1.jpg\"\n  ],\n  \"seconds\": 10,\n  \"aspect_ratio\": \"16:9\",\n  \"resolution\": \"720P\"\n}\n```\n\n### 4.6 Kling 4.0 视频\n\n对外模型：`kling-4.0`（720p）、`kling-4.0-1080p`。原生格式可使用 `POST /text-to-video/kling-4.0`、`POST /image-to-video/kling-4.0`、`POST /omni-video/kling-4.0`，并通过 `GET /tasks?task_ids=任务ID` 查询。原生请求无需 `model`，由 `settings.resolution` 选择清晰度，默认1080p；原生参考图/视频类型为 `refer_image`、`feature_video`，创建返回 `data` 对象，查询返回 `data` 数组。可通过 `POST /api/v3/contents/generations/tasks` 或 `POST /v1/videos` 提交，分别通过对应路径的 `GET /{task_id}` 查询。OpenAI/Sora 直接使用 `prompt`、`seconds`、`size` 和 `input_reference`；Seedance 直接使用 `content` 与顶层 `duration/resolution/ratio/mode`，两者都无需额外 `contents/settings/options`。旧信封仍兼容：`contents` 中 `type=prompt` 为文本，`type=reference_image`、`reference_video` 为参考素材，`first_frame`、`last_frame` 为首尾帧。`kling-4.0` 对应 720p，`kling-4.0-1080p` 对应 1080p；请让 `settings.resolution` 与模型名一致。`settings` 中使用 `duration`（4–30 秒）、`resolution`（720p/1080p）、`aspect_ratio`（21:9、16:9、9:16、1:1）。当前接口最多支持 10 张参考图、5 段参考视频。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\n```json\n{\n  \"model\": \"kling-4.0\",\n  \"prompt\": \"A cinematic product shot\",\n  \"seconds\": \"4\",\n  \"size\": \"1280x720\",\n  \"input_reference\": \"https://example.com/product.jpg\"\n}\n```\n\n### 4.7 MiniMax / Hailuo 视频系列\n\n对外模型：\n- `minimax-h3`\n- `hailuo-2.3`\n\n建议：\n- `minimax-h3` 支持文生视频、图片参考和音频参考，推荐通过 `content` 混排文本与素材；也可使用 `image_urls`、`audio_urls` 等兼容字段。\n- `hailuo-2.3` 需要首帧图片，推荐在 `content` 中传 `role=first_frame` 的 `image_url` 项，或使用 `image_urls` 传首帧图片。\n- `minimax-h3` 常用 `duration=5~15`、`resolution=1440p`；`hailuo-2.3` 常用 `duration=6` 或 `10`、`resolution=768p`。\n\n`minimax-h3` 示例：\n\n```json\n{\n  \"model\": \"minimax-h3\",\n  \"prompt\": \"A cinematic product video with smooth camera motion\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"Use the product image as reference and match the rhythm of the audio.\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/product.jpg\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"product\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/music.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"music\"\n    }\n  ],\n  \"duration\": 8,\n  \"resolution\": \"1440p\",\n  \"aspect_ratio\": \"16:9\",\n  \"generate_audio\": true\n}\n```\n\n`hailuo-2.3` 示例：\n\n```json\n{\n  \"model\": \"hailuo-2.3\",\n  \"prompt\": \"The camera slowly pushes in, natural motion and cinematic lighting.\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"The camera slowly pushes in, natural motion and cinematic lighting.\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/first-frame.jpg\"\n      },\n      \"role\": \"first_frame\",\n      \"name\": \"first\"\n    }\n  ],\n  \"duration\": 10,\n  \"resolution\": \"768p\",\n  \"aspect_ratio\": \"16:9\"\n}\n```\n\n- `mode=t2v`\n- 最小入参：`model + prompt`\n\n- `mode=i2v`\n- 最小入参：`model + prompt + image_url`\n\n- `mode=i2v_first_last`\n- 最小入参：`model + prompt + image_url + end_image_url`\n\n- `mode=reference_images`\n- 最小入参：`model + prompt + reference_images`\n\n- `mode=reference_material`\n- 最小入参：`model + prompt + (image_urls/video_urls/audio_urls 至少一种)`\n\n### Gemini Omni 调用说明\n\n- `gemini-omni` 是 new-api 对外公开的视频模型名，可直接走 `POST /v1/videos`。\n- `mode=t2v`：文生视频，最小入参为 `model + prompt`。\n- `mode=r2v`：参考图/参考素材生成，图片可放在 `image`、`image_url`、`images`、`image_urls`、`reference_images`、`input_reference` 或 `content` 中。\n- `mode=edit`：视频编辑，视频可放在 `video`、`video_url`、`videos` 或 `content` 中，也可同时传参考图。\n- 时长字段可用 `seconds` 或 `duration`，会自动匹配到 4 / 6 / 8 / 10 秒档。\n\nKling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n### Magi-2 1080p\n\n`magi-2-1080p` 支持 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks` 两种格式，分别通过对应路径的 `GET /{task_id}` 查询。固定 1080p，生成时长 4～30 秒。支持 16:9、9:16、1:1、4:3、3:4、21:9；1:1 输出为 1440×1440。参考模式最多 10 张图片、5 段视频、5 段音频，共 20 份素材。每段视频和音频为 2～30 秒，所有视频累计不超过 30 秒，所有音频累计不超过 30 秒。图片上限 30 MB，视频 200 MB，音频 15 MB。首尾帧模式不能混入其他图片、视频或音频参考。提示词可用 `<<<image_1>>>`、`<<<video_1>>>`、`<<<audio_1>>>` 按各类素材输入顺序引用。当前不提供独立 sand.ai 官方格式入口。\n\n```json\n{\n  \"model\": \"magi-2-1080p\",\n  \"prompt\": \"以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。\",\n  \"seconds\": \"4\",\n  \"size\": \"1440x1440\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ],\n  \"video_urls\": [\n    \"https://example.com/rotation.mp4\"\n  ],\n  \"audio_urls\": [\n    \"https://example.com/rhythm.wav\"\n  ]\n}\n```\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n```json\n{\n  \"model\": \"happywan-480p\",\n  \"input_video_seconds\": 6,\n  \"prompt\": \"以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。\",\n  \"seconds\": \"4\",\n  \"resolution\": \"480p\",\n  \"aspect_ratio\": \"16:9\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ],\n  \"video_urls\": [\n    \"https://example.com/motion.mp4\"\n  ],\n  \"audio_urls\": [\n    \"https://example.com/rhythm.wav\"\n  ]\n}\n```\n\n### 参考视频时长参数\n\n`input_video_seconds`\n\n可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。\n\n字段位于请求体顶层，与 model 同级。示例：实际提供 6 秒参考视频、要求输出 4 秒，input_video_seconds 传 0 时，先按 2 秒参考视频估算；最终仍以可信的 6 秒参考视频时长结算。图片、音频时长不计入本字段。\n\n```json\n{\n  \"input_video_seconds\": 0\n}\n```\n\n{/* december-models:start */}\n\n### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n`pixverse-v7-480p`, `pixverse-v7`, `pixverse-v7-1080p`, `pixverse-v7-2k`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16` · `3:2` · `2:3`\n\n```json\n{\n  \"model\": \"pixverse-v7-480p\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"input_video_seconds\": 3,\n  \"seconds\": \"4\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ],\n  \"video_urls\": [\n    \"https://example.com/motion.mp4\"\n  ],\n  \"audio_urls\": [\n    \"https://example.com/rhythm.wav\"\n  ]\n}\n```\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。\n\n`kling-pre-4.5-480p`, `kling-pre-4.5-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks` · `POST /text-to-video/kling-pre-4.5` · `POST /image-to-video/kling-pre-4.5`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16`\n\n```json\n{\n  \"model\": \"kling-pre-4.5-480p\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"seconds\": \"4\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ]\n}\n```\n\n{/* december-models:end */}\n\n{/* sd26:start */}\n\n### Seedance 2.6 / Flash\n\nSeedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。\n\n`sd-2-6`, `sd-2-6-1080p`, `sd-2-6-4k`, `sd-2-6-flash`, `sd-2-6-flash-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"sd-2-6-flash\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"resolution\": \"720p\",\n  \"seconds\": \"4\"\n}\n```\n\n{/* sd26:end */}\n\n{/* muse2:start */}\n\n### Muse Video 2\n\nMuse Video 2 固定 720p，输出为 5～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。\n\n`muse-video-2`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"muse-video-2\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"resolution\": \"720p\",\n  \"seconds\": \"5\"\n}\n```\n\n{/* muse2:end */}\n",
      "tags": [
        "视频生成Sora兼容格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "model",
          "required": true,
          "type": "string",
          "description": "模型名。不同模型会触发不同上游适配逻辑。"
        },
        {
          "name": "prompt",
          "required": false,
          "type": "string",
          "description": "视频描述。Kling 4.0 的标准 OpenAI/Sora 请求直接使用 prompt；使用标准 Seedance 格式时可在 content 的 text 项中提供文本，无需 contents/settings/options。其他模型按各自格式要求提供文本。"
        },
        {
          "name": "image",
          "required": false,
          "type": "string",
          "description": "单图入口，部分兼容模式会映射到 images。"
        },
        {
          "name": "duration",
          "required": false,
          "type": "integer",
          "description": "统一时长入口，部分模型也接受 seconds。"
        },
        {
          "name": "width",
          "required": false,
          "type": "integer",
          "description": "Video width"
        },
        {
          "name": "height",
          "required": false,
          "type": "integer",
          "description": "Video height"
        },
        {
          "name": "fps",
          "required": false,
          "type": "integer",
          "description": "Video frame rate"
        },
        {
          "name": "seed",
          "required": false,
          "type": "integer",
          "description": "Random seed"
        },
        {
          "name": "n",
          "required": false,
          "type": "integer",
          "description": "Number of videos to generate"
        },
        {
          "name": "response_format",
          "required": false,
          "type": "string",
          "description": "Response format"
        },
        {
          "name": "user",
          "required": false,
          "type": "string",
          "description": "User identifier"
        },
        {
          "name": "metadata",
          "required": false,
          "type": "object",
          "description": "动态扩展字段容器。大量模型特有字段从这里反序列化。"
        },
        {
          "name": "tool",
          "required": false,
          "type": "string",
          "description": ""
        },
        {
          "name": "mode",
          "required": false,
          "type": "string",
          "description": "渠道/模式提示字段，如 i2v_first、reference_images 等；`gemini-omni` 使用 `t2v`、`r2v`、`edit`。"
        },
        {
          "name": "images",
          "required": false,
          "type": "array[string]",
          "description": "统一多图入口。Vidu、Seedance、Veo 等会使用。"
        },
        {
          "name": "content",
          "required": false,
          "type": "array",
          "description": "Seedance 格式也可调用 Kling 4.0；文本使用 text，图片/视频/音频使用 image_url/video_url/audio_url 对象。图片 role 为 first_frame、last_frame 或 reference_image，视频为 reference_video，音频为 reference_audio。参考音频须使用支持该能力的全能参考路由，不能由输出音轨推定所有路由均可输入音频。用 mode 区分生成场景。"
        },
        {
          "name": "contents",
          "required": false,
          "type": "array[object]",
          "description": "Kling 4.0 旧信封兼容字段；标准 OpenAI/Sora、Seedance 请求无需提供。"
        },
        {
          "name": "settings",
          "required": false,
          "type": "object",
          "description": "旧信封兼容设置；标准格式直接使用 seconds/size 或 duration/resolution/ratio。"
        },
        {
          "name": "options",
          "required": false,
          "type": "object",
          "description": "旧信封兼容字段；标准格式无需提供。"
        },
        {
          "name": "size",
          "required": false,
          "type": "string",
          "description": "统一尺寸入口，会映射为 resolution/aspect_ratio 等。"
        },
        {
          "name": "seconds",
          "required": false,
          "type": "string",
          "description": "Sora 兼容入口，运行时会回退到 duration。"
        },
        {
          "name": "input_reference",
          "required": false,
          "type": "string|object|binary",
          "description": "Sora/Veo 兼容参考图入口，可为 multipart 文件或兼容对象。"
        },
        {
          "name": "parameters",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "audio_urls",
          "required": false,
          "type": "array",
          "description": "标准 OpenAI/Sora、Seedance 的参考音频 URL 列表；仅用于支持音频参考的全能参考路由，与生成输出音轨开关不同。"
        },
        {
          "name": "resolution",
          "required": false,
          "type": "string",
          "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。"
        },
        {
          "name": "input_video_seconds",
          "type": "number",
          "required": false,
          "description": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
        }
      ],
      "supported_models": [
        "sora-2",
        "sora-2-pro",
        "gemini-omni",
        "happyhorse-1.1",
        "happyhorse-1.1-1080p",
        "wan-3.0-prime",
        "wan-3.0-prime-1080p",
        "sd-2-5-4k",
        "sd-2-5-flash",
        "sd-2-5-flash-480p",
        "happyhorse-1.0",
        "happyhorse-1.0-i2v",
        "happyhorse-1.0-t2v",
        "happyhorse-1.0-r2v",
        "happyhorse-1.0-video-edit",
        "doubao-seedance-1-0-lite-i2v-250428",
        "doubao-seedance-1-0-lite-t2v-250428",
        "doubao-seedance-1-0-pro-250528",
        "doubao-seedance-1-0-pro-fast-251015",
        "doubao-seedance-1-5-pro-251215",
        "doubao-seedance-2-0-260128",
        "doubao-seedance-2-0-fast-260128",
        "sd-2-5",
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
        "kling-4.0",
        "kling-4.0-1080p",
        "grok-imagine-1.0-video",
        "grok-imagine-video-1.5-preview",
        "grok-video-3",
        "minimax-h3",
        "hailuo-2.3",
        "viduq3-turbo",
        "viduq2",
        "vidu2.0",
        "vidu-q4",
        "vidu-q4-540p",
        "magi-2-1080p",
        "happywan-480p",
        "happywan",
        "happywan-1080p",
        "pixverse-v7-480p",
        "pixverse-v7",
        "pixverse-v7-1080p",
        "pixverse-v7-2k",
        "kling-pre-4.5-480p",
        "kling-pre-4.5-1080p",
        "sd-2-6",
        "sd-2-6-1080p",
        "sd-2-6-4k",
        "sd-2-6-flash",
        "sd-2-6-flash-1080p",
        "muse-video-2"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "size": "1280x720",
            "images": [
              "https://example.png"
            ],
            "model": "sora-2",
            "prompt": "this is an example",
            "duration": 12,
            "fps": "24",
            "seed": "20231024",
            "mode": "i2v"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "relay.json 仍是主参考；该扩展说明补充 /v1/videos 的统一请求骨架、动态模型模式和推荐验证模板，供 new-api-docs 与 test_docs.html 共同读取。",
        "request_content_types": [
          "application/json"
        ],
        "base_request_fields": [
          {
            "name": "model",
            "type": "string",
            "required": true,
            "description": "模型名。不同模型会触发不同上游适配逻辑。"
          },
          {
            "name": "prompt",
            "type": "string",
            "required": false,
            "description": "视频描述。Kling 4.0 的标准 OpenAI/Sora 请求直接使用 prompt；使用标准 Seedance 格式时可在 content 的 text 项中提供文本，无需 contents/settings/options。其他模型按各自格式要求提供文本。"
          },
          {
            "name": "mode",
            "type": "string",
            "required": false,
            "description": "渠道/模式提示字段，如 i2v_first、reference_images 等；`gemini-omni` 使用 `t2v`、`r2v`、`edit`。"
          },
          {
            "name": "image",
            "type": "string",
            "required": false,
            "description": "单图入口，部分兼容模式会映射到 images。"
          },
          {
            "name": "images",
            "type": "array[string]",
            "required": false,
            "description": "统一多图入口。Vidu、Seedance、Veo 等会使用。"
          },
          {
            "name": "size",
            "type": "string",
            "required": false,
            "description": "统一尺寸入口，会映射为 resolution/aspect_ratio 等。"
          },
          {
            "name": "duration",
            "type": "integer",
            "required": false,
            "description": "统一时长入口，部分模型也接受 seconds。"
          },
          {
            "name": "seconds",
            "type": "string",
            "required": false,
            "description": "Sora 兼容入口，运行时会回退到 duration。"
          },
          {
            "name": "input_reference",
            "type": "string|object|binary",
            "required": false,
            "description": "Sora/Veo 兼容参考图入口，可为 multipart 文件或兼容对象。"
          },
          {
            "name": "metadata",
            "type": "object",
            "required": false,
            "description": "动态扩展字段容器。大量模型特有字段从这里反序列化。"
          },
          {
            "name": "contents",
            "type": "array[object]",
            "required": false,
            "description": "Kling 4.0 旧信封兼容字段；标准 OpenAI/Sora、Seedance 请求无需提供。"
          },
          {
            "name": "settings",
            "type": "object",
            "required": false,
            "description": "旧信封兼容设置；标准格式直接使用 seconds/size 或 duration/resolution/ratio。"
          },
          {
            "name": "options",
            "type": "object",
            "required": false,
            "description": "旧信封兼容字段；标准格式无需提供。"
          },
          {
            "name": "input_video_seconds",
            "type": "number",
            "required": false,
            "description": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
          }
        ],
        "dynamic_notes": [
          "运行时未知字段可能被收进 metadata，而不是顶层静态 schema。",
          "不同模型对图片输入、首尾帧、参考图数量、content 数组的支持差异较大，不能只靠静态 swagger 自动穷举。",
          "multipart/form-data 常用于 input_reference 文件上传；application/json 常用于 content/metadata 扩展模式。",
          "`gemini-omni` 在 `/v1/videos` 中使用 `mode=t2v/r2v/edit` 区分生成方式，`seconds` 或 `duration` 会自动匹配到 4 / 6 / 8 / 10 秒档。",
          "`minimax-h3` 支持文生视频、图片参考和音频参考；`hailuo-2.3` 需要首帧图片，建议通过 `content` 或 `image_urls` 传入。"
        ],
        "presets": [
          {
            "key": "openai_i2v_json",
            "label": "OpenAI Sora i2v (application/json)",
            "description": "Sora 图生视频 application/json 基础模式。",
            "models": [
              "sora-2",
              "sora-2-pro"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "size": "1280x720",
                  "images": [
                    "https://example.png"
                  ],
                  "model": "sora-2",
                  "prompt": "this is an example",
                  "duration": 12,
                  "fps": "24",
                  "seed": "20231024",
                  "mode": "i2v"
                }
              }
            ]
          },
          {
            "key": "openai_i2v_input_reference",
            "label": "OpenAI i2v (input_reference)",
            "description": "Sora 参考图兼容模式。",
            "models": [
              "sora-2",
              "sora-2-pro"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sora-2",
                  "prompt": "A cinematic drone shot over snowy mountains at sunrise",
                  "input_reference": {
                    "image_url": "https://example.com/input.jpg"
                  },
                  "seconds": "8",
                  "size": "1280x720",
                  "response_format": "url"
                }
              }
            ]
          },
          {
            "key": "openai_alias_compat",
            "label": "Alias兼容 (image_url/duration/aspect_ratio)",
            "description": "兼容别名字段写法。",
            "models": [
              "sora-2",
              "sora-2-pro"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sora-2",
                  "prompt": "A cinematic drone shot over snowy mountains at sunrise",
                  "image_url": "https://example.com/input.jpg",
                  "duration": "8",
                  "aspect_ratio": "16:9",
                  "response_format": "url"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_sora_t2v",
            "label": "Gemini Omni Sora t2v",
            "description": "Gemini Omni 文生视频，使用 Sora 兼容入口。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "t2v",
                  "prompt": "A cinematic product video with smooth camera motion",
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_sora_r2v",
            "label": "Gemini Omni Sora r2v",
            "description": "Gemini Omni 参考图生成，图片可通过 content 或 image_url 等字段传入。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "r2v",
                  "content": [
                    {
                      "type": "text",
                      "text": "Keep the product consistent and create a short ad video"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      }
                    }
                  ],
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "gemini_omni_sora_edit",
            "label": "Gemini Omni Sora edit",
            "description": "Gemini Omni 视频编辑，视频可通过 content 或 video_url 等字段传入。",
            "models": [
              "gemini-omni"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "gemini-omni",
                  "mode": "edit",
                  "content": [
                    {
                      "type": "text",
                      "text": "Change the outfit color while keeping the motion natural"
                    },
                    {
                      "type": "video_url",
                      "video_url": {
                        "url": "https://example.com/input.mp4"
                      }
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/style.jpg"
                      }
                    }
                  ],
                  "duration": 8,
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "canvas_video_tier",
            "label": "固定分辨率视频",
            "description": "固定分辨率视频",
            "models": [
              "happyhorse-1.1",
              "happyhorse-1.1-1080p",
              "wan-3.0-prime",
              "wan-3.0-prime-1080p",
              "sd-2-5-4k",
              "sd-2-5-flash",
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.1-1080p",
                  "prompt": "A white horse walking through a meadow.",
                  "seconds": "5",
                  "size": "1920x1080"
                }
              }
            ]
          },
          {
            "key": "happyhorse_sora_t2v",
            "label": "HappyHorse Sora t2v",
            "description": "HappyHorse 聚合模型文生视频，使用 mode 区分最终模型。",
            "models": [
              "happyhorse-1.0",
              "happyhorse-1.0-i2v",
              "happyhorse-1.0-t2v",
              "happyhorse-1.0-r2v",
              "happyhorse-1.0-video-edit",
              "happyhorse-1.1",
              "happyhorse-1.1-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0",
                  "mode": "t2v",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic white horse running through a neon city street"
                    }
                  ],
                  "duration": 5,
                  "resolution": "720P",
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "happyhorse_sora_i2v",
            "label": "HappyHorse Sora i2v",
            "description": "HappyHorse 首帧图生视频兼容模式。",
            "models": [
              "happyhorse-1.0",
              "happyhorse-1.0-i2v",
              "happyhorse-1.0-t2v",
              "happyhorse-1.0-r2v",
              "happyhorse-1.0-video-edit",
              "happyhorse-1.1",
              "happyhorse-1.1-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0",
                  "mode": "i2v",
                  "content": [
                    {
                      "type": "text",
                      "text": "The camera slowly pushes in, natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/first-frame.jpg"
                    }
                  ],
                  "duration": 5,
                  "resolution": "720P"
                }
              }
            ]
          },
          {
            "key": "happyhorse_sora_r2v",
            "label": "HappyHorse Sora r2v",
            "description": "HappyHorse 多参考图生视频兼容模式，使用 content[] 传递文本与参考图。",
            "models": [
              "happyhorse-1.0",
              "happyhorse-1.0-i2v",
              "happyhorse-1.0-t2v",
              "happyhorse-1.0-r2v",
              "happyhorse-1.0-video-edit",
              "happyhorse-1.1",
              "happyhorse-1.1-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "size": "720x1280",
                  "model": "happyhorse-1.0",
                  "mode": "r2v",
                  "prompt": "this is an example",
                  "duration": 15,
                  "content": [
                    {
                      "type": "text",
                      "text": "this is an example"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.png"
                      },
                      "role": "reference_image",
                      "name": "image1"
                    }
                  ],
                  "parameters": {
                    "resolution": "720P",
                    "ratio": "9:16",
                    "duration": 15,
                    "seed": 1
                  }
                }
              }
            ]
          },
          {
            "key": "happyhorse_sora_video_edit",
            "label": "HappyHorse Sora video_edit",
            "description": "HappyHorse 1.0 视频编辑兼容模式。",
            "models": [
              "happyhorse-1.0",
              "happyhorse-1.0-i2v",
              "happyhorse-1.0-t2v",
              "happyhorse-1.0-r2v",
              "happyhorse-1.0-video-edit"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happyhorse-1.0",
                  "mode": "video_edit",
                  "content": [
                    {
                      "type": "text",
                      "text": "Change the jacket to a striped sweater and keep the motion natural"
                    },
                    {
                      "type": "video_url",
                      "video_url": "https://example.com/input.mp4"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/reference.jpg"
                    }
                  ],
                  "resolution": "720P"
                }
              }
            ]
          },
          {
            "key": "seedance_i2v_first",
            "label": "Seedance i2v_first",
            "description": "单张首帧图生视频。",
            "models": [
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
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedance-1-0-lite-i2v-250428",
                  "mode": "i2v_first",
                  "prompt": "A panda skateboarding in a city street, cinematic",
                  "image_urls": [
                    "https://example.com/first.jpg"
                  ],
                  "seconds": "5",
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "seedance_i2v_first_last",
            "label": "Seedance i2v_first_last",
            "description": "首尾帧双图模式。",
            "models": [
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
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedance-1-0-lite-i2v-250428",
                  "mode": "i2v_first_last",
                  "prompt": "A camera moves from first frame to last frame naturally",
                  "image_urls": [
                    "https://example.com/first.jpg"
                  ],
                  "end_image_url": "https://example.com/last.jpg",
                  "seconds": "5",
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "seedance_reference_images",
            "label": "Seedance reference_images",
            "description": "多张参考图模式。",
            "models": [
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
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedance-1-0-lite-i2v-250428",
                  "mode": "reference_images",
                  "prompt": "Stylized short video keeping character consistency",
                  "reference_images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg"
                  ],
                  "seconds": "5",
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "seedance_reference_material",
            "label": "Seedance 全能参考模式(reference_material)",
            "description": "图、视频、音频混合参考模式。",
            "models": [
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
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "doubao-seedance-1-0-lite-i2v-250428",
                  "mode": "reference_material",
                  "prompt": "Blend image and short reference video into a coherent cinematic clip",
                  "reference_images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg"
                  ],
                  "video_urls": [
                    "https://example.com/ref-video.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/ref-audio.mp3"
                  ],
                  "seconds": "5",
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "seedance_volc_content",
            "label": "Seedance 火山方舟 content 模式",
            "description": "Ark content[] 图像与音频参考素材模式。",
            "models": [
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
              "sd-2-5-flash-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "size": "1280x720",
                  "model": "doubao-seedance-2-0-fast-260128",
                  "prompt": "this is an example",
                  "duration": 15,
                  "fps": "24",
                  "seed": "20231024",
                  "mode": "reference_material",
                  "content": [
                    {
                      "type": "text",
                      "text": "this is an example"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.png"
                      },
                      "role": "reference_image",
                      "name": "image1"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.mp3"
                      },
                      "role": "reference_audio",
                      "name": "audio1"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "veo_first_last_frame",
            "label": "Veo 首尾帧模式",
            "description": "Veo 首尾帧输入模式。",
            "models": [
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
              "veo3.1-pro-4k"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "veo3.1-fast",
                  "prompt": "A smooth transition from first frame to last frame, cinematic motion",
                  "image_urls": [
                    "https://example.com/first-frame.jpg"
                  ],
                  "end_image_url": "https://example.com/last-frame.jpg",
                  "seconds": "8",
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "veo_reference_images_1to3",
            "label": "Veo 1~3张参考图模式",
            "description": "Veo 参考图数量 1~3。",
            "models": [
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
              "veo3.1-pro-4k"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "veo3.1-fast",
                  "prompt": "Use reference style and character consistency for a short ad clip",
                  "reference_images": [
                    "https://example.com/ref-1.jpg"
                  ],
                  "seconds": "8",
                  "size": "1280x720"
                }
              },
              {
                "__body": {
                  "model": "veo3.1-fast",
                  "prompt": "Use reference style and character consistency for a short ad clip",
                  "reference_images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg"
                  ],
                  "seconds": "8",
                  "size": "1280x720"
                }
              },
              {
                "__body": {
                  "model": "veo3.1-fast",
                  "prompt": "Use reference style and character consistency for a short ad clip",
                  "reference_images": [
                    "https://example.com/ref-1.jpg",
                    "https://example.com/ref-2.jpg",
                    "https://example.com/ref-3.jpg"
                  ],
                  "seconds": "8",
                  "size": "1280x720"
                }
              }
            ]
          },
          {
            "key": "kling_4_sora",
            "label": "Kling 4.0 720p OpenAI 视频格式",
            "description": "标准 OpenAI/Sora prompt/seconds/size/input_reference 写法，无需 contents/settings/options。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "prompt": "A cinematic product shot with natural motion",
                  "seconds": "4",
                  "size": "1280x720",
                  "input_reference": "https://example.com/product.jpg"
                }
              }
            ]
          },
          {
            "key": "kling_4_sora_1080p",
            "label": "Kling 4.0 1080p OpenAI 视频格式",
            "description": "标准 OpenAI/Sora prompt/seconds/size/input_reference 写法，无需 contents/settings/options。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "prompt": "A cinematic product shot with natural motion",
                  "seconds": "4",
                  "size": "1920x1080",
                  "input_reference": "https://example.com/product.jpg"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_material",
            "label": "Kling 4.0 720p Seedance · 默认素材参考",
            "description": "Seedance content 格式，mode=reference_material。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_t2v",
            "label": "Kling 4.0 720p Seedance · 纯文本",
            "description": "Seedance content 格式，mode=t2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "t2v",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v",
            "label": "Kling 4.0 720p Seedance · 首帧图生",
            "description": "Seedance content 格式，mode=i2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "i2v",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_first_last",
            "label": "Kling 4.0 720p Seedance · 首尾帧",
            "description": "Seedance content 格式，mode=i2v_first_last。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "i2v_first_last",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/last-frame.jpg"
                      },
                      "role": "last_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_images",
            "label": "Kling 4.0 720p Seedance · 参考图片",
            "description": "Seedance content 格式，mode=reference_images。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_images",
                  "duration": 4,
                  "resolution": "720p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_material_1080p",
            "label": "Kling 4.0 1080p Seedance · 默认素材参考",
            "description": "Seedance content 格式，mode=reference_material。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_t2v_1080p",
            "label": "Kling 4.0 1080p Seedance · 纯文本",
            "description": "Seedance content 格式，mode=t2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "t2v",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_1080p",
            "label": "Kling 4.0 1080p Seedance · 首帧图生",
            "description": "Seedance content 格式，mode=i2v。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "i2v",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_i2v_first_last_1080p",
            "label": "Kling 4.0 1080p Seedance · 首尾帧",
            "description": "Seedance content 格式，mode=i2v_first_last。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "i2v_first_last",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/last-frame.jpg"
                      },
                      "role": "last_frame"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_seedance_reference_images_1080p",
            "label": "Kling 4.0 1080p Seedance · 参考图片",
            "description": "Seedance content 格式，mode=reference_images。单次提交 4 秒案例；调用前替换图片 URL。首尾帧模式不传 ratio。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_images",
                  "duration": 4,
                  "resolution": "1080p",
                  "content": [
                    {
                      "type": "text",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image"
                    }
                  ],
                  "ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "kling_4_text",
            "label": "Kling 4.0 720p 文生视频（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "t2v",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "720p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference",
            "label": "Kling 4.0 720p 参考生成（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "mode": "reference_material",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "reference_image",
                      "url": "https://example.com/product.jpg"
                    },
                    {
                      "type": "reference_video",
                      "url": "https://example.com/motion.mp4"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "720p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference_audio",
            "label": "Kling 4.0 720p 全能参考音频 URL",
            "description": "全能参考音频 URL 示例；需选择支持音频素材的路由，并替换图片/音频 URL。此案例不会与默认案例同时提交。",
            "models": [
              "kling-4.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0",
                  "prompt": "A cinematic product shot with natural motion",
                  "seconds": "4",
                  "size": "1280x720",
                  "input_reference": "https://example.com/product.jpg",
                  "mode": "reference_material",
                  "audio_urls": [
                    "https://example.com/reference.mp3"
                  ]
                }
              }
            ]
          },
          {
            "key": "kling_4_text_1080p",
            "label": "Kling 4.0 1080p 文生视频（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "t2v",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "1080p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference_1080p",
            "label": "Kling 4.0 1080p 参考生成（旧信封兼容）",
            "description": "仅供旧信封客户端兼容；新 OpenAI/Sora、Seedance 调用无需 contents/settings/options。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "mode": "reference_material",
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "A cinematic product shot with natural motion"
                    },
                    {
                      "type": "reference_image",
                      "url": "https://example.com/product.jpg"
                    },
                    {
                      "type": "reference_video",
                      "url": "https://example.com/motion.mp4"
                    }
                  ],
                  "settings": {
                    "duration": 4,
                    "resolution": "1080p",
                    "aspect_ratio": "16:9"
                  },
                  "options": {}
                }
              }
            ]
          },
          {
            "key": "kling_4_reference_audio_1080p",
            "label": "Kling 4.0 1080p 全能参考音频 URL",
            "description": "全能参考音频 URL 示例；需选择支持音频素材的路由，并替换图片/音频 URL。此案例不会与默认案例同时提交。",
            "models": [
              "kling-4.0-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-4.0-1080p",
                  "prompt": "A cinematic product shot with natural motion",
                  "seconds": "4",
                  "size": "1920x1080",
                  "input_reference": "https://example.com/product.jpg",
                  "mode": "reference_material",
                  "audio_urls": [
                    "https://example.com/reference.mp3"
                  ]
                }
              }
            ]
          },
          {
            "key": "grok_reference_video",
            "label": "Grok 视频模式",
            "description": "Grok 视频生成统一模式。",
            "models": [
              "grok-imagine-1.0-video",
              "grok-imagine-video-1.5-preview",
              "grok-video-3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "grok-imagine-1.0-video",
                  "prompt": "A dramatic cinematic shot with fast motion and rich lighting",
                  "reference_images": [
                    "https://example.com/ref-1.jpg"
                  ],
                  "seconds": 10,
                  "aspect_ratio": "16:9",
                  "resolution": "720P"
                }
              }
            ]
          },
          {
            "key": "minimax_h3_sora_reference",
            "label": "MiniMax H3 多素材视频",
            "description": "minimax-h3 文生、图像参考和音频参考，使用 Sora 兼容入口。",
            "models": [
              "minimax-h3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "minimax-h3",
                  "prompt": "A cinematic product video with smooth camera motion",
                  "content": [
                    {
                      "type": "text",
                      "text": "Use the product image as reference and match the rhythm of the audio."
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/product.jpg"
                      },
                      "role": "reference_image",
                      "name": "product"
                    },
                    {
                      "type": "audio_url",
                      "audio_url": {
                        "url": "https://example.com/music.mp3"
                      },
                      "role": "reference_audio",
                      "name": "music"
                    }
                  ],
                  "duration": 8,
                  "resolution": "1440p",
                  "aspect_ratio": "16:9",
                  "generate_audio": true
                }
              }
            ]
          },
          {
            "key": "hailuo_2_3_sora_first_frame",
            "label": "Hailuo 2.3 首帧图生视频",
            "description": "hailuo-2.3 首帧图生视频，使用 Sora 兼容入口。",
            "models": [
              "hailuo-2.3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "hailuo-2.3",
                  "prompt": "The camera slowly pushes in, natural motion and cinematic lighting.",
                  "content": [
                    {
                      "type": "text",
                      "text": "The camera slowly pushes in, natural motion and cinematic lighting."
                    },
                    {
                      "type": "image_url",
                      "image_url": {
                        "url": "https://example.com/first-frame.jpg"
                      },
                      "role": "first_frame",
                      "name": "first"
                    }
                  ],
                  "duration": 10,
                  "resolution": "768p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_sora_t2v",
            "label": "Vidu Sora t2v",
            "description": "Vidu 文生视频兼容模式。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "mode": "t2v",
                  "content": [
                    {
                      "type": "text",
                      "text": "A stylish product ad clip with cinematic lighting"
                    }
                  ],
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_sora_i2v",
            "label": "Vidu Sora i2v",
            "description": "Vidu 单图图生视频兼容模式。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "mode": "i2v",
                  "content": [
                    {
                      "type": "text",
                      "text": "A stylish ad clip from a product still image"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/product.jpg"
                    }
                  ],
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_sora_first_last",
            "label": "Vidu Sora i2v_first_last",
            "description": "Vidu 双图首尾帧兼容模式。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "mode": "i2v_first_last",
                  "content": [
                    {
                      "type": "text",
                      "text": "A smooth shot from start frame to end frame"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/start.jpg"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/end.jpg"
                    }
                  ],
                  "duration": 5,
                  "resolution": "720p"
                }
              }
            ]
          },
          {
            "key": "vidu_sora_reference",
            "label": "Vidu Sora reference_images",
            "description": "Vidu 多参考图兼容模式。",
            "models": [
              "viduq3-turbo",
              "viduq2",
              "vidu2.0"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "viduq3-turbo",
                  "mode": "reference_images",
                  "content": [
                    {
                      "type": "text",
                      "text": "Maintain product style and character consistency"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/ref-1.jpg"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/ref-2.jpg"
                    },
                    {
                      "type": "image_url",
                      "image_url": "https://example.com/ref-3.jpg"
                    }
                  ],
                  "duration": 5,
                  "resolution": "720p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "hailuo_text2video",
            "label": "Hailuo 2.3 首帧图生视频",
            "description": "海螺 2.3 首帧图生模式，可通过 image_urls 传首帧图片。",
            "models": [
              "hailuo-2.3"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "hailuo-2.3",
                  "prompt": "A cinematic travel shot over the coastline",
                  "image_urls": [
                    "https://example.com/first-frame.jpg"
                  ],
                  "duration": 6,
                  "resolution": "768p",
                  "aspect_ratio": "16:9"
                }
              }
            ]
          },
          {
            "key": "vidu_q4_openai_720p_reference",
            "label": "Vidu Q4 720p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4",
                  "prompt": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。",
                  "resolution": "720p",
                  "mode": "reference_material",
                  "seconds": "3",
                  "images": [
                    "https://example.com/reference-1.jpg",
                    "https://example.com/reference-2.jpg"
                  ],
                  "audio_urls": [
                    "https://example.com/reference-1.mp3",
                    "https://example.com/reference-2.mp3"
                  ]
                }
              }
            ]
          },
          {
            "key": "vidu_q4_openai_540p_reference",
            "label": "Vidu Q4 540p 多图 / 音频参考",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [
              "vidu-q4-540p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "vidu-q4-540p",
                  "prompt": "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。",
                  "resolution": "540p",
                  "mode": "reference_material",
                  "seconds": "3",
                  "images": [
                    "https://example.com/reference-1.jpg",
                    "https://example.com/reference-2.jpg"
                  ],
                  "audio_urls": [
                    "https://example.com/reference-1.mp3",
                    "https://example.com/reference-2.mp3"
                  ]
                }
              }
            ]
          },
          {
            "key": "magi_2_1080p_openai",
            "label": "Magi-2 1080p 图/视频/音频参考",
            "description": "4 秒混合参考示例，调用前替换为实际可访问的素材链接。",
            "models": [
              "magi-2-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "magi-2-1080p",
                  "prompt": "以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。",
                  "seconds": "4",
                  "size": "1440x1440",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/rotation.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "happywan_480p_openai",
            "label": "HappyWan 480p 图片、视频、音频参考",
            "description": "固定 480p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan-480p",
                  "input_video_seconds": 6,
                  "prompt": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。",
                  "seconds": "4",
                  "resolution": "480p",
                  "aspect_ratio": "16:9",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/motion.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "happywan_720p_openai",
            "label": "HappyWan 720p 图片、视频、音频参考",
            "description": "固定 720p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan",
                  "input_video_seconds": 6,
                  "prompt": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。",
                  "seconds": "4",
                  "resolution": "720p",
                  "aspect_ratio": "16:9",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/motion.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "happywan_1080p_openai",
            "label": "HappyWan 1080p 图片、视频、音频参考",
            "description": "固定 1080p，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
            "models": [
              "happywan-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "happywan-1080p",
                  "input_video_seconds": 6,
                  "prompt": "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。",
                  "seconds": "4",
                  "resolution": "1080p",
                  "aspect_ratio": "16:9",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/motion.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7_480p",
            "label": "pixverse-v7-480p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7-480p",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "input_video_seconds": 3,
                  "seconds": "4",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/motion.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7",
            "label": "pixverse-v7",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "input_video_seconds": 3,
                  "seconds": "4",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/motion.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7_1080p",
            "label": "pixverse-v7-1080p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7-1080p",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "input_video_seconds": 3,
                  "seconds": "4",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/motion.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "december_pixverse_v7_2k",
            "label": "pixverse-v7-2k",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "pixverse-v7-2k"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "pixverse-v7-2k",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "input_video_seconds": 3,
                  "seconds": "4",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ],
                  "video_urls": [
                    "https://example.com/motion.mp4"
                  ],
                  "audio_urls": [
                    "https://example.com/rhythm.wav"
                  ]
                }
              }
            ]
          },
          {
            "key": "december_kling_pre_4_5_480p",
            "label": "kling-pre-4.5-480p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "kling-pre-4.5-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-pre-4.5-480p",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "seconds": "4",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ]
                }
              }
            ]
          },
          {
            "key": "december_kling_pre_4_5_1080p",
            "label": "kling-pre-4.5-1080p",
            "description": "### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。",
            "models": [
              "kling-pre-4.5-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "kling-pre-4.5-1080p",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "seconds": "4",
                  "image_urls": [
                    "https://example.com/blocks.png"
                  ]
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6",
            "label": "sd-2-6",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "resolution": "720p",
                  "seconds": "4"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_1080p",
            "label": "sd-2-6-1080p",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-1080p",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "resolution": "1080p",
                  "seconds": "4"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_4k",
            "label": "sd-2-6-4k",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-4k"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-4k",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "resolution": "4k",
                  "seconds": "4"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_flash",
            "label": "sd-2-6-flash",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-flash"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-flash",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "resolution": "720p",
                  "seconds": "4"
                }
              }
            ]
          },
          {
            "key": "sd26_sd_2_6_flash_1080p",
            "label": "sd-2-6-flash-1080p",
            "description": "Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。",
            "models": [
              "sd-2-6-flash-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "sd-2-6-flash-1080p",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "resolution": "1080p",
                  "seconds": "4"
                }
              }
            ]
          },
          {
            "key": "muse2_muse_video_2",
            "label": "muse-video-2",
            "description": "Muse Video 2 固定 720p，输出为 5～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。",
            "models": [
              "muse-video-2"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "model": "muse-video-2",
                  "prompt": "彩色积木在柔和光线下缓慢旋转",
                  "aspect_ratio": "16:9",
                  "resolution": "720p",
                  "seconds": "5"
                }
              }
            ]
          }
        ],
        "public_description_md": "- `POST /v1/videos`：创建视频任务\n- `GET /v1/videos/{video_id}`：查询任务状态\n- `GET /v1/videos/{video_id}/content`：获取视频二进制内容\n\n当前对外不提供：\n- `GET /v1/videos`\n- `POST /v1/videos/{video_id}/remix`\n\n标准鉴权头：\n- `Content-Type: application/json`\n\n1. `POST /v1/videos` 创建任务，获取 `id`\n2. 轮询 `GET /v1/videos/{id}` 直到 `completed` 或 `failed`\n3. 完成后优先使用返回中的 `video_url`\n4. 如需统一下载，调用 `GET /v1/videos/{id}/content`\n\n核心参数：\n- `model: string`：必填，对外模型名\n- `prompt: string`：推荐，视频生成描述\n- `seconds: number|string`：可选，目标时长\n- `duration: number|string`：可选，时长别名\n- `size: string`：可选，输出尺寸\n- `mode: string`：可选，常见值 `t2v` `i2v` `i2v_first_last` `reference_material`\n\n常用兼容参数：\n- `aspect_ratio`\n- `ratio`\n- `quality`\n- `resolution`\n- `fps`\n- `image`\n- `image_url`\n- `image_urls`\n- `images`\n- `reference_images`\n- `input_reference`\n- `end_image_url`\n- `last_image_url`\n- `video_urls`\n- `audio_urls`\n- `function_mode`\n- `content`\n- `callback_url`\n- `external_task_id`\n\nKling 4.0 直接使用标准视频参数；具体请求格式见 4.6 节。\n\n### 4.1 Veo 系列\n\n说明：`stable`、`official` 等表示不同分组，不是对外 `model` 后缀；调用时请保持 `model` 为基础模型名，由账户或令牌分组决定实际走哪个分组。\n\n#### Veo 3.x 主模型\n\n- `veo3`\n- `veo3-fast`\n- `veo3-fast-frames`\n- `veo3-frames`\n- `veo3-pro`\n- `veo3-pro-frames`\n- `veo3.1`\n- `veo3.1-fast`\n- `veo3.1-pro`\n- `veo3.1-components`\n- `veo3.1-4k`\n- `veo3.1-pro-4k`\n\n建议：\n- 纯文生视频优先使用 `veo3*` / `veo3.1*` 主模型\n- 图生或参考生视频场景，建议显式传 `mode + image_url/reference_images`\n\n### 4.2 Sora 系列\n\n基础模型：\n- `sora-2`\n- `sora-2-pro`\n\n建议：\n- `sora-2*` 适合通用调用\n- 如需使用 `stable` / `official` 等分组，请保持 `model` 为基础模型名，不要在模型名后追加后缀。\n\n请求示例：\n\n```json\n{\n  \"size\": \"1280x720\",\n  \"images\": [\n    \"https://example.png\"\n  ],\n  \"model\": \"sora-2\",\n  \"prompt\": \"this is an example\",\n  \"duration\": 12,\n  \"fps\": \"24\",\n  \"seed\": \"20231024\",\n  \"mode\": \"i2v\"\n}\n```\n\n### 4.3 HappyHorse 系列\n\n对外模型：\n- `happyhorse-1.0`\n\n建议：\n- `happyhorse-1.0` 通过 `mode` 区分 `t2v`、`i2v`、`r2v`、`video_edit`。\n- Sora 兼容格式中参考图建议使用 `content` 数组传递媒体项。\n- 文本项使用 `type=text`，媒体项使用 `type=image_url` 并可配合 `role`、`name` 标识素材用途。\n\n请求示例：\n\n```json\n{\n  \"size\": \"720x1280\",\n  \"model\": \"happyhorse-1.0\",\n  \"mode\": \"r2v\",\n  \"prompt\": \"this is an example\",\n  \"duration\": 15,\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"this is an example\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"image1\"\n    }\n  ],\n  \"parameters\": {\n    \"resolution\": \"720P\",\n    \"ratio\": \"9:16\",\n    \"duration\": 15,\n    \"seed\": 1\n  }\n}\n```\n\n### 4.4 Seedance 系列\n\n对外模型：\n- `doubao-seedance-1-0-lite-t2v-250428`\n- `doubao-seedance-1-0-lite-i2v-250428`\n- `doubao-seedance-1-0-pro-250528`\n- `doubao-seedance-1-0-pro-fast-251015`\n- `doubao-seedance-1-5-pro-251215`\n- `doubao-seedance-2-0-260128`\n- `doubao-seedance-2-0-fast-260128`\n\n建议：\n- 文生视频优先 `*-t2v-*` 或 `pro / fast`\n- 图生视频优先 `*-i2v-*`\n- 复杂参考素材场景优先使用 `content`\n\n请求示例：\n\n```json\n{\n  \"size\": \"1280x720\",\n  \"model\": \"doubao-seedance-2-0-fast-260128\",\n  \"prompt\": \"this is an example\",\n  \"duration\": 15,\n  \"fps\": \"24\",\n  \"seed\": \"20231024\",\n  \"mode\": \"reference_material\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"this is an example\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.png\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"image1\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"audio1\"\n    }\n  ]\n}\n```\n\n### 4.5 Grok 视频系列\n\n对外模型：\n- `grok-imagine-1.0-video`\n- `grok-imagine-video-1.5-preview`\n- `grok-video-3`\n\n常用参数：\n- `prompt`\n- `ratio` / `aspect_ratio`\n- `resolution` / `size`\n- `seconds` / `duration`\n- `image` / `image_url` / `input_reference`\n- `reference_images`\n\n示例：\n\n```json\n{\n  \"model\": \"grok-imagine-1.0-video\",\n  \"prompt\": \"雨夜霓虹街道上的电影感推镜，光影丰富，运动自然\",\n  \"reference_images\": [\n    \"https://example.com/ref-1.jpg\"\n  ],\n  \"seconds\": 10,\n  \"aspect_ratio\": \"16:9\",\n  \"resolution\": \"720P\"\n}\n```\n\n### 4.6 Kling 4.0 视频\n\n对外模型：`kling-4.0`（720p）、`kling-4.0-1080p`。原生格式可使用 `POST /text-to-video/kling-4.0`、`POST /image-to-video/kling-4.0`、`POST /omni-video/kling-4.0`，并通过 `GET /tasks?task_ids=任务ID` 查询。原生请求无需 `model`，由 `settings.resolution` 选择清晰度，默认1080p；原生参考图/视频类型为 `refer_image`、`feature_video`，创建返回 `data` 对象，查询返回 `data` 数组。可通过 `POST /api/v3/contents/generations/tasks` 或 `POST /v1/videos` 提交，分别通过对应路径的 `GET /{task_id}` 查询。OpenAI/Sora 直接使用 `prompt`、`seconds`、`size` 和 `input_reference`；Seedance 直接使用 `content` 与顶层 `duration/resolution/ratio/mode`，两者都无需额外 `contents/settings/options`。旧信封仍兼容：`contents` 中 `type=prompt` 为文本，`type=reference_image`、`reference_video` 为参考素材，`first_frame`、`last_frame` 为首尾帧。`kling-4.0` 对应 720p，`kling-4.0-1080p` 对应 1080p；请让 `settings.resolution` 与模型名一致。`settings` 中使用 `duration`（4–30 秒）、`resolution`（720p/1080p）、`aspect_ratio`（21:9、16:9、9:16、1:1）。当前接口最多支持 10 张参考图、5 段参考视频。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\n```json\n{\n  \"model\": \"kling-4.0\",\n  \"prompt\": \"A cinematic product shot\",\n  \"seconds\": \"4\",\n  \"size\": \"1280x720\",\n  \"input_reference\": \"https://example.com/product.jpg\"\n}\n```\n\n### 4.7 MiniMax / Hailuo 视频系列\n\n对外模型：\n- `minimax-h3`\n- `hailuo-2.3`\n\n建议：\n- `minimax-h3` 支持文生视频、图片参考和音频参考，推荐通过 `content` 混排文本与素材；也可使用 `image_urls`、`audio_urls` 等兼容字段。\n- `hailuo-2.3` 需要首帧图片，推荐在 `content` 中传 `role=first_frame` 的 `image_url` 项，或使用 `image_urls` 传首帧图片。\n- `minimax-h3` 常用 `duration=5~15`、`resolution=1440p`；`hailuo-2.3` 常用 `duration=6` 或 `10`、`resolution=768p`。\n\n`minimax-h3` 示例：\n\n```json\n{\n  \"model\": \"minimax-h3\",\n  \"prompt\": \"A cinematic product video with smooth camera motion\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"Use the product image as reference and match the rhythm of the audio.\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/product.jpg\"\n      },\n      \"role\": \"reference_image\",\n      \"name\": \"product\"\n    },\n    {\n      \"type\": \"audio_url\",\n      \"audio_url\": {\n        \"url\": \"https://example.com/music.mp3\"\n      },\n      \"role\": \"reference_audio\",\n      \"name\": \"music\"\n    }\n  ],\n  \"duration\": 8,\n  \"resolution\": \"1440p\",\n  \"aspect_ratio\": \"16:9\",\n  \"generate_audio\": true\n}\n```\n\n`hailuo-2.3` 示例：\n\n```json\n{\n  \"model\": \"hailuo-2.3\",\n  \"prompt\": \"The camera slowly pushes in, natural motion and cinematic lighting.\",\n  \"content\": [\n    {\n      \"type\": \"text\",\n      \"text\": \"The camera slowly pushes in, natural motion and cinematic lighting.\"\n    },\n    {\n      \"type\": \"image_url\",\n      \"image_url\": {\n        \"url\": \"https://example.com/first-frame.jpg\"\n      },\n      \"role\": \"first_frame\",\n      \"name\": \"first\"\n    }\n  ],\n  \"duration\": 10,\n  \"resolution\": \"768p\",\n  \"aspect_ratio\": \"16:9\"\n}\n```\n\n- `mode=t2v`\n- 最小入参：`model + prompt`\n\n- `mode=i2v`\n- 最小入参：`model + prompt + image_url`\n\n- `mode=i2v_first_last`\n- 最小入参：`model + prompt + image_url + end_image_url`\n\n- `mode=reference_images`\n- 最小入参：`model + prompt + reference_images`\n\n- `mode=reference_material`\n- 最小入参：`model + prompt + (image_urls/video_urls/audio_urls 至少一种)`\n\n### Gemini Omni 调用说明\n\n- `gemini-omni` 是 new-api 对外公开的视频模型名，可直接走 `POST /v1/videos`。\n- `mode=t2v`：文生视频，最小入参为 `model + prompt`。\n- `mode=r2v`：参考图/参考素材生成，图片可放在 `image`、`image_url`、`images`、`image_urls`、`reference_images`、`input_reference` 或 `content` 中。\n- `mode=edit`：视频编辑，视频可放在 `video`、`video_url`、`videos` 或 `content` 中，也可同时传参考图。\n- 时长字段可用 `seconds` 或 `duration`，会自动匹配到 4 / 6 / 8 / 10 秒档。\n\nKling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。\n\nVidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。\n\n### Magi-2 1080p\n\n`magi-2-1080p` 支持 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks` 两种格式，分别通过对应路径的 `GET /{task_id}` 查询。固定 1080p，生成时长 4～30 秒。支持 16:9、9:16、1:1、4:3、3:4、21:9；1:1 输出为 1440×1440。参考模式最多 10 张图片、5 段视频、5 段音频，共 20 份素材。每段视频和音频为 2～30 秒，所有视频累计不超过 30 秒，所有音频累计不超过 30 秒。图片上限 30 MB，视频 200 MB，音频 15 MB。首尾帧模式不能混入其他图片、视频或音频参考。提示词可用 `<<<image_1>>>`、`<<<video_1>>>`、`<<<audio_1>>>` 按各类素材输入顺序引用。当前不提供独立 sand.ai 官方格式入口。\n\n```json\n{\n  \"model\": \"magi-2-1080p\",\n  \"prompt\": \"以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。\",\n  \"seconds\": \"4\",\n  \"size\": \"1440x1440\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ],\n  \"video_urls\": [\n    \"https://example.com/rotation.mp4\"\n  ],\n  \"audio_urls\": [\n    \"https://example.com/rhythm.wav\"\n  ]\n}\n```\n\n### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。\n\nHappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。\n\n```json\n{\n  \"model\": \"happywan-480p\",\n  \"input_video_seconds\": 6,\n  \"prompt\": \"以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。\",\n  \"seconds\": \"4\",\n  \"resolution\": \"480p\",\n  \"aspect_ratio\": \"16:9\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ],\n  \"video_urls\": [\n    \"https://example.com/motion.mp4\"\n  ],\n  \"audio_urls\": [\n    \"https://example.com/rhythm.wav\"\n  ]\n}\n```\n\n### 参考视频时长参数\n\n`input_video_seconds`\n\n可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。\n\n字段位于请求体顶层，与 model 同级。示例：实际提供 6 秒参考视频、要求输出 4 秒，input_video_seconds 传 0 时，先按 2 秒参考视频估算；最终仍以可信的 6 秒参考视频时长结算。图片、音频时长不计入本字段。\n\n```json\n{\n  \"input_video_seconds\": 0\n}\n```\n\n{/* december-models:start */}\n\n### PixVerse V7\n\nPixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。\n\n`pixverse-v7-480p`, `pixverse-v7`, `pixverse-v7-1080p`, `pixverse-v7-2k`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16` · `3:2` · `2:3`\n\n```json\n{\n  \"model\": \"pixverse-v7-480p\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"input_video_seconds\": 3,\n  \"seconds\": \"4\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ],\n  \"video_urls\": [\n    \"https://example.com/motion.mp4\"\n  ],\n  \"audio_urls\": [\n    \"https://example.com/rhythm.wav\"\n  ]\n}\n```\n\n### Kling 4.5 Preview\n\nKling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。\n\n`kling-pre-4.5-480p`, `kling-pre-4.5-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks` · `POST /text-to-video/kling-pre-4.5` · `POST /image-to-video/kling-pre-4.5`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16`\n\n```json\n{\n  \"model\": \"kling-pre-4.5-480p\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"seconds\": \"4\",\n  \"image_urls\": [\n    \"https://example.com/blocks.png\"\n  ]\n}\n```\n\n{/* december-models:end */}\n\n{/* sd26:start */}\n\n### Seedance 2.6 / Flash\n\nSeedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。\n\n`sd-2-6`, `sd-2-6-1080p`, `sd-2-6-4k`, `sd-2-6-flash`, `sd-2-6-flash-1080p`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"sd-2-6-flash\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"resolution\": \"720p\",\n  \"seconds\": \"4\"\n}\n```\n\n{/* sd26:end */}\n\n{/* muse2:start */}\n\n### Muse Video 2\n\nMuse Video 2 固定 720p，输出为 5～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。\n\n`muse-video-2`\n\n`POST /v1/videos` · `POST /api/v3/contents/generations/tasks`\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`\n\n```json\n{\n  \"model\": \"muse-video-2\",\n  \"prompt\": \"彩色积木在柔和光线下缓慢旋转\",\n  \"aspect_ratio\": \"16:9\",\n  \"resolution\": \"720p\",\n  \"seconds\": \"5\"\n}\n```\n\n{/* muse2:end */}\n",
        "request_field_docs": {
          "model: string": "必填，对外模型名",
          "prompt: string": "推荐，视频生成描述",
          "seconds: number|string": "可选，目标时长",
          "duration: number|string": "可选，时长别名",
          "size: string": "可选，输出尺寸",
          "mode: string": "可选，常见值 `t2v` `i2v` `i2v_first_last` `reference_material`",
          "model": "必填，对外模型名。 `gemini-omni` 可通过 `/v1/videos` 调用。",
          "mode": "可选，视频生成模式。 `gemini-omni` 支持 `t2v`、`r2v`、`edit`。\n\nKling 4.0 可直接使用 Seedance 格式 content/duration/resolution/ratio/mode，或 OpenAI 视频格式 prompt/seconds/size/input_reference；两者都无需额外的 contents/settings/options。旧 contents/settings/options 信封仅作兼容。mode 可选 t2v（纯文本）、i2v（单张首帧）、i2v_first_last（首尾两帧）、reference_images（普通参考图）、reference_material（全能素材参考，音频须使用支持该能力的路由）。省略 mode 且没有显式工具时，有参考素材默认 reference_material，无任何参考素材默认 t2v。参考模式使用普通参考图角色，不把明确的首尾帧静默改成参考图；首尾帧请显式选择 i2v 或 i2v_first_last，并省略画幅参数。Kling 4.0 默认音画同出。全能参考模式支持公网音频 URL：/v1/videos 使用 audio_urls，Seedance 使用 content 的 audio_url 项；需使用支持音频素材的路由。三个原生专用入口当前不接收参考音频字段。",
          "input_video_seconds": "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。"
        },
        "response_field_docs": {},
        "status_enums": [
          "queued",
          "in_progress",
          "completed",
          "failed",
          "video_url",
          "url",
          "completed_at"
        ],
        "error_description_md": "Error fields: `error.code`, `error.message`.\n\n```json\n{\n  \"error\": {\n    \"code\": \"invalid_request_error\",\n    \"message\": \"requires at least one image in `images`\"\n  }\n}\n```"
      }
    },
    {
      "id": "GET /v1/videos/{task_id}",
      "method": "GET",
      "path": "/v1/videos/{task_id}",
      "summary": "获取视频任务状态",
      "description": "OpenAI 兼容的视频任务状态查询接口。\n\n返回视频任务的详细状态信息。",
      "tags": [
        "视频生成Sora兼容格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "task_id",
          "required": true,
          "schema": {
            "type": "string"
          },
          "description": "视频任务 ID"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [],
      "supported_models": [],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "task_id": "sample_task_id"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {}
    },
    {
      "id": "GET /v1/videos/{task_id}/content",
      "method": "GET",
      "path": "/v1/videos/{task_id}/content",
      "summary": "获取视频内容",
      "description": "获取已完成视频任务的视频文件内容。\n\n此接口会代理返回视频文件流。",
      "tags": [
        "视频生成Sora兼容格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "task_id",
          "required": true,
          "schema": {
            "type": "string"
          },
          "description": "视频任务 ID"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [],
      "supported_models": [],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "task_id": "sample_task_id"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {}
    },
    {
      "id": "GET /v1beta/models",
      "method": "GET",
      "path": "/v1beta/models",
      "summary": "Gemini 格式获取",
      "description": "以 Gemini API 格式返回可用模型列表",
      "tags": [
        "获取模型列表"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [],
      "supported_models": [],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {}
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {}
    },
    {
      "id": "POST /v1beta/models/{model}:generateContent",
      "method": "POST",
      "path": "/v1beta/models/{model}:generateContent",
      "summary": "Gemini 图片(Nano Banana)",
      "description": "Gemini 图片生成。\n\nNano Banana系列支持OpenAI Dall-E格式（详见链接 [图片生成OpenAI DALL-E格式](#tag/%E5%9B%BE%E7%89%87%E7%94%9F%E6%88%90OpenAI%20DALL-E%E6%A0%BC%E5%BC%8F)）。\n\nGemini 图片生成兼容接口。`contents[].parts` 中放文本或图片输入，`generationConfig.responseModalities` 通常传 `IMAGE`，图片尺寸通过 `generationConfig.imageConfig.imageSize` 控制。",
      "tags": [
        "图片生成Gemini格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "model",
          "required": true,
          "schema": {
            "type": "string"
          },
          "description": "模型名称"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "contents",
          "required": true,
          "type": "array",
          "description": "必填。Gemini 输入内容数组，通常至少包含一条 user 消息。"
        },
        {
          "name": "generationConfig",
          "required": true,
          "type": "object",
          "description": "生成配置对象。"
        }
      ],
      "supported_models": [],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__path": {
            "model": "sample_model"
          },
          "__body": {
            "contents": [
              {
                "role": "user",
                "parts": [
                  {
                    "text": "draw a cat"
                  }
                ]
              }
            ],
            "generationConfig": {
              "responseModalities": [
                "TEXT",
                "IMAGE"
              ],
              "imageConfig": {
                "aspectRatio": "16:9",
                "imageSize": "4K"
              }
            }
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "description": "补充 /v1beta/models/{model}:generateContent 的 Gemini 图片生成字段说明，避免公开 OpenAPI 在嵌套字段上丢失 description。",
        "public_description_md": "Gemini 图片生成兼容接口。`contents[].parts` 中放文本或图片输入，`generationConfig.responseModalities` 通常传 `IMAGE`，图片尺寸通过 `generationConfig.imageConfig.imageSize` 控制。",
        "request_field_docs": {
          "contents": "必填。Gemini 输入内容数组，通常至少包含一条 user 消息。",
          "contents.[].role": "消息角色，常见值为 `user` 或 `model`。",
          "contents.[].parts": "消息片段数组；文本、图片等输入都放在这里。",
          "contents.[].parts.[].text": "文本输入内容。",
          "contents.[].parts.[].inlineData": "内联二进制内容对象，适用于 base64 图片等输入。",
          "contents.[].parts.[].inlineData.mimeType": "内联内容 MIME 类型，例如 `image/png`。",
          "contents.[].parts.[].inlineData.data": "Base64 编码后的二进制数据内容。",
          "generationConfig": "生成配置对象。",
          "generationConfig.responseModalities": "响应模式列表；图片生成通常传 `IMAGE`。",
          "generationConfig.imageConfig": "图片生成配置对象。",
          "generationConfig.imageConfig.aspectRatio": "宽高比，例如 `16:9`、`1:1`、`9:16`。",
          "generationConfig.imageConfig.imageSize": "输出分辨率等级，例如 `1K`、`2K`、`4K`。"
        }
      }
    },
    {
      "id": "POST /v1beta/models/{model}:predictLongRunning",
      "method": "POST",
      "path": "/v1beta/models/{model}:predictLongRunning",
      "summary": "创建视频（Omni与Veo格式）",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\n该接口专题页用于说明 Omni 与 Veo 相关视频格式，以及当前网关对 Veo 原生格式的支持状态。\n\n当前 Veo 系列对外请使用 OpenAI Sora 兼容模式：`POST /v1/videos`。\n\nGoogle 原生模式路径预留为：`POST /v1beta/models/{model}:predictLongRunning`。当前网关尚未接通 Veo 原生任务分发链路，因此按原生 `instances/parameters` 请求体调用暂不支持。\n\n重点：`gemini-omni` 模型支持的端点是 Sora兼容格式 `POST /v1/videos` 或 Seedance格式 `POST /api/v3/contents/generations/tasks`；不支持本页 Google 原生 Veo `predictLongRunning` 端点。",
      "tags": [
        "视频生成Omni与Veo格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "model",
          "required": true,
          "schema": {
            "type": "string",
            "example": "veo3.1-fast",
            "enum": [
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
              "veo3.1-pro-4k"
            ]
          },
          "description": "Veo 模型名称。"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "instances",
          "required": true,
          "type": "array",
          "description": ""
        },
        {
          "name": "parameters",
          "required": false,
          "type": "object",
          "description": ""
        }
      ],
      "supported_models": [],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__path": {
            "model": "veo3.1-fast"
          },
          "__body": {
            "instances": [
              {
                "prompt": "A cinematic aerial shot of a modern city at sunrise",
                "referenceImages": [
                  {
                    "image": {
                      "inlineData": {
                        "mimeType": "image/png",
                        "data": "BASE64_IMAGE_DATA"
                      }
                    },
                    "referenceType": "asset"
                  }
                ]
              }
            ],
            "parameters": {
              "aspectRatio": "16:9",
              "durationSeconds": 5,
              "resolution": "720p"
            }
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {}
    },
    {
      "id": "GET /v1beta/{operation_name}",
      "method": "GET",
      "path": "/v1beta/{operation_name}",
      "summary": "查询任务（Omni与Veo格式）",
      "description": "该系列支持OpenAI视频生成格式（详见链接 [视频生成Sora兼容格式](/api-reference/cn/视频生成sora兼容格式/创建视频)）。\n\n该接口专题页用于说明 Omni 与 Veo 相关查询格式，以及 Veo 原生查询协议的预留状态。\n\n当前 Veo 系列请改用 `/v1/videos` 统一接口进行创建与查询。\n\n下述 `operation_name` 查询结构仅作为预留协议说明保留，暂不支持实际调用。\n\n重点：`gemini-omni` 模型支持的端点是 Sora兼容格式 `POST /v1/videos` 或 Seedance格式 `POST /api/v3/contents/generations/tasks`；不支持本页 Google 原生 Veo `predictLongRunning` 端点。",
      "tags": [
        "视频生成Omni与Veo格式"
      ],
      "needs_auth": true,
      "path_params": [
        {
          "name": "operation_name",
          "required": true,
          "schema": {
            "type": "string",
            "example": "models/veo3.1-fast/operations/abc123"
          },
          "description": "创建接口返回的完整 operation name。调用时需对 `/` 做 URL 编码。"
        }
      ],
      "query_params": [],
      "header_params": [],
      "body_params": [],
      "supported_models": [],
      "request_content_types": [],
      "default_content_type": "",
      "default_cases": [
        {
          "__path": {
            "operation_name": "models/veo3.1-fast/operations/abc123"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "",
      "interface_extension": {}
    },
    {
      "id": "POST /text-to-video/kling-pre-4.5",
      "method": "POST",
      "path": "/text-to-video/kling-pre-4.5",
      "summary": "Kling 4.5 Preview 文生视频",
      "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
      "tags": [
        "视频生成Kling格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "settings",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "options",
          "required": false,
          "type": "object",
          "description": "可省略、传空对象或明确关闭水印。"
        },
        {
          "name": "prompt",
          "required": true,
          "type": "string",
          "description": ""
        }
      ],
      "supported_models": [
        "kling-pre-4.5-480p",
        "kling-pre-4.5-1080p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "settings": {
              "resolution": "480p",
              "duration": 4,
              "aspect_ratio": "16:9"
            },
            "options": {},
            "prompt": "Colorful shapes in soft studio lighting"
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "title": "Kling 4.5 Preview 文生视频",
        "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
        "public_description_md": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
        "supported_models": [
          "kling-pre-4.5-480p",
          "kling-pre-4.5-1080p"
        ],
        "response_examples": [
          {
            "key": "success",
            "summary": "成功",
            "value": {
              "code": 0,
              "message": "SUCCEED",
              "request_id": "request_example",
              "data": {
                "id": "task_example",
                "status": "submitted",
                "create_time": 1792710000000,
                "update_time": 1792710000000,
                "external_id": ""
              }
            }
          }
        ],
        "request_content_types": [
          "application/json"
        ],
        "presets": [
          {
            "key": "kling45_native_480p",
            "label": "Kling 4.5 Preview 480p",
            "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
            "models": [
              "kling-pre-4.5-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "480p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "prompt": "Colorful shapes in soft studio lighting"
                }
              }
            ]
          },
          {
            "key": "kling45_native_1080p",
            "label": "Kling 4.5 Preview 1080p",
            "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
            "models": [
              "kling-pre-4.5-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "1080p",
                    "duration": 4,
                    "aspect_ratio": "16:9"
                  },
                  "options": {},
                  "prompt": "Colorful shapes in soft studio lighting"
                }
              }
            ]
          }
        ]
      }
    },
    {
      "id": "POST /image-to-video/kling-pre-4.5",
      "method": "POST",
      "path": "/image-to-video/kling-pre-4.5",
      "summary": "Kling 4.5 Preview 首尾帧视频",
      "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
      "tags": [
        "视频生成Kling格式"
      ],
      "needs_auth": true,
      "path_params": [],
      "query_params": [],
      "header_params": [],
      "body_params": [
        {
          "name": "settings",
          "required": false,
          "type": "object",
          "description": ""
        },
        {
          "name": "options",
          "required": false,
          "type": "object",
          "description": "可省略、传空对象或明确关闭水印。"
        },
        {
          "name": "contents",
          "required": true,
          "type": "array",
          "description": "必须同时包含非空prompt和支持的媒体；图生视频必须包含first_frame。first_frame/last_frame不能与refer_image/feature_video混用，否则返回400。各媒体数量限制见接口说明。"
        }
      ],
      "supported_models": [
        "kling-pre-4.5-480p",
        "kling-pre-4.5-1080p"
      ],
      "request_content_types": [
        "application/json"
      ],
      "default_content_type": "application/json",
      "default_cases": [
        {
          "__body": {
            "settings": {
              "resolution": "480p",
              "duration": 4
            },
            "options": {},
            "contents": [
              {
                "type": "prompt",
                "text": "Gentle motion between the two frames"
              },
              {
                "type": "first_frame",
                "url": "https://example.com/first.png"
              },
              {
                "type": "last_frame",
                "url": "https://example.com/last.png"
              }
            ]
          }
        }
      ],
      "drift_status": "ok",
      "drift_count": 0,
      "drift_types": [],
      "doc_source": "relay-openapi+contract-transform",
      "interface_extension": {
        "title": "Kling 4.5 Preview 首尾帧视频",
        "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
        "public_description_md": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
        "supported_models": [
          "kling-pre-4.5-480p",
          "kling-pre-4.5-1080p"
        ],
        "response_examples": [
          {
            "key": "success",
            "summary": "成功",
            "value": {
              "code": 0,
              "message": "SUCCEED",
              "request_id": "request_example",
              "data": {
                "id": "task_example",
                "status": "submitted",
                "create_time": 1792710000000,
                "update_time": 1792710000000,
                "external_id": ""
              }
            }
          }
        ],
        "request_content_types": [
          "application/json"
        ],
        "presets": [
          {
            "key": "kling45_native_480p",
            "label": "Kling 4.5 Preview 480p",
            "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
            "models": [
              "kling-pre-4.5-480p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "480p",
                    "duration": 4
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Gentle motion between the two frames"
                    },
                    {
                      "type": "first_frame",
                      "url": "https://example.com/first.png"
                    },
                    {
                      "type": "last_frame",
                      "url": "https://example.com/last.png"
                    }
                  ]
                }
              }
            ]
          },
          {
            "key": "kling45_native_1080p",
            "label": "Kling 4.5 Preview 1080p",
            "description": "使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。",
            "models": [
              "kling-pre-4.5-1080p"
            ],
            "content_type": "application/json",
            "cases": [
              {
                "__body": {
                  "settings": {
                    "resolution": "1080p",
                    "duration": 4
                  },
                  "options": {},
                  "contents": [
                    {
                      "type": "prompt",
                      "text": "Gentle motion between the two frames"
                    },
                    {
                      "type": "first_frame",
                      "url": "https://example.com/first.png"
                    },
                    {
                      "type": "last_frame",
                      "url": "https://example.com/last.png"
                    }
                  ]
                }
              }
            ]
          }
        ]
      }
    }
  ],
  "DEFAULT_BASE_URL": "https://api.aiid.edu.kg",
  "DEFAULT_LITELLM_BASE_URL": "http://119.29.24.33:4000",
  "DEFAULT_LITELLM_API_KEY": ""
};
