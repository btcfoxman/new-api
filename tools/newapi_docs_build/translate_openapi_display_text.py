#!/usr/bin/env python3
import argparse
import copy
import json
import re
from urllib.parse import quote
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import write_json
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

INLINE_CODE_RE = re.compile(r"`[^`]+`")
MARKDOWN_URL_RE = re.compile(r"(\]\()([^)]+)(\))")
RAW_URL_RE = re.compile(r"https?://[^\s)]+")
TRANSLATABLE_KEYS = {"title", "summary", "description"}
SKIP_TITLE_PATHS = {("paths",), ("components",)}
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
CODE_FENCE_RE = re.compile(r"^```")
TABLE_RULE_RE = re.compile(r"^\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?$")
PATH_RE = re.compile(r"(?P<prefix>\b|(?<=\())(?P<path>/?(?:api-reference/)?cn/[^\s)\"'>]+)")
NON_CHINESE_OPENAPI_LANGS = {"en", "fr", "ja", "ru", "vi"}
NON_CHINESE_OPENAPI_REPLACEMENTS = {
    "\u89c6\u9891\u751f\u6210Omni\u4e0eVeo\u683c\u5f0f": "Video Generation Omni and Veo Format",
    "\u521b\u5efa\u89c6\u9891\uff08Omni\u4e0eVeo\u683c\u5f0f\uff09": "Create video (Omni and Veo format)",
    "\u67e5\u8be2\u4efb\u52a1\uff08Omni\u4e0eVeo\u683c\u5f0f\uff09": "Query task (Omni and Veo format)",
    "\u91cd\u70b9\uff1a`gemini-omni` \u6a21\u578b\u652f\u6301\u7684\u7aef\u70b9\u662f Sora\u517c\u5bb9\u683c\u5f0f `POST /v1/videos` \u6216 Seedance\u683c\u5f0f `POST /api/v3/contents/generations/tasks`\uff1b\u4e0d\u652f\u6301\u672c\u9875 Google \u539f\u751f Veo `predictLongRunning` \u7aef\u70b9\u3002": "`gemini-omni` only supports the Sora-compatible endpoint `POST /v1/videos` or the Seedance-format endpoint `POST /api/v3/contents/generations/tasks`; it does not support the Google-native Veo `predictLongRunning` endpoint on this page.",
    "- `gemini-omni` \u662f new-api \u5bf9\u5916\u516c\u5f00\u7684\u89c6\u9891\u6a21\u578b\u540d\uff0c\u53ef\u76f4\u63a5\u8d70 `POST /v1/videos`\u3002": "- `gemini-omni` is the public video model name exposed by new-api and can be called directly through `POST /v1/videos`.",
    "- `mode=r2v`\uff1a\u53c2\u8003\u56fe/\u53c2\u8003\u7d20\u6750\u751f\u6210\uff0c\u56fe\u7247\u53ef\u653e\u5728 `image`\u3001`image_url`\u3001`images`\u3001`image_urls`\u3001`reference_images`\u3001`input_reference` \u6216 `content` \u4e2d\u3002": "- `mode=r2v`: reference image/material generation. Images can be passed in `image`, `image_url`, `images`, `image_urls`, `reference_images`, `input_reference`, or `content`.",
    "- `mode=edit`\uff1a\u89c6\u9891\u7f16\u8f91\uff0c\u89c6\u9891\u53ef\u653e\u5728 `video`\u3001`video_url`\u3001`videos` \u6216 `content` \u4e2d\uff0c\u4e5f\u53ef\u540c\u65f6\u4f20\u53c2\u8003\u56fe\u3002": "- `mode=edit`: video editing. Videos can be passed in `video`, `video_url`, `videos`, or `content`; reference images can also be passed at the same time.",
    "- `mode=t2v`\uff1a\u6587\u751f\u89c6\u9891\uff0c\u6700\u5c0f\u5165\u53c2\u4e3a `model + prompt`\u3002": "- `mode=t2v`: text-to-video. Minimum input is `model + prompt`.",
    "- `mode=t2v` \u7528\u4e8e\u6587\u751f\u89c6\u9891\uff0c`mode=r2v` \u7528\u4e8e\u53c2\u8003\u56fe/\u53c2\u8003\u7d20\u6750\u751f\u6210\uff0c`mode=edit` \u7528\u4e8e\u89c6\u9891\u7f16\u8f91\u3002": "- `mode=t2v` is for text-to-video, `mode=r2v` is for reference image/material generation, and `mode=edit` is for video editing.",
    "- \u65f6\u957f\u5b57\u6bb5\u53ef\u7528 `seconds` \u6216 `duration`\uff0c\u4f1a\u81ea\u52a8\u5339\u914d\u5230 4 / 6 / 8 / 10 \u79d2\u6863\u3002": "- Duration can be passed as `seconds` or `duration`; it is automatically matched to the 4 / 6 / 8 / 10 second tiers.",
    "- \u65f6\u957f\u5b57\u6bb5\u53ef\u7528 `duration` \u6216 `seconds`\uff0c\u4f1a\u81ea\u52a8\u5339\u914d\u5230 4 / 6 / 8 / 10 \u79d2\u6863\u3002": "- Duration can be passed as `duration` or `seconds`; it is automatically matched to the 4 / 6 / 8 / 10 second tiers.",
    "- `content`\uff1a\u53ef\u9009\uff0c\u706b\u5c71\u65b9\u821f content \u6570\u7ec4\uff0c\u6df7\u6392\u6587\u672c\u3001\u56fe\u7247\u3001\u89c6\u9891\u3001\u97f3\u9891\u7d20\u6750\u3002": "- `content`: Optional Volcengine Ark `content` array mixing text, image, video, and audio materials.",
    "- `content` \u6587\u672c\u9879\u5199\u6cd5\u4e3a `{ \"type\": \"text\", \"text\": \"\u6d4b\u8bd5\u6587\u5b57\" }`\u3002": "- `content` text items use `{ \"type\": \"text\", \"text\": \"test text\" }`.",
    "- `role` \u53ef\u6807\u8bc6\u7d20\u6750\u7528\u9014\uff0c`name` \u53ef\u4f9b\u63d0\u793a\u8bcd\u4e2d\u6309\u540d\u79f0\u5f15\u7528\u3002": "- `role` can identify material purpose, and `name` can be referenced by name in prompts.",
    "- `gemini-omni` \u4e5f\u53ef\u901a\u8fc7\u672c Seedance \u4efb\u52a1\u63a5\u53e3\u8c03\u7528\u3002": "- `gemini-omni` can also be called through this Seedance task endpoint.",
    "- `HappyHorse \u805a\u5408\u6a21\u578b`: \u652f\u6301\u6a21\u578b happyhorse-1.0\uff1b\u805a\u5408\u6a21\u578b\u901a\u8fc7 mode \u533a\u5206\u6700\u7ec8\u6a21\u578b\u3002": "- `HappyHorse aggregate model`: Supports model `happyhorse-1.0`; the aggregate model uses `mode` to select the final model.",
    "- `HappyHorse \u6587\u751f\u89c6\u9891`: \u652f\u6301\u6a21\u578b happyhorse-1.0-t2v\uff1b\u5b98\u65b9\u683c\u5f0f\u6587\u751f\u89c6\u9891\u3002": "- `HappyHorse text-to-video`: Supports model `happyhorse-1.0-t2v`; official text-to-video format.",
    "- `HappyHorse \u9996\u5e27\u56fe\u751f\u89c6\u9891`: \u652f\u6301\u6a21\u578b happyhorse-1.0-i2v\uff1b\u5b98\u65b9\u683c\u5f0f\u9996\u5e27\u56fe\u751f\u89c6\u9891\u3002": "- `HappyHorse first-frame image-to-video`: Supports model `happyhorse-1.0-i2v`; official first-frame image-to-video format.",
    "- `HappyHorse \u53c2\u8003\u751f\u89c6\u9891`: \u652f\u6301\u6a21\u578b happyhorse-1.0-r2v\uff1b\u5b98\u65b9\u683c\u5f0f\u591a\u53c2\u8003\u56fe\u751f\u89c6\u9891\u3002": "- `HappyHorse reference-to-video`: Supports model `happyhorse-1.0-r2v`; official multi-reference image-to-video format.",
    "- `HappyHorse \u89c6\u9891\u7f16\u8f91`: \u652f\u6301\u6a21\u578b happyhorse-1.0-video-edit\uff1b\u5b98\u65b9\u683c\u5f0f\u89c6\u9891\u7f16\u8f91\u3002": "- `HappyHorse video editing`: Supports model `happyhorse-1.0-video-edit`; official video editing format.",
    "- `Vidu \u6587\u751f\u89c6\u9891`: \u652f\u6301\u6a21\u578b viduq3-turbo\uff1b\u5b98\u65b9\u683c\u5f0f\u6587\u751f\u89c6\u9891\u3002": "- `Vidu text-to-video`: Supports model `viduq3-turbo`; official text-to-video format.",
    "- `Vidu \u56fe\u751f\u89c6\u9891`: \u652f\u6301\u6a21\u578b viduq3-turbo\uff1b\u5b98\u65b9\u683c\u5f0f\u5355\u56fe\u56fe\u751f\u89c6\u9891\u3002": "- `Vidu image-to-video`: Supports model `viduq3-turbo`; official single-image image-to-video format.",
    "- `Vidu \u9996\u5c3e\u5e27\u751f\u89c6\u9891`: \u652f\u6301\u6a21\u578b viduq3-turbo\uff1b\u5b98\u65b9\u683c\u5f0f\u9996\u5c3e\u5e27\u53cc\u56fe\u751f\u89c6\u9891\u3002": "- `Vidu first-and-last-frame video`: Supports model `viduq3-turbo`; official first-and-last-frame two-image video format.",
    "- `Vidu \u53c2\u8003\u751f\u89c6\u9891`: \u652f\u6301\u6a21\u578b viduq3-turbo\uff1b\u5b98\u65b9\u683c\u5f0f\u591a\u53c2\u8003\u56fe\u751f\u89c6\u9891\u3002": "- `Vidu reference-to-video`: Supports model `viduq3-turbo`; official multi-reference image-to-video format.",
    "HappyHorse \u963f\u91cc\u89c6\u9891\u751f\u6210\u63a5\u53e3\uff0c\u516c\u5f00\u8def\u5f84\u9075\u5faa DashScope \u5b98\u65b9\u534f\u8bae\u3002": "HappyHorse Aliyun video generation interface. Public paths follow the official DashScope protocol.",
    "Vidu \u5b98\u65b9\u89c6\u9891\u751f\u6210\u63a5\u53e3\uff0c\u516c\u5f00\u8def\u5f84\u9075\u5faa Vidu \u5b98\u65b9\u534f\u8bae\u3002": "Vidu official video generation interface. Public paths follow the official Vidu protocol.",
    "\u652f\u6301 5 \u4e2a\u5bf9\u5916\u6a21\u578b\uff1a`happyhorse-1.0`\u3001`happyhorse-1.0-i2v`\u3001`happyhorse-1.0-t2v`\u3001`happyhorse-1.0-r2v`\u3001`happyhorse-1.0-video-edit`\u3002\u5176\u4e2d `happyhorse-1.0` \u662f\u805a\u5408\u6a21\u578b\uff0c\u9700\u8981\u901a\u8fc7 `mode` \u533a\u5206 `t2v`\u3001`i2v`\u3001`r2v`\u3001`video_edit`\u3002": "Supports 5 public models: `happyhorse-1.0`, `happyhorse-1.0-i2v`, `happyhorse-1.0-t2v`, `happyhorse-1.0-r2v`, and `happyhorse-1.0-video-edit`. `happyhorse-1.0` is an aggregate model and uses `mode` to select `t2v`, `i2v`, `r2v`, or `video_edit`.",
    "\u516c\u5f00\u63a5\u53e3\u4fdd\u6301\u5b98\u65b9\u7aef\u70b9\u683c\u5f0f\uff1b\u6e20\u9053\u4e13\u7528\u524d\u7f00\u4ec5\u7528\u4e8e\u7f51\u5173\u8bf7\u6c42\u7279\u5b9a\u4e0a\u6e38\u6e20\u9053\u65f6\u5185\u90e8\u62fc\u63a5\u3002\u5ba2\u6237\u7aef\u4e0d\u9700\u8981\u663e\u5f0f\u4f20 `X-DashScope-Async`\uff0c\u7531\u7f51\u5173\u6216\u5b98\u65b9\u6e20\u9053\u9002\u914d\u5c42\u5904\u7406\u3002": "Public APIs keep the official endpoint format. Channel-specific prefixes are only assembled internally by the gateway when routing to a specific upstream channel. Clients do not need to pass `X-DashScope-Async`; it is handled by the gateway or official channel adapter.",
    "\u5f53\u524d\u516c\u5f00\u6a21\u578b\uff1a`viduq3-turbo`\u3002\u652f\u6301\u6587\u751f\u89c6\u9891\u3001\u56fe\u751f\u89c6\u9891\u3001\u9996\u5c3e\u5e27\u751f\u89c6\u9891\u3001\u53c2\u8003\u751f\u89c6\u9891\u3002\u540c\u4e00\u6a21\u578b\u4e5f\u652f\u6301\u901a\u8fc7 `/v1/videos` Sora \u517c\u5bb9\u683c\u5f0f\u63a5\u5165\uff0c\u5e38\u7528 `mode` \u4e3a `t2v`\u3001`i2v`\u3001`i2v_first_last`\u3001`reference_images`\u3002": "Current public model: `viduq3-turbo`. It supports text-to-video, image-to-video, first-and-last-frame video, and reference-to-video. The same model can also be called through the `/v1/videos` Sora-compatible format, commonly using `mode` values `t2v`, `i2v`, `i2v_first_last`, and `reference_images`.",
    "`gemini-omni` \u4e0d\u662f Google \u539f\u751f `predictLongRunning` \u8c03\u7528\u6a21\u578b\uff1b\u5982\u9700\u8c03\u7528 `gemini-omni`\uff0c\u8bf7\u4f7f\u7528 `POST /v1/videos`\uff0c\u6216\u4f7f\u7528 `POST /api/v3/contents/generations/tasks` \u7684\u4efb\u52a1\u683c\u5f0f\u3002": "`gemini-omni` is not a Google-native `predictLongRunning` model. To call `gemini-omni`, use `POST /v1/videos` or the task format at `POST /api/v3/contents/generations/tasks`.",
    "- `content` \u56fe\u7247\u3001\u89c6\u9891\u3001\u97f3\u9891\u7d20\u6750\u9879\u5206\u522b\u4f7f\u7528 `image_url`\u3001`video_url`\u3001`audio_url` \u5bf9\u8c61\u5199\u6cd5\uff0c\u4f8b\u5982 `{ \"type\": \"image_url\", \"image_url\": { \"url\": \"https://example.com/ref.png\" }, \"role\": \"reference_image\", \"name\": \"1\" }`\u3002": "- `content` image, video, and audio material items use `image_url`, `video_url`, and `audio_url` objects respectively, for example `{ \"type\": \"image_url\", \"image_url\": { \"url\": \"https://example.com/ref.png\" }, \"role\": \"reference_image\", \"name\": \"1\" }`.",
    "- \u6587\u672c\u53ef\u653e\u5728 `prompt` \u6216 `content` \u7684 `text` \u9879\uff1b\u56fe\u7247\u53ef\u653e\u5728 `image_url / image_urls / reference_images / input_reference / content`\uff1b\u89c6\u9891\u53ef\u653e\u5728 `video_urls / content`\u3002": "- Text can be passed in `prompt` or a `text` item in `content`; images can be passed in `image_url / image_urls / reference_images / input_reference / content`; videos can be passed in `video_urls / content`.",
    "- `input.media` (array[object], \u53ef\u9009): \u591a\u5a92\u4f53\u8f93\u5165\u3002\u56fe\u751f\u89c6\u9891\u4f7f\u7528 `first_frame`\uff0c\u53c2\u8003\u751f\u89c6\u9891\u4f7f\u7528 `reference_image`\uff0c\u89c6\u9891\u7f16\u8f91\u4f7f\u7528 `video` \u548c\u53ef\u9009 `reference_image`\u3002": "- `input.media` (array[object], Optional): Multimedia input. Use `first_frame` for image-to-video, `reference_image` for reference-to-video, and `video` plus optional `reference_image` for video editing.",
    "\u53ef\u9009\u3002\u706b\u5c71\u65b9\u821f content \u6570\u7ec4\uff0c\u6309\u987a\u5e8f\u6df7\u6392\u6587\u672c\u4e0e\u7d20\u6750\u9879\u3002\u6587\u672c\u9879\u4f7f\u7528 `{ \"type\": \"text\", \"text\": \"...\" }`\uff1b\u56fe\u7247\u3001\u89c6\u9891\u3001\u97f3\u9891\u9879\u5206\u522b\u4f7f\u7528 `image_url`\u3001`video_url`\u3001`audio_url` \u5bf9\u8c61\u5e76\u5728\u5176\u4e2d\u653e `url`\uff0c\u53ef\u914d\u5408 `role`\uff08\u5982 `reference_image`\u3001`reference_video`\u3001`reference_audio`\uff09\u548c `name` \u4f9b\u6587\u672c\u5f15\u7528\u3002": "Optional. Volcengine Ark `content` array, mixing text and material items in order. Text items use `{ \"type\": \"text\", \"text\": \"...\" }`; image, video, and audio items use `image_url`, `video_url`, and `audio_url` objects with a `url`, and can include `role` values such as `reference_image`, `reference_video`, `reference_audio` plus `name` for text references.",
    "\u8865\u5145 HappyHorse \u963f\u91cc\u5b98\u65b9\u89c6\u9891\u751f\u6210\u683c\u5f0f\u7684\u516c\u5f00\u8bf7\u6c42\u9aa8\u67b6\u3001\u4efb\u52a1\u67e5\u8be2\u7ed3\u6784\u548c\u63a8\u8350\u9a8c\u8bc1\u6a21\u677f\uff0c\u516c\u5f00\u8def\u5f84\u4fdd\u6301\u5b98\u65b9\u7aef\u70b9\u683c\u5f0f\u3002": "Adds the public request skeleton, task query structure, and recommended validation templates for the HappyHorse Aliyun official video generation format. Public paths keep the official endpoint format.",
    "\u8865\u5145 Vidu \u5b98\u65b9\u89c6\u9891\u751f\u6210\u683c\u5f0f\u7684\u516c\u5f00\u8bf7\u6c42\u9aa8\u67b6\u3001\u4efb\u52a1\u67e5\u8be2\u7ed3\u6784\u548c\u63a8\u8350\u9a8c\u8bc1\u6a21\u677f\uff0c\u516c\u5f00\u8def\u5f84\u4fdd\u6301 Vidu \u5b98\u65b9\u7aef\u70b9\u683c\u5f0f\u3002": "Adds the public request skeleton, task query structure, and recommended validation templates for the Vidu official video generation format. Public paths keep the Vidu official endpoint format.",
    "\u89c6\u9891\u65f6\u957f\uff0c\u5355\u4f4d\u79d2\u3002`viduq3-turbo` \u5e38\u7528 5 \u79d2\uff0c\u53ef\u6309\u5b98\u65b9\u8303\u56f4\u8bbe\u7f6e\u3002": "Video duration, in seconds. `viduq3-turbo` commonly uses 5 seconds and can be set within the official range.",
    "\u8f93\u51fa\u5bbd\u9ad8\u6bd4\uff0c\u6587\u751f/\u53c2\u8003\u751f\u89c6\u9891\u5e38\u7528\uff0c\u5982 `16:9`\u3001`9:16`\u3001`1:1`\u3002": "Output aspect ratio, commonly used for text-to-video and reference-to-video, such as `16:9`, `9:16`, and `1:1`.",
    "\u591a\u5a92\u4f53\u8f93\u5165\u3002\u56fe\u751f\u89c6\u9891\u4f7f\u7528 `first_frame`\uff0c\u53c2\u8003\u751f\u89c6\u9891\u4f7f\u7528 `reference_image`\uff0c\u89c6\u9891\u7f16\u8f91\u4f7f\u7528 `video` \u548c\u53ef\u9009 `reference_image`\u3002": "Multimedia input. Use `first_frame` for image-to-video, `reference_image` for reference-to-video, and `video` plus optional `reference_image` for video editing.",
    "\u53ef\u9009\u3002\u517c\u5bb9\u6a21\u5f0f\u5b57\u6bb5\uff0c\u5982 `t2v`\u3001`i2v`\u3001`i2v_first_last`\u3001`reference_images`\u3001`reference_material`\uff1b`gemini-omni` \u652f\u6301 `t2v`\u3001`r2v`\u3001`edit`\u3002": "Optional. Compatibility mode field, such as `t2v`, `i2v`, `i2v_first_last`, `reference_images`, `reference_material`; `gemini-omni` supports `t2v`, `r2v`, and `edit`.",
    "\u53c2\u8003\u751f\u89c6\u9891\u4e3b\u4f53\u5e93\u683c\u5f0f\u8f93\u5165\uff0c\u53ef\u5305\u542b\u4e3b\u4f53\u540d\u79f0\u3001\u56fe\u7247\u3001\u89c6\u9891\u6216\u97f3\u8272\u7b49\u5b57\u6bb5\u3002": "Reference-to-video subject-library input. It can include subject name, image, video, voice, and related fields.",
    "\u89c6\u9891\u751f\u6210\u63d0\u793a\u8bcd\uff1b\u6587\u751f\u89c6\u9891\u5fc5\u586b\uff0c\u56fe\u751f/\u9996\u5c3e\u5e27/\u53c2\u8003\u751f\u89c6\u9891\u6309\u4e1a\u52a1\u9700\u8981\u4f20\u3002": "Video generation prompt. Required for text-to-video; pass it for image-to-video, first-and-last-frame, or reference-to-video as needed.",
    "\u56fe\u7247\u8f93\u5165\u3002\u56fe\u751f\u89c6\u9891 1 \u5f20\uff0c\u9996\u5c3e\u5e27 2 \u5f20\uff0c\u53c2\u8003\u751f\u89c6\u9891 1~7 \u5f20\u3002": "Image input. Use 1 image for image-to-video, 2 images for first-and-last-frame video, and 1-7 images for reference-to-video.",
    "\u53c2\u8003\u751f\u89c6\u9891\u53ef\u9009\u89c6\u9891\u4e3b\u4f53\u8f93\u5165\uff0c\u6309 Vidu \u5b98\u65b9\u6a21\u578b\u80fd\u529b\u4f7f\u7528\u3002": "Optional video subject input for reference-to-video. Use according to the official Vidu model capabilities.",
    "\u805a\u5408\u6a21\u578b\u6a21\u5f0f\uff0c\u5e38\u89c1\u503c\u4e3a `t2v`\u3001`i2v`\u3001`r2v`\u3001`video_edit`\u3002\u56fa\u5b9a\u5b50\u6a21\u578b\u53ef\u4e0d\u4f20\u3002": "Aggregate model mode. Common values are `t2v`, `i2v`, `r2v`, and `video_edit`. Fixed sub-models can omit it.",
    "HappyHorse \u5bf9\u5916\u6a21\u578b\u540d\u3002\u805a\u5408\u6a21\u578b `happyhorse-1.0` \u9700\u914d\u5408 `mode` \u4f7f\u7528\u3002": "HappyHorse public model name. The aggregate model `happyhorse-1.0` must be used with `mode`.",
    "Vidu \u5bf9\u5916\u6a21\u578b\u540d\uff0c\u5f53\u524d\u516c\u5f00 `viduq3-turbo`\u3002": "Vidu public model name. Current public model: `viduq3-turbo`.",
    "\u7d20\u6750\u7528\u9014\u6807\u8bc6\uff0c\u5e38\u89c1\u503c\u5982 reference_image\u3001reference_video\u3001reference_audio\u3002": "Material purpose marker. Common values include `reference_image`, `reference_video`, and `reference_audio`.",
    "\u7d20\u6750\u540d\u79f0\uff0c\u53ef\u4f9b\u6587\u672c\u63d0\u793a\u8bcd\u5f15\u7528\u6216\u533a\u5206\u591a\u4e2a\u7d20\u6750\u3002": "Material name, used for text prompt references or to distinguish multiple materials.",
    "\u5fc5\u586b\u3002\u6a21\u578b\u540d\u79f0\u3002\u53ef\u4f20 Seedance \u5bf9\u5916\u6a21\u578b\uff0c\u4e5f\u53ef\u4f20 `gemini-omni`\u3002": "Required. Model name. Pass a public Seedance model or `gemini-omni`.",
    "\u5fc5\u586b\uff0c\u5bf9\u5916\u6a21\u578b\u540d\u3002 `gemini-omni` \u53ef\u901a\u8fc7 `/v1/videos` \u8c03\u7528\u3002": "Required public model name. `gemini-omni` can be called through `/v1/videos`.",
    "\u53ef\u9009\uff0c\u89c6\u9891\u751f\u6210\u6a21\u5f0f\u3002 `gemini-omni` \u652f\u6301 `t2v`\u3001`r2v`\u3001`edit`\u3002": "Optional video generation mode. `gemini-omni` supports `t2v`, `r2v`, and `edit`.",
    "\u8fd0\u52a8\u5e45\u5ea6\uff0c\u5e38\u89c1\u503c `auto`\u3001`small`\u3001`medium`\u3001`large`\u3002": "Motion amplitude. Common values: `auto`, `small`, `medium`, `large`.",
    "\u4efb\u52a1\u72b6\u6001\uff0c\u5e38\u89c1\u503c `PENDING`\u3001`RUNNING`\u3001`SUCCEEDED`\u3001`FAILED`\u3002": "Task status. Common values: `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`.",
    "\u4efb\u52a1\u72b6\u6001\uff0c\u5e38\u89c1\u503c `created`\u3001`queueing`\u3001`processing`\u3001`success`\u3001`failed`\u3002": "Task status. Common values: `created`, `queueing`, `processing`, `success`, `failed`.",
    "\u56fe\u7247 URL\uff0c\u63a8\u8350\u5bf9\u8c61\u5199\u6cd5\uff1a`{\"url\":\"https://...\"}`\u3002": "Image URL. Recommended object form: `{\"url\":\"https://...\"}`.",
    "\u89c6\u9891 URL\uff0c\u63a8\u8350\u5bf9\u8c61\u5199\u6cd5\uff1a`{\"url\":\"https://...\"}`\u3002": "Video URL. Recommended object form: `{\"url\":\"https://...\"}`.",
    "\u97f3\u9891 URL\uff0c\u63a8\u8350\u5bf9\u8c61\u5199\u6cd5\uff1a`{\"url\":\"https://...\"}`\u3002": "Audio URL. Recommended object form: `{\"url\":\"https://...\"}`.",
    "\u8f93\u51fa\u5206\u8fa8\u7387\uff0c\u5e38\u89c1\u503c `540p`\u3001`720p`\u3001`1080p`\u3002": "Output resolution. Common values: `540p`, `720p`, `1080p`.",
    "\u8f93\u51fa\u5206\u8fa8\u7387\uff0c\u5e38\u89c1\u503c `720P`\u3001`1080P`\u3002": "Output resolution. Common values: `720P`, `1080P`.",
    "\u8f93\u51fa\u5bbd\u9ad8\u6bd4\uff0c\u6587\u751f\u89c6\u9891\u548c\u53c2\u8003\u751f\u89c6\u9891\u5e38\u7528\u3002": "Output aspect ratio, commonly used for text-to-video and reference-to-video.",
    "\u6587\u672c\u5185\u5bb9\uff0c\u4ec5 type=text \u65f6\u4f7f\u7528\u3002": "Text content, used only when `type=text`.",
    "\u521b\u5efa\u4efb\u52a1\u8fd4\u56de\u7684\u4efb\u52a1 ID\uff0c\u7528\u4e8e\u67e5\u8be2\u4efb\u52a1\u3002": "Task ID returned by task creation, used to query the task.",
    "\u4efb\u52a1 ID\uff0c\u6765\u81ea\u521b\u5efa\u4efb\u52a1\u8fd4\u56de\u7684 `task_id`\u3002": "Task ID returned by task creation as `task_id`.",
    "\u4efb\u52a1 ID\uff0c\u6765\u81ea\u521b\u5efa\u4efb\u52a1\u8fd4\u56de\u7684 `id`\u3002": "Task ID returned by task creation as `id`.",
    "\u4efb\u52a1\u6210\u529f\u540e\u7684\u751f\u6210\u89c6\u9891 URL\u3002": "Generated video URL after task success.",
    "\u4efb\u52a1\u6210\u529f\u540e\u7684\u5c01\u9762 URL\u3002": "Cover URL after task success.",
    "\u662f\u5426\u5f00\u542f\u97f3\u89c6\u9891\u76f4\u51fa\u3002": "Whether to enable direct audio/video output.",
    "\u662f\u5426\u4f7f\u7528\u9519\u5cf0\u751f\u6210\u3002": "Whether to use off-peak generation.",
    "\u662f\u5426\u6dfb\u52a0\u6c34\u5370\u3002": "Whether to add a watermark.",
    "\u5e26\u6c34\u5370\u89c6\u9891 URL\u3002": "Watermarked video URL.",
    "\u89c6\u9891\u751f\u6210\u6216\u7f16\u8f91\u63d0\u793a\u8bcd\u3002": "Video generation or editing prompt.",
    "\u8f93\u51fa\u5206\u8fa8\u7387\u6863\u4f4d\u3002": "Output resolution tier.",
    "\u5185\u5bb9\u9879\u7c7b\u578b\u3002": "Content item type.",
    "\u968f\u673a\u79cd\u5b50\u3002": "Random seed.",
    "\u53ef\u9009": "Optional",
    "\u5fc5\u586b": "Required",
    "\u652f\u6301\u6a21\u578b\uff1a": "Supported models:",
    "\u7edf\u4e00\u8bf7\u6c42\u5b57\u6bb5\uff1a": "Unified request fields:",
    "\u5e38\u89c1\u6a21\u578b/\u6a21\u5f0f\u5dee\u5f02\uff1a": "Common model/mode differences:",
    "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f": "Video generation Seedance",
    "\u89c6\u9891\u751f\u6210Seedance\u706b\u5c71\u65b9\u821f": "Video generation Seedance",
    "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f": "Video generation Vidu",
    "\u89c6\u9891\u751f\u6210Vidu\u5b98\u65b9": "Video generation Vidu",
    "\u89c6\u9891\u751f\u6210HappyHorse\u963f\u91cc": "Video generation HappyHorse",
    "\u521b\u5efa\u89c6\u9891(HappyHorse)": "Create video (HappyHorse)",
    "\u67e5\u8be2\u4efb\u52a1(HappyHorse)": "Query task (HappyHorse)",
    "\u521b\u5efa\u6587\u751f\u89c6\u9891(Vidu)": "Create text-to-video (Vidu)",
    "\u521b\u5efa\u56fe\u751f\u89c6\u9891(Vidu)": "Create image-to-video (Vidu)",
    "\u521b\u5efa\u9996\u5c3e\u5e27\u89c6\u9891(Vidu)": "Create first-and-last-frame video (Vidu)",
    "\u521b\u5efa\u53c2\u8003\u751f\u89c6\u9891(Vidu)": "Create reference-to-video (Vidu)",
    "\u67e5\u8be2\u4efb\u52a1(Vidu)": "Query task (Vidu)",
    "HappyHorse \u805a\u5408\u6a21\u578b": "HappyHorse aggregate model",
    "HappyHorse \u9996\u5e27\u56fe\u751f\u89c6\u9891": "HappyHorse first-frame image-to-video",
    "HappyHorse \u53c2\u8003\u751f\u89c6\u9891": "HappyHorse reference-to-video",
    "HappyHorse \u89c6\u9891\u7f16\u8f91": "HappyHorse video editing",
    "Vidu \u9996\u5c3e\u5e27\u751f\u89c6\u9891": "Vidu first-and-last-frame video",
    "Vidu \u53c2\u8003\u751f\u89c6\u9891": "Vidu reference-to-video",
    "Seedance content \u4efb\u52a1": "Seedance content task",
    "Alias\u517c\u5bb9": "Alias compatibility",
    "Gemini Omni \u8c03\u7528\uff1a": "Gemini Omni calls:",
    "Gemini Omni \u8c03\u7528\u8bf4\u660e": "Gemini Omni call notes",
    "\u6d4b\u8bd5\u6587\u5b57": "test text",
    "\u628a\u4e3b\u4f53\u6539\u6210\u8d5b\u535a\u670b\u514b\u591c\u666f": "Change the subject to a cyberpunk night scene",
    "\u6539\u6210\u8d5b\u535a\u670b\u514b\u591c\u666f\u98ce\u683c": "Change it to a cyberpunk night scene style",
    "\u4e00\u5f20\u7535\u5f71\u611f\u6d77\u8fb9\u65e5\u843d\u4eba\u50cf": "a cinematic seaside sunset portrait",
    "\u6d77\u8fb9\u65e5\u843d\uff0c\u7535\u5f71\u611f\u4eba\u50cf": "seaside sunset, cinematic portrait",
    "\u751f\u6210\u4e00\u5f20\u6d77\u8fb9\u8df3\u821e\u7684\u56fe\u7247": "generate an image of dancing by the sea",
    "\u96e8\u591c\u9713\u8679\u8857\u9053\u4e0a\u7684\u7535\u5f71\u611f\u63a8\u955c\uff0c\u5149\u5f71\u4e30\u5bcc\uff0c\u8fd0\u52a8\u81ea\u7136": "cinematic push-in shot on a neon street on a rainy night, rich lighting, natural motion",
    "\u6d77\u8fb9\u65e5\u843d\u955c\u5934\uff0c\u7535\u5f71\u611f\uff0c\u98ce\u5439\u957f\u53d1": "seaside sunset shot, cinematic look, wind blowing long hair",
    "\u5b87\u822a\u5458\u7ad9\u8d77\u8eab\u8d70\u4e86": "an astronaut stands up and walks away",
    "\u4eba\u7269\u8f6c\u8eab\u8d70\u5f00": "the person turns around and walks away",
    "\u53c2\u8003\u7d20\u6750\u751f\u6210\u4e00\u6bb5\u5267\u60c5\u77ed\u89c6\u9891": "generate a short narrative video from reference materials",
    "\u81f3\u5c11\u4e00\u79cd": "at least one",
}

OPENAPI_DISPLAY_TEXT_OVERRIDES = {
    "en": {
        "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f": "Video generation Seedance",
        "\u89c6\u9891\u751f\u6210Seedance\u706b\u5c71\u65b9\u821f": "Video generation Seedance",
        "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f": "Video generation Vidu",
        "\u89c6\u9891\u751f\u6210Vidu\u5b98\u65b9": "Video generation Vidu",
        "\u89c6\u9891\u751f\u6210HappyHorse\u963f\u91cc": "Video generation HappyHorse",
    },
    "zh-tw": {
        "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f": "\u5f71\u7247\u751f\u6210 Seedance \u683c\u5f0f",
        "\u89c6\u9891\u751f\u6210Seedance\u706b\u5c71\u65b9\u821f": "\u5f71\u7247\u751f\u6210 Seedance \u683c\u5f0f",
        "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f": "\u5f71\u7247\u751f\u6210 Vidu \u683c\u5f0f",
        "\u89c6\u9891\u751f\u6210Vidu\u5b98\u65b9": "\u5f71\u7247\u751f\u6210 Vidu \u683c\u5f0f",
    },
    "fr": {
        "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f": "G\u00e9n\u00e9ration vid\u00e9o Seedance",
        "\u89c6\u9891\u751f\u6210Seedance\u706b\u5c71\u65b9\u821f": "G\u00e9n\u00e9ration vid\u00e9o Seedance",
        "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f": "G\u00e9n\u00e9ration vid\u00e9o Vidu",
        "\u89c6\u9891\u751f\u6210Vidu\u5b98\u65b9": "G\u00e9n\u00e9ration vid\u00e9o Vidu",
    },
    "ja": {
        "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f": "Video generation Seedance",
        "\u89c6\u9891\u751f\u6210Seedance\u706b\u5c71\u65b9\u821f": "Video generation Seedance",
        "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f": "Video generation Vidu",
        "\u89c6\u9891\u751f\u6210Vidu\u5b98\u65b9": "Video generation Vidu",
    },
    "ru": {
        "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f": "\u0413\u0435\u043d\u0435\u0440\u0430\u0446\u0438\u044f \u0432\u0438\u0434\u0435\u043e Seedance",
        "\u89c6\u9891\u751f\u6210Seedance\u706b\u5c71\u65b9\u821f": "\u0413\u0435\u043d\u0435\u0440\u0430\u0446\u0438\u044f \u0432\u0438\u0434\u0435\u043e Seedance",
        "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f": "\u0413\u0435\u043d\u0435\u0440\u0430\u0446\u0438\u044f \u0432\u0438\u0434\u0435\u043e Vidu",
        "\u89c6\u9891\u751f\u6210Vidu\u5b98\u65b9": "\u0413\u0435\u043d\u0435\u0440\u0430\u0446\u0438\u044f \u0432\u0438\u0434\u0435\u043e Vidu",
    },
    "vi": {
        "\u89c6\u9891\u751f\u6210Seedance\u683c\u5f0f": "Tạo video Seedance",
        "\u89c6\u9891\u751f\u6210Seedance\u706b\u5c71\u65b9\u821f": "Tạo video Seedance",
        "\u89c6\u9891\u751f\u6210Vidu\u683c\u5f0f": "Tạo video Vidu",
        "\u89c6\u9891\u751f\u6210Vidu\u5b98\u65b9": "Tạo video Vidu",
    },
}


def _slugify_segment(text: str, lang_path: str) -> str:
    stripped = text.strip().strip("/")
    if not stripped:
        return stripped
    if lang_path == "en":
        slug = re.sub(r"[^a-z0-9]+", "-", stripped.lower())
        slug = re.sub(r"-{2,}", "-", slug).strip("-")
        return slug or "page"
    return quote(stripped, safe="-_.~")


def _apply_non_chinese_openapi_fallback(text: str, lang_path: str) -> str:
    raise TranslationError(MISSING_TRANSLATION_CONFIG_MESSAGE)

    if lang_path not in NON_CHINESE_OPENAPI_LANGS or not CJK_RE.search(text):
        return text
    out = text
    for source, replacement in sorted(NON_CHINESE_OPENAPI_REPLACEMENTS.items(), key=lambda item: len(item[0]), reverse=True):
        out = out.replace(source, replacement)
    return out


def apply_non_chinese_openapi_fallbacks(value: Any, lang_path: str) -> Any:
    raise TranslationError(MISSING_TRANSLATION_CONFIG_MESSAGE)

    if lang_path not in NON_CHINESE_OPENAPI_LANGS:
        return value
    if isinstance(value, str):
        return _apply_non_chinese_openapi_fallback(value, lang_path)
    if isinstance(value, list):
        return [apply_non_chinese_openapi_fallbacks(item, lang_path) for item in value]
    if isinstance(value, dict):
        return {key: apply_non_chinese_openapi_fallbacks(item, lang_path) for key, item in value.items()}
    return value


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
        context={"format": "openapi internal docs route segment", "lang_path": lang_path},
    )[0]
    return _slugify_segment(translated, lang_path)


def _rewrite_internal_links(text: str, translator: BatchTranslator, target_language: str, lang_path: str) -> str:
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
        return prefix + leading_slash + "/".join(head + translated_tail)

    out = PATH_RE.sub(repl, text)
    out = out.replace("/api-reference/cn/", f"/api-reference/{lang_path}/")
    out = out.replace("api-reference/cn/", f"api-reference/{lang_path}/")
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


def _collect_targets(obj: Any, path: Tuple[str, ...], out: List[Tuple[Tuple[Any, ...], str]]) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            next_path = path + (str(key),)
            if key in TRANSLATABLE_KEYS and isinstance(value, str) and value.strip():
                if key == "title" and any(part in {"paths", "components", "properties", "schemas"} for part in path):
                    pass
                else:
                    out.append((next_path, value))
            elif key == "name" and len(path) == 2 and path[0] == "tags" and path[1].isdigit() and isinstance(value, str) and value.strip():
                out.append((next_path, value))
            _collect_targets(value, next_path, out)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _collect_targets(item, path + (str(idx),), out)


def _set_path(obj: Any, path: Tuple[str, ...], value: str) -> None:
    target = obj
    for part in path[:-1]:
        if isinstance(target, list):
            target = target[int(part)]
        else:
            target = target[part]
    last = path[-1]
    if isinstance(target, list):
        target[int(last)] = value
    else:
        target[last] = value


def _get_path(obj: Any, path: Tuple[Any, ...]) -> Any:
    target = obj
    for part in path:
        if isinstance(target, list):
            target = target[int(part)]
        elif isinstance(target, dict):
            target = target.get(part)
        else:
            return None
    return target


def _load_existing_openapi(output_dir: Path, lang_path: str) -> Optional[Dict[str, Any]]:
    path = output_dir / "api-reference" / lang_path / "openapi.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _translate_markdown_text(
    text: str,
    translator: BatchTranslator,
    target_language: str,
    lang_path: str,
    context_format: str,
) -> str:
    rewritten = _rewrite_internal_links(text, translator, target_language, lang_path)
    lines = rewritten.splitlines()
    if not lines:
        return rewritten

    in_code = False
    tasks: List[str] = []
    task_meta: List[Tuple[int, Dict[str, str]]] = []
    output_lines = list(lines)

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if CODE_FENCE_RE.match(stripped):
            in_code = not in_code
            continue
        if in_code or not stripped or TABLE_RULE_RE.match(stripped):
            continue
        masked, mapping = _mask_text(raw_line)
        tasks.append(masked)
        task_meta.append((idx, mapping))

    if not tasks:
        return rewritten

    translated = translator.translate_texts(
        tasks,
        target_language=target_language,
        domain="openapi_display_text_v2",
        context={"format": context_format, "lang_path": lang_path},
    )
    for (idx, mapping), translated_line in zip(task_meta, translated):
        output_lines[idx] = _unmask_text(translated_line, mapping)
    return "\n".join(output_lines)


def _translate_tag_name(
    text: str,
    translator: BatchTranslator,
    target_language: str,
    lang_path: str,
) -> str:
    fixed = get_route_segment_map(lang_path).get(text.strip().lower()) or get_route_segment_map(lang_path).get(
        text.strip().lower().replace(" ", "").replace("/", "").replace("-", "")
    )
    if fixed:
        return fixed
    rewritten = _rewrite_internal_links(text, translator, target_language, lang_path)
    masked, mapping = _mask_text(rewritten)
    translated = translator.translate_texts(
        [masked],
        target_language=target_language,
        domain="openapi_tag_name_v1",
        context={"format": "openapi tag name", "lang_path": lang_path},
    )[0]
    return _unmask_text(translated, mapping)


def _replace_operation_tags(obj: Any, tag_map: Dict[str, str]) -> None:
    if isinstance(obj, dict):
        tags = obj.get("tags")
        if isinstance(tags, list):
            obj["tags"] = [tag_map.get(tag, tag) if isinstance(tag, str) else tag for tag in tags]
        for value in obj.values():
            _replace_operation_tags(value, tag_map)
    elif isinstance(obj, list):
        for item in obj:
            _replace_operation_tags(item, tag_map)


def translate_openapi_display_text(
    cn_openapi_path: Path,
    output_dir: Path,
    translator: Optional[BatchTranslator],
    languages: List[str],
) -> Dict[str, Any]:
    cn_spec = json.loads(cn_openapi_path.read_text(encoding="utf-8"))
    if translator is None:
        raise TranslationError(MISSING_TRANSLATION_CONFIG_MESSAGE)

    targets: List[Tuple[Tuple[Any, ...], str]] = []
    _collect_targets(cn_spec, tuple(), targets)
    text_map: Dict[str, List[Tuple[Any, ...]]] = {}
    for path, text in targets:
        text_map.setdefault(text, []).append(path)

    count = 0
    for lang_path in languages:
        spec = copy.deepcopy(cn_spec)
        target_language = TARGET_LANGS[lang_path]
        source_texts = list(text_map.keys())
        for source_text in source_texts:
            override = OPENAPI_DISPLAY_TEXT_OVERRIDES.get(lang_path, {}).get(source_text)
            if override is not None:
                final_text = override
            else:
                final_text = _translate_markdown_text(
                    source_text,
                    translator=translator,
                    target_language=target_language,
                    lang_path=lang_path,
                    context_format="openapi markdown fields",
                )
            for path in text_map[source_text]:
                path_text = final_text
                _set_path(spec, path, path_text)
        # Keep operation tags identical to the final translated top-level tags.
        # Mintlify's OpenAPI page routing/groups are derived from operation tags;
        # if these diverge from tags[].name, generated page slugs drift.
        final_tag_map: Dict[str, str] = {}
        cn_tags = cn_spec.get("tags", [])
        translated_tags = spec.get("tags", [])
        if isinstance(cn_tags, list) and isinstance(translated_tags, list):
            for cn_tag, translated_tag in zip(cn_tags, translated_tags):
                if not isinstance(cn_tag, dict) or not isinstance(translated_tag, dict):
                    continue
                source_name = cn_tag.get("name")
                final_name = translated_tag.get("name")
                if isinstance(source_name, str) and source_name.strip() and isinstance(final_name, str) and final_name.strip():
                    final_tag_map[source_name] = final_name
        _replace_operation_tags(spec.get("paths", {}), final_tag_map)
        output_path = output_dir / "api-reference" / lang_path / "openapi.json"
        write_json(output_path, spec)
        count += 1
    translator.save_cache()
    return {"enabled": True, "languages": languages, "openapi_count": count}


def main() -> None:
    parser = argparse.ArgumentParser(description="Translate CN OpenAPI display text fields into target languages.")
    parser.add_argument("--cn-openapi", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--languages", nargs="+", default=["en", "zh-tw", "fr", "ja", "ru", "vi"])
    parser.add_argument("--api-base", default="")
    parser.add_argument("--api-key", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--batch-max-items", type=int, default=24)
    parser.add_argument("--batch-max-chars", type=int, default=6000)
    parser.add_argument("--cache", default="tools/newapi_docs_build/.generated/i18n_cache_openapi.json")
    args = parser.parse_args()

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
        result = translate_openapi_display_text(
            cn_openapi_path=Path(args.cn_openapi).resolve(),
            output_dir=Path(args.output).resolve(),
            translator=translator,
            languages=args.languages,
        )
    except TranslationError as exc:
        raise SystemExit(str(exc)) from exc
    print(result)


if __name__ == "__main__":
    main()
