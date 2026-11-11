"""Publish the one reviewed sample only; not an automatic publishing path."""
import hashlib,json,sys
import editorial as e
from topic_plan import topic_marker
PID=278
TOPIC='Matte vs Glossy Tile Finishes: What Buyers Need to Know'
EXPECTED='d1f05b319a315cae6e3b388b2ba21d4c1c34e19014b32928ba7c4d33800ad0e5'
WARNING='<blockquote>Editorial review required: this is an unverified pilot draft. Check every claim, the cited sources, product-specific suitability, links and SEO metadata before considering publication.</blockquote>\n'
SOURCES=(
 ('https://www.crossville.com/learn/tile-basics/finishes-coatings/',('mechanically grinding and polishing','glossy tiles achieve their shine through a glaze','hide dirt, fingerprints, and smudges')),
 ('https://www.marazziusa.com/tile-passport/articles/matte-vs-glossy-tile-when-and-where-to-use-each-finish',('kitchen backsplashes','matte floor tile')),
)
PRODUCTS=(('Afson Beige','Glossy','https://nirvanaport.com/tiles/afson-beige/'),('Arena','Matte','https://nirvanaport.com/tiles/arena/'))

def verify_sources():
    for url,phrases in SOURCES:
        final,body,_=e.fetch_public(url)
        if final!=url or not all(x in e.plain(body).lower() for x in phrases):
            raise e.Stop('A source changed or is inaccessible; publication stopped')
    _,body,_=e.fetch_public(e.SITE+'/wp-json/nirvana/v1/tiles?per_page=50&page=1')
    try: tiles=json.loads(body)
    except Exception: raise e.Stop('Catalogue unavailable; publication stopped') from None
    if not isinstance(tiles,list): raise e.Stop('Catalogue unavailable; publication stopped')
    for name,finish,url in PRODUCTS:
        found=[p for p in tiles if isinstance(p,dict) and p.get('title')==name and p.get('permalink')==url]
        if len(found)!=1 or finish not in (found[0].get('taxonomies') or {}).get('finish',[]):
            raise e.Stop('Product details changed; publication stopped')
        final,_,_=e.fetch_public(url,limit=1000)
        if final!=url: raise e.Stop('Product link changed; publication stopped')
    final,_,_=e.fetch_public(e.SITE+'/contact/',limit=1000)
    if final!=e.SITE+'/contact/':raise e.Stop('Contact link changed; publication stopped')

def prepared_content(p,uid):
    content=e.raw(p)
    if p.get('id')!=PID or not e.is_ours(p,uid) or p.get('status')!='draft' or e.title(p)!=e.HOLD+TOPIC:
        raise e.Stop('Sample is not the expected owned held draft')
    if hashlib.sha256(content.encode()).hexdigest()!=EXPECTED: raise e.Stop('Sample changed; publication stopped')
    if not content.startswith(WARNING) or content.count(WARNING)!=1: raise e.Stop('Unexpected review notice')
    marker='\n<!-- '+e.MARKER+' -->'
    if content.count(marker)!=1 or topic_marker('tile-finishes-matte-glossy') not in content: raise e.Stop('Expected markers missing')
    content=content[len(WARNING):].replace(marker,'\n<p>'+e.SOURCE_NOTE+'</p>'+marker,1)
    urls=[x[0] for x in SOURCES]+[x[2] for x in PRODUCTS]+[e.SITE+'/contact/']
    body=content.split(marker,1)[0]
    e.validate_article({'title':TOPIC,'seo_title':TOPIC,'meta_description':'Understand matte and glossy tile finishes, their appearance and the questions to ask before selecting a tile.','slug':'matte-vs-glossy-tile-finishes-buyers-guide','primary_keyword':'matte vs glossy tile','article_html':body},urls)
    return content

def run():
    uid=e.wp('/users/me?context=edit')['id']
    verify_sources()
    posts=e.wp_list('posts'); e.reject_near_duplicate(TOPIC,[{'title':e.plain(e.title(p))} for p in posts])
    p=e.current_post(PID);content=prepared_content(p,uid)
    latest=e.current_post(PID)
    if prepared_content(latest,uid)!=content or e.fingerprint(latest)!=e.fingerprint(p):
        raise e.Stop('Sample changed during preparation; publication stopped')
    e.wp('/posts/'+str(PID),{'title':TOPIC,'content':content,'status':'publish'},'POST')
    saved=e.current_post(PID)
    if not e.is_ours(saved,uid) or saved.get('status')!='publish' or e.title(saved)!=TOPIC or e.raw(saved)!=content:
        raise e.Stop('Publication result not verified; inspect WordPress before retrying')
    url=saved.get('link','')
    if not isinstance(url,str) or not url.startswith(e.SITE+'/'): raise e.Stop('Published link not verified; inspect WordPress')
    print('VERIFIED PUBLISHED POST:',url,flush=True)
    try:
        final,body,_=e.fetch_public(url,limit=240000)
        if final!=url or e.SOURCE_NOTE not in e.plain(body): raise e.Stop('Public page or note not yet visible')
        print('PUBLIC NOTE VERIFIED',flush=True)
    except Exception:
        print('Public page readback could not be confirmed; inspect published post.',flush=True)
    try:
        e.send('✅ مقاله نمونه منتشر شد. لینک‌های مرتبط نیروانا و یادداشت منابع در متن قرار گرفته‌اند.\n'+url)
        print('Telegram notification accepted.',flush=True)
    except Exception:
        print('Telegram notification failed; article remains published.',flush=True)

if __name__=='__main__':
    try: run()
    except e.Stop as err:
        print('SAFE STOP:',str(err),file=sys.stderr);sys.exit(1)
