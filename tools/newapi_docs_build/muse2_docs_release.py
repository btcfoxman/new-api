"""Build only the Muse Video 2 endpoint sections from a reviewed published baseline."""
from copy import deepcopy
import json
from pathlib import Path
import re
from muse2_docs import MODELS, PATHS, DESCRIPTION, augment_openapi, extend_extensions, example

TEXT={'cn': 'Muse Video 2 固定 720p，输出为 4～30 秒整数。支持文本与全能参考，最多 20 图、5 视频、5 音频，共 30 份素材。参考视频每段至少 4 秒、合计不超过 30 秒。画幅支持 16:9、9:16、4:3、3:4、1:1、21:9，提示词上限 32,000 字符。未传 mode 时素材保持全能参考；不支持首尾帧、编辑或续写模式。每任务返回一个视频。input_video_seconds 仅用于预估，结算采用服务端核验的参考视频时长，与输出同价。支持 OpenAI/Sora 与 Ark 提交及对应查询端点。', 'zh-tw': 'Muse Video 2 固定 720p，輸出 4–30 秒整數。支援文字與全能參考，上限 20 圖、5 影片、5 音訊，共 30 份。每段參考影片至少 4 秒，合計不超過 30 秒。畫幅：16:9、9:16、4:3、3:4、1:1、21:9；提示詞上限 32,000 字元。不指定 mode 時保留全能參考；不支援首尾幀、編輯或續寫。每個任務輸出一個影片。input_video_seconds 僅供預估；依伺服器核驗的參考影片與輸出時長同價計費。支援 OpenAI/Sora 和 Ark 提交及查詢。', 'en': 'Muse Video 2: fixed 720p, integer output duration of 4–30 seconds. Text and multimodal reference generation; up to 20 images, 5 videos and 5 audio clips, 30 total. Each reference video must be at least 4 seconds; combined video duration must not exceed 30 seconds. Ratios: 16:9, 9:16, 4:3, 3:4, 1:1, 21:9. Prompt limit: 32,000 characters. Omitted mode keeps media as references. First/last frames, editing and extension are unsupported. One output per task. input_video_seconds is an estimate; settlement uses server-verified reference video duration at the output rate. OpenAI/Sora and Ark submission and polling are supported.', 'fr': 'Muse Video 2 : 720p fixe, sortie entière de 4 à 30 secondes. Texte et références multimodales : 20 images, 5 vidéos et 5 audios au maximum, 30 au total. Chaque vidéo de référence dure au moins 4 secondes ; total vidéo limité à 30 secondes. Formats : 16:9, 9:16, 4:3, 3:4, 1:1, 21:9. Texte : 32 000 caractères maximum. Sans mode, les médias restent des références. Images initiale/finale, édition et prolongement non pris en charge. Une vidéo par tâche. input_video_seconds est une estimation ; la durée des vidéos de référence vérifiée par le serveur est facturée au même tarif que la sortie. Création et suivi OpenAI/Sora et Ark.', 'ja': 'Muse Video 2 は 720p 固定、出力は整数の 4～30 秒です。テキストと全能参照に対応し、画像 20・動画 5・音声 5、合計 30 件まで。参照動画は各 4 秒以上、合計 30 秒以内。比率は 16:9、9:16、4:3、3:4、1:1、21:9。プロンプトは 32,000 文字以内。mode 省略時も素材は参照のままです。開始・終了フレーム、編集、延長には非対応。1 タスクにつき動画 1 件。input_video_seconds は見積もりで、サーバー検証済み参照動画時間を出力と同単価で精算します。OpenAI/Sora と Ark の作成・照会に対応。', 'ru': 'Muse Video 2: фиксированное 720p, целая длительность 4–30 секунд. Текст и мультимодальные референсы: до 20 изображений, 5 видео и 5 аудио, всего 30. Каждое референсное видео — не менее 4 секунд, общая длительность до 30 секунд. Форматы: 16:9, 9:16, 4:3, 3:4, 1:1, 21:9. Текст до 32 000 символов. Без mode материалы остаются референсами. Первый/последний кадр, редактирование и продление не поддерживаются. Один результат на задачу. input_video_seconds — оценка; проверенная сервером длительность референсного видео оплачивается по тарифу выхода. Создание и опрос через OpenAI/Sora и Ark.', 'vi': 'Muse Video 2: 720p cố định, đầu ra nguyên 4–30 giây. Hỗ trợ văn bản và tham chiếu đa phương tiện: tối đa 20 ảnh, 5 video và 5 âm thanh, tổng 30. Mỗi video tham chiếu ít nhất 4 giây; tổng thời lượng video không quá 30 giây. Tỷ lệ: 16:9, 9:16, 4:3, 3:4, 1:1, 21:9. Tối đa 32.000 ký tự. Bỏ mode vẫn giữ tư liệu làm tham chiếu. Không hỗ trợ khung đầu/cuối, chỉnh sửa hoặc nối dài. Một video mỗi tác vụ. input_video_seconds chỉ để ước tính; thời lượng video tham chiếu do máy chủ xác minh được tính cùng đơn giá đầu ra. Hỗ trợ gửi và truy vấn OpenAI/Sora và Ark.'}
START,END='{/* muse2:start */}','{/* muse2:end */}'
ESTIMATE={
 'cn':'仅用于预估，结算采用服务端核验值。',
 'zh-tw':'僅用於估計，結算採用伺服器核驗值。',
 'en':'Estimate only; settlement uses the server-verified duration.',
 'fr':'Estimation uniquement ; la facturation utilise la durée vérifiée par le serveur.',
 'ja':'見積もり専用です。精算にはサーバーが検証した時間を使用します。',
 'ru':'Только оценка; расчёт использует длительность, проверенную сервером.',
 'vi':'Chỉ dùng để ước tính; thanh toán theo thời lượng do máy chủ xác minh.',
}


def section(language,path=None):
 text='### Muse Video 2\n\n'+TEXT[language]+'\n\n'+', '.join('`'+m+'`' for m in MODELS)
 text+='\n\n'+' · '.join('`POST '+p+'`' for p in PATHS)
 text+='\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`'
 if path:
  body=example('muse-video-2',path)
  if language not in {'cn','zh-tw'}:
   if 'prompt' in body:body['prompt']='Colorful blocks rotating in soft light'
   else:body['content'][0]['text']='Colorful blocks rotating in soft light'
  text+='\n\n```json\n'+json.dumps(body,ensure_ascii=False,indent=2)+'\n```'
 return START+'\n\n'+text+'\n\n'+END


def replace(text,value):
 if START in text:return re.sub(re.escape(START)+'.*?'+re.escape(END),lambda _:value,text,flags=re.S)
 return text.rstrip()+'\n\n'+value+'\n'


def merge_spec(original,language):
 result=augment_openapi(deepcopy(original))
 for path in PATHS:
  op=result['paths'][path]['post'];op['description']=replace(op.get('description',''),section(language,path))
  media=op['requestBody']['content']['application/json']
  for branch in media['schema']['anyOf'][1:]:
   branch['description']=TEXT[language]
   branch['properties']['input_video_seconds']['description']=ESTIMATE[language]
  for key,value in media['examples'].items():
   if not key.startswith('muse2_') or language in {'cn','zh-tw'}:continue
   body=value['value']
   if 'prompt' in body:body['prompt']='Colorful blocks rotating in soft light'
   else:body['content'][0]['text']='Colorful blocks rotating in soft light'
 return result


def build_muse2_scope(repo_root:Path,output:Path):
 from jsonschema import Draft7Validator
 changed=[]
 for language in TEXT:
  target=output/'api-reference'/language/'openapi.json';original=json.loads(target.read_text(encoding='utf-8-sig'))
  result=merge_spec(original,language);assert merge_spec(result,language)==result
  for path,value in original['paths'].items():
   if path not in PATHS:assert result['paths'][path]==value
   else:
    for method,op in value.items():
     if method!='post':assert result['paths'][path][method]==op
  for path in PATHS:
   media=result['paths'][path]['post']['requestBody']['content']['application/json'];v=Draft7Validator({**media['schema'],'components':result.get('components',{})})
   for name in MODELS:v.validate(example(name,path))
   bad=example('muse-video-2',path);bad['resolution']='1080p';assert not v.is_valid(bad)
  target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');changed.append(str(target.relative_to(output)))
  for page in ['models','overview']:
   target=output/language/(page+'.mdx');target.write_text(replace(target.read_text(encoding='utf-8-sig'),section(language)),encoding='utf-8');changed.append(str(target.relative_to(output)))
  for target in (output/'api-reference'/language).rglob('*.mdx'):
   text=target.read_text(encoding='utf-8-sig');header=text.split('---',2)[1]
   path=next((p for p in PATHS if ' POST '+p+'"' in header),None)
   if path:target.write_text(replace(text,section(language,path)),encoding='utf-8');changed.append(str(target.relative_to(output)))
 bundle=repo_root/'tools/newapi_docs_build/test_docs.data.js'
 if bundle.exists():
  text=bundle.read_text(encoding='utf-8-sig');data=json.loads(text[text.index('{'):text.rfind(';')]);ext=extend_extensions({'endpoints':{p:{'post':{}} for p in PATHS}})
  for op in data['OPS']:
   path=op.get('path')
   if op.get('method')!='POST' or path not in PATHS:continue
   generated=ext['endpoints'][path]['post'];op['description']=replace(op.get('description',''),section('cn',path))
   op['supported_models']=list(dict.fromkeys([*op.get('supported_models',[]),*MODELS]))
   item=op.setdefault('interface_extension',{});item['public_description_md']=replace(item.get('public_description_md',''),section('cn',path))
   item['presets']=[p for p in item.get('presets',[]) if not p.get('key','').startswith('muse2_')]+generated['presets']
  bundle.write_text('window.TEST_DOCS_DATA = '+json.dumps(data,ensure_ascii=False,indent=2)+';\n',encoding='utf-8-sig')
 return {'scope':'muse2','languages':list(TEXT),'files':changed,'unrelated_operations_preserved':True}
