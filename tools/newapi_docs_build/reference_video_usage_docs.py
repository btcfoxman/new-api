"""Public reference-duration estimate contract shared by every docs build path."""
from copy import deepcopy
import json
from pathlib import Path
import re

FIELD = "input_video_seconds"
PATHS = ("/v1/videos", "/api/v3/contents/generations/tasks",
         "/api/v1/services/aigc/video-generation/video-synthesis")
COPY = {
    "cn": (
        "参考视频时长参数",
        "可选，非负数字，单位秒，支持小数；填写本次所有参考视频的预计总时长，不得超过模型支持的参考视频总时长上限。此值仅用于预扣额度估算，不能作为最终扣费依据。显式传入的值小于 2 秒（包括 0）时，参考视频部分自动按 2 秒预扣，但仍会正常传递视频素材，并在成功后按服务端核验或可信回执中的参考视频总时长结算，多退少补。有参考视频但未传此字段时，以本次输出时长作为参考视频总时长预扣，例如输出 6 秒时按 6 秒输出加 6 秒参考视频预扣。参考视频总时长先合计，再四舍五入为整数秒（小数部分小于 0.5 舍去，达到 0.5 进 1）；预扣和成功后的可信时长结算均采用此规则，不逐段取整。原始可信小数时长仍保留用于核对；无参考视频时不叠加参考时长。仅对当前模型及分组已开启“参考视频计时长”的请求生效；未开启时保持原有计价。",
        "字段位于请求体顶层，与 model 同级。示例：实际提供 6 秒参考视频、要求输出 4 秒，input_video_seconds 传 0 时，先按 2 秒参考视频估算；最终仍以可信的 6 秒参考视频时长结算。图片、音频时长不计入本字段。",
    ),
    "zh-tw": (
        "參考影片時長參數",
        "選填，非負數字，單位秒，支援小數；填寫所有參考影片的預估總時長，不可超過模型支援的參考影片總時長上限。此值僅用於預扣額度估算，不能作為最終扣費依據。明確傳入的值小於 2 秒（包括 0）時，參考影片部分自動按 2 秒預扣，但仍正常傳遞影片素材，成功後依伺服器核驗或可信回執中的參考影片總時長結算，多退少補。有參考影片但未傳此欄位時，以本次輸出時長作為參考影片總時長預扣，例如輸出 6 秒時按 6 秒輸出加 6 秒參考影片預扣。參考影片時長先合計，再四捨五入為整數秒（小數部分小於 0.5 捨去，達到 0.5 進 1）；預扣與成功後的可信時長結算均採此規則，不逐段取整。原始可信小數時長仍保留供核對；無參考影片時不加入參考時長。僅對目前模型及群組已啟用參考影片時長計費的請求生效；未啟用時維持原有計價。",
        "欄位位於請求本文頂層，與 model 同級。例：實際提供 6 秒參考影片、輸出 4 秒，input_video_seconds 傳 0 時，先按 2 秒參考影片預扣；最終仍依可信的 6 秒參考影片時長結算。圖片、音訊時長不計入此欄位。",
    ),
    "en": (
        "Reference video duration estimate",
        "Optional non-negative number of seconds; fractions are allowed. Supply the estimated total duration of all reference videos, within the model's reference-video duration limit. This value is used only to estimate the initial reservation, never as evidence for the final charge. An explicit value below 2 seconds, including 0, reserves 2 reference-video seconds, but still forwards the video assets. On success, settlement uses the total reference-video duration verified by the server or supplied in a trusted receipt, refunding excess or collecting any shortfall. If reference videos are present and this field is omitted, the reference estimate equals the requested output duration: a six-second output reserves six output seconds plus six reference seconds. Sum all reference durations first, then round the total to the nearest whole second, with halves rounded up (6.4 becomes 6; 6.5 becomes 7). Apply this rule to both reservation and trusted final settlement, not separately to each asset. Preserve the original verified fractional duration for auditing. With no reference video, no reference duration is added. This applies only when reference-video duration billing is enabled for the selected model and group; otherwise existing pricing is unchanged.",
        "Put this field at the top level of the request body, alongside model. Example: with a six-second reference video and four-second output, input_video_seconds: 0 reserves 2 reference seconds initially; settlement still uses the trusted six reference seconds. Do not include image or audio duration in this field.",
    ),
    "fr": (
        "Durée estimée des vidéos de référence",
        "Nombre facultatif de secondes, positif ou nul ; les décimales sont acceptées. Indiquez la durée totale estimée des vidéos de référence, sans dépasser la limite du modèle. Cette valeur sert uniquement à estimer la réservation initiale, jamais à établir le montant final. Une valeur explicite inférieure à 2 secondes, y compris 0, réserve 2 secondes de référence, sans supprimer les vidéos transmises. Après réussite, le règlement utilise la durée totale vérifiée par le serveur ou fournie par un justificatif fiable ; tout excédent est remboursé et tout manque est prélevé. Si des vidéos de référence sont présentes et que ce champ est absent, leur durée estimée est égale à celle de la sortie demandée : une sortie de 6 secondes réserve 6 secondes de sortie plus 6 secondes de référence. Additionnez d'abord toutes les durées de référence, puis arrondissez le total à la seconde entière la plus proche, les demies vers le haut (6,4 devient 6 ; 6,5 devient 7). Cette règle s'applique à la réservation et au règlement final fiable, et non séparément à chaque vidéo. La durée fractionnaire vérifiée est conservée pour vérification. Sans vidéo de référence, aucune durée n'est ajoutée. Ce mécanisme s'applique uniquement si la facturation des vidéos de référence est activée pour le modèle et le groupe sélectionnés ; sinon la tarification existante reste inchangée.",
        "Placez le champ à la racine du corps de la requête, au même niveau que model. Exemple : référence de six secondes, sortie de quatre secondes et input_video_seconds: 0. La réservation estime 2 secondes de référence, mais le règlement utilise les six secondes fiables. N'incluez pas la durée des images ou de l'audio.",
    ),
    "ja": (
        "参照動画の推定時間",
        "任意の非負の数値で、単位は秒です。小数も指定できます。モデルの上限以内で、すべての参照動画の推定合計時間を指定します。この値は事前引き落としの見積もり専用で、最終請求の根拠にはなりません。0 を含む 2 秒未満の明示的な値は、参照動画を 2 秒として仮計算しますが、動画素材は通常どおり送信されます。成功後はサーバーで検証した時間、または信頼できる応答の参照動画合計時間で精算し、過剰分を返金、不足分を追加請求します。参照動画があり、このフィールドを省略した場合は、指定した出力時間と同じ参照時間で仮計算します。出力が 6 秒なら、出力 6 秒と参照 6 秒の合計を事前に引き落とします。参照時間はすべて合計してから秒単位で四捨五入し、0.5 秒以上を切り上げます（6.4 は 6、6.5 は 7）。この規則は事前計算と信頼できる時間に基づく確定精算の両方に適用し、素材ごとには丸めません。検証済みの元の小数時間は照合用に保存します。参照動画がなければ参照時間は加算しません。選択したモデルとグループで参照動画の時間課金が有効な場合のみ適用し、無効な場合は既存の料金を維持します。",
        "リクエスト本文の最上位に model と並べて指定します。例：6 秒の参照動画と 4 秒の出力で input_video_seconds: 0 を送っても、初期見積もりは参照時間 2 秒として計算され、最終精算には信頼できる参照時間 6 秒が使われます。画像や音声の時間は含めません。",
    ),
    "ru": (
        "Оценка длительности референсных видео",
        "Необязательное неотрицательное число секунд; допускаются дробные значения. Укажите ожидаемую суммарную длительность всех референсных видео в пределах лимита модели. Значение используется только для предварительного резервирования, а не как основание окончательного списания. Явное значение меньше 2 секунд, включая 0, резервирует 2 секунды референса, но видео передаются как обычно. После успеха расчёт использует суммарную длительность, проверенную сервером или полученную из доверенного подтверждения: излишек возвращается, недостающее списывается дополнительно. Если референсные видео есть, а поле отсутствует, оценка равна запрошенной длительности результата: для результата в 6 секунд резервируются 6 секунд результата и 6 секунд референса. Сначала суммируются длительности всех референсов, затем сумма округляется до целой секунды; половина округляется вверх (6,4 → 6; 6,5 → 7). Это правило применяется к резервированию и окончательному расчёту по доверенной длительности, а не отдельно к каждому видео. Исходная проверенная дробная длительность сохраняется для сверки. Если видео нет, референсная длительность не добавляется. Правило действует только при включённой оплате длительности референсных видео для выбранной модели и группы; иначе существующая тарификация не меняется.",
        "Разместите поле на верхнем уровне тела запроса рядом с model. Пример: референс 6 секунд, результат 4 секунды и input_video_seconds: 0. Предварительная оценка референса составляет 2 секунды, но итоговый расчёт использует доверенные 6 секунд. Не включайте длительность изображений или аудио.",
    ),
    "vi": (
        "Thời lượng video tham chiếu ước tính",
        "Số giây không âm, không bắt buộc; chấp nhận số thập phân. Nhập tổng thời lượng ước tính của mọi video tham chiếu trong giới hạn của mô hình. Giá trị chỉ dùng để ước tính khoản giữ trước, không làm căn cứ tính phí cuối cùng. Giá trị được truyền rõ ràng nhỏ hơn 2 giây, kể cả 0, sẽ giữ trước cho 2 giây tham chiếu nhưng vẫn chuyển các video bình thường. Khi thành công, quyết toán dùng tổng thời lượng đã được máy chủ xác minh hoặc nhận từ xác nhận đáng tin cậy; hoàn phần dư hoặc thu thêm phần thiếu. Nếu có video tham chiếu nhưng bỏ qua trường này, thời lượng tham chiếu ước tính bằng thời lượng đầu ra được yêu cầu: đầu ra 6 giây giữ trước 6 giây đầu ra cộng 6 giây tham chiếu. Cộng thời lượng của tất cả video tham chiếu trước, rồi làm tròn tổng đến giây nguyên gần nhất, phần lẻ từ 0,5 làm tròn lên (6,4 thành 6; 6,5 thành 7). Áp dụng cho cả giữ trước và quyết toán theo thời lượng đáng tin cậy, không làm tròn từng video riêng lẻ. Giữ lại thời lượng lẻ đã xác minh để đối chiếu. Không có video thì không cộng thời lượng tham chiếu. Chỉ áp dụng khi mô hình và nhóm đã bật tính phí thời lượng video tham chiếu; nếu không, cách tính phí hiện có được giữ nguyên.",
        "Đặt trường ở cấp cao nhất của nội dung yêu cầu, cùng cấp với model. Ví dụ: video tham chiếu 6 giây, đầu ra 4 giây và input_video_seconds: 0 ước tính ban đầu 2 giây tham chiếu; quyết toán vẫn dùng 6 giây đáng tin cậy. Không tính thời lượng ảnh hoặc âm thanh vào trường này.",
    ),
}


def field_schema(language="cn"):
    return {"type": "number", "minimum": 0, "example": 6, "description": COPY[language][1]}


def section(language="cn"):
    title, description, example = COPY[language]
    return f"### {title}\n\n`{FIELD}`\n\n{description}\n\n{example}\n\n```json\n{{\n  \"input_video_seconds\": 0\n}}\n```"


def replace_section(text, language="cn"):
    titles = "|".join(re.escape(value[0]) for value in COPY.values())
    pattern = rf"(?ms)^### (?:{titles})\n.*?(?=^### |\Z)"
    value = section(language).rstrip() + "\n\n"
    return re.sub(pattern, lambda _: value, text) if re.search(pattern, text) else text.rstrip() + "\n\n" + value


def _augment_schema(schema, spec, language):
    if "$ref" in schema:
        name = schema["$ref"].removeprefix("#/components/schemas/")
        original = deepcopy(spec["components"]["schemas"][name])
        original.update({k: v for k, v in schema.items() if k != "$ref"})
        schema.clear(); schema.update(original)
    for keyword in ("anyOf", "oneOf", "allOf"):
        if isinstance(schema.get(keyword), list):
            for branch in schema[keyword]:
                _augment_schema(branch, spec, language)
    if schema.get("type") == "object" or "properties" in schema:
        schema.setdefault("properties", {})[FIELD] = field_schema(language)


def augment_openapi(spec, language="cn"):
    for path in PATHS:
        operation = spec.get("paths", {}).get(path, {}).get("post")
        if not isinstance(operation, dict):
            continue
        operation["description"] = replace_section(operation.get("description", ""), language)
        for kind, media in operation.get("requestBody", {}).get("content", {}).items():
            if kind in ("application/json", "multipart/form-data", "application/x-www-form-urlencoded"):
                _augment_schema(media.setdefault("schema", {"type": "object"}), spec, language)
    return spec


def augment_extension(extension, language="cn"):
    extension.setdefault("request_field_docs", {})[FIELD] = COPY[language][1]
    extension["public_description_md"] = replace_section(extension.get("public_description_md", ""), language)
    fields = extension.setdefault("base_request_fields", [])
    fields[:] = [x for x in fields if x.get("name") != FIELD]
    fields.append({"name": FIELD, "type": "number", "required": False, "description": COPY[language][1]})
    return extension


def augment_extensions(data):
    for path in PATHS:
        op = data.get("endpoints", {}).get(path, {}).get("post")
        if isinstance(op, dict):
            augment_extension(op)
    return data


def build_reference_video_usage_scope(repo_root: Path, output: Path):
    """Regenerate only this field and its explanation over published docs."""
    changed = []
    for language in COPY:
        path = output / "api-reference" / language / "openapi.json"
        before = json.loads(path.read_text(encoding="utf-8-sig"))
        after = augment_openapi(deepcopy(before), language)
        assert augment_openapi(deepcopy(after), language) == after
        for endpoint in before["paths"]:
            if endpoint not in PATHS:
                assert before["paths"][endpoint] == after["paths"][endpoint]
        path.write_text(json.dumps(after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        changed.append(str(path.relative_to(output)).replace("\\", "/"))
        for page in (output / "api-reference" / language).rglob("*.mdx"):
            text = page.read_text(encoding="utf-8-sig")
            if any(f" POST {endpoint}\"" in text.split("---", 2)[1] for endpoint in PATHS):
                page.write_text(replace_section(text, language).rstrip() + "\n", encoding="utf-8")
                changed.append(str(page.relative_to(output)).replace("\\", "/"))
    bundle = repo_root / "tools/newapi_docs_build/test_docs.data.js"
    raw = bundle.read_text(encoding="utf-8-sig")
    payload = json.loads(raw[raw.index("{"):raw.rfind(";")])
    for op in payload["OPS"]:
        if op.get("method") != "POST" or op.get("path") not in PATHS:
            continue
        op["description"] = replace_section(op.get("description", ""))
        augment_extension(op.setdefault("interface_extension", {}))
        fields = op.setdefault("body_params", [])
        fields[:] = [x for x in fields if x.get("name") != FIELD]
        fields.append({"name": FIELD, "type": "number", "required": False, "description": COPY["cn"][1]})
    bundle.write_text("window.TEST_DOCS_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8-sig")
    report = {"scope": "reference-video-usage", "languages": list(COPY), "files": changed,
              "unrelated_api_contracts_preserved": True}
    generated = repo_root / "tools/newapi_docs_build/.generated"
    generated.mkdir(exist_ok=True)
    (generated / "reference-video-usage-release.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
