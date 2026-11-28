"""Read-only model, search and vision experiment; no uploads or Telegram actions."""
import editorial as e
import editorial_images as images
from unittest.mock import patch

def consume():
    if e._model_requests >= e.MAX_MODEL_REQUESTS: raise e.Stop('Request cap reached')
    e._model_requests += 1

def main(article=None, topic=''):
    article = article or ('<p>Grout colour can change how a tiled surface looks.</p>'
       '<h2>Matching and contrasting grout colours</h2>'
       '<p>Grout fills the joints between tiles. When grout is close in colour to the tile, '
       'the individual joints may appear less prominent; a contrasting grout colour makes '
       'the grid of joints more visually apparent. A side-by-side example helps readers '
       'see how the same tile layout appears with different grout colours.</p>'
       '<h2>Practical choices</h2><p>Choose the colour in light of the design and the '
       'actual tile. Compare samples before making a final decision, and check product '
       'instructions for the installation.</p>')
    e._generation_free_only=True
    def plan_model(prompt):
        result=e.json_response(e.gemini(prompt,json_mode=True)[0])
        print('Image plan:',result,flush=True)
        return result
    target=images.plan(article,e.plain,plan_model,topic=topic)
    if not target:
        print('No explanatory image needed',flush=True);return
    print('Target heading:',target['heading'],'query:',target['query'],flush=True)
    print('Visual requirement:',target['visual'],flush=True)
    discover=images.discover
    def logged_discover(query):
        candidates=discover(query)
        print('Search query:',query,'candidates:',[c['title'] for c in candidates],flush=True)
        return candidates
    def assess(target,candidate,data):
        verdict=images.assess_with_groq(target,candidate,data,api=e.api,required=e.required,
                  system_rules=e.SYSTEM_RULES,plain=e.plain,consume_request=consume)
        print('Candidate visual verdict:',candidate['title'],verdict.get('accept'),flush=True)
        return verdict
    with patch.object(images,'plan',return_value=target),patch.object(images,'discover',side_effect=logged_discover):
        result=images.choose(article,e.plain,None,assess,topic=topic)
    print('End-to-end contextual image status:',result['status'],flush=True)
    print('Image search report:',__import__('json').dumps(result.get('report',{}),ensure_ascii=True),flush=True)
    if result.get('image'):
        image=result['image'];print('Selected source:',image['candidate']['page'],flush=True)
        print('Proliminary alt:',image['alt'],flush=True)
    # Separately exercise the keyless directory with a neutral synthetic topic.
    # Restrict this probe to the directory; the real vision model still decides.
    directory_target={'id':0,'heading':'Tile grout','text':'Tile joints with grout.',
                      'insert_at':0,'visual':'A ceramic tile surface with visible grout',
                      'query':'tile grout','general_query':'ceramic tile floor',
                      'topic':'Tile grout'}
    with patch.object(images,'plan',return_value=directory_target), \
         patch.object(images,'discover_openverse',return_value=[]), \
         patch.object(images,'discover',return_value=[]), \
         patch.dict(images.os.environ,{'PEXELS_API_KEY':'','TAVILY_API_KEY':''}):
        probe=e.choose_context_image(article,topic='Tile grout',required_image=True)
    print('Directory-only probe status:',probe['status'],flush=True)
    print('Directory-only probe report:',__import__('json').dumps(probe.get('report',{}),ensure_ascii=True),flush=True)
    if probe.get('image'):
        photo=probe['image']
        print('Directory-only selected:',photo['candidate']['page'],'WebP bytes:',len(photo['webp']),flush=True)
    key=images.os.environ.get('TAVILY_API_KEY','')
    if key:
        try:
            rows=images.discover_tavily_pexels('ceramic tile floor',key)
            print('Tavily Pexels credited candidates:',len(rows),flush=True)
        except Exception as exc:
            print('Tavily Pexels probe error:',images.error_kind(exc),flush=True)
    print('No post, media, or message created.',flush=True)


if __name__=='__main__': main()

# One-off read-only diagnostics for the Pexels filename hypothesis and draft caption.
if __name__=='__main__':
    import json,re
    key=images.os.environ.get('TAVILY_API_KEY','')
    for query in ('32021732 pexels photographer', '7794427 pexels photographer'):
        try:
            data=images.tavily_photo_search_data(query,key)
            for row in data.get('results',[])[:3]:
                print('Pexels photographer probe:',json.dumps({'query':query,'url':row.get('url'),
                      'title':row.get('title'),'content':str(row.get('content',''))[:450],
                      'raw_content':str(row.get('raw_content',''))[:450],
                      'images':row.get('images',[])[:1]},ensure_ascii=True),flush=True)
        except Exception as exc: print('Pexels probe error:',images.error_kind(exc),flush=True)
    post=e.current_post(310)
    captions=re.findall(r'<figcaption>.*?</figcaption>',e.raw(post),flags=re.I|re.S)
    print('Current draft:',json.dumps({'id':post['id'],'status':post['status'],'modified_gmt':post.get('modified_gmt'),
          'fingerprint':e.fingerprint(post),'title':e.title(post),'captions':captions[:2]},ensure_ascii=True),flush=True)
