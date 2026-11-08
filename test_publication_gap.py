"""Local, mocked demonstrations of known publication gaps; no network is used.

These tests describe present behavior, not desirable safety guarantees. If a
server-side compare-and-publish implementation is added, replace these with
real concurrency tests that assert stale versions cannot be published.
"""
import copy
import unittest
from unittest.mock import patch

import editorial as e
from test_editorial import POST, callback


class KnownPublicationGaps(unittest.TestCase):
    def test_edit_between_client_check_and_publish_can_be_published(self):
        state={'post':copy.deepcopy(POST)}
        original=copy.deepcopy(state['post'])
        def current_post(_):
            return copy.deepcopy(state['post'])
        def wp(_path, payload, _method):
            # Simulate a separate editor's committed change immediately after the
            # callback's GET/version check and immediately before its POST.
            state['post']['content']['raw']='<p>Changed after review.</p><!-- '+e.MARKER+' -->'
            state['post']['status']=payload['status']
            state['post']['link']='https://example.invalid/post'
            return copy.deepcopy(state['post'])
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',side_effect=current_post),\
             patch.object(e,'wp',side_effect=wp),patch.object(e,'api',return_value=({'status':'publish'},{})),\
             patch.object(e,'fetch_public',return_value=('', '', {})),patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('a',post=original),7)
        self.assertEqual(state['post']['status'],'publish')
        self.assertNotEqual(e.fingerprint(original),e.fingerprint(state['post']))
        self.assertIn('Changed after review',state['post']['content']['raw'])

    def test_seo_change_is_not_in_current_approval_fingerprint(self):
        original=copy.deepcopy(POST)
        changed=copy.deepcopy(original)
        # Stand-in for separate Rank Math storage; standard post data did not
        # expose these fields in the previous live check.
        original['rank_math_title']='Reviewed SEO title'
        changed['rank_math_title']='Changed SEO title'
        self.assertEqual(e.fingerprint(original),e.fingerprint(changed))
        published={**changed,'status':'publish','link':'https://example.invalid/post'}
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=changed),\
             patch.object(e,'wp',return_value=published) as write,patch.object(e,'api',return_value=({'status':'publish'},{})),\
             patch.object(e,'fetch_public',return_value=('', '', {})),patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('a',post=original),7)
        write.assert_called_once_with('/posts/13',{'status':'publish'},'POST')

if __name__=='__main__':
    unittest.main()
