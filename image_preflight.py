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
        print('Synthetic plan:',result,flush=True)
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
    print('No post, media, or message created.',flush=True)

def current_pei_draft():
    """Read-only diagnostic for the requested PEI draft, never writes or sends."""
    uid=e.wp('/users/me?context=edit')['id']
    drafts=e.own_drafts(uid)
    matches=[p for p in drafts if 'pei' in e.title(p).lower()]
    if len(matches)!=1:
        print('PEI draft count:',len(matches),'Available draft titles:',[e.plain(e.title(p)) for p in drafts],flush=True)
        raise SystemExit('Cannot uniquely identify the PEI draft; no changes made.')
    post=e.current_post(matches[0]['id'])
    if post.get('status')!='draft' or not e.is_ours(post,uid):
        raise SystemExit('Draft changed; no changes made.')
    print('Diagnosing existing draft:',e.plain(e.title(post)),flush=True)
    main(e.raw(post),e.plain(e.title(post)))

if __name__=='__main__': current_pei_draft()
