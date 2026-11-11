import copy, unittest
from unittest.mock import patch
import one_time_contextual_preview as x
import editorial as e

class ContextPreviewTests(unittest.TestCase):
    def test_mismatched_preview_stops_without_write(self):
        p={'id':278,'author':7,'status':'draft','title':{'raw':e.HOLD+'Draft'},'content':{'raw':'changed <!-- '+e.MARKER+' --> '+x.topic_marker('tile-finishes-matte-glossy')}}
        with patch.object(x,'verify_catalog'),patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'current_post',return_value=p),patch.object(e,'send') as send:
            with self.assertRaisesRegex(e.Stop,'changed since creation'):x.run()
            wp.assert_called_once_with('/users/me?context=edit');send.assert_not_called()
    def test_rejects_not_held_and_missing_marker(self):
        p={'id':278,'author':7,'status':'draft','title':{'raw':'Draft'},'content':{'raw':'<!-- '+e.MARKER+' -->'}}
        with self.assertRaises(e.Stop):x.verify_post(p,7)
        p['title']['raw']=e.HOLD+'Draft'
        with self.assertRaises(e.Stop):x.verify_post(p,7)
    def test_success_changes_only_three_text_snippets_and_remains_held(self):
        import hashlib
        body='<p>'+('</p><p>'.join(a for a,b in x.EDITS))+'</p><!-- '+e.MARKER+' -->'+x.topic_marker('tile-finishes-matte-glossy')
        post={'id':278,'author':7,'status':'draft','title':{'raw':e.HOLD+'Draft'},'content':{'raw':body},'slug':'draft','excerpt':{'raw':'Description'}}
        revised=body
        for old,new in x.EDITS: revised=revised.replace(old,new,1)
        saved=copy.deepcopy(post);saved['content']['raw']=revised
        with patch.object(x,'verify_catalog'),patch.object(x,'EXPECTED',hashlib.sha256(body.encode()).hexdigest()),patch.object(e,'wp',side_effect=[{'id':7},{}]) as wp,patch.object(e,'current_post',side_effect=[post,post,saved]),patch.object(e,'send') as send:
            x.run()
            self.assertEqual(wp.call_args.args,('/posts/278',{'content':revised},'POST'))
            send.assert_called_once()

    def test_exactly_three_safe_edits(self):
        self.assertEqual(len(x.EDITS),3)
        self.assertEqual(len({a for a,b in x.EDITS}),3)
        self.assertTrue(all('<a href="https://nirvanaport.com/' in b for a,b in x.EDITS))
if __name__=='__main__':unittest.main()
