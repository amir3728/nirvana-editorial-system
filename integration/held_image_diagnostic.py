"""Read-only diagnostic of the held quantity draft; never mutate WP or Telegram."""
import json
from pathlib import Path
from unittest.mock import patch
import editorial as e
import editorial_images as images
from topic_plan import topic_marker

def main():
    e._generation_free_only=True
    uid=e.wp('/users/me?context=edit')['id']
    matches=[p for p in e.wp_list('posts','draft',uid) if e.is_ours(p,uid) and e.title(p).startswith(e.HOLD) and topic_marker('tile-area-carton-calculation') in e.raw(p)]
    if len(matches)!=1: raise e.Stop('Expected exactly one held quantity draft')
    post=matches[0]
    print('Held draft ID:',post['id'],'status:',post['status'],'fingerprint:',e.fingerprint(post),flush=True)
    print('HELD DRAFT START',flush=True)
    print(e.raw(post),flush=True)
    print('HELD DRAFT END',flush=True)
    def model(prompt): return e.json_response(e.gemini(prompt,json_mode=True)[0],'image plan')
    target=images.plan(e.raw(post),e.plain,model)
    if not target:
        print('Image plan: no explanatory image needed',flush=True);return
    print('Image plan:',json.dumps({k:target[k] for k in ('heading','visual','query')},ensure_ascii=False),flush=True)
    direct=images.discover; index=images.discover_openverse
    def logged_direct(query):
        v=direct(query);print('Commons:',query,'eligible:',len(v),'titles:',[x['title'] for x in v],flush=True);return v
    def logged_index(query):
        v=index(query);print('Openverse:',query,'eligible:',len(v),flush=True);return v
    def consume():
        if e._model_requests>=e.MAX_MODEL_REQUESTS: raise e.Stop('Request cap')
        e._model_requests+=1
    def assess(t,c,data):
        try:
            verdict=images.assess_with_groq(t,c,data,api=e.api,required=e.required,system_rules=e.SYSTEM_RULES,plain=e.plain,consume_request=consume)
            print('Vision:',c['title'],'accept:',verdict.get('accept'),flush=True);return verdict
        except Exception as exc:
            print('Vision unavailable:',type(exc).__name__,str(exc)[:150],flush=True);raise
    with patch.object(images,'plan',return_value=target),patch.object(images,'discover',side_effect=logged_direct),patch.object(images,'discover_openverse',side_effect=logged_index):
        result=images.choose(e.raw(post),e.plain,None,assess)
    print('Result:',result['status'],flush=True)
    if result.get('image'):
        print('Selected:',result['image']['candidate']['page'],flush=True)
        Path('held-candidate.webp').write_bytes(result['image']['webp'])
    print('Read-only diagnostic: no post, media, or message changed.',flush=True)

if __name__=='__main__': main()
