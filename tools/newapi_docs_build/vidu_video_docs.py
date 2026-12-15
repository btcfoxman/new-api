"""Public Vidu Q4 capabilities and examples shared by generated interfaces."""

from copy import deepcopy

VIDU_Q4_MODELS = ("vidu-q4", "vidu-q4-540p")
VIDU_Q4_DESCRIPTION = (
    "Vidu Q4：`vidu-q4` 固定 720p，`vidu-q4-540p` 固定 540p，支持生成 3～16 秒视频。"
    "至少需要 1 张图片，最多支持 15 张参考图；参考生成可附带最多 3 段 MP3 音频，"
    "每段 3～12 秒、最大 50MB。不支持纯文生、指定首尾帧或参考视频。多张图片用于共同参考，不表示首尾位置。"
    "可通过 `POST /v1/videos`、`POST /api/v3/contents/generations/tasks`，"
    "或 Vidu 格式 `POST /ent/v2/img2video`、`POST /ent/v2/reference2video` 创建任务。"
    "统一入口推荐使用 `mode=reference_images`；带音频时使用 `mode=reference_material`。"
    "参考音频可用 `audio_urls`，Seedance 格式也可用标准 `content` 的 `audio_url` 项；"
    "`audio` 布尔字段表示生成音频开关，与参考音频 URL 列表分别使用。分辨率须与模型名一致。"
)


def _shared_video_schema(operation):
    schema = operation["requestBody"]["content"]["application/json"]["schema"]
    if isinstance(schema.get("anyOf"), list):
        candidates = [branch for branch in schema["anyOf"]
                      if isinstance(branch, dict) and not branch.get("x-kling-4-request")]
        if len(candidates) != 1:
            raise ValueError("Expected one published shared video schema")
        schema = candidates[0]
    return schema


def enhance_vidu_q4_shared_parameters(paths):
    """Document the standard fields used by the Q4 examples without narrowing other models."""
    for path in ("/v1/videos", "/api/v3/contents/generations/tasks"):
        operation = (paths.get(path) or {}).get("post")
        if not isinstance(operation, dict):
            continue
        properties = _shared_video_schema(operation).setdefault("properties", {})
        properties.setdefault("audio_urls", {
            "type": "array", "items": {"type": "string"},
            "description": "Vidu Q4 参考音频，最多 3 段 MP3，每段 3～12 秒、最大 50MB；与 audio 布尔开关分开。",
        })
        properties.setdefault("resolution", {
            "type": "string",
            "description": "输出分辨率，常见值 `540p`、`720p`、`1080p`。",
        })


def merge_vidu_q4_public_openapi(published, generated):
    """Select generated Vidu changes while retaining other published model contracts."""
    result = deepcopy(published)
    for path, item in generated.get("paths", {}).items():
        if path.startswith("/ent/v2/"):
            result["paths"][path] = deepcopy(item)
    for path in ("/v1/videos", "/api/v3/contents/generations/tasks"):
        old = result["paths"][path]["post"]
        new = generated["paths"][path]["post"]
        old_media = old["requestBody"]["content"]["application/json"]
        new_media = new["requestBody"]["content"]["application/json"]
        schema = _shared_video_schema(old)
        properties = schema.setdefault("properties", {})
        generated_properties = _shared_video_schema(new)["properties"]
        model = properties.setdefault("model", {"type": "string"})
        if isinstance(model.get("enum"), list):
            model["enum"] = [value for value in model["enum"] if value not in {"kling-video", "kling-image-v3"}]
            model["enum"].extend(value for value in VIDU_Q4_MODELS if value not in model["enum"])
        for field in ("audio_urls", "resolution"):
            if field not in generated_properties:
                raise ValueError("Generated Q4 shared parameters are incomplete")
            properties.setdefault(field, deepcopy(generated_properties[field]))
        mode = properties.get("mode", {})
        if isinstance(mode.get("enum"), list):
            mode["enum"].extend(value for value in ("reference_images", "reference_material") if value not in mode["enum"])
        examples = old_media.setdefault("examples", {})
        for key, example in list(examples.items()):
            if (example.get("value") or {}).get("model") in {"kling-video", "kling-image-v3"}:
                del examples[key]
        for key, example in new_media.get("examples", {}).items():
            if (example.get("value") or {}).get("model") in VIDU_Q4_MODELS:
                examples[key] = deepcopy(example)
        paragraphs = str(new.get("description") or "").split("\n\n")
        note = next((paragraph for paragraph in paragraphs
                     if all(model in paragraph for model in VIDU_Q4_MODELS) and "MP3" in paragraph.upper()), None)
        if not note:
            raise ValueError("Generated Q4 capabilities paragraph is missing")
        marker = "\n\n## Vidu Q4\n\n"
        old["description"] = str(old.get("description") or "").split(marker, 1)[0] + marker + note
    return result


def merge_vidu_q4_test_docs(published, generated):
    """Keep existing debugger defaults/presets while adding generated Q4 cases."""
    result = deepcopy(published)
    current = {(row["path"], row["method"]): row for row in generated["OPS"]}
    shared = {(path, "POST") for path in ("/v1/videos", "/api/v3/contents/generations/tasks")}
    rows = []
    seen = set()
    for row in result["OPS"]:
        key = (row["path"], row["method"])
        seen.add(key)
        new = current.get(key)
        if row["path"].startswith("/ent/v2/") and new:
            rows.append(deepcopy(new))
            continue
        if key in shared:
            if new is None:
                raise ValueError("Generated Q4 debugger entry is missing")
            body = row.setdefault("body_params", [])
            names = {field["name"] for field in body}
            new_body = {field["name"]: field for field in new.get("body_params", [])}
            for name in ("audio_urls", "resolution"):
                if name not in new_body:
                    raise ValueError("Generated Q4 debugger parameter is missing")
                if name not in names:
                    body.append(deepcopy(new_body[name]))
            models = row.setdefault("supported_models", [])
            models[:] = [model for model in models if model not in {"kling-video", "kling-image-v3"}]
            models.extend(model for model in VIDU_Q4_MODELS if model not in models)
            old_extension = row.setdefault("interface_extension", {})
            presets = old_extension.setdefault("presets", [])
            q4 = [preset for preset in new.get("interface_extension", {}).get("presets", [])
                  if set(preset.get("models") or []) & set(VIDU_Q4_MODELS)]
            if len(q4) != 2:
                raise ValueError("Generated Q4 debugger presets are incomplete")
            keys = {preset["key"] for preset in q4}
            presets[:] = [preset for preset in presets if preset.get("key") not in keys] + deepcopy(q4)
            paragraphs = str(new.get("description") or "").split("\n\n")
            note = next((paragraph for paragraph in paragraphs
                         if all(model in paragraph for model in VIDU_Q4_MODELS) and "MP3" in paragraph.upper()), None)
            if not note:
                raise ValueError("Generated Q4 debugger capabilities are missing")
            marker = "\n\n## Vidu Q4\n\n"
            row["description"] = str(row.get("description") or "").split(marker, 1)[0] + marker + note
        rows.append(row)
    rows.extend(deepcopy(row) for key, row in current.items() if row["path"].startswith("/ent/v2/") and key not in seen)
    result["OPS"] = rows
    return result


def vidu_q4_presets(*, protocol="openai", single=False):
    presets = []
    for model in VIDU_Q4_MODELS:
        resolution = "540p" if model.endswith("-540p") else "720p"
        urls = ["https://example.com/reference-1.jpg"]
        if not single:
            urls.append("https://example.com/reference-2.jpg")
        audio_urls = [] if single else ["https://example.com/reference-1.mp3", "https://example.com/reference-2.mp3"]
        prompt = "保持参考图中的主体与色彩，镜头缓慢推进，主体自然运动。"
        body = {"model": model, "prompt": prompt, "duration": 3, "resolution": resolution}
        if protocol == "vidu":
            body["images"] = urls
            if audio_urls:
                body["audio_urls"] = audio_urls
        elif protocol == "seedance":
            body.update(mode="reference_material" if audio_urls else "reference_images", content=[{"type": "text", "text": prompt}, *[
                {"type": "image_url", "image_url": {"url": url}, "role": "reference_image"} for url in urls
            ], *[{"type": "audio_url", "audio_url": {"url": url}, "role": "reference_audio"} for url in audio_urls]])
            body.pop("prompt")
        else:
            body.update(mode="reference_material" if audio_urls else "reference_images", seconds="3")
            body["input_reference" if single else "images"] = urls[0] if single else urls
            if audio_urls:
                body["audio_urls"] = audio_urls
            body.pop("duration")
        presets.append({
            "key": f"vidu_q4_{protocol}_{resolution}_{'single' if single else 'reference'}",
            "label": f"Vidu Q4 {resolution} {'单图' if single else '多图 / 音频参考'}",
            "description": "单图或两图两段 MP3 参考示例；多图用于共同参考，不指定首尾帧。调用前替换示例素材 URL。",
            "models": [model], "content_type": "application/json", "cases": [{"__body": body}],
        })
    return presets
