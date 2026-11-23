"""Read-only Commons/Openverse retrieval diagnostic; no uploads or model calls."""
from unittest.mock import patch
import editorial as e
import editorial_images as images


def main():
    target={'id':0, 'heading':'Grout color comparison', 'text':'x'*100, 'insert_at':0,
            'visual':'matching and contrasting grout color between tiles', 'query':'tile grout color'}
    seen=[]
    original=images.discover
    def logged(query):
        candidates=original(query)
        seen.append(query)
        print('Commons query:',query,'eligible records:',len(candidates),flush=True)
        return candidates
    def reject(target, candidate, data):
        # This diagnostic does not visually assess or approve an image.
        print('Ranked candidate for separate visual review:',candidate['title'],flush=True)
        return {'accept':False}
    with patch.object(images,'plan',return_value=target), patch.object(images,'discover',side_effect=logged), \
         patch.object(images,'download_thumbnail',return_value=b'diagnostic'), \
         patch.object(images,'prepare',return_value=(b'diagnostic',1200,800)):
        result=images.choose('',e.plain,None,reject)
    if seen!=['tile grout color','grout color']:
        raise SystemExit('Expected both bounded Commons searches')
    print('Diagnostic status:',result['status'],'; no visual approval, upload, draft or message.',flush=True)

if __name__=='__main__': main()
