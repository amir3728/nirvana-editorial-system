"""One-time, narrowly scoped update to the existing held preview; never publish."""
import hashlib,json,sys
import editorial as e
from topic_plan import topic_marker

PID=278
EXPECTED='dcd0a9c10085a02a9dca49ecceb1279fe063daff18726af23cf55f31585dee01'
PRODUCTS=(('Afson Beige','Glossy','https://nirvanaport.com/tiles/afson-beige/'),
          ('Arena','Matte','https://nirvanaport.com/tiles/arena/'))
EDITS=(
 ('When comparing products, ask whether the product is described as glazed, polished or another finish.',
  'For one glossy example, Nirvana lists <a href="https://nirvanaport.com/tiles/afson-beige/">Afson Beige</a> with a glossy finish. When comparing products, ask whether the product is described as glazed, polished or another finish.'),
 ('Marazzi suggests matte finishes for floors and understated walls.',
  'Marazzi suggests matte finishes for floors and understated walls. Nirvana lists <a href="https://nirvanaport.com/tiles/arena/">Arena</a> with a matte finish; check the current specifications for the specific product.'),
 ('For product availability or specifications, contact Nirvana with the tile and project details.',
  'For product availability or specifications, <a href="https://nirvanaport.com/contact/">contact Nirvana</a> with the tile and project details.')
)

def verify_catalog():
    _,text,_=e.fetch_public(e.SITE+'/wp-json/nirvana/v1/tiles?per_page=50&page=1')
    try: items=json.loads(text)
    except Exception: raise e.Stop('Catalogue cannot be verified') from None
    if not isinstance(items,list): raise e.Stop('Catalogue cannot be verified')
    for name,finish,url in PRODUCTS:
        rows=[r for r in items if isinstance(r,dict) and r.get('title')==name and r.get('permalink')==url]
        if len(rows)!=1 or finish not in (rows[0].get('taxonomies') or {}).get('finish',[]):
            raise e.Stop('Product finish or URL no longer verified')
        final,_,_=e.fetch_public(url,limit=1000)
        if final!=url: raise e.Stop('Product URL changed')
    contact=e.SITE+'/contact/'
    final,_,_=e.fetch_public(contact,limit=1000)
    if final!=contact: raise e.Stop('Contact URL changed')

def verify_post(p,uid):
    if p.get('id')!=PID or not e.is_ours(p,uid) or p.get('status')!='draft' or not e.title(p).startswith(e.HOLD):
        raise e.Stop('Preview is not an owned held draft')
    if topic_marker('tile-finishes-matte-glossy') not in e.raw(p): raise e.Stop('Topic marker missing')
    if hashlib.sha256(e.raw(p).encode()).hexdigest()!=EXPECTED: raise e.Stop('Preview changed since creation; no edit made')

def run():
    uid=e.wp('/users/me?context=edit')['id']
    verify_catalog()
    p=e.current_post(PID);verify_post(p,uid)
    content=e.raw(p)
    for old,new in EDITS:
        if content.count(old)!=1: raise e.Stop('Preview section changed; no edit made')
        content=content.replace(old,new,1)
    latest=e.current_post(PID);verify_post(latest,uid)
    if e.fingerprint(latest)!=e.fingerprint(p): raise e.Stop('Preview changed during preparation; no edit made')
    e.wp('/posts/'+str(PID),{'content':content},'POST')
    saved=e.current_post(PID)
    if not e.is_ours(saved,uid) or saved.get('status')!='draft' or not e.title(saved).startswith(e.HOLD) or e.raw(saved)!=content:
        raise e.Stop('Save not verified; inspect preview before retrying')
    print('VERIFIED CONTEXTUAL PREVIEW:',e.SITE+'/?p='+str(PID)+'&preview=true',flush=True)
    e.send('🟡 پیش‌نویس نمونه به‌روزرسانی شد: در متن به دو محصول مرتبط نیروانا لینک داده شد. نوشته همچنان پیش‌نویس است و قبل از انتشار به بررسی منابع و سئو نیاز دارد.\n'+e.SITE+'/?p='+str(PID)+'&preview=true')
    print('Telegram notification accepted.',flush=True)

if __name__=='__main__':
    try: run()
    except e.Stop as err:
        print('SAFE STOP:',str(err),file=sys.stderr);sys.exit(1)
