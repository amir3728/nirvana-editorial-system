"""One user-approved preview, not an automated release or an evidence-audit bypass.

This script is only for the manual workflow option added for this one dispatch.
The article remains a WordPress draft with a verification hold, and it must be
reviewed by an editor. This does not change normal generation gates.
"""
import sys
import editorial as e
from topic_plan import topic_marker, next_foundation

TOPIC='Matte vs Glossy Tile Finishes: What Buyers Need to Know'
SLUG='matte-vs-glossy-tile-finishes-buyers-guide'
ARTICLE='''<blockquote>Editorial review required: this is an unverified pilot draft. Check every claim, the cited sources, product-specific suitability, links and SEO metadata before considering publication.</blockquote>
<p>Matte and glossy describe how a tile surface looks and interacts with light. Glossy tiles have a shiny, reflective appearance; matte tiles offer a softer, less reflective look. Knowing the distinction makes it easier to discuss a project with a supplier and compare the information on product pages.</p>
<h2>What does a glossy finish mean?</h2>
<p>A glossy surface reflects light and can create a bright visual effect. Marazzi describes glossy tiles as an option for backsplashes, bathroom walls and accent walls. In Crossville's terminology, a gloss finish obtains its shine from a glaze, while a polished porcelain finish is created by mechanically polishing the surface. These terms are related but do not necessarily describe the same process.</p>
<p>When comparing products, ask whether the product is described as glazed, polished or another finish. Review the supplier's specifications rather than assuming that a photograph reveals exactly how the tile was made.</p>
<h2>What does a matte finish mean?</h2>
<p>Matte surfaces have a muted appearance with less shine. Crossville describes its unpolished matte surface as non-reflective and notes that it can hide fingerprints, smudges and dirt more effectively than glossier surfaces. This is a product-maker's description, not a promise that every matte tile has the same maintenance requirements.</p>
<p>Marazzi suggests matte finishes for floors and understated walls. The appearance of any particular tile will depend on the product and the lighting around it, so reviewing an actual sample in the intended space can help buyers compare options.</p>
<h2>Choosing by room and use</h2>
<p>Start with the surface's purpose: is the tile for a wall, a backsplash or a floor? Glossy finishes may be useful where a reflective accent is desired, while a matte finish can provide a quieter visual backdrop. Combining matte and glossy surfaces is another design option; for example, Marazzi describes a matte floor paired with a glossy wall.</p>
<p>Visual finish alone is not a substitute for product-specific technical information. In particular, do not assume that every matte tile is suitable for a wet floor or that every glossy tile is unsuitable. Ask the supplier for the relevant slip-resistance information, intended use and installation guidance for the specific tile. Check any applicable local requirements and consult the project professional where appropriate.</p>
<h2>Maintenance and specifications</h2>
<p>Ask for the manufacturer's cleaning and care instructions before ordering. Consider where the tile will be installed, how often it will be cleaned and which products the manufacturer recommends. Compare the relevant technical data for each candidate rather than relying solely on the finish name.</p>
<p>Finish is only one part of a product description. Confirm the actual size, thickness, intended application and packaging information with the supplier. Where several tiles are being combined, ask the installer and suppliers about their respective installation requirements.</p>
<h2>Questions to ask before ordering</h2>
<ul><li>Is this tile intended for the wall or floor and for the conditions of the project?</li><li>Is the finish described as matte, glazed gloss, polished or something else?</li><li>What cleaning instructions and technical documents are available for this exact product?</li><li>Can samples be viewed under the lighting planned for the space?</li><li>How are quantities, packaging and delivery arranged for the order?</li></ul>
<p>Use these questions to compare specific products rather than treating a finish label as evidence of performance. For product availability or specifications, contact Nirvana with the tile and project details.</p>
<h2>References</h2>
<ul><li><a href="https://www.crossville.com/learn/tile-basics/finishes-coatings/">Crossville: tile finishes and coatings</a></li><li><a href="https://www.marazziusa.com/tile-passport/articles/matte-vs-glossy-tile-when-and-where-to-use-each-finish">Marazzi: matte vs glossy tile</a></li></ul>'''

def run():
    uid=e.wp('/users/me?context=edit')['id']
    drafts=e.wp_list('posts','draft',uid)
    pending=[p for p in drafts if e.is_ours(p,uid) and not e.title(p).startswith(e.REJECTED)]
    if pending:
        p=pending[0]
        print('NO NEW DRAFT: an existing editorial-system draft is pending. ID:',p['id'], flush=True)
        return
    posts=e.wp_list('posts')
    foundation=next_foundation(posts)
    if not foundation or foundation['id']!='tile-finishes-matte-glossy':
        raise e.Stop('First planned topic is no longer the next topic; no draft created')
    inventory=[{'title':e.plain(e.title(p))} for p in posts+drafts]
    e.reject_near_duplicate(TOPIC,inventory)
    urls=['https://www.crossville.com/learn/tile-basics/finishes-coatings/','https://www.marazziusa.com/tile-passport/articles/matte-vs-glossy-tile-when-and-where-to-use-each-finish']
    meta={'title':TOPIC,'seo_title':TOPIC,'meta_description':'Understand matte and glossy tile finishes, their appearance and the questions to ask before selecting a tile.', 'slug':SLUG,'primary_keyword':'matte vs glossy tile','article_html':ARTICLE}
    e.validate_article(meta,urls)
    content=ARTICLE+'\n<!-- '+e.MARKER+' -->\n'+topic_marker('tile-finishes-matte-glossy')
    result=e.wp('/posts',{'title':e.HOLD+TOPIC,'content':content,'excerpt':meta['meta_description'],'slug':SLUG,'status':'draft'},'POST')
    pid=result.get('id')
    if type(pid)!=int or pid<=0: raise e.Stop('Draft creation response missing ID; inspect WordPress before retrying')
    print('CREATED DRAFT ID:',pid,flush=True)
    saved=e.current_post(pid)
    if not e.is_ours(saved,uid) or saved.get('status')!='draft' or not e.title(saved).startswith(e.HOLD) or topic_marker('tile-finishes-matte-glossy') not in e.raw(saved):
        raise e.Stop('Draft verification failed; inspect WordPress before retrying')
    print('VERIFIED HELD DRAFT:',e.SITE+'/?p='+str(pid)+'&preview=true',flush=True)
    try:
        e.send('🟡 پیش‌نویس آزمایشی با اجازه شما ساخته شد؛ هنوز نیاز به بررسی منابع، محتوا و سئو دارد و منتشر نشده است.\n'+e.SITE+'/?p='+str(pid)+'&preview=true')
        print('Telegram notification sent.',flush=True)
    except Exception:
        print('Telegram notification failed; the held draft still exists.',flush=True)

if __name__=='__main__':
    try: run()
    except e.Stop as err:
        print('SAFE STOP:',str(err),file=sys.stderr);sys.exit(1)
