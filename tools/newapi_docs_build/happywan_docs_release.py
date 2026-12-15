"""Deterministic HappyWan-only release over an existing public docs checkout.

Reviewed translations are kept with their Chinese source. This narrow release
does not depend on the online translator or regenerate unrelated contracts.
"""
from copy import deepcopy
import json
from pathlib import Path
import re

from happywan_video_docs import HAPPYWAN_DESCRIPTION, HAPPYWAN_MODELS, happywan_body, happywan_presets, HAPPYWAN_ENDPOINTS, HAPPYWAN_QUERY_PATH

DESCRIPTIONS = {
    'cn': HAPPYWAN_DESCRIPTION,
    'zh-tw': '### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` 分別固定為 480p、720p、1080p。生成時長為 4～45 秒的整數。支援 OpenAI `/v1/videos` 和 Ark `/api/v3/contents/generations/tasks`，透過對應路徑的 `GET /{task_id}` 查詢。比例支援 21:9、16:9、4:3、1:1、3:4、9:16。多模態參考最多 50 張圖片、10 段影片、10 段音訊，共 70 份；音訊參考必須搭配圖片或影片。每段影片及音訊為 2～45 秒，各類累計不超過 45 秒。首尾幀模式不能混入其他參考素材。提示詞上限 20,000 字元，可用 `Image 1`、`Video 1`、`Audio 1` 按各類素材順序引用。',
    'en': '### HappyWan\n\n`happywan-480p`, `happywan`, and `happywan-1080p` use fixed resolutions of 480p, 720p, and 1080p respectively. Duration is an integer from 4 to 45 seconds. Use OpenAI `/v1/videos` or Ark `/api/v3/contents/generations/tasks`, then query `GET /{task_id}` under the same path. Supported ratios: 21:9, 16:9, 4:3, 1:1, 3:4, 9:16. Multimodal reference mode accepts up to 50 images, 10 videos, and 10 audio clips, 70 assets in total. Audio references require an image or video. Each video or audio clip must be 2–45 seconds; total video duration and total audio duration must each be at most 45 seconds. First/last frame mode cannot be mixed with other reference assets. Prompts allow 20,000 characters. Refer to assets in input order with `Image 1`, `Video 1`, and `Audio 1`.',
    'fr': '### HappyWan\n\n`happywan-480p`, `happywan` et `happywan-1080p` utilisent respectivement les résolutions fixes 480p, 720p et 1080p. La durée est un entier de 4 à 45 secondes. Utilisez OpenAI `/v1/videos` ou Ark `/api/v3/contents/generations/tasks`, puis `GET /{task_id}` sous le même chemin. Formats : 21:9, 16:9, 4:3, 1:1, 3:4, 9:16. Le mode de référence multimodale accepte jusqu’à 50 images, 10 vidéos et 10 extraits audio, soit 70 éléments. Les références audio nécessitent une image ou une vidéo. Chaque extrait vidéo ou audio doit durer de 2 à 45 secondes ; la durée cumulée de chaque catégorie ne doit pas dépasser 45 secondes. Le mode première/dernière image ne se combine pas avec les autres références. Les instructions sont limitées à 20 000 caractères. Référencez les éléments dans leur ordre avec `Image 1`, `Video 1` et `Audio 1`.',
    'ja': '### HappyWan\n\n`happywan-480p`、`happywan`、`happywan-1080p` の解像度は、それぞれ 480p、720p、1080p に固定されています。生成時間は 4～45 秒の整数です。OpenAI `/v1/videos` または Ark `/api/v3/contents/generations/tasks` で送信し、同じパスの `GET /{task_id}` で確認します。対応比率：21:9、16:9、4:3、1:1、3:4、9:16。マルチモーダル参照は画像 50 枚、動画 10 本、音声 10 本、合計 70 素材までです。音声参照には画像または動画が必要です。動画・音声は各 2～45 秒で、それぞれの合計も 45 秒以内にしてください。最初と最後のフレームを指定するモードでは、他の参照素材を併用できません。プロンプトは 20,000 文字までです。入力順に `Image 1`、`Video 1`、`Audio 1` で素材を参照できます。',
    'ru': '### HappyWan\n\nМодели `happywan-480p`, `happywan` и `happywan-1080p` используют фиксированное разрешение 480p, 720p и 1080p соответственно. Длительность — целое число от 4 до 45 секунд. Отправляйте запрос через OpenAI `/v1/videos` или Ark `/api/v3/contents/generations/tasks`, затем проверяйте результат через `GET /{task_id}` по тому же пути. Соотношения сторон: 21:9, 16:9, 4:3, 1:1, 3:4, 9:16. Мультимодальный режим принимает до 50 изображений, 10 видео и 10 аудиофрагментов, всего 70 материалов. Для аудиореференса также требуется изображение или видео. Каждый видео- или аудиофрагмент должен длиться 2–45 секунд; суммарная длительность каждой категории — не более 45 секунд. Режим первого и последнего кадра нельзя совмещать с другими референсами. Максимальная длина запроса — 20 000 символов. Ссылайтесь на материалы в порядке ввода: `Image 1`, `Video 1`, `Audio 1`.',
    'vi': '### HappyWan\n\n`happywan-480p`, `happywan` và `happywan-1080p` lần lượt có độ phân giải cố định 480p, 720p và 1080p. Thời lượng là số nguyên từ 4 đến 45 giây. Gửi qua OpenAI `/v1/videos` hoặc Ark `/api/v3/contents/generations/tasks`, rồi truy vấn `GET /{task_id}` dưới cùng đường dẫn. Tỷ lệ hỗ trợ: 21:9, 16:9, 4:3, 1:1, 3:4, 9:16. Chế độ tham chiếu đa phương thức nhận tối đa 50 ảnh, 10 video và 10 đoạn âm thanh, tổng cộng 70 tư liệu. Tham chiếu âm thanh phải đi kèm ảnh hoặc video. Mỗi đoạn video hoặc âm thanh dài 2–45 giây; tổng thời lượng của từng loại không vượt quá 45 giây. Không kết hợp chế độ khung hình đầu/cuối với các tư liệu tham chiếu khác. Lời nhắc tối đa 20.000 ký tự. Dùng `Image 1`, `Video 1` và `Audio 1` để tham chiếu theo thứ tự đầu vào.',
}


NATIVE_NOTES = {
    "cn": "HappyHorse / Wan 官方格式也支持以上三个 HappyWan 模型：使用 `POST /api/v1/services/aigc/video-generation/video-synthesis` 创建，通过 `GET /api/v1/tasks/{task_id}` 查询；提示词和参考素材放在 `input.prompt`、`input.media`，输出参数放在 `parameters`。顶层 `input_video_seconds` 只估算预扣，实扣按可信参考视频总时长结算。",
    "zh-tw": "HappyHorse / Wan 官方格式亦支援以上三個 HappyWan 模型：以 `POST /api/v1/services/aigc/video-generation/video-synthesis` 建立，再用 `GET /api/v1/tasks/{task_id}` 查詢；提示詞與素材放在 `input.prompt`、`input.media`，輸出參數放在 `parameters`。頂層 `input_video_seconds` 僅估算預扣，實扣依可信參考影片總時長結算。",
    "en": "All three HappyWan models also support the HappyHorse / Wan format: create with `POST /api/v1/services/aigc/video-generation/video-synthesis` and poll `GET /api/v1/tasks/{task_id}`. Put the prompt and references in `input.prompt` and `input.media`, and output settings in `parameters`. Top-level `input_video_seconds` estimates the reservation only; settlement uses trusted reference-video duration.",
    "fr": "Les trois modèles HappyWan acceptent aussi le format HappyHorse / Wan : création par `POST /api/v1/services/aigc/video-generation/video-synthesis`, puis suivi par `GET /api/v1/tasks/{task_id}`. Placez le texte et les références dans `input.prompt` et `input.media`, et les réglages de sortie dans `parameters`. Le champ racine `input_video_seconds` estime uniquement la réservation ; la durée fiable détermine le règlement.",
    "ja": "3 種類の HappyWan は HappyHorse / Wan 形式にも対応します。`POST /api/v1/services/aigc/video-generation/video-synthesis` で作成し、`GET /api/v1/tasks/{task_id}` で確認します。プロンプトと素材は `input.prompt`、`input.media`、出力設定は `parameters` に指定します。最上位の `input_video_seconds` は仮計算専用で、確定請求は信頼できる参照動画時間に基づきます。",
    "ru": "Все три модели HappyWan также поддерживают формат HappyHorse / Wan: создание через `POST /api/v1/services/aigc/video-generation/video-synthesis`, проверка через `GET /api/v1/tasks/{task_id}`. Текст и материалы задаются в `input.prompt` и `input.media`, параметры результата — в `parameters`. Поле верхнего уровня `input_video_seconds` служит только для предварительного списания; окончательная сумма определяется доверенной длительностью.",
    "vi": "Cả ba mô hình HappyWan cũng hỗ trợ định dạng HappyHorse / Wan: tạo bằng `POST /api/v1/services/aigc/video-generation/video-synthesis`, kiểm tra bằng `GET /api/v1/tasks/{task_id}`. Đặt lời nhắc và tư liệu trong `input.prompt`, `input.media`; cấu hình đầu ra trong `parameters`. Trường cấp cao nhất `input_video_seconds` chỉ ước tính khoản giữ trước; quyết toán dùng thời lượng video tham chiếu đáng tin cậy.",
}


def section(language, protocol=None):
    text = DESCRIPTIONS[language] + '\n\n' + NATIVE_NOTES[language]
    if protocol:
        body = happywan_body(protocol, 'happywan-480p')
        if language not in {'cn', 'zh-tw'}:
            prompt = 'Animate the shapes in Image 1 using the motion in Video 1 and rhythm in Audio 1.'
            if protocol == 'seedance':
                body['content'][0]['text'] = prompt
            elif protocol == 'dashscope':
                body['input']['prompt'] = prompt
            else:
                body['prompt'] = prompt
        text += '\n\n```json\n' + json.dumps(body, ensure_ascii=False, indent=2) + '\n```'
    return text


def replace_section(text, value):
    pattern = r'(?ms)^### HappyWan[^\n]*\n.*?(?=^### |\Z)'
    if re.search(pattern, text):
        return re.sub(pattern, lambda _: value.rstrip() + '\n\n', text)
    return text.rstrip() + '\n\n' + value.rstrip() + '\n\n'


def merge_spec(published, generated, language):
    result = deepcopy(published)
    for path, protocol in HAPPYWAN_ENDPOINTS.items():
        target = result['paths'][path]['post']
        target['description'] = replace_section(target.get('description', ''), section(language, protocol))
        media = target['requestBody']['content']['application/json']
        schema = media['schema']
        branches = [b for b in schema.get('anyOf', [schema]) if not b.get('x-kling-4-request')]
        assert len(branches) == 1
        model = branches[0].setdefault('properties', {}).setdefault('model', {'type': 'string'})
        if isinstance(model.get('enum'), list):
            model['enum'] = list(dict.fromkeys([*model['enum'], *HAPPYWAN_MODELS]))
        source = generated['paths'][path]['post']['requestBody']['content']['application/json']
        media['examples'] = {k: v for k, v in media.get('examples', {}).items() if not k.startswith('happywan_')}
        for key, value in source.get('examples', {}).items():
            if key.startswith('happywan_'):
                example = deepcopy(value)
                if language not in {'cn', 'zh-tw'}:
                    example['summary'] = str(example.get('value', {}).get('model', 'HappyWan'))
                    example.pop('description', None)
                    body = example.get('value', {})
                    prompt = 'Animate the supplied shapes with gentle motion and a soft rhythm.'
                    if 'prompt' in body:
                        body['prompt'] = prompt
                    elif body.get('content'):
                        body['content'][0]['text'] = prompt
                    elif body.get('input'):
                        body['input']['prompt'] = prompt
                media.setdefault('examples', {})[key] = example
    query = result['paths'][HAPPYWAN_QUERY_PATH]['get']
    query['description'] = replace_section(query.get('description', ''), section(language))
    for path in published['paths']:
        if path not in {*HAPPYWAN_ENDPOINTS, HAPPYWAN_QUERY_PATH}:
            assert published['paths'][path] == result['paths'][path]
    return result


def build_happywan_scope(repo_root: Path, output: Path):
    from export_public_openapi import export_public_openapi
    from gen_interface_extensions import generate_interface_extensions
    from jsonschema import Draft7Validator
    from common import find_public_pricing_rule_text
    generated_dir = repo_root / 'tools/newapi_docs_build/.generated'
    generated_dir.mkdir(exist_ok=True)
    extensions = generate_interface_extensions(repo_root)
    extension_path = generated_dir / 'happywan-interface-extensions.json'
    extension_path.write_text(json.dumps(extensions, ensure_ascii=False, indent=2), encoding='utf-8')
    generated = export_public_openapi(source=repo_root/'new-api/docs/openapi/relay.json',
        output=generated_dir/'happywan-openapi.json', title='Public API', version='1.0.0',
        server_url='https://api.aiid.edu.kg', interface_extensions_path=extension_path)
    changed = []
    for language in DESCRIPTIONS:
        path = output / 'api-reference' / language / 'openapi.json'
        published = json.loads(path.read_text(encoding='utf-8-sig'))
        result = merge_spec(published, generated, language)
        assert merge_spec(result, generated, language) == result
        for endpoint, protocol in HAPPYWAN_ENDPOINTS.items():
            op = result['paths'][endpoint]['post']
            validator = Draft7Validator(op['requestBody']['content']['application/json']['schema'])
            for model in HAPPYWAN_MODELS:
                validator.validate(happywan_body(protocol, model))
            assert all(m in json.dumps(op) for m in HAPPYWAN_MODELS)
            assert not find_public_pricing_rule_text(section(language))
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        changed.append(str(path.relative_to(output)))
        for page in ['models.mdx', 'overview.mdx']:
            path = output / language / page
            before = path.read_text(encoding='utf-8-sig')
            text = section(language) + '\n\n' + '\n'.join(
                '- `' + model + '` — `' + resolution + '`; `/v1/videos`, `/api/v3/contents/generations/tasks`'
                for model, resolution in zip(HAPPYWAN_MODELS, ['480p', '720p', '1080p']))
            after = replace_section(before, text)
            assert replace_section(after, text) == after
            path.write_text(after.rstrip() + '\n', encoding='utf-8')
            changed.append(str(path.relative_to(output)))
        for path in (output / "api-reference" / language).rglob("*.mdx"):
            before = path.read_text(encoding="utf-8-sig")
            frontmatter = before.split("---", 2)[1]
            protocol = next((value for endpoint, value in HAPPYWAN_ENDPOINTS.items()
                             if f' POST {endpoint}"' in frontmatter), None)
            is_query = f' GET {HAPPYWAN_QUERY_PATH}"' in frontmatter
            if protocol or is_query:
                after = replace_section(before, section(language, protocol)).rstrip() + "\n"
                path.write_text(after, encoding="utf-8")
                changed.append(str(path.relative_to(output)))
    # Update only HappyWan-capable operations in the interactive bundle.
    bundle = repo_root / 'tools/newapi_docs_build/test_docs.data.js'
    raw = bundle.read_text(encoding='utf-8-sig')
    payload = json.loads(raw[raw.index('{'):raw.rfind(';')])
    for op in payload['OPS']:
        is_query = op.get('method') == 'GET' and op.get('path') == HAPPYWAN_QUERY_PATH
        protocol = HAPPYWAN_ENDPOINTS.get(op.get('path')) if op.get('method') == 'POST' else None
        if not protocol and not is_query:
            continue
        op['description'] = replace_section(op.get('description', ''), section('cn', protocol))
        op['supported_models'] = list(dict.fromkeys([*op.get('supported_models', []), *HAPPYWAN_MODELS]))
        extension = op.setdefault('interface_extension', {})
        extension['public_description_md'] = replace_section(extension.get('public_description_md', ''), section('cn', protocol))
        if protocol:
            extension['presets'] = [x for x in extension.get('presets', []) if not x.get('key', '').startswith('happywan_')] + happywan_presets(protocol)
        if protocol == 'dashscope':
            fields = deepcopy(extensions['endpoints'][op['path']]['post']['base_request_fields'])
            extension['base_request_fields'] = fields
            descriptions = {field['name']: field['description'] for field in fields}
            for field in op.get('body_params', []):
                if field.get('name') in descriptions:
                    field['description'] = descriptions[field['name']]
            assert any(field.get('name') == 'model' and 'HappyWan' in field.get('description', '')
                       for field in op.get('body_params', []))

    bundle.write_text('window.TEST_DOCS_DATA = ' + json.dumps(payload, ensure_ascii=False, indent=2) + ';\n', encoding='utf-8-sig')
    report = {'scope': 'happywan', 'languages': list(DESCRIPTIONS), 'files': changed, 'unrelated_api_contracts_preserved': True}
    (generated_dir/'happywan-release.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report
