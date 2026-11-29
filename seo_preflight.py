"""Exercise the production SEO draft path on one self-identifying temporary draft.

No publication, media, or Telegram messages. Trash only the exact own draft created.
"""
import uuid
from unittest.mock import patch
import editorial as e


def main():
    marker='NIRVANA_TEMP_SEO_CONTRACT_'+uuid.uuid4().hex
    subject='[TEMP SEO TEST - DO NOT PUBLISH]'
    polished={'title':subject,'seo_title':"Tile & Ceramic Buyer's Guide – Contract Test 314159",
              'meta_description':"Temporary & unpublished buyer's guide: never publish.",
              'primary_keyword':'tile contract test', 'slug':'temp-seo-'+uuid.uuid4().hex}
    content='<p>Temporary diagnostic draft. Never publish.</p><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->\n<!-- '+marker+' -->'
    me=e.wp('/users/me?context=edit'); uid=me.get('id')
    if type(uid)!=int: raise e.Stop('Cannot determine test author')
    original=e.wp; created=[]; result={'reviewed':False}
    def guarded_wp(path,payload=None,method=None):
        if path=='/posts' and method=='POST':
            if payload.get('status')!='draft' or payload.get('title')!=e.HOLD+subject or marker not in payload.get('content',''):
                raise e.Stop('Unexpected test creation request')
            response=original(path,payload,method)
            pid=response.get('id')
            if type(pid)!=int or pid<=0: raise e.Stop('Temporary draft ID unavailable')
            created.append(pid);print('Temporary draft:',pid,flush=True)
            return response
        if method=='POST' and payload and payload.get('status')=='publish':
            raise e.Stop('Publication forbidden in preflight')
        return original(path,payload,method)
    def verify_no_send(post,extra=''):
        if post.get('status')!='draft' or post.get('author')!=uid or marker not in e.raw(post):
            raise e.Stop('Temporary review target mismatch')
        sig=e.review_fingerprint(post)
        if len(sig)!=16: raise e.Stop('Fingerprint unavailable')
        result['reviewed']=True
        print('PASS: production draft path and SEO review fingerprint verified; no message sent.',flush=True)
    failure=None
    try:
        with patch.object(e,'wp',side_effect=guarded_wp),patch.object(e,'wait_for_review',side_effect=verify_no_send):
            e.create_review_draft(polished,content,uid)
        if not result['reviewed']: raise e.Stop('Review test did not complete')
    except Exception as err:
        failure=err
        print('SAFE STOP: production draft path failed:',type(err).__name__,str(err)[:180],flush=True)
        if created:
            try:
                actual=e.read_rankmath(created[0]); expected=e.seo_values(polished)
                print('Test values expected:',repr(expected),flush=True)
                print('Test values observed:',repr({k:actual[k] for k in expected}),flush=True)
            except Exception:
                print('Test metadata details unavailable.',flush=True)
    finally:
        for pid in created:
            try:
                p=original('/posts/'+str(pid)+'?context=edit')
                if (p.get('author')!=uid or p.get('status')!='draft' or marker not in e.raw(p)
                        or e.title(p) not in (subject,e.HOLD+subject)):
                    raise e.Stop('Test draft changed; cleanup skipped')
                trashed=original('/posts/'+str(pid),method='DELETE')
                if trashed.get('status')!='trash': raise e.Stop('Trash not confirmed')
                print('Temporary draft cleanup: trash confirmed',flush=True)
            except Exception as err:
                print('Cleanup not confirmed; inspect temporary draft',pid,flush=True)
                failure=failure or err
    if failure: raise SystemExit(1)

if __name__=='__main__': main()
