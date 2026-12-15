"""Deterministic, endpoint-scoped December release from the public docs baseline."""
from copy import deepcopy
import json
from pathlib import Path
import re

from december_model_docs import (PIXVERSE, KLING_PREVIEW, VIDEOS, VIDEO_PATHS, IMAGE_PATHS,
    PIXVERSE_DESCRIPTION, KLING_PREVIEW_DESCRIPTION, MJ_DESCRIPTION,
    augment_openapi, extend_extensions, video_body, image_body)
from kling_preview_docs import PATHS as NATIVE_PREVIEW_PATHS, extend_native_paths, publish_preview_pages

# Reviewed translations: no online translation or changes to unrelated pages.
TEXT = {
 'cn': [PIXVERSE_DESCRIPTION, KLING_PREVIEW_DESCRIPTION, MJ_DESCRIPTION],
 'zh-tw': [
  '固定解析度為 480p、720p、1080p、2K；輸出 4–60 秒整數時長。未傳 mode 時，無素材為 t2v，有素材為 reference_material。最多 30 張圖片、5 段影片、5 段音訊；音訊需搭配圖片或影片。影片與音訊的累計時長各為 3–30 秒。i2v 僅限一張首幀，不支援首尾雙圖。提示詞上限 20,000 字元。input_video_seconds 僅供預估，最終使用伺服器核驗的參考影片總時長。',
  '480p 樣片與 1080p；輸出 4–45 秒整數時長。未傳 mode 時：零圖文生、一圖首幀、兩圖首尾幀。超過兩圖、影片、音訊或明確要求全能參考皆拒絕。可用 t2v、i2v、i2v_first_last。Kling 4.0 仍預設全能參考。提示詞上限 22,000 字元。',
  '每次固定四張獨立圖片；未傳 n 預設 4，明確傳非 4 則拒絕。其他圖片模型仍固定 n=1。最多 20 張參考圖、1,024 字元提示詞；支援 1K/2K，預設比例 1:1。quality：low、medium、high、xhigh，預設 xhigh。四張結果全部完成才回傳成功。'],
 'en': [
  'Fixed resolutions: 480p, 720p, 1080p and 2K. Integer output duration: 4–60 seconds. Omitted mode selects t2v without references and reference_material with references. Maximum: 30 images, 5 videos and 5 audio clips. Audio requires an image or video. Aggregate video duration and aggregate audio duration must each be 3–30 seconds when supplied. Explicit i2v accepts one first frame; first/last pairs are unsupported. Prompt limit: 20,000 characters. input_video_seconds is an estimate; final usage uses server-verified reference-video duration.',
  '480p preview or 1080p; integer output duration: 4–45 seconds. With mode omitted: zero images means text-to-video, one means first frame, two means first/last frames. More than two images, video/audio references and explicit omni reference requests are rejected. Modes: t2v, i2v, i2v_first_last. Kling 4.0 retains its default omni reference behavior. Prompt limit: 22,000 characters.',
  'Exactly four independent images per request. Omitted n defaults to 4; any explicit value other than 4 is rejected. Other image models remain fixed at n=1. Up to 20 reference images and 1,024 prompt characters; 1K/2K output, default ratio 1:1. quality: low, medium, high, xhigh; default xhigh. Success is returned only after all four images are ready.'],
 'fr': [
  'Résolutions fixes : 480p, 720p, 1080p et 2K. Durée entière de 4 à 60 secondes. Sans mode explicite : t2v sans référence, reference_material avec références. Maximum : 30 images, 5 vidéos et 5 extraits audio. Un audio nécessite une image ou une vidéo. La durée cumulée de chaque catégorie vidéo/audio fournie doit être de 3 à 30 secondes. i2v accepte une seule première image ; les paires première/dernière sont refusées. Texte : 20 000 caractères. input_video_seconds est une estimation ; la durée des références est vérifiée par le serveur.',
  'Aperçu 480p ou 1080p ; durée entière de 4 à 45 secondes. Sans mode : zéro image produit une vidéo à partir du texte, une image définit la première, deux définissent la première et la dernière. Plus de deux images, les références vidéo/audio et le mode omnidirectionnel explicite sont refusés. Modes : t2v, i2v, i2v_first_last. Kling 4.0 conserve son mode de référence par défaut. Texte : 22 000 caractères.',
  'Exactement quatre images indépendantes par requête. n vaut 4 par défaut ; toute autre valeur explicite est refusée. Les autres modèles restent à n=1. Jusqu’à 20 images de référence et 1 024 caractères ; sortie 1K/2K, format par défaut 1:1. quality : low, medium, high, xhigh ; défaut xhigh. Le succès exige les quatre résultats.'],
 'ja': [
  '固定解像度は 480p、720p、1080p、2K。出力は整数の 4～60 秒。mode 省略時は、参照なしで t2v、参照ありで reference_material。画像 30 枚、動画 5 本、音声 5 本まで。音声には画像または動画が必要です。指定した動画と音声の合計時間は各種類 3～30 秒。i2v は最初の画像 1 枚のみで、最初と最後の 2 枚には非対応。プロンプトは 20,000 文字まで。input_video_seconds は推定値で、最終使用量にはサーバーが検証した参照動画時間を使います。',
  '480p プレビューまたは 1080p。整数の 4～45 秒。mode 省略時、画像 0 枚はテキスト生成、1 枚は最初のフレーム、2 枚は最初と最後のフレーム。3 枚以上、動画・音声参照、全能参照の明示指定は拒否します。モード：t2v、i2v、i2v_first_last。Kling 4.0 の既定の全能参照は変わりません。プロンプトは 22,000 文字まで。',
  '1 回につき独立した画像を必ず 4 枚返します。n 省略時は 4、4 以外の明示指定は拒否。他の画像モデルは n=1 のままです。参照画像 20 枚、プロンプト 1,024 文字まで。1K/2K、既定の比率は 1:1。quality は low、medium、high、xhigh、既定は xhigh。4 枚すべての完了後に成功を返します。'],
 'ru': [
  'Фиксированные разрешения: 480p, 720p, 1080p и 2K. Целая длительность: 4–60 секунд. Без mode: t2v без материалов, reference_material с материалами. Максимум 30 изображений, 5 видео и 5 аудио. Аудио требует изображения или видео. Суммарная длительность каждой указанной категории видео/аудио — 3–30 секунд. i2v принимает только первый кадр; пара первого и последнего не поддерживается. Запрос до 20 000 символов. input_video_seconds — оценка; итоговая длительность референсов проверяется сервером.',
  'Предпросмотр 480p или 1080p; целая длительность 4–45 секунд. Без mode: ноль изображений — генерация по тексту, одно — первый кадр, два — первый и последний. Более двух изображений, видео/аудио и явный универсальный режим отклоняются. Режимы: t2v, i2v, i2v_first_last. Kling 4.0 сохраняет универсальный режим по умолчанию. Запрос до 22 000 символов.',
  'Ровно четыре отдельных изображения за запрос. Без n используется 4; любое другое явно заданное значение отклоняется. У остальных моделей остаётся n=1. До 20 референсов и 1 024 символов; 1K/2K, формат по умолчанию 1:1. quality: low, medium, high, xhigh; по умолчанию xhigh. Успех возвращается после готовности всех четырёх изображений.'],
 'vi': [
  'Độ phân giải cố định: 480p, 720p, 1080p và 2K. Thời lượng nguyên 4–60 giây. Không truyền mode: t2v nếu không có tư liệu, reference_material nếu có. Tối đa 30 ảnh, 5 video, 5 âm thanh. Âm thanh cần kèm ảnh hoặc video. Tổng thời lượng của từng loại video/âm thanh được cung cấp phải từ 3–30 giây. i2v chỉ nhận một khung đầu, không nhận cặp đầu/cuối. Tối đa 20.000 ký tự. input_video_seconds chỉ ước tính; thời lượng tham chiếu cuối cùng do máy chủ xác minh.',
  'Bản xem trước 480p hoặc 1080p; thời lượng nguyên 4–45 giây. Không truyền mode: không ảnh là văn bản, một ảnh là khung đầu, hai ảnh là khung đầu/cuối. Từ ba ảnh, tham chiếu video/âm thanh và yêu cầu tham chiếu toàn năng đều bị từ chối. Chế độ: t2v, i2v, i2v_first_last. Kling 4.0 giữ chế độ tham chiếu toàn năng mặc định. Tối đa 22.000 ký tự.',
  'Mỗi yêu cầu trả đúng bốn ảnh độc lập. Không truyền n thì mặc định 4; giá trị tường minh khác 4 bị từ chối. Các mô hình ảnh khác vẫn cố định n=1. Tối đa 20 ảnh tham chiếu, 1.024 ký tự; 1K/2K, tỷ lệ mặc định 1:1. quality: low, medium, high, xhigh; mặc định xhigh. Chỉ trả thành công khi đủ cả bốn ảnh.'],
}
HEADINGS = ['PixVerse V7', 'Kling 4.5 Preview', 'MJ V8.2']
START, END = '{/* december-models:start */}', '{/* december-models:end */}'


def section(language, path=None):
    indexes = [0, 1] if path in VIDEO_PATHS else [2] if path in IMAGE_PATHS else [0, 1, 2]
    parts = []
    for i in indexes:
        models = PIXVERSE if i == 0 else KLING_PREVIEW if i == 1 else ['mj-v8.2']
        paths = VIDEO_PATHS + NATIVE_PREVIEW_PATHS if i == 1 else VIDEO_PATHS if i == 0 else IMAGE_PATHS
        text = '### ' + HEADINGS[i] + '\n\n' + TEXT[language][i]
        text += '\n\n' + ', '.join('`' + m + '`' for m in models)
        text += '\n\n' + ' · '.join('`POST ' + p + '`' for p in paths)
        text += '\n\n' + ('`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`' if i < 2 else '`GET /v1/responses/{response_id}`')
        if i < 2:
            text += '\n\n`21:9` · `16:9` · `4:3` · `1:1` · `3:4` · `9:16`' + (' · `3:2` · `2:3`' if i == 0 else '')
        if path:
            body = video_body(models[0], path) if i < 2 else image_body(path)
            if language not in {'cn', 'zh-tw'}:
                if 'prompt' in body: body['prompt'] = 'Colorful shapes in soft studio lighting'
                elif body.get('content'): body['content'][0]['text'] = 'Colorful shapes in soft studio lighting'
                elif body.get('input'): body['input'][0]['content'][0]['text'] = 'Four geometric poster compositions'
            text += '\n\n```json\n' + json.dumps(body, ensure_ascii=False, indent=2) + '\n```'
        parts.append(text)
    return START + '\n\n' + '\n\n'.join(parts) + '\n\n' + END


def replace_section(text, value):
    pattern = re.escape(START) + r'.*?' + re.escape(END)
    if START in text:
        return re.sub(pattern, lambda _: value, text, flags=re.S)
    return text.rstrip() + '\n\n' + value + '\n'


def merge_spec(published, language):
    result = augment_openapi(deepcopy(published))
    for path in VIDEO_PATHS + IMAGE_PATHS:
        op = result['paths'][path]['post']
        op['description'] = replace_section(op.get('description', ''), section(language, path))
        media = op['requestBody']['content']['application/json']
        for branch in media['schema']['anyOf'][1:]:
            name = branch['properties']['model']['enum'][0]
            branch['description'] = TEXT[language][0 if name in PIXVERSE else 1 if name in KLING_PREVIEW else 2]
        if language not in {'cn', 'zh-tw'}:
            for key, example in media.get('examples', {}).items():
                if not key.startswith('december_'): continue
                body = example['value']
                if 'prompt' in body: body['prompt'] = 'Colorful shapes in soft studio lighting'
                elif body.get('content'): body['content'][0]['text'] = 'Colorful shapes in soft studio lighting'
                elif body.get('input'): body['input'][0]['content'][0]['text'] = 'Four geometric poster compositions'
    return {**result, 'paths':extend_native_paths(result['paths'],language)}


def build_december_scope(repo_root: Path, output: Path):
    from jsonschema import Draft7Validator
    changed = []
    specs = {}
    for language in TEXT:
        target = output / 'api-reference' / language / 'openapi.json'
        original = json.loads(target.read_text(encoding='utf-8-sig'))
        result = merge_spec(original, language)
        assert merge_spec(result, language) == result
        for path, value in original['paths'].items():
            if path not in VIDEO_PATHS + IMAGE_PATHS + NATIVE_PREVIEW_PATHS + ['/tasks']:
                assert result['paths'][path] == value
            elif path in VIDEO_PATHS + IMAGE_PATHS:
                for method, operation in value.items():
                    if method != 'post': assert result['paths'][path][method] == operation
            elif path == '/tasks':
                before_query=deepcopy(value);after_query=deepcopy(result['paths'][path])
                before_query['get'].pop('description',None);after_query['get'].pop('description',None)
                assert before_query==after_query
        for path in VIDEO_PATHS + IMAGE_PATHS:
            media = result['paths'][path]['post']['requestBody']['content']['application/json']
            validator = Draft7Validator({**media['schema'], 'components':result.get('components', {})})
            for key, example in media['examples'].items():
                if key.startswith('december_'): validator.validate(example['value'])
            if path in IMAGE_PATHS:
                invalid = image_body(path); invalid['n'] = 1
                assert not validator.is_valid(invalid)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        specs[language] = result
        changed.append(str(target.relative_to(output)))
        for page in ['models.mdx', 'overview.mdx']:
            target = output / language / page
            original_text = target.read_text(encoding='utf-8-sig')
            target.write_text(replace_section(original_text, section(language)), encoding='utf-8')
            changed.append(str(target.relative_to(output)))
        for target in (output / 'api-reference' / language).rglob('*.mdx'):
            original_text = target.read_text(encoding='utf-8-sig')
            frontmatter = original_text.split('---', 2)[1]
            endpoint = next((p for p in VIDEO_PATHS + IMAGE_PATHS if f' POST {p}"' in frontmatter), None)
            if endpoint:
                target.write_text(replace_section(original_text, section(language, endpoint)), encoding='utf-8')
                changed.append(str(target.relative_to(output)))
    changed.extend(publish_preview_pages(output,specs))
    bundle = repo_root / 'tools/newapi_docs_build/test_docs.data.js'
    if bundle.exists():
        raw = bundle.read_text(encoding='utf-8-sig')
        payload = json.loads(raw[raw.index('{'):raw.rfind(';')])
        extensions = extend_extensions({'endpoints':{p:{'post':{}} for p in VIDEO_PATHS+IMAGE_PATHS}})
        for op in payload['OPS']:
            path = op.get('path')
            if op.get('method') != 'POST' or path not in extensions['endpoints']: continue
            generated = extensions['endpoints'][path]['post']
            op['description'] = replace_section(op.get('description', ''), section('cn', path))
            op['supported_models'] = list(dict.fromkeys([*op.get('supported_models', []), *generated['supported_models']]))
            ext = op.setdefault('interface_extension', {})
            ext['public_description_md'] = replace_section(ext.get('public_description_md', ''), section('cn', path))
            ext['presets'] = [p for p in ext.get('presets', []) if not p.get('key', '').startswith('december_')] + generated['presets']
        from kling_native_docs import native_extensions
        native = native_extensions()
        payload['OPS'] = [op for op in payload['OPS'] if op.get('path') not in NATIVE_PREVIEW_PATHS]
        for path in NATIVE_PREVIEW_PATHS:
            op = deepcopy(next(op for op in payload['OPS'] if op['path']==path.replace('kling-pre-4.5','kling-4.0')))
            extension=native[path]['post']
            op.update(id='POST '+path,path=path,summary=extension['title'],description=extension['description'],
                supported_models=extension['supported_models'],interface_extension=extension,
                default_cases=extension['presets'][0]['cases'])
            payload['OPS'].append(op)
        for op in payload['OPS']:
            if op.get('path')=='/tasks':
                op.update(description=native['/tasks']['get']['description'],supported_models=native['/tasks']['get']['supported_models'])
                op['interface_extension'].update(native['/tasks']['get'])
        bundle.write_text('window.TEST_DOCS_DATA = ' + json.dumps(payload, ensure_ascii=False, indent=2) + ';\n', encoding='utf-8-sig')
    return {'scope':'december','languages':list(TEXT),'files':changed,'unrelated_operations_preserved':True}
