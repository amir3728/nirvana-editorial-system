import unittest
from unittest.mock import patch
import editorial as e
from topic_plan import next_foundation, topic_marker

class CatalogueImageTests(unittest.TestCase):
    def test_linked_product_and_exact_media(self):
        url=e.SITE+'/wp-content/uploads/2026/11/thing-render.webp'; page=e.SITE+'/tiles/thing/'
        tile={'title':'Thing','permalink':page,'gallery':[{'url':url,'width':1024,'height':1024}]}
        rows=[{'id':4,'source_url':url,'mime_type':'image/webp'}]
        with patch.object(e,'wp',return_value=rows): image=e.catalogue_image({'article_html':'<a href="'+page+'">Thing</a>'},[tile])
        self.assertEqual(image['id'],4)
        out=e.insert_catalogue_image('<p>Hello</p><h2>Next</h2>',image)
        self.assertIn('alt="Illustrative rendering of Thing tile',out); self.assertIn(url,out);self.assertLess(out.index('<figure'),out.index('<h2>'))
    def test_reject_external_and_low_resolution(self):
        for url,width in [('https://evil.example/img-render.webp',1024),(e.SITE+'/wp-content/uploads/img-render.webp',100)]:
            with self.assertRaises(e.Stop): e.catalogue_image({'article_html':''},[{'title':'X','permalink':e.SITE+'/tiles/x/','gallery':[{'url':url,'width':width,'height':1024}]}])
    def test_draft_without_image_is_sent_for_review(self):
        import copy
        content='<p>Useful text.</p><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
        polished={'title':'X','seo_title':'X SEO','primary_keyword':'tile','meta_description':'A guide','slug':'x'}
        state={}
        def wp(path,payload=None,method=None):
            if path=='/posts':
                state.update({'id':5,'author':4,'status':'draft','title':{'raw':payload['title']},
                  'content':{'raw':payload['content']},'excerpt':{'raw':payload['excerpt']},
                  'slug':'x','featured_media':0,'categories':[],'tags':[]})
                return {'id':5}
            state['title']['raw']=payload['title'];return copy.deepcopy(state)
        seo=e.seo_values(polished)
        with patch.object(e,'wp',side_effect=wp),patch.object(e,'current_post',side_effect=lambda _:copy.deepcopy(state)), \
             patch.object(e,'set_and_verify_rankmath'),patch.object(e,'read_rankmath',return_value=seo), \
             patch.object(e,'wait_for_review') as review:
            e.create_review_draft(polished,content,4)
        self.assertEqual(state['status'],'draft')
        self.assertEqual(state['featured_media'],0)
        self.assertIn(e.SEO_MARKER,state['content']['raw'])
        self.assertNotIn('<img',state['content']['raw'])
        review.assert_called_once()

    def test_image_free_draft_still_requires_marker_and_verified_readback(self):
        polished={'title':'X','meta_description':'A guide','slug':'x'}
        with patch.object(e,'wp') as wp:
            with self.assertRaises(e.Stop): e.create_review_draft(polished,e.SOURCE_NOTE,4)
            wp.assert_not_called()
        content='<p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
        saved={'id':5,'author':4,'status':'draft','title':{'raw':'X'},'content':{'raw':content},'featured_media':99}
        with patch.object(e,'wp',return_value={'id':5}), patch.object(e,'current_post',return_value=saved), patch.object(e,'wait_for_review') as review:
            with self.assertRaises(e.Stop): e.create_review_draft(polished,content,4)
            review.assert_not_called()
    def test_pending_foundations_advance_only_when_requested(self):
        first=next_foundation([]); d={'status':'draft','title':{'raw':first['topic']},'content':{'raw':topic_marker(first['id'])}}
        self.assertEqual(next_foundation([d])['id'],first['id'])
        self.assertNotEqual(next_foundation([d],include_drafts=True)['id'],first['id'])
