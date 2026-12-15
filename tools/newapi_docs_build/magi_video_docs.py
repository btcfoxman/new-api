"""Public Magi-2 contract shared by both video API documentation generators."""
import json
import re
from copy import deepcopy

MAGI_MODEL = "magi-2-1080p"
MAGI_DESCRIPTION = (
    "### Magi-2 1080p\n\n"
    "`magi-2-1080p` 支持 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks` 两种格式，"
    "分别通过对应路径的 `GET /{task_id}` 查询。固定 1080p，生成时长 4～30 秒。"
    "支持 16:9、9:16、1:1、4:3、3:4、21:9；1:1 输出为 1440×1440。"
    "参考模式最多 10 张图片、5 段视频、5 段音频，共 20 份素材。每段视频和音频为 2～30 秒，"
    "所有视频累计不超过 30 秒，所有音频累计不超过 30 秒。图片上限 30 MB，视频 200 MB，音频 15 MB。"
    "首尾帧模式不能混入其他图片、视频或音频参考。提示词可用 `<<<image_1>>>`、`<<<video_1>>>`、"
    "`<<<audio_1>>>` 按各类素材输入顺序引用。当前不提供独立 sand.ai 官方格式入口。"
)


def magi_body(protocol="openai"):
    prompt = "以 <<<image_1>>> 的彩色积木为主体，参考 <<<video_1>>> 的缓慢转动及 <<<audio_1>>> 的轻柔节奏。"
    refs = {"image": "https://example.com/blocks.png", "video": "https://example.com/rotation.mp4",
            "audio": "https://example.com/rhythm.wav"}
    if protocol == "seedance":
        return {"model": MAGI_MODEL, "duration": 4, "resolution": "1080p", "ratio": "1:1",
                "content": [{"type": "text", "text": prompt}] + [
                    {"type": kind + "_url", kind + "_url": {"url": url}, "role": "reference_" + kind}
                    for kind, url in refs.items()]}
    return {"model": MAGI_MODEL, "prompt": prompt, "seconds": "4", "size": "1440x1440",
            **{kind + "_urls": [url] for kind, url in refs.items()}}


def magi_presets(protocol="openai"):
    return [{"key": "magi_2_1080p_" + protocol, "label": "Magi-2 1080p 图/视频/音频参考",
             "description": "4 秒混合参考示例，调用前替换为实际可访问的素材链接。",
             "models": [MAGI_MODEL], "content_type": "application/json",
             "cases": [{"__body": magi_body(protocol)}]}]


def magi_example_description(protocol="openai"):
    return MAGI_DESCRIPTION + "\n\n```json\n" + json.dumps(magi_body(protocol), ensure_ascii=False, indent=2) + "\n```"


def merge_magi_public_openapi(published, generated):
    """Apply generated Magi examples without replacing unrelated published contracts."""
    result = deepcopy(published)
    for path in ("/v1/videos", "/api/v3/contents/generations/tasks"):
        target = result["paths"][path]["post"]
        source = generated["paths"][path]["post"]
        description = re.search(r"(?m)^### [^\n]*Magi[^\n]*\n.*?```json\s*\n.*?\n```",
                                source["description"], flags=re.S)
        if description is None:
            raise ValueError("Generated Magi description/example missing")
        if MAGI_MODEL not in target.get("description", ""):
            target["description"] = target.get("description", "").rstrip() + "\n\n" + description.group(0)
        media = target["requestBody"]["content"]["application/json"]
        generated_media = source["requestBody"]["content"]["application/json"]
        schema = media["schema"]
        branches = schema.get("anyOf", [schema])
        shared = [b for b in branches if not b.get("x-kling-4-request")]
        if len(shared) != 1:
            raise ValueError("Expected one shared video request schema")
        model = shared[0].setdefault("properties", {}).setdefault("model", {"type": "string"})
        if isinstance(model.get("enum"), list) and MAGI_MODEL not in model["enum"]:
            model["enum"].append(MAGI_MODEL)
        for key, value in generated_media.get("examples", {}).items():
            if key.startswith("magi_2_1080p_"):
                media.setdefault("examples", {})[key] = deepcopy(value)
    return result


def merge_magi_page(published, generated):
    """Insert the generated, translated Magi catalog section once."""
    if MAGI_MODEL in published:
        return published
    headings = list(re.finditer(r"(?m)^### ([^\n]+)\n", generated))
    start = next((h for h in headings if "Magi" in h.group(1)), None)
    if start is None:
        raise ValueError("Generated Magi catalog section missing")
    end = next((h.start() for h in headings if h.start() > start.start() and "Magi" not in h.group(1)), len(generated))
    section = generated[start.start():end].strip()
    anchor = re.search(r"(?m)^### ", published)
    if anchor is None:
        raise ValueError("Published catalog insertion anchor missing")
    return published[:anchor.start()] + section + "\n\n" + published[anchor.start():]
