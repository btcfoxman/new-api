"""Build only the SD 2.6 endpoint sections from a reviewed published baseline."""
from copy import deepcopy
import json
from pathlib import Path
import re
from sd26_docs import MODELS, PATHS, DESCRIPTION, augment_openapi, extend_extensions, example

TEXT={
 'cn':DESCRIPTION,
 'en':'Seedance 2.6: 720p, 1080p, 4K. Flash: 720p, 1080p. The base name selects 720p; resolution cannot override a fixed model suffix. Output: integer 4–30 seconds. With mode omitted, media are omni references; one or two images are not inferred as frames. Explicit i2v selects one first frame; i2v_first_last selects two frames, without other references. Standard: up to 30 images, 10 videos and 10 audio clips; Flash: 10 images, 5 videos and 5 audio clips. Audio-only references are supported. Each video/audio clip must be 2–30 seconds; each type totals at most 30 seconds. Suggested prompt limit: 15,000 characters. input_video_seconds is an estimate; billing uses server-verified input and output duration at the same per-second rate. Supports OpenAI/Sora and Ark.',
 'zh-tw':'Seedance 2.6：720p、1080p、4K；Flash：720p、1080p。基礎名稱為 720p，resolution 不可覆蓋固定型號。輸出為 4–30 秒整數。未傳 mode 時素材採全能參考，一或兩張圖片不會自動視為首尾幀。明確指定 i2v 使用一張首幀；i2v_first_last 使用兩張首尾幀，不可混入其他素材。普通版上限 30 圖、10 影片、10 音訊；Flash 為 10 圖、5 影片、5 音訊，支援純音訊參考。每段影片或音訊 2–30 秒，同類合計不超過 30 秒。提示詞建議上限 15,000 字元。input_video_seconds 僅為估計；按伺服器核驗的輸入與輸出時長同價計費。支援 OpenAI/Sora 和 Ark。',
 'fr':'Seedance 2.6 : 720p, 1080p, 4K ; Flash : 720p, 1080p. Le nom de base sélectionne 720p ; la résolution du modèle est fixe. Sortie entière de 4 à 30 secondes. Sans mode, les médias restent des références ; une ou deux images ne deviennent pas automatiquement des images initiale/finale. i2v accepte une image initiale ; i2v_first_last une paire, sans autres médias. Standard : 30 images, 10 vidéos, 10 audios ; Flash : 10 images, 5 vidéos, 5 audios. Référence audio seule acceptée. Chaque vidéo/audio : 2–30 secondes, total par type de 30 secondes maximum. Texte conseillé : 15 000 caractères. input_video_seconds est une estimation ; la facturation utilise les durées d’entrée et de sortie vérifiées par le serveur au même tarif par seconde. OpenAI/Sora et Ark.',
 'ja':'Seedance 2.6 は 720p・1080p・4K、Flash は 720p・1080p。基本名は 720p で、固定解像度は変更できません。出力は整数の 4～30 秒。mode 省略時は全能参照で、画像 1～2 枚を自動的に開始・終了フレームへ変換しません。i2v は開始画像 1 枚、i2v_first_last は開始・終了画像 2 枚で、他の素材は併用不可。通常版は画像 30・動画 10・音声 10、Flash は画像 10・動画 5・音声 5 まで。音声のみの参照に対応。動画・音声は各 2～30 秒、種類ごとの合計は 30 秒まで。プロンプトは 15,000 文字以内を推奨。input_video_seconds は見積もりで、サーバーが検証した入力・出力時間を同じ秒単価で精算します。OpenAI/Sora と Ark に対応。',
 'ru':'Seedance 2.6: 720p, 1080p, 4K; Flash: 720p, 1080p. Базовое имя означает 720p; разрешение модели фиксировано. Целая длительность 4–30 секунд. Без mode материалы остаются универсальными референсами; одна или две картинки не становятся ключевыми кадрами автоматически. i2v — первый кадр, i2v_first_last — первый и последний, без других материалов. Обычная версия: 30 изображений, 10 видео, 10 аудио; Flash: 10, 5, 5 соответственно. Допустим только аудиореференс. Каждый видео/аудиофайл: 2–30 секунд, сумма каждого типа до 30 секунд. Рекомендуемый предел текста: 15 000 символов. input_video_seconds — оценка; проверенные сервером входная и выходная длительности оплачиваются по одинаковой посекундной ставке. OpenAI/Sora и Ark.',
 'vi':'Seedance 2.6: 720p, 1080p, 4K; Flash: 720p, 1080p. Tên cơ bản là 720p; không thể đổi độ phân giải cố định của mẫu. Đầu ra nguyên 4–30 giây. Khi bỏ mode, tư liệu là tham chiếu đa năng; một hoặc hai ảnh không tự chuyển thành khung đầu/cuối. i2v nhận một khung đầu; i2v_first_last nhận hai khung, không kèm tư liệu khác. Bản thường: 30 ảnh, 10 video, 10 âm thanh; Flash: 10 ảnh, 5 video, 5 âm thanh. Hỗ trợ tham chiếu chỉ có âm thanh. Mỗi video/âm thanh 2–30 giây, tổng từng loại tối đa 30 giây. Khuyến nghị tối đa 15.000 ký tự. input_video_seconds chỉ là ước tính; tính phí theo thời lượng đầu vào và đầu ra do máy chủ xác minh với cùng đơn giá mỗi giây. Hỗ trợ OpenAI/Sora và Ark.',
}
START,END='{/* sd26:start */}','{/* sd26:end */}'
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
 text='### Seedance 2.6 / Flash\n\n'+TEXT[language]+'\n\n'+', '.join('`'+m+'`' for m in MODELS)
 text+='\n\n'+' · '.join('`POST '+p+'`' for p in PATHS)
 text+='\n\n`GET /v1/videos/{task_id}` · `GET /api/v3/contents/generations/tasks/{task_id}`'
 if path:
  body=example('sd-2-6-flash',path)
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
   if not key.startswith('sd26_') or language in {'cn','zh-tw'}:continue
   body=value['value']
   if 'prompt' in body:body['prompt']='Colorful blocks rotating in soft light'
   else:body['content'][0]['text']='Colorful blocks rotating in soft light'
 return result


def build_sd26_scope(repo_root:Path,output:Path):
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
   bad=example('sd-2-6-flash',path);bad['resolution']='4k';assert not v.is_valid(bad)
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
   item['presets']=[p for p in item.get('presets',[]) if not p.get('key','').startswith('sd26_')]+generated['presets']
  bundle.write_text('window.TEST_DOCS_DATA = '+json.dumps(data,ensure_ascii=False,indent=2)+';\n',encoding='utf-8-sig')
 return {'scope':'sd26','languages':list(TEXT),'files':changed,'unrelated_operations_preserved':True}
