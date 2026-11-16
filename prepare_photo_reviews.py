#!/usr/bin/env python3
"""One-time replacement of two identified draft images; never publishes.

Photos were individually obtained from their Pexels pages and converted to
WebP, with page/photographer manually verified. This is not an automated
photo-licensing or future image-selection solution.
"""
import base64
import hashlib
import html
import http.client
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
import editorial as e

TARGETS=(
    {'id':282,'signature':'0bdf0482159cc3b1','file':'review-images/peter.webp',
     'creator':'Peter Vang','page':'https://www.pexels.com/photo/modern-bathroom-with-marble-tile-and-vanity-35493890/',
     'alt':'Bathroom interior with a tiled wall and white vanity','width':1600,'height':1200},
    {'id':286,'signature':'6411aafe568dc7e7','file':'review-images/elizabeth.webp',
     'creator':'Elizabeth Tamara','page':'https://www.pexels.com/photo/interior-design-of-a-luxurious-bathroom-14111840/',
     'alt':'Contemporary bathroom with a double vanity and shower','width':1067,'height':1600},
)
FIGURE=re.compile(r'<figure class="wp-block-image"><img src="https://nirvanaport\.com/wp-content/uploads/[^"<>]+" alt="Illustrative rendering of [^"<>]+ tile from the Nirvana catalogue" width="\d+" height="\d+" loading="lazy" /><figcaption>Illustrative product rendering: <a href="https://nirvanaport\.com/tiles/[^"<>]+">[^<>]+</a> from Nirvana\.</figcaption></figure>')

def assert_target(post,uid,target):
    if (post.get('id')!=target['id'] or post.get('status')!='draft' or not e.is_ours(post,uid)
        or e.title(post).startswith((e.HOLD,e.REJECTED)) or e.SOURCE_NOTE not in e.raw(post)
        or e.fingerprint(post)!=target['signature']):
        raise e.Stop('Draft changed or is not eligible; no update to this draft')
    if len(FIGURE.findall(e.raw(post)))!=1:
        raise e.Stop('Expected original figure not found exactly once; no update')

def upload_webp(target):
    image=Path(target['file']).read_bytes()
    if not (12<=len(image)<=1_000_000 and image[:4]==b'RIFF' and image[8:12]==b'WEBP'):
        raise e.Stop('Invalid prepared WebP asset')
    name='nirvana-review-'+str(target['id'])+'-'+hashlib.sha256(image).hexdigest()[:12]+'.webp'
    auth=base64.b64encode((e.required('WORDPRESS_USERNAME')+':'+e.required('WORDPRESS_APP_PASSWORD')).encode()).decode()
    conn=http.client.HTTPSConnection('nirvanaport.com',timeout=45)
    try:
        conn.request('POST','/wp-json/wp/v2/media',body=image,headers={'Authorization':'Basic '+auth,
                     'Content-Type':'image/webp','Content-Disposition':'attachment; filename="'+name+'"',
                     'User-Agent':e.USER_AGENT})
        res=conn.getresponse(); raw=res.read(1_000_001)
        if not 200<=res.status<300 or len(raw)>1_000_000: raise e.Stop('WordPress media upload failed (HTTP '+str(res.status)+')')
        try: media=json.loads(raw)
        except ValueError: raise e.Stop('WordPress media response invalid') from None
    except e.Stop: raise
    except Exception: raise e.Stop('WordPress media upload failed') from None
    finally: conn.close()
    url=media.get('source_url',''); parsed=urlsplit(url)
    if (type(media.get('id')) is not int or media['id']<=0 or parsed.scheme!='https'
        or parsed.netloc!='nirvanaport.com' or not parsed.path.startswith('/wp-content/uploads/')
        or not parsed.path.endswith('.webp') or parsed.query or parsed.fragment or media.get('mime_type')!='image/webp'):
        raise e.Stop('Uploaded media metadata invalid; inspect WordPress media')
    e.wp('/media/'+str(media['id']),{'alt_text':target['alt'],
         'caption':'Photo by '+target['creator']+' on Pexels. Illustrative image.'},'POST')
    return media

def replace_figure(content,target,media):
    src=html.escape(media['source_url'],quote=True); alt=html.escape(target['alt'],quote=True)
    page=html.escape(target['page'],quote=True); creator=html.escape(target['creator'])
    replacement=('<figure class="wp-block-image size-large" style="max-width:760px;margin:1.5em auto">'
                 '<img src="'+src+'" alt="'+alt+'" width="'+str(target['width'])+'" height="'+str(target['height'])+'" '
                 'loading="lazy" style="width:100%;height:auto" />'
                 '<figcaption>Illustrative image. Photo by <a href="'+page+'">'+creator+' on Pexels</a>.</figcaption></figure>')
    out,n=FIGURE.subn(lambda _:replacement,content)
    if n!=1: raise e.Stop('Expected original figure not found exactly once')
    return out

def prepare(target,uid):
    post=e.current_post(target['id']);assert_target(post,uid,target)
    media=upload_webp(target)
    # Narrow race window; concurrent editing is not an atomic transaction.
    current=e.current_post(target['id']);assert_target(current,uid,target)
    content=replace_figure(e.raw(current),target,media)
    e.wp('/posts/'+str(target['id']),{'content':content,'featured_media':media['id'],'status':'draft'},'POST')
    updated=e.current_post(target['id'])
    if (not e.is_ours(updated,uid) or updated.get('status')!='draft' or updated.get('featured_media')!=media['id']
        or media['source_url'] not in e.raw(updated) or target['page'] not in e.raw(updated)
        or e.SOURCE_NOTE not in e.raw(updated)):
        raise e.Stop('Saved draft verification failed; inspect WordPress before resending')
    e.wait_for_review(updated,'🖼 عکس و منبع آن به‌روز شده‌اند؛ لطفاً تصویر و متن را بررسی کن. این تصویر نمونه است و محصول مشخص نیروانا نیست.')
    print('Updated draft',target['id'],'and sent for explicit review; not published.',flush=True)

def main():
    user=e.wp('/users/me?context=edit');uid=user.get('id')
    if type(uid) is not int or uid<=0: raise e.Stop('Could not verify editor')
    for target in TARGETS: prepare(target,uid)

if __name__=='__main__':
    try: main()
    except e.Stop as error:
        print('SAFE STOP:',error,flush=True); raise SystemExit(1)
