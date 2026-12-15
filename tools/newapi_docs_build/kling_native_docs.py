"""The public, supported subset of Kling 4.0's native task protocol."""

from copy import deepcopy
from typing import Any, Dict

KLING_NATIVE_OPERATIONS = {
    "/text-to-video/kling-pre-4.5": "post",
    "/image-to-video/kling-pre-4.5": "post",
    "/text-to-video/kling-4.0": "post",
    "/image-to-video/kling-4.0": "post",
    "/omni-video/kling-4.0": "post",
    "/tasks": "get",
}
# Compatibility routes remain available in the service, but are retired from
# public documentation and must not reappear through a raw OpenAPI source.
KLING_LEGACY_DOC_OPERATIONS = {
    "/kling/v1/videos/text2video": "post",
    "/kling/v1/videos/image2video": "post",
    "/kling/v1/videos/text2video/{task_id}": "get",
    "/kling/v1/videos/image2video/{task_id}": "get",
}
KLING_NATIVE_TAG = "视频生成Kling格式"


def native_body(path: str, resolution: str = "1080p") -> Dict[str, Any]:
    if path.endswith('kling-pre-4.5'):
        from kling_preview_docs import preview_body
        return preview_body(path, resolution)
    body = {"settings": {"resolution": resolution, "duration": 10}, "options": {}}
    if path == "/text-to-video/kling-4.0":
        body["prompt"] = "A cinematic landscape with natural motion"
        body["settings"]["aspect_ratio"] = "16:9"
    else:
        body["contents"] = [
            {"type": "prompt", "text": "A cinematic product shot with natural motion"},
        ]
        if path == "/omni-video/kling-4.0":
            body["settings"]["aspect_ratio"] = "16:9"
            body["contents"].extend([
                {"type": "refer_image", "url": "https://example.com/reference.jpg"},
                {"type": "feature_video", "url": "https://example.com/motion.mp4"},
            ])
        else:
            body["contents"].append({"type": "first_frame", "url": "https://example.com/first-frame.jpg"})
    return body


def native_description(path: str) -> str:
    common = (
        "Kling 4.0 原生任务接口。使用本站 Bearer API Key 鉴权。请求体无需 model；"
        "settings.resolution=720p 使用 kling-4.0，1080p 使用 kling-4.0-1080p，默认1080p。"
        "创建成功后使用返回的 data.id 调用 GET /tasks?task_ids=任务ID；多个ID用逗号分隔。"
        "查询的 data 为数组，结果视频位于 data[].outputs[].url。\n\n"
        "当前支持提示词、first_frame、last_frame、refer_image、feature_video 的对应生成场景。"
        "模型默认音画同出。"
        "当前原生入口未公开 settings.audio、refer_audio 或 voice，不要额外传入音频开关或声音素材。"
        "不支持 middle_frame、base_video、element、回调或自定义外部任务ID；"
        "非空options.callback_url、非空options.external_task_id、非空contents.id及其它未支持字段会返回400。"
        "options 可省略或传空对象，也可传 watermark_info.enabled=false；开启水印暂不支持。"
        "当前时长支持4至30秒，默认10秒；3秒暂不支持。文生与参考场景画幅默认16:9，显式adaptive会返回400。"
        "首尾帧场景不接受显式settings.aspect_ratio，画幅按首张frame图尺寸确定。"
    )
    if path == "/text-to-video/kling-4.0":
        return common + "\n\n文生视频传顶层 prompt，不需要 contents。"
    if path == "/image-to-video/kling-4.0":
        return common + "\n\n图生视频的 contents 必须包含非空prompt与first_frame，可同时传last_frame；首尾帧各最多1张。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。不接受settings.aspect_ratio。"
    if path == "/omni-video/kling-4.0":
        return common + "\n\n全能参考的 contents 必须包含非空prompt与至少一个支持的媒体。历史首尾帧场景可传first_frame、last_frame或两者，但处理能力以当前可用模型能力为准；能力不匹配时拒绝，不会把帧图静默改成普通参考图。首尾帧新接入推荐使用图生视频入口。首尾帧不能与refer_image参考图或feature_video参考视频混用，混用会返回400。参考场景可组合refer_image参考图与feature_video参考视频。first_frame、last_frame、refer_image各最多1项，feature_video最多5项。暂不支持依赖id引用的多参考图场景。"
    return common


def _task_schema(*, outputs: bool = False) -> Dict[str, Any]:
    properties = {
        "id": {"type": "string", "description": "本站任务ID，查询时原样传入。"},
        "status": {"type": "string", "enum": ["submitted", "processing", "succeeded", "failed"]},
        "create_time": {"type": "integer", "format": "int64", "description": "创建时间，Unix毫秒。"},
        "update_time": {"type": "integer", "format": "int64", "description": "更新时间，Unix毫秒。"},
        "external_id": {"type": "string", "maxLength": 0},
    }
    if outputs:
        properties.update({
            "message": {"type": "string", "description": "任务状态说明，失败时为错误原因。"},
            "outputs": {"type": "array", "items": {"type": "object", "properties": {
                "type": {"type": "string", "enum": ["video"]},
                "id": {"type": "string"},
                "url": {"type": "string", "format": "uri"},
                "duration": {"type": "string", "description": "视频时长，秒。"},
            }}},
        })
    return {"type": "object", "properties": properties}


def _response(*, query: bool = False) -> Dict[str, Any]:
    task = _task_schema(outputs=query)
    schema = {"type": "object", "required": ["code", "message", "request_id", "data"], "properties": {
        "code": {"type": "integer", "example": 0},
        "message": {"type": "string"},
        "request_id": {"type": "string"},
        "data": {"type": "array", "items": task} if query else task,
    }}
    item = {"id": "task_example", "status": "succeeded" if query else "submitted", "create_time": 1792710000000, "update_time": 1792710000000, "external_id": ""}
    if query:
        item.update({"message": "", "outputs": [{"type": "video", "id": "video_example", "url": "https://example.com/result.mp4", "duration": "10"}]})
    return {"description": "成功", "content": {"application/json": {"schema": schema, "example": {"code": 0, "message": "SUCCEED", "request_id": "request_example", "data": [item] if query else item}}}}


def native_paths() -> Dict[str, Any]:
    result = {}
    titles = {"/text-to-video/kling-4.0": "Kling 文生视频", "/image-to-video/kling-4.0": "Kling 图生视频", "/omni-video/kling-4.0": "Kling 全能参考"}
    for path, title in titles.items():
        content_types = ["prompt", "first_frame", "last_frame"]
        if path == "/omni-video/kling-4.0":
            content_types.extend(["refer_image", "feature_video"])
        settings = {"resolution": {"type": "string", "enum": ["720p", "1080p"], "default": "1080p"}, "duration": {"type": "integer", "minimum": 4, "maximum": 30, "default": 10}}
        if path != "/image-to-video/kling-4.0":
            settings["aspect_ratio"] = {"type": "string", "enum": ["21:9", "16:9", "9:16", "1:1"]}
            if path != "/omni-video/kling-4.0":
                settings["aspect_ratio"]["default"] = "16:9"
        properties = {"settings": {"type": "object", "additionalProperties": False, "properties": settings}, "options": {"type": "object", "additionalProperties": False, "description": "可省略、传空对象或明确关闭水印。", "properties": {"watermark_info": {"type": "object", "additionalProperties": False, "required": ["enabled"], "properties": {"enabled": {"type": "boolean", "enum": [False]}}}}}}
        if path == "/text-to-video/kling-4.0":
            properties["prompt"] = {"type": "string", "minLength": 1}
            required = ["prompt"]
        else:
            contents_description = "必须同时包含非空prompt和支持的媒体；图生视频必须包含first_frame。first_frame/last_frame不能与refer_image/feature_video混用，否则返回400。各媒体数量限制见接口说明。"
            if path == "/omni-video/kling-4.0":
                contents_description += "历史首尾帧请求按当前可用模型能力校验；首尾帧新接入推荐图生视频入口。"
            properties["contents"] = {"type": "array", "minItems": 2, "description": contents_description, "items": {"oneOf": [
                {"type": "object", "additionalProperties": False, "required": ["type", "text"], "properties": {"type": {"type": "string", "enum": ["prompt"]}, "text": {"type": "string", "minLength": 1}}},
                {"type": "object", "additionalProperties": False, "required": ["type", "url"], "properties": {"type": {"type": "string", "enum": content_types[1:]}, "url": {"type": "string", "format": "uri", "pattern": "^https?://"}}},
            ]}}
            required = ["contents"]
        request_schema = {"type": "object", "additionalProperties": False, "required": required, "properties": properties}
        if path == "/omni-video/kling-4.0":
            # OpenAPI 3.0-compatible modes couple media roles to frame sizing.
            # `not` excludes a prompt-only array without array contains/if.
            properties["contents"]["not"] = {"items": {"properties": {"type": {"enum": ["prompt"]}}}}
            request_schema["oneOf"] = [
                {"description": "历史首尾帧兼容场景：first_frame、last_frame或两者，受当前可用模型能力限制。不混用参考素材；省略aspect_ratio，画幅沿首张frame。", "properties": {
                    "contents": {"items": {"properties": {"type": {"enum": ["prompt", "first_frame", "last_frame"]}}}},
                    "settings": {"not": {"required": ["aspect_ratio"]}},
                }},
                {"description": "参考场景：refer_image和feature_video可组合使用，画幅默认16:9。", "properties": {
                    "contents": {"items": {"properties": {"type": {"enum": ["prompt", "refer_image", "feature_video"]}}}},
                    "settings": {"properties": {"aspect_ratio": {**settings["aspect_ratio"], "default": "16:9"}}},
                }},
            ]
        result[path] = {"post": {"summary": title, "operationId": "create_kling4_native_" + path.split('/')[1].replace('-', '_'), "tags": [KLING_NATIVE_TAG], "description": native_description(path), "requestBody": {"required": True, "content": {"application/json": {"schema": request_schema, "examples": {resolution: {"summary": resolution, "value": native_body(path, resolution)} for resolution in ("720p", "1080p")}}}}, "responses": {"200": _response(), "400": {"description": "请求参数无效或包含未支持字段。"}}}}
    result["/tasks"] = {"get": {"summary": "批量查询 Kling 任务", "operationId": "query_kling4_native_tasks", "tags": [KLING_NATIVE_TAG], "description": "使用创建接口返回的本站任务ID。task_ids为逗号分隔的1至100个唯一ID；只查询当前令牌所属用户的Kling 4.0任务。任意ID不存在、不属于当前用户或不是Kling 4.0任务时整体返回404。data始终为数组，完成后的outputs包含视频URL。不支持external_task_ids或POST /tasks列表查询。", "parameters": [{"name": "task_ids", "in": "query", "required": True, "schema": {"type": "string", "example": "task_example_1,task_example_2"}}], "responses": {"200": _response(query=True), "400": {"description": "task_ids缺失或参数无效。"}, "404": {"description": "任务不存在或不可访问。"}}}}
    from kling_preview_docs import extend_native_paths
    return extend_native_paths(result)


def _native_demo_presets(path: str) -> list[Dict[str, Any]]:
    """Executable debugger demos are independent of the public API examples."""
    if path == "/tasks":
        return [
            {"key": "kling_native_query_single", "label": "查询一个任务", "description": "将 task_ids 替换为创建接口返回的 data.id。", "cases": [{"__query": {"task_ids": "REPLACE_WITH_CREATED_TASK_ID"}}]},
            {"key": "kling_native_query_batch", "label": "批量查询任务", "description": "填写同一用户创建的多个 data.id，以英文逗号分隔；这是一条批量查询请求。", "cases": [{"__query": {"task_ids": "REPLACE_WITH_CREATED_TASK_ID_1,REPLACE_WITH_CREATED_TASK_ID_2"}}]},
        ]
    # Already used in the repository's public examples; verified as image/jpeg.
    image_url = "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=1024"
    scenes = {
        "/text-to-video/kling-4.0": [("text", "文生视频")],
        "/image-to-video/kling-4.0": [("first_frame", "首帧图生视频"), ("first_last", "首尾帧图生视频")],
        "/omni-video/kling-4.0": [("refer_image", "全能参考图"), ("feature_video", "全能参考视频（需替换URL）")],
    }
    if path not in scenes:
        return []
    result = []
    for resolution in ("720p", "1080p"):
        for scene, label in scenes[path]:
            body: Dict[str, Any] = {"settings": {"resolution": resolution, "duration": 4}, "options": {}}
            description = "单个4秒案例；通过 settings.resolution 选择清晰度，无需 model 字段。"
            if scene == "text":
                body["prompt"] = "A cinematic coastal landscape, gentle waves and a slow smooth camera movement"
                body["settings"]["aspect_ratio"] = "16:9"
            else:
                if path == "/omni-video/kling-4.0":
                    body["settings"]["aspect_ratio"] = "16:9"
                body["contents"] = [{"type": "prompt", "text": "Subtle natural motion with a gentle camera movement, preserving the subject and scene"}]
                media_url = image_url
                if scene == "feature_video":
                    media_url = "https://example.com/replace-with-reference-video.mp4"
                    description += "参考视频URL是占位值，提交前必须替换为可公开访问的HTTP(S)视频URL；此案例不会随默认参考图案例提交。"
                else:
                    description += "图片使用公开示例URL，可替换为你有权使用且可公开访问的HTTP(S)图片URL。"
                body["contents"].append({"type": "first_frame" if scene == "first_last" else scene, "url": media_url})
                if scene == "first_last":
                    body["contents"][0]["text"] = "Create subtle natural motion that returns to the original pose and framing"
                    body["contents"].append({"type": "last_frame", "url": image_url})
                    description += "首尾帧暂用同一张图演示循环，可分别替换为目标首帧与尾帧URL；不能同时加入参考图或参考视频。"
            result.append({
                "key": "kling4_native_" + resolution + "_" + scene,
                "label": "Kling " + label + " · " + resolution + " · 4秒",
                "description": description,
                "models": ["kling-4.0" if resolution == "720p" else "kling-4.0-1080p"],
                "content_type": "application/json",
                "cases": [{"__body": body}],
            })
    return result


def native_extensions() -> Dict[str, Any]:
    result = {}
    for path, path_item in native_paths().items():
        method = KLING_NATIVE_OPERATIONS[path]
        operation = path_item[method]
        extension = {"title": operation["summary"], "description": operation["description"], "public_description_md": operation["description"], "supported_models": ["kling-4.0", "kling-4.0-1080p"], "response_examples": [{"key": "success", "summary": "成功", "value": operation["responses"]["200"]["content"]["application/json"]["example"]}]}
        if method == "post":
            extension["request_content_types"] = ["application/json"]
            extension["presets"] = [{"key": "kling4_native_" + resolution, "label": "Kling " + resolution, "description": "通过settings.resolution选择清晰度，无需model字段。", "models": ["kling-4.0" if resolution == "720p" else "kling-4.0-1080p"], "content_type": "application/json", "cases": [{"__body": native_body(path, resolution)}]} for resolution in ("720p", "1080p")]
        if path.endswith('kling-pre-4.5'):
            from kling_preview_docs import MODELS, preview_body
            extension['supported_models'] = MODELS
            extension['presets'] = [{'key':'kling45_native_'+resolution,'label':'Kling 4.5 Preview '+resolution,
                'description':operation['description'],'models':[model],'content_type':'application/json',
                'cases':[{'__body':preview_body(path,resolution)}]} for resolution,model in zip(['480p','1080p'],MODELS)]
        elif path == '/tasks':
            from kling_preview_docs import MODELS
            extension['supported_models'] += MODELS
        demo_presets = _native_demo_presets(path)
        if demo_presets:
            extension["test_docs_presets"] = demo_presets
            extension["test_docs_description"] = (
                "调试默认仅提交一个720p、4秒案例；切换案例可选1080p或其它素材场景，不会同时提交所有分辨率。创建后复制返回的data.id，到GET /tasks中查询。素材URL可替换；参考视频案例中的URL必须先替换。"
                if method == "post" else
                "将task_ids中的占位值替换为创建接口返回的data.id；单个ID查询一个任务，多个ID用英文逗号分隔。无需model字段，不要填视频ID或外部任务ID。"
            )
        result[path] = {method: deepcopy(extension)}
    return result


def validate_native_docs(spec: Dict[str, Any]) -> None:
    for path, method in KLING_NATIVE_OPERATIONS.items():
        operation = spec.get("paths", {}).get(path, {}).get(method)
        if not isinstance(operation, dict):
            raise ValueError(f"Kling native docs missing {method.upper()} {path}")
        schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
        expected = "array" if method == "get" else "object"
        if schema.get("properties", {}).get("data", {}).get("type") != expected:
            raise ValueError(f"Kling native docs have wrong response envelope on {path}")
        if method == "post":
            request = operation["requestBody"]["content"]["application/json"]["schema"]
            if "model" in request.get("properties", {}) or "model" in request.get("required", []):
                raise ValueError(f"Kling native docs must select model by resolution on {path}")
