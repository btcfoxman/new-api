"""Public Seedance 2.6 contracts shared by the full documentation generators."""
from copy import deepcopy

MODELS = {'sd-2-6': '720p', 'sd-2-6-1080p': '1080p', 'sd-2-6-4k': '4k',
          'sd-2-6-flash': '720p', 'sd-2-6-flash-1080p': '1080p'}
PATHS = ['/v1/videos', '/api/v3/contents/generations/tasks']
DESCRIPTION = (
    'Seedance 2.6 支持 720p、1080p、4K，Seedance 2.6 Flash 支持 720p、1080p；'
    '基础模型名为 720p，其他分辨率使用对应后缀，不能用 resolution 覆盖固定型号。输出时长为 4～30 秒整数。'
    '支持文生、首帧、首尾帧和全能参考。未传 mode 时，有素材使用全能参考，无素材使用文生；'
    '一张或两张普通参考图不会自动变为首尾帧。首帧和首尾帧需明确指定 mode=i2v 或 i2v_first_last。'
    '普通版最多 30 图、10 视频、10 音频，合计 50 份；Flash 最多 10 图、5 视频、5 音频，合计 20 份。'
    '支持纯音频参考，视频和音频每段 2～30 秒，同类累计不超过 30 秒。'
    '画幅支持 21:9、16:9、4:3、1:1、3:4、9:16，提示词建议不超过 15,000 字符。'
    '素材可按顺序引用 Image 1、Video 1、Audio 1。input_video_seconds 仅用于预估；'
    '结算采用服务端核验的输入视频总时长与输出时长，参考视频与输出同价。'
    '支持 OpenAI/Sora 与 Ark，提交后在对应路径追加 /{task_id} 查询状态和结果链接。')


def example(model, path):
    value = {'model': model, 'prompt': '彩色积木在柔和光线下缓慢旋转', 'duration': 4,
             'aspect_ratio': '16:9', 'resolution': MODELS[model]}
    if path.endswith('/tasks'):
        value['content'] = [{'type': 'text', 'text': value.pop('prompt')}]
        value['ratio'] = value.pop('aspect_ratio')
    else:
        value['seconds'] = str(value.pop('duration'))
    return value


def extend_extensions(data):
    for path in PATHS:
        endpoint = data.get('endpoints', {}).get(path, {}).get('post')
        if endpoint is None:
            continue
        endpoint['public_description_md'] = endpoint.get('public_description_md', '').rstrip() + '\n\n### Seedance 2.6 / Flash\n\n' + DESCRIPTION
        endpoint['supported_models'] = list(dict.fromkeys([*endpoint.get('supported_models', []), *MODELS]))
        for name in MODELS:
            endpoint.setdefault('presets', []).append({'key': 'sd26_' + name.replace('-', '_'),
                'label': name, 'description': DESCRIPTION, 'models': [name], 'content_type': 'application/json',
                'cases': [{'__body': example(name, path)}]})
    return data


def augment_openapi(spec):
    for path in PATHS:
        operation = spec.get('paths', {}).get(path, {}).get('post')
        if operation is None:
            continue
        media = operation.setdefault('requestBody', {}).setdefault('content', {}).setdefault('application/json', {})
        original = deepcopy(media.get('schema') or {'type': 'object'})
        if original.get('x-sd26-models'):
            original = original['anyOf'][0]
        else:
            original = {'allOf': [original, {'not': {'properties': {'model': {'enum': list(MODELS)}}, 'required': ['model']}}]}
        branches = [original]
        for name, resolution in MODELS.items():
            flash = 'flash' in name
            properties = {'model': {'type': 'string', 'enum': [name]}, 'resolution': {'type': 'string', 'enum': [resolution]},
                'prompt': {'type': 'string', 'maxLength': 15000}, 'content': {'type': 'array', 'items': {'type': 'object'}},
                'duration': {'type': 'integer', 'minimum': 4, 'maximum': 30},
                'seconds': {'type': 'string', 'pattern': r'^(?:[4-9]|[12][0-9]|30)$'},
                'mode': {'type': 'string', 'enum': ['t2v', 'i2v', 'i2v_first_last', 'reference_images', 'reference_material']},
                'aspect_ratio': {'type': 'string'}, 'ratio': {'type': 'string'},
                'input_video_seconds': {'type': 'number', 'minimum': 0, 'maximum': 30, 'description': '仅用于预估，结算采用服务端核验值。'}}
            for kind, maximum in [('image', 10 if flash else 30), ('video', 5 if flash else 10), ('audio', 5 if flash else 10)]:
                properties[kind + '_urls'] = {'type': 'array', 'maxItems': maximum, 'items': {'type': 'string', 'format': 'uri'}}
            branches.append({'type': 'object', 'required': ['model'], 'properties': properties, 'description': DESCRIPTION})
            media.setdefault('examples', {})['sd26_' + name.replace('-', '_')] = {'summary': name, 'value': example(name, path)}
        media['schema'] = {'anyOf': branches, 'x-sd26-models': True}
    return spec
