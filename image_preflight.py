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
            print('Tavily Pexels name-or-ID candidates:',len(rows),flush=True)
            if rows:
                print('Pexels candidate source:',rows[0]['page'],'credit:',rows[0].get('artist') or ('Pexels #'+rows[0]['photo_id']),flush=True)
                pexels_target={'id':0,'heading':'Tile floors','text':'Ceramic tile floors and their appearance.',
                               'insert_at':0,'visual':'A ceramic tile floor','query':'ceramic tile floor',
                               'general_query':'tile floor','topic':'Ceramic tile floors'}
                with patch.object(images,'plan',return_value=pexels_target), \
                     patch.object(images,'discover_tavily_pexels',return_value=rows), \
                     patch.object(images,'discover_photo_directory',return_value=[]), \
                     patch.object(images,'discover_openverse',return_value=[]), \
                     patch.object(images,'discover',return_value=[]), \
                     patch.dict(images.os.environ,{'PEXELS_API_KEY':''}):
                    actual=e.choose_context_image(article,topic='Ceramic tile floors')
                print('Pexels-only live pipeline:',actual['status'],flush=True)
                if actual.get('image'):
                    picked=actual['image']; credit=picked['candidate'].get('artist') or ('Pexels #'+picked['candidate']['photo_id'])
                    print('Pexels-only selected:',picked['candidate']['page'],'credit:',credit,'WebP bytes:',len(picked['webp']),flush=True)
        except Exception as exc:
            print('Tavily Pexels probe error:',images.error_kind(exc),flush=True)
    with patch.dict(images.os.environ,{'GROQ_API_KEY':''}):
        offline=e.choose_context_image(article,topic='Slip resistance tile floor',required_image=True)
    print('No-vision offline fallback:',offline['status'],flush=True)
    if offline.get('image'):
        picked=offline['image'];print('Offline fallback source:',picked['candidate']['page'],'WebP bytes:',len(picked['webp']),flush=True)
    print('No post, media, or message created.',flush=True)


if __name__=='__main__': main()
