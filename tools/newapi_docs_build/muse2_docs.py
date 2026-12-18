"""Public Muse Video 2 contracts shared by the full documentation generators."""
from copy import deepcopy

MODELS = {'muse-video-2': '720p'}
PATHS = ['/v1/videos', '/api/v3/contents/generations/tasks']
DESCRIPTION = 'Muse Video 2 固定 720p，输出为 4～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。'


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
        endpoint['public_description_md'] = endpoint.get('public_description_md', '').rstrip() + '\n\n### Muse Video 2\n\n' + DESCRIPTION
        endpoint['supported_models'] = list(dict.fromkeys([*endpoint.get('supported_models', []), *MODELS]))
        for name in MODELS:
            endpoint.setdefault('presets', []).append({'key': 'muse2_' + name.replace('-', '_'),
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
        if original.get('x-muse2-models'):
            original = original['anyOf'][0]
        else:
            original = {'allOf': [original, {'not': {'properties': {'model': {'enum': list(MODELS)}}, 'required': ['model']}}]}
        branches = [original]
        for name, resolution in MODELS.items():
            flash = 'flash' in name
            properties = {'model': {'type': 'string', 'enum': [name]}, 'resolution': {'type': 'string', 'enum': [resolution]},
                'prompt': {'type': 'string', 'maxLength': 32000}, 'content': {'type': 'array', 'items': {'type': 'object'}},
                'duration': {'type': 'integer', 'minimum': 4, 'maximum': 30},
                'seconds': {'type': 'string', 'pattern': r'^(?:[4-9]|[12][0-9]|30)$'},
                'mode': {'type': 'string', 'enum': ['t2v', 'reference_images', 'reference_material', 'generate']},
                'aspect_ratio': {'type': 'string'}, 'ratio': {'type': 'string'},
                'input_video_seconds': {'type': 'number', 'minimum': 0, 'maximum': 30, 'description': '仅用于预估，结算采用服务端核验值。'}}
            for kind, maximum in [('image', 20), ('video', 5), ('audio', 5)]:
                properties[kind + '_urls'] = {'type': 'array', 'maxItems': maximum, 'items': {'type': 'string', 'format': 'uri'}}
            branches.append({'type': 'object', 'required': ['model'], 'properties': properties, 'description': DESCRIPTION})
            media.setdefault('examples', {})['muse2_' + name.replace('-', '_')] = {'summary': name, 'value': example(name, path)}
        media['schema'] = {'anyOf': branches, 'x-muse2-models': True}
    return spec
