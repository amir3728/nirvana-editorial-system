"""Fail-closed mitigation tests for known publication gaps; no network.

Disabling mutating Telegram callbacks prevents the unsafe client path from
being used. It does NOT implement atomic server-side compare-and-publish, does
not cover other clients, and does not add Rank Math to the fingerprint.
"""
import copy
import unittest
from unittest.mock import patch
import editorial as e
from test_editorial import POST, callback


class PublicationMitigationTests(unittest.TestCase):
    def test_legacy_approval_never_reads_or_writes_even_during_possible_race(self):
        state={'post':copy.deepcopy(POST)}
        original=copy.deepcopy(state['post'])
        def unsafe_write(_path,payload,_method):
            state['post']['content']['raw']='changed after check'
            state['post']['status']=payload['status']
            return state['post']
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post') as read,\
             patch.object(e,'wp',side_effect=unsafe_write) as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('a',post=original),7)
        read.assert_not_called();write.assert_not_called();self.assertEqual(state['post']['status'],'draft')

    def test_rank_math_not_in_fingerprint_but_legacy_approval_is_disabled(self):
        original=copy.deepcopy(POST);changed=copy.deepcopy(original)
        original['rank_math_title']='Reviewed SEO title';changed['rank_math_title']='Changed SEO title'
        self.assertEqual(e.fingerprint(original),e.fingerprint(changed))
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post') as read,patch.object(e,'wp') as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('a',post=original),7)
        read.assert_not_called();write.assert_not_called()

if __name__=='__main__':unittest.main()
