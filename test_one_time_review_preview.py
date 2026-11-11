import copy, unittest
from unittest.mock import patch
import editorial as e
import one_time_review_preview as p

class PreviewTests(unittest.TestCase):
    def test_create_once_and_keep_hold(self):
        created={'id':123}
        saved={'id':123,'author':7,'status':'draft','title':{'raw':e.HOLD+p.TOPIC},'content':{'raw':p.ARTICLE+'<!-- '+e.MARKER+' -->\n'+p.topic_marker('tile-finishes-matte-glossy')}}
        def call(path,payload=None,method=None):
            return {'id':7} if path.startswith('/users/me') else created
        with patch.object(e,'wp',side_effect=call) as wp,patch.object(e,'wp_list',return_value=[]),patch.object(e,'current_post',return_value=saved),patch.object(e,'send') as send,patch('builtins.print'):
            p.run()
            payload=wp.call_args_list[1].args[1]
            self.assertEqual(payload['status'],'draft');self.assertTrue(payload['title'].startswith(e.HOLD))
            self.assertIn(p.topic_marker('tile-finishes-matte-glossy'),payload['content'])
            self.assertEqual(len(wp.call_args_list),2);send.assert_called_once()
            self.assertEqual(len(send.call_args.args),1)
    def test_pending_draft_blocks_new_write(self):
        pending={'id':4,'author':7,'status':'draft','title':{'raw':e.HOLD+'Previous'},'content':{'raw':e.MARKER}}
        with patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'wp_list',return_value=[pending]),patch.object(e,'send') as send,patch('builtins.print'):
            p.run();wp.assert_called_once();send.assert_not_called()
    def test_existing_similar_post_blocks_new_write(self):
        post={'status':'publish','title':{'raw':p.TOPIC},'content':{'raw':''}}
        with patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'wp_list',side_effect=[[],[post]]),patch('builtins.print'):
            with self.assertRaises(e.Stop):p.run()
            wp.assert_called_once()
    def test_missing_or_invalid_save_requires_inspection(self):
        with patch.object(e,'wp',side_effect=[{'id':7},{'id':123}]) as wp,patch.object(e,'wp_list',return_value=[]),patch.object(e,'current_post',return_value={'id':123,'status':'publish'}),patch.object(e,'send') as send,patch('builtins.print'):
            with self.assertRaises(e.Stop):p.run()
            self.assertEqual(len(wp.call_args_list),2);send.assert_not_called()

if __name__=='__main__':unittest.main()
