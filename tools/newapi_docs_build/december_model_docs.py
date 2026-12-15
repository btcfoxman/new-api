"""Endpoint-specific contracts for PixVerse V7, Kling preview and MJ V8.2."""
from copy import deepcopy

PIXVERSE = ['pixverse-v7-480p','pixverse-v7','pixverse-v7-1080p','pixverse-v7-2k']
KLING_PREVIEW = ['kling-pre-4.5-480p','kling-pre-4.5-1080p']
VIDEOS = PIXVERSE + KLING_PREVIEW
VIDEO_PATHS = ['/v1/videos','/api/v3/contents/generations/tasks']
IMAGE_PATHS = ['/v1/images/generations','/v1/images/edits','/v1/responses']
PIXVERSE_DESCRIPTION = (
    'PixVerse V7 提供 480p、720p、1080p、2K 四个固定分辨率模型，输出 4～60 秒整数时长。'
    '支持 OpenAI/Sora 和 Ark，两种格式均在提交路径后追加 /{task_id} 查询。'
    '未传 mode 时，有素材使用 reference_material，无素材使用 t2v。全能参考最多 30 图、5 视频、5 音频，合计 40 份；'
    '音频参考必须同时提供图片或视频。视频和音频累计时长各为 3～30 秒。'
    '显式 i2v 仅支持一张首帧，不支持首尾两图模式。画幅支持 21:9、16:9、4:3、1:1、3:4、9:16、3:2、2:3。'
    '提示词最多 20,000 字符，可按顺序引用 Image 1、Video 1、Audio 1。'
    'input_video_seconds 仅用于预估；最终采用服务端核验的参考视频总时长。')
KLING_PREVIEW_DESCRIPTION = (
    'Kling 4.5 Preview 提供 480p 样片和 1080p 两个模型，输出 4～45 秒整数时长。'
    '支持 OpenAI/Sora 和 Ark，并通过对应 GET 任务路径查询。未传 mode 时，零图为文生、一图为首帧、两图为首尾帧；'
    '超过两图、视频参考、音频参考均拒绝。明确要求全能参考 reference_material/reference_images 也会拒绝。'
    '可显式选择 t2v、i2v、i2v_first_last。Kling 4.0 仍保持默认全能参考的既有行为。'
    '画幅支持 21:9、16:9、4:3、1:1、3:4、9:16；提示词最多 22,000 字符。')
MJ_DESCRIPTION = (
    'MJ V8.2 支持同步 POST /v1/images/generations、POST /v1/images/edits，以及异步 POST /v1/responses；'
    '异步任务使用 GET /v1/responses/{response_id} 查询。每次固定返回四张独立图片链接；未传 n 默认 4，显式非 4 拒绝。'
    '其他图片模型仍默认并固定 n=1。参考图最多 20 张，提示词最多 1,024 字符，支持 1K/2K；默认画幅 1:1。'
    'quality 支持 low、medium、high、xhigh，默认 xhigh。所有四张结果完成后才返回成功。')


def video_body(model, path):
    pix = model in PIXVERSE
    body = {'model':model,'prompt':'彩色积木在柔和光线下缓慢旋转','duration':4,'aspect_ratio':'16:9'}
    refs = {'image':['https://example.com/blocks.png']}
    if pix:
        refs.update(video=['https://example.com/motion.mp4'],audio=['https://example.com/rhythm.wav'])
        body['input_video_seconds'] = 3
    if path.endswith('/tasks'):
        body['content'] = [{'type':'text','text':body.pop('prompt')}] + [
            {'type':kind+'_url',kind+'_url':{'url':url}} for kind,urls in refs.items() for url in urls]
        body['ratio'] = body.pop('aspect_ratio')
    else:
        body['seconds'] = str(body.pop('duration'))
        body.update({kind+'_urls':urls for kind,urls in refs.items()})
    return body


def image_body(path):
    value = {'model':'mj-v8.2','prompt':'四种简洁的几何海报构图','n':4,'ratio':'1:1'}
    if path.endswith('/edits'):
        value['image_urls'] = ['https://example.com/reference.png']
    if path.endswith('/responses'):
        value['input'] = [{'role':'user','content':[{'type':'input_text','text':value.pop('prompt')}]}]
        value['tools'] = [{'type':'image_generation'}]
        value['background'] = True
    return value


def extend_extensions(data):
    for path in VIDEO_PATHS + IMAGE_PATHS:
        ext = data.get('endpoints',{}).get(path,{}).get('post')
        if ext is None:
            continue
        video = path in VIDEO_PATHS
        models = VIDEOS if video else ['mj-v8.2']
        description = ('### PixVerse V7\n\n'+PIXVERSE_DESCRIPTION+'\n\n### Kling 4.5 Preview\n\n'+KLING_PREVIEW_DESCRIPTION) if video else '### MJ V8.2\n\n'+MJ_DESCRIPTION
        ext['public_description_md'] = ext.get('public_description_md','').rstrip()+'\n\n'+description
        ext['supported_models'] = list(dict.fromkeys([*ext.get('supported_models',[]),*models]))
        for model in models:
            ext.setdefault('presets',[]).append({'key':'december_'+model.replace('.','_').replace('-','_'),
                'label':model,'description':description,'models':[model],'content_type':'application/json',
                'cases':[{'__body':video_body(model,path) if video else image_body(path)}]})
    return data


def augment_openapi(spec):
    for path in VIDEO_PATHS + IMAGE_PATHS:
        operation = spec.get('paths',{}).get(path,{}).get('post')
        if operation is None:
            continue
        video = path in VIDEO_PATHS
        models = VIDEOS if video else ['mj-v8.2']
        media = operation.setdefault('requestBody',{}).setdefault('content',{}).setdefault('application/json',{})
        original = deepcopy(media.get('schema') or {'type':'object'})
        if original.get('x-december-models'):
            original = original['anyOf'][0]
        else:
            if '$ref' in original:
                original = {'allOf':[original]}
            original.setdefault('allOf',[]).append({'not':{'properties':{'model':{'enum':models}},'required':['model']}})
        branches = [original]
        for model in models:
            props = {'model':{'type':'string','enum':[model]}, 'prompt':{'type':'string'},
                     'image_urls':{'type':'array','items':{'type':'string','format':'uri'},'maxItems':30 if model in PIXVERSE else 2 if video else 20}}
            if video:
                props.update(duration={'type':'integer','minimum':4,'maximum':60 if model in PIXVERSE else 45,'default':4},
                             mode={'type':'string','enum':['t2v','i2v','reference_material'] if model in PIXVERSE else ['t2v','i2v','i2v_first_last']},
                             seconds={'type':'string','pattern':r'^\d+$'}, aspect_ratio={'type':'string'},ratio={'type':'string'},
                             content={'type':'array','items':{'type':'object'}},
                             video_urls={'type':'array','maxItems':5 if model in PIXVERSE else 0,'items':{'type':'string','format':'uri'}},
                             audio_urls={'type':'array','maxItems':5 if model in PIXVERSE else 0,'items':{'type':'string','format':'uri'}})
                description = PIXVERSE_DESCRIPTION if model in PIXVERSE else KLING_PREVIEW_DESCRIPTION
            else:
                props.update(n={'type':'integer','enum':[4],'default':4},ratio={'type':'string','default':'1:1'},
                             resolution={'type':'string','enum':['1k','2k']},
                             quality={'type':'string','enum':['low','medium','high','xhigh'],'default':'xhigh'})
                if path.endswith('/responses'):
                    props.update(input={'oneOf':[{'type':'string'},{'type':'array','items':{'type':'object'}}]},
                                 tools={'type':'array','items':{'type':'object'}},background={'type':'boolean','default':True})
                description = MJ_DESCRIPTION
            branches.append({'type':'object','required':['model'],'properties':props,'description':description})
            media.setdefault('examples',{})['december_'+model.replace('.','_').replace('-','_')] = {
                'summary':model,'value':video_body(model,path) if video else image_body(path)}
        media['schema'] = {'anyOf':branches, 'x-december-models':True}
    return spec
