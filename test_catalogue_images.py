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
    def test_no_image_no_draft(self):
        with patch.object(e,'wp') as wp:
            with self.assertRaises(e.Stop): e.create_review_draft({'title':'X'}, e.SOURCE_NOTE+e.MARKER, 4, [])
            wp.assert_not_called()
    def test_pending_foundations_advance_only_when_requested(self):
        first=next_foundation([]); d={'status':'draft','title':{'raw':first['topic']},'content':{'raw':topic_marker(first['id'])}}
        self.assertEqual(next_foundation([d])['id'],first['id'])
        self.assertNotEqual(next_foundation([d],include_drafts=True)['id'],first['id'])
