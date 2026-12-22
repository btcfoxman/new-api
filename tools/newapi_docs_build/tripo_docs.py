"""Tripo v3 endpoints and translated reference pages for both gateways."""
from pathlib import Path
import json

MODELS = ("sd3d-3.0", "tripo-p2", "tripo-v3.1", "hyper-rodin-2.5")
PATHS = ("/v3/generation/text-to-model", "/v3/generation/image-to-model", "/v3/tasks/{task_id}")
TITLES = {
    "cn": ("3D 模型生成", "文生 3D 模型", "图生 3D 模型", "查询 3D 任务",
           "使用 1 至 1024 个字符描述主体、外形、材质和颜色。", "单图可直接传一张公开的 JPEG 或 PNG 图片链接，不能同时传提示词。仅 `sd3d-3.0` 支持多视角，可在 `input` 对象中传入同一物体的 1 至 6 张图片链接。必填 `front`（正面），可选 `back`（背面）、`left`（左侧）、`right`（右侧）、`top`（顶部）、`bottom`（底部）。缺少的视角请省略。所有视角合成一个 GLB，按一次生成计费。",
           "保存 data.task_id，用同一账号轮询。成功后从 data.output.model_url 下载 GLB。失败时查看 data.error_message。"),
    "zh-tw": ("3D 模型生成", "文字生成 3D", "圖片生成 3D", "查詢 3D 任務",
              "使用 1 至 1024 個字元描述主體、外觀和材質。", "單圖可直接傳公開的 JPEG 或 PNG 網址，不可同時傳提示詞。僅 `sd3d-3.0` 可用 `input` 物件傳入同一物體的 1 至 6 張圖片。必填 `front`（正面），選填 `back`、`left`、`right`、`top`、`bottom`。略過缺少的視角。所有視角合成一個 GLB，按一次生成計費。",
              "儲存 data.task_id 並用同一帳號查詢。成功後從 data.output.model_url 下載 GLB，失敗時查看 data.error_message。"),
    "en": ("3D models", "Text to 3D", "Image to 3D", "Get a 3D task",
           "Describe the subject, shape and materials in 1–1024 characters.", "Submit a public JPEG or PNG URL without a prompt. Only `sd3d-3.0` also accepts an `input` object with 1–6 views of the same object. Include `front` and optionally `back`, `left`, `right`, `top`, `bottom`. Omit missing views. All views produce one GLB and count as one generation.",
           "Poll with data.task_id using the same account. Download the GLB from data.output.model_url on success. See data.error_message on failure."),
    "fr": ("Modèles 3D", "Texte vers 3D", "Image vers 3D", "Consulter la tâche 3D",
           "Décrivez le sujet en 1 à 1024 caractères.", "Envoyez une URL publique JPEG ou PNG sans texte. Seul `sd3d-3.0` accepte aussi un objet `input` avec 1 à 6 vues du même objet. `front` est obligatoire. Les vues `back`, `left`, `right`, `top`, `bottom` sont facultatives. Un seul GLB est généré et facturé.",
           "Interrogez data.task_id avec le même compte. Téléchargez le GLB via data.output.model_url ou consultez data.error_message en cas d’échec."),
    "ja": ("3D モデル", "テキストから 3D", "画像から 3D", "3D タスクの照会",
           "1～1024 文字で対象の形や素材を指定します。", "公開 JPEG または PNG の URL を指定します。プロンプトは使えません。`sd3d-3.0` のみ、同じ被写体の画像 1〜6 枚を `input` オブジェクトで指定できます。`front` は必須、`back`、`left`、`right`、`top`、`bottom` は任意です。GLB を 1 個生成し、1 回分の料金がかかります。",
           "同じアカウントで data.task_id を照会します。成功時は data.output.model_url から GLB を取得し、失敗時は data.error_message を確認します。"),
    "ru": ("3D-модели", "Из текста в 3D", "Из изображения в 3D", "Проверка задачи 3D",
           "Опишите объект в 1–1024 символах.", "Передайте публичную ссылку на JPEG или PNG без текста. Только `sd3d-3.0` принимает объект `input` с 1–6 видами одного предмета. Укажите `front` и при необходимости `back`, `left`, `right`, `top`, `bottom`. Все виды объединяются в один GLB и оплачиваются как одна генерация.",
           "Проверяйте data.task_id из той же учётной записи. Ссылка на GLB находится в data.output.model_url, причина ошибки в data.error_message."),
    "vi": ("Mô hình 3D", "Văn bản thành 3D", "Ảnh thành 3D", "Tra cứu tác vụ 3D",
           "Mô tả chủ thể bằng 1–1024 ký tự.", "Gửi URL JPEG hoặc PNG công khai, không kèm mô tả. Chỉ `sd3d-3.0` nhận đối tượng `input` gồm 1–6 góc nhìn của cùng một vật thể. Bắt buộc có `front`. Các góc `back`, `left`, `right`, `top`, `bottom` là tùy chọn. Tất cả ảnh tạo một GLB và tính phí một lần.",
           "Tra cứu data.task_id bằng cùng tài khoản. Tải GLB tại data.output.model_url hoặc xem lỗi tại data.error_message."),
}
SLUGS = ("text-to-model", "image-to-model", "task-status")


def extend(spec, language):
    title, text, image, query, prompt, url, poll = TITLES[language]
    if title not in {tag["name"] for tag in spec.setdefault("tags", [])}:
        spec["tags"].append({"name": title})
    uri = {"type": "string", "format": "uri", "pattern": "^https?://", "maxLength": 8192}
    for i, path in enumerate(PATHS):
        method = "get" if i == 2 else "post"
        models = list(MODELS[1:] if i == 0 else MODELS)
        op = {"tags": [title], "summary": (text, image, query)[i], "operationId": "tripo_" + SLUGS[i].replace("-", "_"),
              "description": (prompt, url, "")[i] + " " + poll}
        task = {"task_id": "task_example"}
        fields = {"task_id": {"type": "string"}}
        if i < 2:
            key = ("prompt", "input")[i]
            op["description"] += "\n\n" + ", ".join("`" + n + "`" for n in models)
            setting = ({"type": "string", "minLength": 1, "maxLength": 1024} if i == 0 else
                       {"oneOf": [uri, {"type": "object", "required": ["url"], "additionalProperties": False, "properties": {"url": uri}}]})
            schema = {"type": "object", "required": ["model", key], "additionalProperties": False,
                      "properties": {"model": {"type": "string", "enum": models}, key: setting}}
            value = "A matte ceramic fox with a curled tail" if i == 0 else "https://example.org/fox.png"
            if i == 1:
                views = ("front", "back", "left", "right", "top", "bottom")
                mapping = {"type": "object", "required": ["front"], "additionalProperties": False,
                           "properties": {v: uri for v in views}}
                schema = {"oneOf": [schema, {"type": "object", "required": ["model", "input"],
                          "additionalProperties": False, "properties": {
                              "model": {"type": "string", "enum": ["sd3d-3.0"]}, "input": mapping}}]}
                example = {"model": "sd3d-3.0", "input": {
                    v: f"https://example.org/{v}.png" for v in ("front", "left")}}
                op["description"] += "\n\n```json\n" + json.dumps(example, indent=2) + "\n```"
            op["requestBody"] = {"required": True, "content": {"application/json": {
                "schema": schema, "example": {"model": models[0], key: value}}}}
        else:
            op["parameters"] = [{"name": "task_id", "in": "path", "required": True, "schema": {"type": "string"}}]
            fields.update(status={"type": "string", "enum": ["queued", "running", "success", "failed", "cancelled"]},
                          progress={"type": "integer", "minimum": 0, "maximum": 100}, error_message={"type": "string"},
                          output={"type": "object", "properties": {"model_url": {"type": "string"}}})
            task.update(status="success", progress=100, output={"model_url": "https://example.org/fox.glb"})
        op["responses"] = {"200": {"description": "OK", "content": {"application/json": {
            "schema": {"type": "object", "required": ["code", "data"], "properties": {
                "code": {"type": "integer", "enum": [0]}, "data": {"type": "object", "properties": fields, "required": ["task_id"]}}},
            "example": {"code": 0, "data": task}}}}, "400": {"description": "Invalid parameters"},
            "401": {"description": "Unauthorized"}, "404": {"description": "Task not found"}}
        spec["paths"][path] = {method: op}


def publish(output):
    root = Path(output)
    config = json.loads((root / "docs.json").read_text(encoding="utf-8-sig"))
    for lang in config["navigation"]["languages"]:
        key = {"zh-Hant": "zh-tw"}.get(lang["language"], lang["language"])
        prefix = f"api-reference/{key}"
        path = root / prefix / "openapi.json"
        spec = json.loads(path.read_text(encoding="utf-8-sig"))
        extend(spec, key)
        path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        pages = []
        for i, slug in enumerate(SLUGS):
            name = f"{prefix}/tripo/{slug}"
            page = root / (name + ".mdx")
            page.parent.mkdir(exist_ok=True)
            label = TITLES[key][i + 1]
            method = "GET" if i == 2 else "POST"
            page.write_text(f'---\ntitle: "{label}"\nopenapi: "/{prefix}/openapi.json {method} {PATHS[i]}"\ngenerated: true\n---\n', encoding="utf8")
            pages.append(name)
        guide = root / key / "models.mdx"
        if guide.exists():
            intro = guide.read_text(encoding="utf-8-sig").split("{/* tripo:start */}")[0].rstrip()
            section = ["{/* tripo:start */}", "## " + TITLES[key][0], TITLES[key][-1]]
            section.append(TITLES[key][5])
            for i, page in enumerate(pages):
                section.append(f"[{TITLES[key][i+1]}](/{page}) · `{PATHS[i]}`")
            for model, brand in zip(MODELS, ["ByteDance Seed3D 3.0", "Tripo P2", "Tripo v3.1", "Hyper3D Rodin 2.5"]):
                methods = TITLES[key][2] if model == MODELS[0] else " / ".join(TITLES[key][1:3])
                section.append(f"- `{model}` · {brand} · {methods} → GLB")
            guide.write_text(intro + "\n\n" + "\n\n".join(section) + "\n", encoding="utf8")
        groups = lang["tabs"][0]["groups"]
        groups[:] = [g for g in groups if g.get("group") != TITLES[key][0]]
        groups.append({"group": TITLES[key][0], "pages": pages})
    (root / "docs.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return {"languages": len(config["navigation"]["languages"]), "paths": list(PATHS)}
