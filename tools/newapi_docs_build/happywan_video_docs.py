"""Public HappyWan aliases and examples shared by both video API formats."""
import json

HAPPYWAN_MODELS = ("happywan-480p", "happywan", "happywan-1080p")
HAPPYWAN_ENDPOINTS = {
    "/v1/videos": "openai",
    "/api/v3/contents/generations/tasks": "seedance",
    "/api/v1/services/aigc/video-generation/video-synthesis": "dashscope",
}
HAPPYWAN_QUERY_PATH = "/api/v1/tasks/{task_id}"
HAPPYWAN_DESCRIPTION = (
    "### HappyWan\n\n"
    "`happywan-480p`、`happywan`、`happywan-1080p` 分别固定为 480p、720p、1080p，"
    "支持 4～45 秒整数时长。支持 OpenAI `/v1/videos`、Ark `/api/v3/contents/generations/tasks`，"
    "以及 HappyHorse / Wan 官方格式 `/api/v1/services/aigc/video-generation/video-synthesis`。"
    "官方格式创建后使用 `GET /api/v1/tasks/{task_id}` 查询，OpenAI / Ark 在各自创建路径追加 `/{task_id}` 查询。"
    "画幅支持 21:9、16:9、4:3、1:1、3:4、9:16。"
    "参考模式最多 50 张图片、10 段视频、10 段音频，共 70 份素材；音频参考应同时提供图片或视频。"
    "单段参考视频和音频建议为 2～45 秒，视频累计与音频累计各不超过 45 秒。"
    "提示词上限 20,000 字符，可用 `Image 1`、`Video 1`、`Audio 1` 在提示词中引用各类素材的输入顺序。"
    "首尾帧模式与多模态参考模式分开使用，首尾帧不能混入其他参考图、视频或音频。"
)


def happywan_body(protocol="openai", model="happywan-480p"):
    resolution = {"happywan-480p": "480p", "happywan": "720p", "happywan-1080p": "1080p"}[model]
    prompt = "以 Image 1 的彩色积木为主体，参考 Video 1 的缓慢运动和 Audio 1 的柔和节奏。"
    refs = {"image": "https://example.com/blocks.png", "video": "https://example.com/motion.mp4", "audio": "https://example.com/rhythm.wav"}
    if protocol == "dashscope":
        return {"model": model, "input_video_seconds": 6,
                "input": {"prompt": prompt, "media": [
                    {"type": "reference_" + kind, "url": url} for kind, url in refs.items()]},
                "parameters": {"resolution": resolution.upper(), "ratio": "16:9", "duration": 4}}
    if protocol == "seedance":
        return {"model": model, "input_video_seconds": 6, "duration": 4, "resolution": resolution, "ratio": "16:9",
                "content": [{"type": "text", "text": prompt}] + [
                    {"type": kind + "_url", kind + "_url": {"url": url}, "role": "reference_" + kind}
                    for kind, url in refs.items()]}
    return {"model": model, "input_video_seconds": 6, "prompt": prompt, "seconds": "4", "resolution": resolution, "aspect_ratio": "16:9",
            **{kind + "_urls": [url] for kind, url in refs.items()}}


def happywan_presets(protocol="openai"):
    return [{"key": "happywan_" + resolution + "_" + protocol,
             "label": "HappyWan " + resolution + " 图片、视频、音频参考",
             "description": "固定 " + resolution + "，4～45 秒；参考素材上限为 50 图、10 视频、10 音频。",
             "models": [model], "content_type": "application/json",
             "cases": [{"__body": happywan_body(protocol, model)}]}
            for model, resolution in zip(HAPPYWAN_MODELS, ("480p", "720p", "1080p"))]


def happywan_example_description(protocol="openai"):
    path = next(path for path, name in HAPPYWAN_ENDPOINTS.items() if name == protocol)
    return HAPPYWAN_DESCRIPTION + "\n\n`POST " + path + "`：\n\n```json\n" + json.dumps(happywan_body(protocol), ensure_ascii=False, indent=2) + "\n```"
