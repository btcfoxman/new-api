#!/usr/bin/env python3
from typing import Any, Dict, List


SKILLS: List[Dict[str, Any]] = [
    {
        "slug": "newapi-image",
        "title": "NewAPI Image",
        "description": "Generate and edit images with NewAPI, including asynchronous Responses API image tasks.",
        "page": "image",
        "capabilities": [
            {"id": "models", "method": "GET", "path": "/v1/models", "label": "查询可用模型", "instruction": "List available models."},
            {"id": "generate", "method": "POST", "path": "/v1/images/generations", "label": "生成图片", "instruction": "Generate images."},
            {"id": "edit", "method": "POST", "path": "/v1/images/edits", "label": "编辑图片", "instruction": "Edit images from references."},
            {"id": "responses-create", "method": "POST", "path": "/v1/responses", "label": "创建异步图片任务", "instruction": "Create an asynchronous image task."},
            {"id": "responses-get", "method": "GET", "path": "/v1/responses/{response_id}", "label": "查询异步图片任务", "instruction": "Query an asynchronous image task."},
        ],
    },
    {
        "slug": "newapi-video",
        "title": "NewAPI Video",
        "description": "Create and query Sora-compatible and Seedance-compatible video generation tasks with NewAPI.",
        "page": "video",
        "capabilities": [
            {"id": "models", "method": "GET", "path": "/v1/models", "label": "查询可用模型", "instruction": "List available models."},
            {"id": "sora-create", "method": "POST", "path": "/v1/videos", "label": "创建 Sora 兼容视频任务", "instruction": "Create a Sora-compatible video task."},
            {"id": "sora-status", "method": "GET", "path": "/v1/videos/{task_id}", "label": "查询 Sora 兼容视频任务", "instruction": "Query a Sora-compatible video task."},
            {"id": "sora-content", "method": "GET", "path": "/v1/videos/{task_id}/content", "label": "下载视频结果", "instruction": "Download completed video content."},
            {"id": "seedance-create", "method": "POST", "path": "/api/v3/contents/generations/tasks", "label": "创建 Seedance 视频任务", "instruction": "Create a Seedance-compatible video task."},
            {"id": "seedance-status", "method": "GET", "path": "/api/v3/contents/generations/tasks/{task_id}", "label": "查询 Seedance 视频任务", "instruction": "Query a Seedance-compatible video task."},
        ],
    },
    {
        "slug": "newapi-music",
        "title": "NewAPI Music",
        "description": "Create music generation tasks and query their results by task ID with NewAPI.",
        "page": "music",
        "capabilities": [
            {"id": "models", "method": "GET", "path": "/v1/models", "label": "查询可用模型", "instruction": "List available models."},
            {"id": "create", "method": "POST", "path": "/suno/submit/music", "label": "创建音乐任务", "instruction": "Create a music generation task."},
            {"id": "status", "method": "GET", "path": "/suno/fetch/{task_id}", "label": "按 ID 查询音乐任务", "instruction": "Query a music task by ID."},
        ],
    },
]
