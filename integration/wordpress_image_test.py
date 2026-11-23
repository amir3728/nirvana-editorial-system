"""Only tests an isolated localhost WordPress instance, never production."""
import io
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from unittest.mock import patch
from PIL import Image
import editorial as e
import editorial_images as im

host='http://127.0.0.1:8888'
wp_url=host+'/wp-json/wp/v2'
password=open(os.environ['RUNNER_TEMP']+'/wp-test-password').read()
content=('<p>Introduction.</p><h2>Joint example</h2>'
         '<p>A visible joint separates adjacent tile edges.</p>'
         '<h2>References</h2><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->')
pos=content.index('</p>',content.index('<h2>Joint example</h2>'))+4
buf=io.BytesIO();Image.new('RGB',(800,800),'#eee9df').save(buf,format='WEBP')
candidate={'target':{'insert_at':pos},'webp':buf.getvalue(),'width':800,'height':800,
    'alt':'A local test image representing tile joints','candidate':{'title':'File:Local test.jpg',
    'artist':'Local test creator','page':'https://commons.wikimedia.org/wiki/File:Local_test.jpg',
    'license_name':'CC0','license_url':im.CC0}}
polished={'title':'Local image test','meta_description':'Local test','slug':'local-image-test'}
orig=im._commons_url
real_wp=e.wp
def local_or_original(url, name):
    if name=='nirvanaport.com': return url.startswith(host+'/wp-content/uploads/')
    return orig(url,name)
with patch.object(e,'WP',wp_url),patch.object(im,'_commons_url',side_effect=local_or_original), \
     patch.dict(os.environ,{'WORDPRESS_USERNAME':'lab_admin','WORDPRESS_APP_PASSWORD':password}), \
     patch.object(e,'wait_for_review') as review:
    e.create_review_draft(polished,content,1,candidate)
    assert review.call_count==1
    saved=review.call_args.args[0]
    assert saved['status']=='draft' and e.title(saved)=='Local image test'
    assert '<figure' in e.raw(saved) and 'Local test.jpg' in e.raw(saved)
    assert saved['featured_media']==0
    print('PASS: WordPress draft held, media uploaded and read back, figure saved, draft released for simulated review; no publication.')

# Force a media readback mismatch, verify the actual newly uploaded media is
# deleted and the new post remains held; never call a publication endpoint.
with patch.object(e,'WP',wp_url),patch.object(im,'_commons_url',side_effect=local_or_original), \
     patch.dict(os.environ,{'WORDPRESS_USERNAME':'lab_admin','WORDPRESS_APP_PASSWORD':password}):
    before=real_wp('/media?per_page=100&context=edit')
    def wrong_readback(path,payload=None,method=None):
        result=real_wp(path,payload,method)
        if path.startswith('/media/') and path.endswith('?context=edit') and isinstance(result,dict):
            result=dict(result);result['alt_text']='deliberate mismatch'
        return result
    with patch.object(e,'wp',side_effect=wrong_readback),patch.object(e,'wait_for_review') as review:
        try:
            e.create_review_draft({**polished,'title':'Local failed image test','slug':'local-failed-image-test'},content,1,candidate)
            raise AssertionError('Corrupt readback was not blocked')
        except e.Stop:
            pass
        review.assert_not_called()
    after=real_wp('/media?per_page=100&context=edit')
    assert {x['id'] for x in after}=={x['id'] for x in before}
    rows=real_wp('/posts?status=draft&per_page=100&context=edit')
    held=[p for p in rows if e.title(p)==e.HOLD+'Local failed image test']
    assert len(held)==1 and e.raw(held[0])==content
    print('PASS: media readback mismatch blocked release and safely cleaned the new attachment.')

# Exercise the original diagram path against an actual isolated WordPress.
diagram_content=('<p>Introduction.</p><h2>Measuring floor area</h2>'
    '<p>For an L-shaped room floor divide the area into rectangles, calculate each and sum the totals.</p>'
    '<h2>References</h2><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->')
diagram_target=im.sections(diagram_content,e.plain)[0]
diagram_target['visual']='Diagram of an L-shaped floor divided into rectangular sections'
diagram=im.generated_l_shape(diagram_target)
assert diagram is not None
with patch.object(e,'WP',wp_url),patch.object(im,'_commons_url',side_effect=local_or_original), \
     patch.dict(os.environ,{'WORDPRESS_USERNAME':'lab_admin','WORDPRESS_APP_PASSWORD':password}), \
     patch.object(e,'wait_for_review') as review:
    e.create_review_draft({'title':'Original diagram integration','meta_description':'Local test','slug':'original-diagram-integration'},diagram_content,1,diagram)
    saved=review.call_args.args[0]
    assert saved['status']=='draft' and '<figcaption>Illustrative diagram:' in e.raw(saved)
    assert 'Wikimedia' not in e.raw(saved)
    print('PASS: original L-shaped diagram uploaded, read back, placed, and draft released for simulated review; no publication.')
