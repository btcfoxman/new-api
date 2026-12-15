"""Kling 4.5 native endpoints, shared by full and scoped documentation builds."""
from copy import deepcopy
import json

PATHS = ['/text-to-video/kling-pre-4.5', '/image-to-video/kling-pre-4.5']
MODELS = ['kling-pre-4.5-480p', 'kling-pre-4.5-1080p']
COPY = {
 'cn': ['Kling 4.5 Preview 文生视频', 'Kling 4.5 Preview 首尾帧视频', '使用 Bearer API Key；无需 model。settings.resolution 支持 480p 样片或 1080p，默认 1080p；settings.duration 为 4–45 秒整数，默认 10。文生传顶层 prompt；图生传 contents 中的 prompt、first_frame，可加一张 last_frame，各帧最多一张。图生不接受 settings.aspect_ratio，画幅沿首帧。拒绝全能参考、额外图片、视频及音频。文生画幅可用 21:9、16:9、9:16、1:1。options 可省略或为空；不支持回调、自定义任务ID或开启水印。使用返回的 data.id 查询 GET /tasks?task_ids=任务ID，结果位于 data[].outputs[].url。查询支持同一用户的 Kling 4.0 和 4.5 Preview 任务。'],
 'zh-tw': ['Kling 4.5 Preview 文生影片', 'Kling 4.5 Preview 首尾幀影片', '使用 Bearer API Key；不需 model。settings.resolution 支援 480p 樣片或 1080p，預設 1080p；settings.duration 為 4–45 秒整數，預設 10。文生傳頂層 prompt；圖生傳 contents 的 prompt、first_frame，可加一張 last_frame，各幀最多一張。圖生不接受 settings.aspect_ratio，畫幅沿首幀。拒絕全能參考、額外圖片、影片及音訊。文生比例：21:9、16:9、9:16、1:1。options 可省略或為空；不支援回呼、自訂任務ID或開啟浮水印。以 data.id 查詢 GET /tasks?task_ids=任務ID，結果為 data[].outputs[].url。查詢支援同一使用者的 Kling 4.0 與 4.5 Preview 任務。'],
 'en': ['Kling 4.5 Preview Text to Video', 'Kling 4.5 Preview First and Last Frames', 'Use a Bearer API key; omit model. settings.resolution accepts 480p preview or 1080p (default). settings.duration is an integer from 4 to 45 seconds, default 10. Text requests use top-level prompt. Image requests use contents with prompt, one first_frame and optionally one last_frame. Image requests reject settings.aspect_ratio and follow the first frame. Omni references, extra images, video and audio are rejected. Text aspect ratios: 21:9, 16:9, 9:16, 1:1. Omit options or use an empty object; callbacks, custom task IDs and enabled watermarks are unsupported. Query data.id through GET /tasks?task_ids=ID; results are in data[].outputs[].url. Queries support the same user’s Kling 4.0 and 4.5 Preview tasks.'],
 'fr': ['Kling 4.5 Preview Texte vers vidéo', 'Kling 4.5 Preview Première et dernière images', 'Authentification Bearer, sans model. settings.resolution : 480p ou 1080p (défaut). settings.duration : entier de 4 à 45 secondes, défaut 10. Texte : prompt à la racine. Image : contents avec prompt, un first_frame et éventuellement un last_frame. Le format suit la première image ; settings.aspect_ratio est refusé. Références universelles, images supplémentaires, vidéo et audio refusés. Formats texte : 21:9, 16:9, 9:16, 1:1. options vide ou omis ; callbacks, identifiants personnalisés et filigrane activé non pris en charge. Interroger data.id via GET /tasks?task_ids=ID ; résultat dans data[].outputs[].url. La requête accepte les tâches Kling 4.0 et 4.5 Preview du même utilisateur.'],
 'ja': ['Kling 4.5 Preview テキスト動画', 'Kling 4.5 Preview 最初と最後のフレーム', 'Bearer API キーを使用し、model は省略します。settings.resolution は 480p または 1080p（既定）。settings.duration は整数の 4～45 秒、既定 10 秒。テキストはトップレベルの prompt。画像は contents に prompt と first_frame を指定し、last_frame を 1 枚追加できます。各フレームは最大 1 枚。画像では settings.aspect_ratio を拒否し、最初のフレームに従います。全能参照、追加画像、動画、音声は非対応。テキスト比率：21:9、16:9、9:16、1:1。options は省略または空にします。コールバック、独自タスク ID、透かしの有効化は非対応。data.id を GET /tasks?task_ids=ID で照会し、data[].outputs[].url を取得します。同じユーザーの Kling 4.0 と 4.5 Preview を照会できます。'],
 'ru': ['Kling 4.5 Preview Видео по тексту', 'Kling 4.5 Preview Первый и последний кадры', 'Ключ Bearer, без model. settings.resolution: 480p или 1080p (по умолчанию). settings.duration: целое число 4–45 секунд, по умолчанию 10. Текст: поле prompt. Изображения: contents с prompt, одним first_frame и необязательным last_frame. Формат определяется первым кадром; settings.aspect_ratio отклоняется. Универсальные референсы, лишние изображения, видео и аудио не поддерживаются. Форматы текста: 21:9, 16:9, 9:16, 1:1. options можно опустить или оставить пустым. Обратные вызовы, свои ID и включённый водяной знак не поддерживаются. Запрос GET /tasks?task_ids=ID по data.id возвращает data[].outputs[].url. Доступны задачи Kling 4.0 и 4.5 Preview того же пользователя.'],
 'vi': ['Kling 4.5 Preview Văn bản thành video', 'Kling 4.5 Preview Khung đầu và cuối', 'Dùng khóa Bearer, không truyền model. settings.resolution: 480p hoặc 1080p (mặc định). settings.duration: số nguyên 4–45 giây, mặc định 10. Văn bản dùng prompt ở cấp gốc. Ảnh dùng contents gồm prompt, một first_frame và tùy chọn một last_frame. Tỷ lệ theo khung đầu; không nhận settings.aspect_ratio. Từ chối tham chiếu toàn năng, ảnh dư, video và âm thanh. Tỷ lệ văn bản: 21:9, 16:9, 9:16, 1:1. Bỏ qua options hoặc để rỗng; không hỗ trợ callback, ID tùy chỉnh hay bật watermark. Tra data.id bằng GET /tasks?task_ids=ID; kết quả tại data[].outputs[].url. Hỗ trợ tra tác vụ Kling 4.0 và 4.5 Preview của cùng người dùng.'],
}


def preview_body(path, resolution='1080p'):
 body={'settings':{'resolution':resolution,'duration':4},'options':{}}
 if path==PATHS[0]:
  body.update(prompt='Colorful shapes in soft studio lighting');body['settings']['aspect_ratio']='16:9'
 else:
  body['contents']=[{'type':'prompt','text':'Gentle motion between the two frames'},
    {'type':'first_frame','url':'https://example.com/first.png'},
    {'type':'last_frame','url':'https://example.com/last.png'}]
 return body


def extend_native_paths(paths, language='cn'):
 result=deepcopy(paths)
 for index,path in enumerate(PATHS):
  base=path.replace('kling-pre-4.5','kling-4.0')
  op=deepcopy(paths[base]['post'])
  op.update(summary=COPY[language][index],description=COPY[language][2],operationId='create_kling45_native_'+str(index))
  op.pop('x-mint',None)
  media=op['requestBody']['content']['application/json'];schema=media['schema']
  settings=schema['properties']['settings']['properties']
  settings['resolution'].update(enum=['480p','1080p'],default='1080p')
  settings['duration'].update(minimum=4,maximum=45,default=10)
  if index==1:
   schema['properties']['contents'].update(maxItems=3,description=COPY[language][2])
  media['examples']={r:{'summary':r,'value':preview_body(path,r)} for r in ['480p','1080p']}
  result[path]={'post':op}
 if '/tasks' in result:
  old=result['/tasks']['get'].get('description','')
  marker='\n\nKling 4.5 Preview: '
  old=old.split(marker)[0].replace('Kling 4.0 / 4.5 Preview','Kling 4.0')
  result['/tasks']['get']['description']=old.replace('Kling 4.0','Kling 4.0 / 4.5 Preview')+marker+COPY[language][2]
 return result


def publish_preview_pages(output, specs):
 changed=[];links={}
 for language,spec in specs.items():
  for index,path in enumerate(PATHS):
   base=spec['paths'][path.replace('kling-pre-4.5','kling-4.0')]['post']
   parent=base['x-mint']['href'].rsplit('/',1)[0]
   href=parent+'/kling-45-preview-'+('text-to-video' if index==0 else 'first-last-frames')
   spec['paths'][path]['post']['x-mint']={'href':href}
   relative=href.lstrip('/')+'.mdx';target=output/relative
   target.parent.mkdir(parents=True,exist_ok=True)
   target.write_text('---\ntitle: '+json.dumps(COPY[language][index],ensure_ascii=False)+'\nopenapi: '+json.dumps('/api-reference/'+language+'/openapi.json POST '+path)+'\ngenerated: true\n---\n',encoding='utf-8')
   changed.append(relative);links.setdefault(base['x-mint']['href'].lstrip('/'),[]).append(href.lstrip('/'))
  target=output/'api-reference'/language/'openapi.json'
  target.write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 target=output/'docs.json';nav=json.loads(target.read_text(encoding='utf-8-sig'))
 def visit(node):
  if isinstance(node,dict):
   for value in node.values():visit(value)
  elif isinstance(node,list):
   additions=[link for old in list(node) if isinstance(old,str) for link in links.get(old,[]) if link not in node]
   node.extend(additions)
   for value in node:visit(value)
 visit(nav)
 target.write_text(json.dumps(nav,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 return changed+['docs.json']
