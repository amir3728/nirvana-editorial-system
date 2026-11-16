import unittest
from unittest.mock import patch
import prepare_photo_reviews as p
import editorial as e

class PhotoReviewTests(unittest.TestCase):
 def test_replaces_exact_one_figure_and_escapes(self):
  old='<figure class="wp-block-image"><img src="https://nirvanaport.com/wp-content/uploads/2026/x.webp" alt="Illustrative rendering of A tile from the Nirvana catalogue" width="1024" height="1024" loading="lazy" /><figcaption>Illustrative product rendering: <a href="https://nirvanaport.com/tiles/a/">A</a> from Nirvana.</figcaption></figure>'
  t=dict(p.TARGETS[0]);t['creator']='A & B'
  new=p.replace_figure('<p>lead</p>'+old+'<p>end</p>',t,{'source_url':'https://nirvanaport.com/wp-content/uploads/x.webp'})
  self.assertIn('A &amp; B',new);self.assertIn('max-width:760px',new);self.assertNotIn('Illustrative product rendering',new);self.assertIn('<p>end</p>',new)
  with self.assertRaises(e.Stop):p.replace_figure(old+old,t,{'source_url':'https://nirvanaport.com/wp-content/uploads/x.webp'})
 def test_changed_draft_stops_before_upload(self):
  with patch.object(e,'current_post',return_value={'id':282,'status':'publish'}),patch.object(p,'upload_webp') as upload:
   with self.assertRaises(e.Stop):p.prepare(p.TARGETS[0],3)
   upload.assert_not_called()
 def test_asset_magic_and_ceiling(self):
  for target in p.TARGETS:
   b=p.Path(target['file']).read_bytes();self.assertEqual(b[:4],b'RIFF');self.assertEqual(b[8:12],b'WEBP');self.assertLess(len(b),1_000_000)
