#!/usr/bin/env python3
"""Read-only check of media access using the editorial account."""
import json
import editorial as e
try:
 me=e.wp('/users/me?context=edit');print('Editor id:',me.get('id'),'can upload:',me.get('capabilities',{}).get('upload_files'))
 for path in ['/media?context=edit&per_page=5&search=image-arya-60-5-render','/media?per_page=5&search=image-arya-60-5-render','/media/100?context=edit','/media/100']:
  try:
   result=e.wp(path); print('Media probe',path,'results:',len(result) if isinstance(result,list) else 'single','id:', result.get('id') if isinstance(result,dict) else [x.get('id') for x in result])
  except e.Stop as error: print('Media probe',path,'error:',str(error))
except e.Stop as error: print('Probe failed:',str(error));raise

_,body,_=e.fetch_public(e.SITE+"/wp-json/nirvana/v1/tiles?per_page=50&page=1")
image=e.catalogue_image({"article_html":"<p>Illustrative example.</p>"},json.loads(body))
print("Usable WebP catalogue media:",json.dumps({k:image[k] for k in ("id","name","width","height")},ensure_ascii=False))

