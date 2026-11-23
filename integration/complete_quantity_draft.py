"""One-time, version-bound completion of draft 300. Never publishes."""
import hashlib
import os
import re
import editorial as e
import editorial_images as images
from topic_plan import topic_marker

EXPECTED_FINGERPRINT='67370b00630245ad'
POST_ID=300
PARAGRAPHS={
'79048e8e154aa1a5': '<p>To estimate how many cartons of tile to order, measure the area to be tiled, add a project-specific allowance for cuts and breakage, then divide by the coverage on the selected carton and round up. This gives a starting estimate to check with the installer and supplier before ordering.</p>',
'eb645d226fd68571': '<p><strong>Net area</strong> is the surface to be tiled after excluding areas that will not be covered. A <strong>wastage allowance</strong> is additional material planned for cuts and breakage. <strong>Carton coverage</strong> is the area stated for a box of the selected tile. Check the actual product information rather than assuming that every carton covers the same area.</p>',
'bce9368f81e833fd': '<p>For a rectangular floor, multiply its length by its width. For an L-shaped room, divide the floor into smaller rectangles, calculate each area and sum the totals. Measure wall sections separately and subtract openings that will not be tiled. Check dimensions carefully, use consistent units, and take the layout and cuts around openings into account.</p>',
'292208978662afa0': '<p>An allowance helps account for edge cuts, unusable offcuts and accidental breakage. The appropriate amount depends on the tile, layout, room geometry and the installer’s plan. A diagonal or intricate layout can involve more cutting than a simple straight layout. Ask the installer to assess the project rather than treating one allowance as universal.</p>',
'f55f473be26ddd8a': '<p>Divide the planned area, including the allowance, by the coverage stated for one carton. Round up to a whole carton when tiles are sold by the box.</p><p>For example, if the net area is 12 square metres and the project allowance is 2 square metres, the planned area is 14 square metres. At an illustrative coverage of 1.5 square metres per carton, 14 ÷ 1.5 is about 9.33 cartons, so the estimate is 10 whole cartons. These numbers are examples, not a recommended allowance or a product specification.</p>',
'adbfb1dac23912d0': '<p>Confirm the carton coverage, quantities and availability with the supplier before ordering. Discuss the layout and allowance with the installer, and consider keeping suitable spare tiles for future repairs. Check shade and batch information when ordering together; tiles ordered later may not match exactly.</p>',
'4be44741dfb3491f': '<p>Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>',
}

def revised_body(body):
    found=set()
    def change(match):
        old=match.group(); key=hashlib.sha256(old.encode()).hexdigest()[:16]
        if key not in PARAGRAPHS: return old
        if key in found: raise e.Stop('Ambiguous paragraph; no edit')
        found.add(key);return PARAGRAPHS[key]
    revised=re.sub(r'<p>.*?</p>',change,body,flags=re.S|re.I)
    if found!=set(PARAGRAPHS): raise e.Stop('Draft text changed; no edit')
    old='<h2>General Installation Considerations</h2>'
    if revised.count(old)!=1: raise e.Stop('Heading changed; no edit')
    return revised.replace(old,'<h2>Before Ordering</h2>',1)

def main():
    os.environ['NIRVANA_SIMPLE_QA']='true'
    uid=e.wp('/users/me?context=edit')['id']; post=e.current_post(POST_ID)
    if (not e.is_ours(post,uid) or post.get('status')!='draft' or not e.title(post).startswith(e.HOLD)
        or e.fingerprint(post)!=EXPECTED_FINGERPRINT or topic_marker('tile-area-carton-calculation') not in e.raw(post)
        or post.get('featured_media')!=0):
        raise e.Stop('Draft changed or is not the expected held draft; no edit')
    content=revised_body(e.raw(post))
    body=content.split('<h2>References</h2>',1)[0]
    urls=re.findall(r'href="([^"]+)"',content)
    e.validate_article({'title':'Tile Quantities','seo_title':'Tile Quantities','meta_description':'Tile quantities guide',
                        'slug':'tile-quantities','primary_keyword':'tile quantities','article_html':body},urls)
    e.practical_claim_guard(body)
    e.risky_wording_check(body)
    sources=[]
    for url in ('https://axolitiles.in/blog/how-many-tiles-do-i-need',
                'https://www.ceramictileimports.com.au/blog/how-many-tiles-do-i-need/',
                'https://www.tileamerica.com/trade/installers-builders/tile-pro-blog/don-t-come-up-short-pro-tile-ordering-guidelines-for-large-tiles'):
        final, html, _=e.fetch_public(url)
        if not e.trusted_research_url(final) or len(e.plain(html))<500:
            raise e.Stop('Source unavailable; no edit')
        sources.append({'text':e.plain(html)})
    e.originality_check(body,sources)
    selected=[section for section in images.sections(content,e.plain) if section['heading']=='Measuring the Net Area']
    if len(selected)!=1: raise e.Stop('Image section changed; no edit')
    target={**selected[0],'visual':'Diagram of an L-shaped floor divided into rectangular sections'}
    diagram=images.generated_l_shape(target)
    if not diagram: raise e.Stop('No matching original diagram; no edit')
    # Re-read immediately before the write. Ordinary WP REST is not an atomic
    # compare-and-swap, so concurrent edits remain a residual race.
    if e.fingerprint(e.current_post(POST_ID))!=EXPECTED_FINGERPRINT: raise e.Stop('Draft changed; no edit')
    e.wp('/posts/'+str(POST_ID),{'content':content},'POST')
    saved=e.current_post(POST_ID)
    if not e.is_ours(saved,uid) or saved.get('status')!='draft' or e.title(saved)!=e.title(post) or e.raw(saved)!=content:
        raise e.Stop('Draft edit outcome uncertain; inspect before continuing')
    placed=e.attach_context_image(saved,content,uid,diagram)
    latest=e.current_post(POST_ID)
    if e.fingerprint(latest)!=e.fingerprint(placed) or e.title(latest)!=e.title(post):
        raise e.Stop('Draft changed before review; not released')
    desired=e.title(post)[len(e.HOLD):]
    e.wp('/posts/'+str(POST_ID),{'title':desired},'POST')
    released=e.current_post(POST_ID)
    if (not e.is_ours(released,uid) or released.get('status')!='draft' or e.title(released)!=desired
        or e.raw(released)!=e.raw(placed) or topic_marker('tile-area-carton-calculation') not in e.raw(released)):
        raise e.Stop('Draft release outcome uncertain; inspect before review')
    e.wait_for_review(released)
    print('Corrected draft and original diagram saved; sent for explicit approval. Not published.',flush=True)

if __name__=='__main__': main()
