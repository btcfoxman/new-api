"""Tripo v3 endpoints and translated reference pages for both gateways."""
from pathlib import Path
import json

MODELS = ("sd3d-3.0", "tripo-p2", "tripo-v3.1", "hyper-rodin-2.5")
PATHS = ("/v3/generation/text-to-model", "/v3/generation/image-to-model", "/v3/tasks/{task_id}", "/v3/generation/multiview-to-model")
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
SLUGS = ("text-to-model", "image-to-model", "task-status", "multiview-to-model")


DETAILS = {
    "cn": ("多视图生成 3D", "同一物体的 2–6 张图片。每项只写一个视角，必须包含正面，视角不能重复。也可按以下顺序传四个地址，缺图填空字符串或 `null`。",
           "几何精度", "纹理", "纹理精度", "平滑度", "可选参数", "默认值",
           "关闭纹理时忽略纹理精度。模型不支持的档位回到默认值。只有 Seed3D 使用平滑度。"),
    "zh-tw": ("多視角生成 3D", "同一物件的 2–6 張圖片。每項只填一個視角，須包含正面且不得重複。也可依下列順序傳四個網址，缺圖填空字串或 `null`。",
              "幾何精度", "紋理", "紋理精度", "平滑度", "選用參數", "預設值",
              "關閉紋理時忽略紋理精度。不支援的等級使用預設值。只有 Seed3D 使用平滑度。"),
    "en": ("Multi-view to 3D", "Send 2–6 views of one object, one distinct view per entry, including the front. Alternatively send four URL slots in the order below. Use an empty string or `null` for missing views.",
           "Geometry quality", "Texture", "Texture quality", "Smoothness", "Optional parameters", "Default",
           "Disabling texture overrides texture quality. Unsupported levels use the default. Only Seed3D uses smoothness."),
    "fr": ("Vues multiples vers 3D", "Envoyez 2 à 6 vues distinctes du même objet, dont la face avant. Indiquez une vue par entrée ou quatre URL dans l’ordre ci-dessous. Utilisez une chaîne vide ou `null` pour les vues absentes.",
           "Qualité géométrique", "Texture", "Qualité de texture", "Lissage", "Paramètres facultatifs", "Par défaut",
           "Désactiver la texture annule le réglage de sa qualité. Les niveaux non pris en charge utilisent la valeur par défaut. Seul Seed3D utilise le lissage."),
    "ja": ("複数視点から 3D を生成", "同じ物体の正面を含む 2～6 枚を指定します。各要素に異なる視点を 1 つずつ指定するか、以下の順に 4 つの URL を指定します。画像がない位置には空文字列または `null` を指定します。",
           "形状の精度", "テクスチャ", "テクスチャの品質", "滑らかさ", "任意のパラメータ", "既定値",
           "テクスチャが無効の場合、品質設定は無視されます。未対応のレベルには既定値を使います。滑らかさは Seed3D のみに適用されます。"),
    "ru": ("3D по нескольким ракурсам", "Отправьте 2–6 разных ракурсов одного объекта, включая вид спереди. Укажите один ракурс в каждом элементе или четыре URL в указанном ниже порядке. Пропуски обозначайте пустой строкой или `null`.",
           "Качество геометрии", "Текстура", "Качество текстуры", "Сглаживание", "Необязательные параметры", "По умолчанию",
           "При отключении текстуры её качество игнорируется. Для недоступных уровней используется значение по умолчанию. Сглаживание применяется только в Seed3D."),
    "vi": ("Tạo 3D từ nhiều góc nhìn", "Gửi 2–6 góc nhìn khác nhau của cùng một vật thể, gồm mặt trước. Mỗi mục có một góc nhìn hoặc dùng bốn URL theo thứ tự bên dưới. Dùng chuỗi rỗng hoặc `null` cho ảnh thiếu.",
           "Độ chi tiết hình học", "Kết cấu", "Chất lượng kết cấu", "Độ mịn", "Tham số tùy chọn", "Mặc định",
           "Khi tắt kết cấu, chất lượng kết cấu bị bỏ qua. Mức không được hỗ trợ sẽ dùng giá trị mặc định. Chỉ Seed3D dùng độ mịn."),
}
VIEWS = ("front", "back", "left", "right", "top", "bottom")


def controls(language):
    _, _, geometry, texture, quality, smoothness, *_ = DETAILS[language]
    return {
        "geometry_quality": {"type": "string", "enum": ["low", "standard", "detailed"],
                             "default": "standard", "description": geometry + " · `detailed` → sd3d-3.0, tripo-v3.1"},
        "texture": {"type": "boolean", "default": True, "description": texture},
        "texture_quality": {"type": "string", "enum": ["standard", "detailed"], "default": "standard",
                            "description": quality + " · `detailed` → sd3d-3.0, tripo-p2, tripo-v3.1"},
        "smoothness": {"type": "string", "enum": ["smooth", "micro"], "default": "smooth",
                       "description": smoothness + " · sd3d-3.0"},
    }


def guide_options(language):
    heading, default, note = DETAILS[language][-3:]
    rows = ["### " + heading, "", note, ""]
    for key, item in controls(language).items():
        choices = ", ".join("`" + v + "`" for v in item.get("enum", ["true", "false"]))
        initial = str(item["default"]).lower()
        rows.append(f"- `{key}` · {item['description']} · {choices} · {default} `{initial}`")
    return "\n".join(rows)


def extend(spec, language):
    title, text, image, query, prompt, url, poll = TITLES[language]
    multi, instructions = DETAILS[language][:2]
    instructions += " " + "`[front, left, back, right]`" + "\n\n" + ", ".join(VIEWS)
    options = controls(language)
    if title not in {tag["name"] for tag in spec.setdefault("tags", [])}:
        spec["tags"].append({"name": title})
    uri = {"type": "string", "format": "uri", "pattern": "^https?://", "maxLength": 8192}
    for i, path in enumerate(PATHS):
        method = "get" if i == 2 else "post"
        models = list(MODELS[1:] if i == 0 else MODELS[:1] if i == 3 else MODELS)
        op = {"tags": [title], "summary": (text, image, query, multi)[i], "operationId": "tripo_" + SLUGS[i].replace("-", "_"),
              "description": (prompt, url, "", instructions)[i] + " " + poll}
        task = {"task_id": "task_example"}
        fields = {"task_id": {"type": "string"}}
        if i != 2:
            key = ("prompt", "input", None, "inputs")[i]
            op["description"] += "\n\n" + ", ".join("`" + n + "`" for n in models)
            setting = ({"type": "string", "minLength": 1, "maxLength": 1024} if i == 0 else
                       {"oneOf": [uri, {"type": "object", "required": ["url"], "additionalProperties": False, "properties": {"url": uri}}]})
            schema = {"type": "object", "required": ["model", key], "additionalProperties": False,
                      "properties": {"model": {"type": "string", "enum": models}, key: setting, **options}}
            value = "A matte ceramic fox with a curled tail" if i == 0 else "https://example.org/fox.png"
            if i == 1:
                views = VIEWS
                mapping = {"type": "object", "required": ["front"], "additionalProperties": False,
                           "properties": {v: uri for v in views}}
                schema = {"oneOf": [schema, {"type": "object", "required": ["model", "input"],
                          "additionalProperties": False, "properties": {
                              "model": {"type": "string", "enum": ["sd3d-3.0"]}, "input": mapping, **options}}]}
                example = {"model": "sd3d-3.0", "input": {
                    v: f"https://example.org/{v}.png" for v in ("front", "left")}}
                op["description"] += "\n\n```json\n" + json.dumps(example, indent=2) + "\n```"
            if i == 3:
                named = {"type": "object", "minProperties": 1, "maxProperties": 1,
                         "additionalProperties": False, "properties": {v: uri for v in VIEWS}}
                slot = {**uri, "nullable": True, "pattern": "^https?://|^$"}
                slot.pop("format")
                schema["properties"][key] = {"oneOf": [
                    {"type": "array", "items": named, "minItems": 2, "maxItems": 6, "uniqueItems": True},
                    {"type": "array", "items": slot, "minItems": 4, "maxItems": 4},
                ], "description": instructions}
                value = [{v: f"https://example.org/{v}.png"} for v in ("front", "left")]
            op["description"] += "\n\n" + guide_options(language)
            settings = {"geometry_quality": "standard", "texture": True, "texture_quality": "standard"}
            if i == 3:
                settings.update(geometry_quality="detailed", smoothness="micro")
            op["requestBody"] = {"required": True, "content": {"application/json": {
                "schema": schema, "example": {"model": models[0], key: value, **settings}}}}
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
        labels = (*TITLES[key][1:4], DETAILS[key][0])
        for i, slug in enumerate(SLUGS):
            name = f"{prefix}/tripo/{slug}"
            page = root / (name + ".mdx")
            page.parent.mkdir(exist_ok=True)
            label = labels[i]
            method = "GET" if i == 2 else "POST"
            page.write_text(f'---\ntitle: "{label}"\nopenapi: "/{prefix}/openapi.json {method} {PATHS[i]}"\ngenerated: true\n---\n', encoding="utf8")
            pages.append(name)
        guide = root / key / "models.mdx"
        if guide.exists():
            intro = guide.read_text(encoding="utf-8-sig").split("{/* tripo:start */}")[0].rstrip()
            section = ["{/* tripo:start */}", "## " + TITLES[key][0], TITLES[key][-1]]
            section.append(TITLES[key][5])
            for i, page in enumerate(pages):
                section.append(f"[{labels[i]}](/{page}) · `{PATHS[i]}`")
            for model, brand in zip(MODELS, ["ByteDance Seed3D 3.0", "Tripo P2", "Tripo v3.1", "Hyper3D Rodin 2.5"]):
                methods = " / ".join((labels[1], labels[3])) if model == MODELS[0] else " / ".join(TITLES[key][1:3])
                section.append(f"- `{model}` · {brand} · {methods} → GLB")
            section.append(guide_options(key))
            guide.write_text(intro + "\n\n" + "\n\n".join(section) + "\n", encoding="utf8")
        groups = lang["tabs"][0]["groups"]
        groups[:] = [g for g in groups if g.get("group") != TITLES[key][0]]
        groups.append({"group": TITLES[key][0], "pages": pages})
    (root / "docs.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return {"languages": len(config["navigation"]["languages"]), "paths": list(PATHS)}
